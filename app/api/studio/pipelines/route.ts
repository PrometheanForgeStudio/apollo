import { connection } from "next/server";
import { fail, projectOf } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

export async function GET(request: Request) {
  await connection();
  try {
    return Response.json(await studioJson(projectOf(request), ["pipeline", "list"]));
  } catch (e) {
    return fail(e, 500);
  }
}
