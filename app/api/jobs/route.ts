import { connection } from "next/server";
import { buildArgs } from "@/lib/argv";
import { cliTree, findCommand } from "@/lib/server/cli";
import { listJobs } from "@/lib/server/jobs";
import { startToolJob } from "@/lib/server/scheduler";
import type { FollowUp, FormValues, JobKind } from "@/lib/types";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(request: Request) {
  await connection();
  const params = new URL(request.url).searchParams;
  const kind = params.get("kind") as JobKind | null;
  return Response.json(
    await listJobs(project(request), { kind: kind ?? undefined, limit: Number(params.get("limit") ?? 100), threadId: params.get("thread") ?? undefined }),
  );
}

/**
 * Start a `python -m tools` command, either from a form ({command, values}: the arguments are built here
 * from the CLI's own schema) or as plain arguments ({args}: from `python -m tools studio run` or a chain).
 * Heavy commands wait their turn unless force is set.
 */
export async function POST(request: Request) {
  const body = (await request.json()) as {
    command?: string[];
    values?: FormValues;
    args?: string[];
    threadId?: string;
    force?: boolean;
    then?: FollowUp[];
    project?: string;
  };
  let args: string[];
  try {
    if (body.args) {
      if (!Array.isArray(body.args) || !body.args.every((a) => typeof a === "string")) throw new Error("args must be a list of words");
      args = body.args;
    } else {
      const command = findCommand(await cliTree(), body.command ?? []);
      if (!command) return Response.json({ error: "No such command" }, { status: 400 });
      args = buildArgs(command, body.values ?? {});
    }
    const threadId = body.threadId && /^[0-9a-f-]{36}$/.test(body.threadId) ? body.threadId : undefined;
    return Response.json(await startToolJob(project(request), args, { threadId, force: !!body.force, then: body.then }));
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 400 });
  }
}
