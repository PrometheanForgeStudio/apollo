import { Badge } from "@/components/ui/badge";
import type { ModelSummary } from "@/lib/types";

export type ModelRow = ModelSummary & { kilnOpenNotes: number | null; kilnUrl: string | null };

export function ApprovalBadge({ model }: { model: ModelSummary }) {
  if (model.approved) return <Badge className="bg-emerald-500/15 text-emerald-300">Approved {model.approved.date}</Badge>;
  if (model.rounds.length) return <Badge variant="outline" className="border-primary/40 text-primary">In review · {model.rounds[0]}</Badge>;
  return <Badge variant="outline">Not built</Badge>;
}
