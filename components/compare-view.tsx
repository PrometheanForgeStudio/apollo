"use client";

import { useState } from "react";
import { FileTile } from "@/components/file-preview";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { fileUrl } from "@/lib/files";
import type { ModelRound } from "@/lib/types";
import { GlbView } from "@/components/studio/glb-view";

/** Two GLBs side by side; each viewer orbits its own camera. */
function TwinViewers({ left, right }: { left: string; right: string }) {
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <div className="relative">
        <GlbView src={left} className="h-[50vh] w-full" />
      </div>
      <div className="relative">
        <GlbView src={right} className="h-[50vh] w-full" />
      </div>
    </div>
  );
}

/** Two builds of a model, or a build against its concept: models, then sheets, side by side. */
export function CompareView({ rounds, refs }: { rounds: ModelRound[]; refs: string[] }) {
  const withModel = rounds.filter((r) => r.models[0]);
  const [left, setLeft] = useState(withModel[1]?.name ?? withModel[0]?.name ?? "");
  const [right, setRight] = useState(withModel[0]?.name ?? "");
  const CONCEPT = "concept";
  const L = withModel.find((r) => r.name === left);
  const R = withModel.find((r) => r.name === right);
  const pick = (value: string, set: (v: string) => void) => (
    <Select value={value} onValueChange={set}>
      <SelectTrigger className="w-40"><SelectValue /></SelectTrigger>
      <SelectContent>
        {refs.length > 0 && <SelectItem value={CONCEPT}>Concept</SelectItem>}
        {withModel.map((r) => <SelectItem key={r.name} value={r.name}>{r.name}</SelectItem>)}
      </SelectContent>
    </Select>
  );
  const sheetsOf = (side: string, round?: ModelRound) => (side === CONCEPT ? refs : round?.sheets ?? []);
  const sheetName = (p: string) => p.split("/").pop()!.replace(/^.*?(sheet|_)/, "");
  const ls = sheetsOf(left, L);
  const rs = sheetsOf(right, R);
  return (
    <div className="grid gap-4">
      <div className="flex items-center gap-2 text-sm">
        {pick(left, setLeft)} <span className="text-muted-foreground">against</span> {pick(right, setRight)}
      </div>
      {L && R ? (
        <TwinViewers left={fileUrl(L.models[0])} right={fileUrl(R.models[0])} />
      ) : (
        <p className="text-xs text-muted-foreground">Pick two builds to view them side by side; the concept shows its pictures below.</p>
      )}
      <div className="grid gap-2">
        {Array.from({ length: Math.max(ls.length, rs.length) }, (_, i) => (
          <div key={i} className="grid grid-cols-2 gap-2">
            {ls[i] ? <FileTile path={ls[i]} caption={sheetName(ls[i])} onOpen={(p) => window.open(fileUrl(p), "_blank")} /> : <div />}
            {rs[i] ? <FileTile path={rs[i]} caption={sheetName(rs[i])} onOpen={(p) => window.open(fileUrl(p), "_blank")} /> : <div />}
          </div>
        ))}
      </div>
    </div>
  );
}
