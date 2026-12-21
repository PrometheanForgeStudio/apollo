"use client";

import { Check, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { Approval, PlanRow } from "@/lib/studio-types";
import { useProjectUrl } from "@/hooks/use-project-url";
import { cn } from "@/lib/utils";

const GATE: Record<string, { label: string; hint: string }> = {
  before: { label: "Before it runs", hint: "The stage waits for your consent before it starts" },
  after: { label: "After it runs", hint: "The stage ran; its outputs wait for your consent" },
};

const STATE: Record<string, { cls: string; label: string }> = {
  pending: { cls: "bg-stone-500/10 text-stone-300 border-stone-500/30", label: "Awaiting your decision" },
  approved: { cls: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30", label: "Approved" },
  rejected: { cls: "bg-destructive/15 text-red-300 border-destructive/40", label: "Rejected" },
};

export function ApprovalRow({
  approval,
  assetId,
  version,
  planRow,
  onDecided,
}: {
  approval: Approval;
  assetId: string;
  version: string;
  planRow?: PlanRow;
  onDecided?: () => void;
}) {
  const url = useProjectUrl();
  const [deciding, setDeciding] = useState<"approve" | "reject" | null>(null);
  const gate = GATE[approval.when];
  const state = STATE[approval.state];

  async function decide(approve: boolean) {
    setDeciding(approve ? "approve" : "reject");
    try {
      const res = await fetch(url(`/api/assets/${assetId}/approve`), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          version,
          stage: approval.stage_id,
          approve,
          reject: !approve,
          note: approval.note ?? undefined,
        }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Could not record the decision");
      toast.success(`Stage ${approval.stage_id} ${approve ? "approved" : "rejected"}`);
      onDecided?.();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setDeciding(null);
    }
  }

  const pending = approval.state === "pending";
  return (
    <Card className={cn("border-l-2 pl-3", pending ? "border-amber-500" : "border-muted")}>
      <CardHeader className="flex flex-row items-center justify-between gap-2 pb-1.5">
        <div className="min-w-0">
          <CardTitle className="text-sm">{planRow?.title ?? approval.stage_id}</CardTitle>
          <CardDescription className="text-xs text-muted-foreground">
            {gate.label} · {gate.hint}{approval.note ? ` · ${approval.note}` : ""}
          </CardDescription>
        </div>
        <Badge variant="outline" className={cn("text-[10px]", state.cls)}>
          {state.label}
        </Badge>
      </CardHeader>
      <CardContent className="pt-1.5">
        <div className="grid gap-2 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs text-muted-foreground">{approval.stage_id}</span>
            {planRow?.provider && (
              <span className="font-mono text-xs text-muted-foreground">{planRow.provider_name ?? planRow.provider}</span>
            )}
            {planRow?.optional && <Badge variant="outline" className="text-[10px]">optional</Badge>}
          </div>
          {approval.at && (
            <p className="text-[10px] text-muted-foreground">
              Recorded {new Date(approval.at).toLocaleString()}
            </p>
          )}
        </div>
        <div className="flex gap-2 sm:flex-row sm:items-center">
          {pending && (
            <Button
              size="sm"
              onClick={() => decide(true)}
              disabled={deciding === "approve"}
              className="flex-1"
            >
              {deciding === "approve" ? <Loader2 className="size-3.5 mr-1.5 animate-spin" /> : <Check className="size-3.5 mr-1.5" />}
              Approve
            </Button>
          )}
          {pending && (
            <Button
              size="sm"
              variant="destructive"
              onClick={() => decide(false)}
              disabled={deciding === "reject"}
              className="flex-1"
            >
              {deciding === "reject" ? <Loader2 className="size-3.5 mr-1.5 animate-spin" /> : <X className="size-3.5 mr-1.5" />}
              Reject
            </Button>
          )}
          {!pending && (
            <Button size="sm" variant="outline" disabled>
              {approval.state === "approved" ? <Check className="size-3.5 mr-1.5" /> : <X className="size-3.5 mr-1.5" />}
              Decided
            </Button>
          )}
          <a
            href={url(`/assets/${assetId}?v=${version}`)}
            className="text-[10px] underline-offset-4 hover:underline text-muted-foreground ml-auto sm:ml-0"
          >
            View version
          </a>
        </div>
      </CardContent>
    </Card>
  );
}

function Loader2({ className }: { className?: string }) {
  return <svg className={cn("animate-spin -ml-1 h-3.5 w-3.5", className)} xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
  </svg>;
}
