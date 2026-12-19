import { connection } from "next/server";
import { cliTree } from "@/lib/server/cli";

export async function GET(request: Request) {
  await connection();
  const refresh = new URL(request.url).searchParams.has("refresh");
  try {
    return Response.json(await cliTree(refresh));
  } catch (error) {
    return Response.json({ error: `Could not read the tools' commands: ${(error as Error).message}` }, { status: 500 });
  }
}
