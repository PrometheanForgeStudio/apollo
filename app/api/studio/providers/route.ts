import { connection } from "next/server";
import { fail, projectOf } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

let cache: { at: number; project: string; data: unknown } | null = null;

/** Every provider, its status and its fit for this machine. Cached 30 s (detection runs programs). */
export async function GET(request: Request) {
  await connection();
  const project = projectOf(request);
  const refresh = new URL(request.url).searchParams.has("refresh");
  if (!refresh && cache && cache.project === project && Date.now() - cache.at < 30_000) return Response.json(cache.data);
  try {
    const data = await studioJson(project, ["provider", "list"]);
    cache = { at: Date.now(), project, data };
    return Response.json(data);
  } catch (e) {
    return fail(e, 500);
  }
}
