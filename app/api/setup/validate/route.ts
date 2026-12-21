import { connection } from "next/server";
import { fail } from "@/lib/server/request";
import { validateRepoRoot } from "@/lib/setup";

/** Validate a proposed game-repository root for the setup wizard: it must exist
 *  and be a directory. Returns what we can tell about it without guessing. */
export async function POST(request: Request) {
  await connection();
  const body = (await request.json().catch(() => ({}))) as { repoRoot?: string };
  const result = validateRepoRoot(body?.repoRoot ?? "");
  if (!result.ok) return fail(result.error ?? "invalid repository root", 400);
  // result.ok true guarantees result.resolved is set.
  return Response.json({ ok: true, repoRoot: result.resolved!, exists: true, isDir: true });
}
