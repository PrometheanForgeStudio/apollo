import { watch, type FSWatcher } from "node:fs";
import { mkdirSync } from "node:fs";
import { connection } from "next/server";
import { dataDir, modelsDir } from "@/lib/server/paths";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

/** One push channel for every page: a `change` event names what changed under .data
 * (jobs/<id>, threads/<id>, decisions/<name>, models/<name>, models), at most every 400 ms.
 * Pages reload what they show.
 */
export async function GET(request: Request) {
  await connection();
  const proj = project(request);
  mkdirSync(dataDir(proj), { recursive: true });
  const encoder = new TextEncoder();
  let watcher: FSWatcher | null = null;
  let ping: ReturnType<typeof setInterval> | undefined;
  let flush: ReturnType<typeof setTimeout> | undefined;
  const pending = new Set<string>();

  let modelsWatcher: FSWatcher | null = null;
  const stream = new ReadableStream({
    start(controller) {
      const send = (event: string, data: unknown) => {
        try {
          controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
        } catch {
          /* closed */
        }
      };
      send("hello", {});
      watcher = watch(dataDir(proj), { recursive: true }, (_type, name) => {
        if (!name) return;
        const parts = String(name).split("/");
        // Logs grow all the time; the job page streams them separately.
        if (parts[0] === "jobs" && (parts[2] === "log" || parts[2] === "outputs.txt")) return;
        pending.add(parts.slice(0, 2).join("/").replace(/\.json(\.tmp)?$/, ""));
        flush ??= setTimeout(() => {
          flush = undefined;
          send("change", [...pending]);
          pending.clear();
        }, 400);
      });

      // Watch models directory for new models, approvals, review rounds
      try {
        modelsWatcher = watch(modelsDir(proj), { recursive: true }, (_type, name) => {
          if (!name) return;
          const parts = String(name).split("/");
          const modelName = parts[0];
          if (!modelName) return;
          // Ignore transient files
          const last = parts[parts.length - 1];
          if (last.startsWith(".") || last.endsWith(".tmp") || last === "review.log") return;
          // Emit model-specific and list change events
          pending.add(`models/${modelName}`);
          pending.add("models");
          flush ??= setTimeout(() => {
            flush = undefined;
            send("change", [...pending]);
            pending.clear();
          }, 400);
        });
      } catch {
        // modelsDir might not exist yet
      }

      ping = setInterval(() => send("ping", Date.now()), 25000);
    },
    cancel() {
      watcher?.close();
      modelsWatcher?.close();
      clearInterval(ping);
      clearTimeout(flush);
    },
  });
  return new Response(stream, {
    headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache, no-transform", Connection: "keep-alive" },
  });
}
