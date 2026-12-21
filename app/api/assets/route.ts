import { connection } from "next/server";
import { fail, projectOf } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

export async function GET(request: Request) {
  await connection();
  try {
    return Response.json(await studioJson(projectOf(request), ["asset", "list"]));
  } catch (e) {
    return fail(e, 500);
  }
}

const CATEGORIES = ["prop", "environment", "character", "sprite", "texture", "ui", "audio", "music", "vfx", "other"];

export async function POST(request: Request) {
  const body = (await request.json()) as { name?: string; category?: string; engine?: string; brief?: string };
  const name = (body.name ?? "").trim();
  if (!name || name.length > 120) return fail("give the asset a name (up to 120 characters)");
  if (body.category && !CATEGORIES.includes(body.category)) return fail("unknown category");
  if (body.engine && !["godot", "unreal", "unity", "generic"].includes(body.engine)) return fail("unknown engine");
  const args = ["asset", "new", name, "--category", body.category ?? "prop", "--engine", body.engine ?? "godot"];
  if (body.brief) args.push("--brief", body.brief.slice(0, 4000));
  try {
    return Response.json(await studioJson(projectOf(request), args));
  } catch (e) {
    return fail(e, 500);
  }
}
