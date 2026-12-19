import { connection } from "next/server";
import { decide, pickCandidate, readDecisions, type Checkpoint } from "@/lib/server/decisions";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(_request: Request, ctx: RouteContext<"/api/decisions/[name]">) {
  await connection();
  const { name } = await ctx.params;
  try {
    return Response.json(await readDecisions(project(_request), name));
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 400 });
  }
}

/**
 * The owner's decision at a checkpoint: {checkpoint: "front", candidate: N} picks a front concept;
 * {checkpoint: "views"|"mesh", file} approves; {checkpoint, undo: true} takes it back.
 */
export async function POST(request: Request, ctx: RouteContext<"/api/decisions/[name]">) {
  const { name } = await ctx.params;
  const body = (await request.json()) as { checkpoint?: Checkpoint; candidate?: number; file?: string; note?: string; undo?: boolean };
  try {
    if (!body.checkpoint || !["front", "views", "mesh"].includes(body.checkpoint)) throw new Error("checkpoint must be front, views or mesh");
    if (body.file && (!body.file.startsWith("source-assets/generated/") || body.file.includes(".."))) throw new Error("bad file");
    if (body.undo) return Response.json(await decide(project(request), name, body.checkpoint, null));
    if (body.checkpoint === "front" && body.candidate) return Response.json(await pickCandidate(project(request), name, body.candidate));
    return Response.json(await decide(project(request), name, body.checkpoint, { file: body.file, note: body.note }));
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 400 });
  }
}
