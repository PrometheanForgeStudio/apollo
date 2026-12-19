import { connection } from "next/server";
import { createProject, getProject, listProjects, projectNameValid } from "@/lib/projects";

export async function GET() {
  await connection();
  return Response.json(await listProjects());
}

export async function POST(request: Request) {
  await connection();
  const body = (await request.json()) as { name?: string; repoRoot?: string };
  const { name, repoRoot } = body;
  if (!name || !projectNameValid(name)) return Response.json({ error: "bad project name" }, { status: 400 });
  if (!repoRoot) return Response.json({ error: "repoRoot required" }, { status: 400 });
  if (getProject(name)) return Response.json({ error: "Project already exists" }, { status: 409 });
  try {
    const project = await createProject(name, repoRoot);
    return Response.json(project);
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 400 });
  }
}
