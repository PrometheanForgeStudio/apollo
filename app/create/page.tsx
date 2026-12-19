import { redirect } from "next/navigation";

/**
 * The old Create page drove commands that live in the game repository, not in this backend
 * (docs/KNOWN_ISSUES.md #1). Asset creation is now the pipeline-driven New asset page.
 */
export default async function CreatePage({ searchParams }: PageProps<"/create">) {
  const project = (await searchParams).project;
  redirect(typeof project === "string" ? `/assets/new?project=${encodeURIComponent(project)}` : "/assets/new");
}
