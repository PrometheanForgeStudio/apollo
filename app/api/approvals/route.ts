import { connection } from "next/server";
import { fail, projectOf } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

/** Every approval gate still awaiting a decision, across all assets. */
export async function GET(request: Request) {
  await connection();
  try {
    return Response.json(await studioJson(projectOf(request), ["asset", "approvals", "--all", "--json"]));
  } catch (e) {
    return fail(e, 500);
  }
}
