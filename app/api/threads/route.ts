import { randomUUID } from "node:crypto";
import { connection } from "next/server";
import { RUNNERS } from "@/lib/runners";
import { createThread, listThreads } from "@/lib/server/agents";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(request: Request) {
  await connection();
  const group = new URL(request.url).searchParams.get("group");
  const threads = await listThreads(project(request));
  return Response.json(group ? threads.filter((t) => t.groupId === group) : threads);
}

/**
 * Start a conversation. With runners (several agents), the same message goes to each, in one group
 * that the compare page shows side by side; each uses its first mode and its own default model.
 */
export async function POST(request: Request) {
  const body = (await request.json()) as { prompt?: string; runner?: string; runners?: string[]; role?: string; model?: string; mode?: string; project?: string };
  const prompt = body.prompt?.trim();
  if (!prompt) return Response.json({ error: "Write a message first" }, { status: 400 });
  const proj = body.project ?? project(request);
  try {
    if (body.runners?.length) {
      const groupId = randomUUID();
      const threads = [];
      for (const id of body.runners) {
        const r = RUNNERS.find((x) => x.id === id);
        if (!r) throw new Error(`unknown agent ${id}`);
        const mode = r.modes.some((m) => m.id === body.mode) ? body.mode! : r.modes[0].id;
        threads.push(await createThread(proj, { prompt, runner: r.id, role: body.role ?? "assistant", model: "", mode, groupId }));
      }
      return Response.json({ groupId, threads });
    }
    const thread = await createThread(proj, {
      prompt,
      runner: body.runner ?? "claude",
      role: body.role ?? "assistant",
      model: (body.model ?? "").trim(),
      mode: body.mode ?? "",
    });
    return Response.json(thread);
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 400 });
  }
}
