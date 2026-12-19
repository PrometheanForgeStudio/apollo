import { open } from "node:fs/promises";
import { connection } from "next/server";
import { logPath, readJob } from "@/lib/server/jobs";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

/** The job's log as server-sent events: `log` chunks as they are written, then `status`. */
export async function GET(request: Request, ctx: RouteContext<"/api/jobs/[id]/stream">) {
  await connection();
  const { id } = await ctx.params;
  const proj = project(request);
  if (!readJob(id, proj)) return new Response("No such job", { status: 404 });
  const from = Number(new URL(request.url).searchParams.get("from") ?? 0);
  const encoder = new TextEncoder();
  const decoder = new TextDecoder();
  let offset = Number.isFinite(from) && from > 0 ? from : 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let closed = false;

  const stream = new ReadableStream({
    async start(controller) {
      const send = (event: string, data: unknown) =>
        controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
      const tick = async () => {
        if (closed) return;
        try {
          const file = await open(logPath(id, proj), "r");
          try {
            const { size } = await file.stat();
            while (offset < size) {
              const buffer = Buffer.alloc(Math.min(size - offset, 256 * 1024));
              const { bytesRead } = await file.read(buffer, 0, buffer.length, offset);
              if (!bytesRead) break;
              offset += bytesRead;
              send("log", { text: decoder.decode(buffer.subarray(0, bytesRead), { stream: true }), offset });
            }
          } finally {
            await file.close();
          }
          const job = readJob(id, proj);
          send("status", job);
          if (job && job.status !== "running" && job.status !== "queued") {
            closed = true;
            controller.close();
            return;
          }
        } catch (error) {
          send("error", { message: (error as Error).message });
        }
        timer = setTimeout(tick, 700);
      };
      await tick();
    },
    cancel() {
      closed = true;
      clearTimeout(timer);
    },
  });
  return new Response(stream, {
    headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache, no-transform", Connection: "keep-alive" },
  });
}
