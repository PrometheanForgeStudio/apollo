import { useSearchParams } from "next/navigation";

/** Append ?project=<name> to a URL when the page has a project search param. */
export function withProject(url: string): string {
  const params = new URL(url, window.location.origin);
  const existing = new URLSearchParams(window.location.search).get("project");
  if (!existing) return url;
  if (params.searchParams.has("project")) return url;
  return `${url}${url.includes("?") ? "&" : "?"}project=${existing}`;
}
