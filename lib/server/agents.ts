import "server-only";
import { randomBytes, randomUUID } from "node:crypto";
import { mkdirSync, readFileSync } from "node:fs";
import fs from "node:fs/promises";
import path from "node:path";
import { ROLES, STUDIO_NOTE } from "@/lib/roles";
import { RUNNERS, runner as getRunner } from "@/lib/runners";
import type { Thread, ThreadEvent } from "@/lib/types";
import { logPath, readJob, startJob } from "./jobs";
import { dataDir, PYTHON, repoRoot } from "./paths";

export function threadsDir(project = "default"): string {
  return path.join(dataDir(project), "threads");
}

function threadFile(project: string, id: string): string {
  if (!/^[0-9a-f-]{36}$/.test(id)) throw new Error(`bad thread id ${id}`);
  return path.join(threadsDir(project), `${id}.json`);
}

async function save(project: string, thread: Thread): Promise<void> {
  await fs.mkdir(threadsDir(project), { recursive: true });
  const file = threadFile(project, thread.id);
  await fs.writeFile(file + ".tmp", JSON.stringify(thread, null, 1));
  await fs.rename(file + ".tmp", file);
}

export async function readThread(project: string, id: string): Promise<Thread | null> {
  try {
    return JSON.parse(await fs.readFile(threadFile(project, id), "utf8"));
  } catch {
    return null;
  }
}

function lastTurnRunning(project: string, thread: Thread): boolean {
  const last = thread.turns.at(-1);
  return !!last && readJob(last.jobId, project, { light: true })?.status === "running";
}

export async function listThreads(project = "default"): Promise<(Thread & { running: boolean; waiting: number })[]> {
  let names: string[] = [];
  try {
    names = await fs.readdir(threadsDir(project));
  } catch {
    return [];
  }
  const threads = await Promise.all(names.filter((n) => n.endsWith(".json")).map((n) => readThread(project, n.slice(0, -5))));
  return threads
    .filter((t): t is Thread => !!t)
    .map((t) => ({
      ...t,
      running: lastTurnRunning(project, t),
      waiting: (t.events ?? []).filter((e) => (e.type === "ask" || e.type === "permission") && !e.answer).length,
    }))
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt));
}

export async function createThread(project: string, opts: {
  prompt: string;
  runner: string;
  role: string;
  model: string;
  mode: string;
  groupId?: string;
}): Promise<Thread> {
  const r = RUNNERS.find((x) => x.id === opts.runner);
  if (!r) throw new Error(`unknown agent ${opts.runner}`);
  if (!ROLES.some((x) => x.id === opts.role)) throw new Error(`unknown role ${opts.role}`);
  const mode = opts.mode || r.modes[0].id;
  if (!r.modes.some((m) => m.id === mode)) throw new Error(`${r.name} has no mode ${mode}`);
  if (opts.model && !/^[\w./:#@-]+$/.test(opts.model)) throw new Error("A model name has letters, digits and . / : # @ - only");
  const thread: Thread = {
    id: randomUUID(),
    title: opts.prompt.replace(/\s+/g, " ").slice(0, 80),
    runner: r.id,
    role: opts.role,
    model: opts.model,
    mode,
    sessionId: null,
    createdAt: new Date().toISOString(),
    turns: [],
    events: [],
    groupId: opts.groupId,
  };
  return addTurn(project, thread, opts.prompt);
}

export async function continueThread(project: string, id: string, prompt: string): Promise<Thread> {
  const thread = await readThread(project, id);
  if (!thread) throw new Error("no such conversation");
  if (lastTurnRunning(project, thread)) throw new Error("the agent is still working on the last message");
  // Programs that choose their own session id print it; read it from the turns so far.
  if (!thread.sessionId) {
    const r = getRunner(thread.runner);
    for (const turn of thread.turns) {
      try {
        thread.sessionId = r.sessionFromLog(readFileSync(logPath(turn.jobId), "utf8"));
      } catch {
        /* log gone */
      }
      if (thread.sessionId) break;
    }
  }
  return addTurn(project, thread, prompt);
}

async function addTurn(project: string, thread: Thread, prompt: string): Promise<Thread> {
  const r = getRunner(thread.runner);
  const role = ROLES.find((x) => x.id === thread.role) ?? ROLES[0];
  // Claude Code sends its permission questions to the owner through the Studio (tools/studio/mcp.py).
  const permissionServer =
    r.id === "claude"
      ? JSON.stringify({
          mcpServers: {
            studio: {
              command: PYTHON,
              args: ["-m", "tools.studio.mcp"],
              cwd: repoRoot(),
              env: { PYTHONPATH: repoRoot(), STUDIO_THREAD_ID: thread.id, STUDIO_URL: process.env.STUDIO_URL ?? `http://127.0.0.1:${process.env.STUDIO_PORT ?? process.env.PORT ?? "4850"}` },
            },
          },
        })
      : undefined;
  const argv = r.argv({
    prompt,
    first: thread.turns.length === 0,
    threadId: thread.id,
    sessionId: thread.sessionId,
    model: thread.model,
    mode: thread.mode,
    instructions: `${role.prompt}\n\n${STUDIO_NOTE}`,
    permissionServer,
  });
  const job = await startJob({
    kind: "agent",
    lane: "light",
    title: `${r.name}: ${thread.title}`,
    argv,
    threadId: thread.id,
    // A permission question may wait for the owner for a long time.
    env: r.id === "claude" ? { MCP_TOOL_TIMEOUT: String(24 * 3600 * 1000) } : undefined,
    project,
  });
  thread.turns.push({ jobId: job.id, prompt });
  await save(project, thread);
  return thread;
}

/** Something the agent shows or asks the owner. */
export async function addEvent(project: string, threadId: string, event: Pick<ThreadEvent, "type" | "text" | "paths" | "options" | "input">): Promise<ThreadEvent> {
  const thread = await readThread(project, threadId);
  if (!thread) throw new Error("no such conversation");
  const full: ThreadEvent = {
    ...event,
    id: `e${Date.now().toString(36)}${randomBytes(2).toString("hex")}`,
    jobId: thread.turns.at(-1)?.jobId,
    at: new Date().toISOString(),
  };
  thread.events = [...(thread.events ?? []), full];
  await save(project, thread);
  return full;
}

export async function readEvent(project: string, threadId: string, eventId: string): Promise<ThreadEvent | null> {
  return (await readThread(project, threadId))?.events?.find((e) => e.id === eventId) ?? null;
}

/** The owner's answer. Questions go to the agent as its next message once its turn has ended. */
export async function answerEvent(project: string, threadId: string, eventId: string, answer: { text: string; allow?: boolean }): Promise<ThreadEvent> {
  const thread = await readThread(project, threadId);
  const event = thread?.events?.find((e) => e.id === eventId);
  if (!thread || !event) throw new Error("no such question");
  if (event.answer) throw new Error("already answered");
  event.answer = { ...answer, at: new Date().toISOString() };
  if (event.type !== "ask") event.delivered = true;
  await save(project, thread);
  await deliverAnswers(project);
  return event;
}

/** Send answered questions to agents whose turn has ended. Called by the scheduler too. */
export async function deliverAnswers(project = "default"): Promise<void> {
  let names: string[] = [];
  try {
    names = await fs.readdir(threadsDir(project));
  } catch {
    return;
  }
  for (const name of names.filter((n) => n.endsWith(".json"))) {
    const thread = await readThread(project, name.slice(0, -5));
    const ready = thread?.events?.filter((e) => e.type === "ask" && e.answer && !e.delivered) ?? [];
    if (!thread || !ready.length || lastTurnRunning(project, thread)) continue;
    // Claimed once, even with several server processes.
    try {
      mkdirSync(path.join(threadsDir(project), `${thread.id}.deliver-${ready.map((e) => e.id).join("-")}`));
    } catch {
      continue;
    }
    for (const e of ready) e.delivered = true;
    await save(project, thread);
    const text = ready.map((e) => `You asked: “${e.text}”\nThe owner answered: ${e.answer!.text}`).join("\n\n");
    await continueThread(project, thread.id, text).catch((error) => console.error("[studio] could not deliver an answer", error));
  }
}

/** Update a thread's title. */
export async function renameThread(project: string, id: string, title: string): Promise<Thread | null> {
  const thread = await readThread(project, id);
  if (!thread) return null;
  thread.title = title.trim().slice(0, 120) || thread.title;
  await save(project, thread);
  return thread;
}

/** Delete a thread permanently. */
export async function deleteThread(project: string, id: string): Promise<boolean> {
  const file = threadFile(project, id);
  try {
    await fs.rm(file);
    return true;
  } catch {
    return false;
  }
}

/** Search threads by title or prompt content. */
export async function searchThreads(project = "default", query: string): Promise<Thread[]> {
  const threads = await listThreads(project);
  const q = query.toLowerCase();
  return threads.filter((t) => t.title.toLowerCase().includes(q) || t.turns.some((t) => t.prompt.toLowerCase().includes(q)));
}

/** Export a thread as JSON or Markdown. */
export async function exportThread(project: string, id: string, format: "json" | "markdown" = "json"): Promise<string | null> {
  const thread = await readThread(project, id);
  if (!thread) return null;
  if (format === "json") return JSON.stringify(thread, null, 1);
  const lines = [`# ${thread.title}`, `Runner: ${thread.runner}, Role: ${thread.role}, Mode: ${thread.mode}`, ""];
  for (const turn of thread.turns) lines.push(`## ${turn.prompt}`, "");
  return lines.join("\n");
}

/** Create a new thread branched from a specific turn in an existing thread. */
export async function branchThread(project: string, opts: {
  sourceThreadId: string;
  turnIndex: number;
  prompt: string;
  runner?: string;
  role?: string;
  model?: string;
  mode?: string;
}): Promise<Thread> {
  const source = await readThread(project, opts.sourceThreadId);
  if (!source) throw new Error("no such conversation");
  if (opts.turnIndex < 0 || opts.turnIndex >= source.turns.length) throw new Error("bad turn index");
  return createThread(project, {
    prompt: opts.prompt,
    runner: opts.runner ?? source.runner,
    role: opts.role ?? source.role,
    model: opts.model ?? source.model,
    mode: opts.mode ?? source.mode,
    groupId: source.groupId,
  });
}
