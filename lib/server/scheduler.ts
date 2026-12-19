import "server-only";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import fs from "node:fs/promises";
import path from "node:path";
import { shellLine } from "@/lib/argv";
import { laneOf } from "@/lib/lanes";
import type { FollowUp, Job } from "@/lib/types";
import { createThread, deliverAnswers } from "./agents";
import { cliTree, commandOf } from "./cli";
import { allJobIds, heavyRunning, jobDir, launch, readJob, startJob } from "./jobs";
import { readModel } from "./models";
import { PYTHON, repoRoot } from "./paths";

/*
 * One tick every two seconds: start the next queued heavy job when none is running, start
 * the follow-ups of jobs that ended well, and hand the owner's answers to agents that have
 * finished their turn. Several server processes may tick at once (Next.js dev): every action
 * is claimed with an atomic mkdir first, so it happens once.
 */

function claim(dir: string, name: string): boolean {
  try {
    mkdirSync(path.join(dir, name));
    return true;
  } catch {
    return false;
  }
}

/** Start a tool command as a job, from the arguments after `python -m tools`. */
export async function startToolJob(
  project: string,
  args: string[],
  opts: { threadId?: string; then?: FollowUp[]; parentId?: string; force?: boolean } = {},
): Promise<Job> {
  const command = commandOf(await cliTree(), args);
  if (!command) throw new Error(`No such command: ${args.slice(0, 3).join(" ")}`);
  if (command.path[0] === "studio") throw new Error("Studio commands cannot run as jobs");
  return startJob({
    kind: "tool",
    title: shellLine(args),
    argv: [PYTHON, "-m", "tools", ...args],
    lane: laneOf(command.path),
    command: command.path,
    args,
    threadId: opts.threadId,
    then: opts.then,
    parentId: opts.parentId,
    force: opts.force,
    project,
  });
}

async function reviewerPrompt(project: string, model: string): Promise<string> {
  const detail = await readModel(project, model);
  const prompt = detail?.roundsDetail[0]?.reviewerPrompt;
  if (!prompt) throw new Error(`${model} has no reviewer prompt yet`);
  return fs.readFile(path.join(repoRoot(), prompt), "utf8");
}

async function startFollowUps(project: string, job: Job): Promise<void> {
  const next: NonNullable<Job["next"]> = [];
  for (const step of job.then ?? []) {
    try {
      if (step.type === "tool") {
        const started = await startToolJob(project, step.args, { then: step.then, parentId: job.id, threadId: job.threadId });
        next.push({ jobId: started.id, title: started.title });
      } else {
        const prompt = step.reviewOf ? await reviewerPrompt(project, step.reviewOf) : step.prompt ?? "";
        const thread = await createThread(project, { prompt, runner: step.runner, role: step.role, model: step.model, mode: step.mode });
        next.push({ threadId: thread.id, title: `${step.role} agent: ${thread.title}` });
      }
    } catch (error) {
      next.push({ title: `Could not start: ${(error as Error).message}` });
    }
  }
  writeFileSync(path.join(jobDir(job.id, project), "next.json"), JSON.stringify(next, null, 1));
}

async function tick(project: string): Promise<void> {
  const ids = allJobIds(project).slice(-400);
  // The heavy queue: oldest first, one at a time.
  if (!heavyRunning(project)) {
    for (const id of ids) {
      const job = readJob(id, project, { light: true });
      if (job?.status !== "queued" || job.lane !== "heavy") continue;
      const dir = jobDir(id, project);
      if (!claim(dir, "claim")) continue;
      let env: Record<string, string> = {};
      try {
        env = JSON.parse(readFileSync(path.join(dir, "env.json"), "utf8"));
      } catch {
        /* no extra environment */
      }
      launch(job, project, env);
      break;
    }
  }
  // Follow-ups of jobs that ended well.
  for (const id of ids) {
    const dir = jobDir(id, project);
    if (existsSync(path.join(dir, "followed"))) continue;
    const job = readJob(id, project, { light: true });
    if (!job?.then?.length || job.status === "running" || job.status === "queued") continue;
    if (!claim(dir, "followed")) continue;

    if (job.status === "completed") await startFollowUps(project, job);
    else writeFileSync(path.join(dir, "next.json"), JSON.stringify([{ title: `Not started: the job ${job.status}` }]));
  }
  await deliverAnswers(project);
}

declare global {
  var __studioScheduler: ReturnType<typeof setInterval> | undefined;
}

export function ensureScheduler(project = "default"): void {
  if (globalThis.__studioScheduler) return;
  let running = false;
  globalThis.__studioScheduler = setInterval(async () => {
    if (running) return;
    running = true;
    try {
      await tick(project);
    } catch (error) {
      console.error("[studio scheduler]", error);
    } finally {
      running = false;
    }
  }, 2000);
}
