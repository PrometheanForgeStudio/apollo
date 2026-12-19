import "server-only";
import { createReadStream, existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "fs";
import { spawn, spawnSync } from "child_process";
import path from "path";
import { projectConfigPath } from "@/lib/projects";
import { dataDir, PYTHON, repoRoot, TOOLS_PYTHONPATH, outputRoots, walkDir } from "./paths";
import type { Job, JobKind, JobOutputs, OutputFile, FollowUp } from "@/lib/types";
import type { Lane } from "@/lib/lanes";

export function jobsDir(project = "default"): string {
  return path.join(dataDir(project), "jobs");
}

const IS_WINDOWS = process.platform === "win32";

export function jobDir(id: string, project = "default"): string {
  return path.join(jobsDir(project), id);
}

function newId(): string {
  return crypto.randomUUID();
}

function alive(pid: number | undefined): boolean {
  if (!pid) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

function writeRecord(job: Job, project: string): void {
  const dir = jobDir(job.id, project);
  writeFileSync(path.join(dir, "record.json"), JSON.stringify(job, null, 2));
}

/** The last `bytes` of a file, as text ("" when it does not exist). */
export async function tail(file: string, bytes = 8192): Promise<string> {
  if (!existsSync(file)) return "";
  const size = statSync(file).size;
  if (size === 0) return "";
  const start = Math.max(0, size - bytes);
  return new Promise<string>((resolve) => {
    let out = "";
    const stream = createReadStream(file, { start, end: size - 1 });
    stream.on("data", (chunk) => (out += chunk.toString()));
    stream.on("end", () => resolve(out));
    stream.on("error", () => resolve(""));
  });
}

/** Start the process for a job that is ready to run. */
export function launch(job: Job, project: string, env: Record<string, string> = {}): Job {
  const dir = jobDir(job.id, project);
  writeFileSync(path.join(dir, "log"), "", { flag: "a" });
  // tools.lib.runjob writes the log and the exit code on every OS (no /bin/sh), and outlives this server.
  const child = spawn(PYTHON, ["-m", "tools.lib.runjob", dir, "--", ...job.argv], {
    cwd: repoRoot(project),
    detached: true,
    stdio: "ignore",
    windowsHide: true,
    env: {
      ...process.env,
      ...env,
      JOB_DIR: dir,
      STUDIO_JOB_DIR: dir,
      STUDIO_JOB_ID: job.id,
      STUDIO_URL: process.env.STUDIO_URL ?? `http://127.0.0.1:${process.env.STUDIO_PORT ?? process.env.PORT ?? "4850"}`,
      ...(job.threadId ? { STUDIO_THREAD_ID: job.threadId } : {}),
      ...(project !== "default" ? { PROJECT_CONFIG: projectConfigPath(project) } : {}),
      PYTHONPATH: TOOLS_PYTHONPATH,
      PYTHONUNBUFFERED: "1",
      FORCE_COLOR: "0",
    },
  });
  child.unref();
  job.pid = child.pid;
  job.startedAt = new Date().toISOString();
  job.status = "running";
  writeRecord(job, project);
  return job;
}

/** A heavy job is running now. */
export function heavyRunning(project = "default"): boolean {
  return allJobIds(project).some((id) => {
    const j = readJob(id, project, { light: true });
    return !!j && j.lane === "heavy" && j.status === "running";
  });
}

/** A heavy job is running or waiting: a new one must queue behind it. */
export function heavyBusy(project = "default", except?: string): boolean {
  return allJobIds(project).some((id) => {
    if (id === except) return false;
    const j = readJob(id, project, { light: true });
    return !!j && j.lane === "heavy" && (j.status === "running" || j.status === "queued");
  });
}

export async function startJob(opts: {
  kind: JobKind;
  title: string;
  argv: string[];
  lane: Lane;
  command?: string[];
  args?: string[];
  threadId?: string;
  then?: FollowUp[];
  parentId?: string;
  force?: boolean;
  env?: Record<string, string>;
  project?: string;
}): Promise<Job> {
  const projectName = opts.project ?? "default";
  const id = newId();
  const job: Job = {
    id,
    kind: opts.kind,
    title: opts.title,
    argv: opts.argv,
    lane: opts.lane,
    threadId: opts.threadId,
    status: "queued",
    createdAt: new Date().toISOString(),
    then: opts.then ?? [],
    next: [],
    parentId: opts.parentId,
  };
  mkdirSync(jobDir(id, projectName), { recursive: true });
  writeRecord(job, projectName);
  // Light work starts now; heavy work waits for the scheduler's one-at-a-time queue (unless forced).
  if (opts.lane !== "heavy" || opts.force) return launch(job, projectName, opts.env ?? {});
  if (opts.env) writeFileSync(path.join(jobDir(id, projectName), "env.json"), JSON.stringify(opts.env));
  return job;
}

/** Start a queued job now, ahead of the heavy queue (the owner confirmed it). */
export function runQueuedNow(id: string, project = "default"): Job | null {
  const job = readJob(id, project);
  if (!job || job.status !== "queued") return null;
  return launch(job, project);
}

export function allJobIds(project = "default"): string[] {
  const dir = jobsDir(project);
  if (!existsSync(dir)) return [];
  return readdirSync(dir).filter((f) => existsSync(path.join(dir, f, "record.json")));
}

/**
 * A job's record, brought up to date: a running job whose wrapper wrote an exit code has ended
 * (completed on 0, else failed); one whose process is gone without an exit code is "lost".
 */
// eslint-disable-next-line @typescript-eslint/no-unused-vars -- callers pass { light } (kept for compatibility)
export function readJob(id: string, project = "default", _opts: { light?: boolean } = {}): Job | null {
  let job: Job;
  try {
    job = JSON.parse(readFileSync(path.join(jobDir(id, project), "record.json"), "utf8"));
  } catch {
    return null;
  }
  if (job.status !== "running" && job.status !== "cancelled") return job;
  const exitFile = path.join(jobDir(id, project), "exit");
  if (existsSync(exitFile)) {
    if (job.exitCode !== undefined && job.exitCode !== null) return job;
    const code = Number.parseInt(readFileSync(exitFile, "utf8").trim(), 10);
    job.exitCode = Number.isNaN(code) ? null : code;
    if (job.status === "running") job.status = code === 0 ? "completed" : "failed";
    job.endedAt = job.endedAt ?? statSync(exitFile).mtime.toISOString();
    writeRecord(job, project);
  } else if (job.status === "running" && job.pid && !alive(job.pid)) {
    job.status = "lost";
    job.endedAt = new Date().toISOString();
    writeRecord(job, project);
  }
  return job;
}

export async function listJobs(project: string, filter?: { kind?: JobKind; limit?: number; threadId?: string }): Promise<Job[]> {
  const ids = allJobIds(project);
  const jobs = ids.map((id) => readJob(id, project)).filter((j): j is Job => !!j);
  jobs.sort((a, b) => (b.createdAt ?? "").localeCompare(a.createdAt ?? ""));
  // Queue position: oldest queued heavy job is number 1; the running heavy job has none.
  const queuedHeavy = jobs.filter((j) => j.lane === "heavy" && j.status === "queued");
  queuedHeavy.sort((a, b) => (a.createdAt ?? "").localeCompare(b.createdAt ?? ""));
  for (const [i, j] of queuedHeavy.entries()) j.queuePosition = i + 1;
  let result = jobs;
  if (filter?.kind) result = result.filter((j) => j.kind === filter.kind);
  if (filter?.threadId) result = result.filter((j) => j.threadId === filter.threadId);
  if (filter?.limit) result = result.slice(0, filter.limit);
  return result;
}

export function logPath(id: string, project = "default"): string {
  return path.join(jobDir(id, project), "log");
}

/** Stop a running job and everything it started, or take a queued one out. Only on the owner's click. */
export async function cancelJob(id: string, project = "default"): Promise<Job | null> {
  const job = readJob(id, project);
  if (!job) return null;
  if (job.pid && alive(job.pid)) {
    if (IS_WINDOWS) {
      // The whole tree; runjob still records the exit code if it survives long enough.
      spawnSync("taskkill", ["/PID", String(job.pid), "/T", "/F"], { windowsHide: true });
    } else {
      try {
        process.kill(-job.pid, "SIGTERM"); // the job's process group: the wrapper and everything it started
      } catch {
        try { process.kill(job.pid, "SIGTERM"); } catch {}
      }
    }
  }
  job.status = "cancelled";
  job.endedAt = new Date().toISOString();
  writeRecord(job, project);
  return job;
}

/** Files under the output roots written while the job ran (by modification time), newest first. */
export async function jobOutputs(job: Job, project = "default", limit = 300): Promise<JobOutputs> {
  const from = job.startedAt ? Date.parse(job.startedAt) - 1000 : Date.now();
  const until = job.endedAt ? Date.parse(job.endedAt) + 2000 : Infinity;
  const out: OutputFile[] = [];
  for (const root of outputRoots(project)) {
    const base = typeof root === "string" ? path.join(repoRoot(project), root) : root.absolute;
    if (!existsSync(base)) continue;
    try {
      for await (const full of walkDir(base, 8)) {
        if (path.basename(full).startsWith(".")) continue;
        const st = statSync(full, { throwIfNoEntry: false });
        if (!st || st.mtimeMs < from || st.mtimeMs > until) continue;
        out.push({ path: full, size: st.size, mtime: st.mtimeMs.toString() });
        if (out.length >= limit * 4) break;
      }
    } catch {
      continue;
    }
  }
  out.sort((a, b) => Number(b.mtime) - Number(a.mtime));
  return { files: out.slice(0, limit), method: "scan" };
}
