import { connection } from "next/server";
import { readModelRounds } from "@/lib/server/models";
import type { ModelRoundDetail } from "@/lib/types";

interface RouteContext {
  params: Promise<{ name: string }>;
}

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(_request: Request, context: RouteContext) {
  await connection();
  const { name } = await context.params;
  if (!/^[a-z0-9][a-z0-9-]*$/.test(name)) {
    return Response.json({ error: "Invalid model name" }, { status: 400 });
  }
  try {
    const rounds = await readModelRounds(project(_request), name);
    return Response.json({ name, rounds });
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 500 });
  }
}
