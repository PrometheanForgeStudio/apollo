"use client";

import { useSearchParams } from "next/navigation";
import { useCallback } from "react";

/** Returns a function that appends ?project=<name> to an API URL when the page has one (stable while the project is). */
export function useProjectUrl() {
  const params = useSearchParams();
  const project = params.get("project");
  return useCallback(
    (url: string) => (project ? `${url}${url.includes("?") ? "&" : "?"}project=${project}` : url),
    [project],
  );
}
