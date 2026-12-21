export { cn } from "cn";
import type { Classification } from "@/lib/studio-types";

/** Worst (most restrictive) licence classification across a list of licence records. Mirrors ProvidersPage ordering. */
export function worstLicenceClassification(licences: { classification: Classification }[]): Classification {
  const WORST: Classification[] = ["not-applicable", "commercial-clear", "conditional", "unknown", "non-commercial", "territory-restricted"];
  if (!licences.length) return "unknown";
  const meaningful = licences.filter((l) => l.classification !== "not-applicable");
  if (!meaningful.length) return "not-applicable";
  return meaningful.reduce((w, l) => (WORST.indexOf(l.classification) > WORST.indexOf(w) ? l.classification : w), "commercial-clear" as Classification);
}
