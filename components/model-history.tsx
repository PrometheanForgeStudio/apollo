"use client";

import { ChevronDown, ChevronUp, CheckCircle, Clock, Triangle, Box, ImageIcon, AlertTriangle } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { fileUrl } from "@/lib/files";
import type { ModelRoundDetail } from "@/lib/types";
import { cn } from "@/lib/utils";

interface ModelHistoryProps {
  modelName: string;
  rounds: ModelRoundDetail[];
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

function formatNumber(n: number): string {
  if (n >= 1000000) return (n / 1000000).toFixed(1) + "M";
  if (n >= 1000) return (n / 1000).toFixed(1) + "k";
  return n.toString();
}

function DiffBadge({ label, value, positiveIsGood = false }: { label: string; value: number; positiveIsGood?: boolean }) {
  if (value === 0) return null;
  const isPositive = value > 0;
  const good = positiveIsGood ? isPositive : !isPositive;
  return (
    <Badge variant={good ? "default" : "destructive"} className="text-xs gap-1">
      {label} {isPositive ? "+" : ""}{value.toFixed(label.includes("%") ? 1 : 0)}
    </Badge>
  );
}

function RoundCard({ round, index, expanded, onToggle }: { round: ModelRoundDetail; index: number; expanded: boolean; onToggle: () => void }) {
  const isApproved = round.approved;
  const stats = round.stats;
  const diff = round.diff;

  return (
    <Card className={cn("overflow-hidden", isApproved && "border-emerald-500/30 bg-emerald-500/5")}>
      <CardHeader className="p-3" onClick={onToggle}>
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="icon" onClick={(e) => { e.stopPropagation(); onToggle(); }} aria-label={expanded ? "Collapse" : "Expand"}>
            {expanded ? <ChevronUp className="size-4" /> : <ChevronDown className="size-4" />}
          </Button>
          <div className="flex items-center gap-2 flex-1 min-w-0">
            <span className="font-mono font-semibold text-sm">{round.name}</span>
            <span className="text-xs text-muted-foreground">{formatDate(round.date)}</span>
            {isApproved && (
              <CheckCircle className="size-4 text-emerald-400" />
            )}
          </div>
          <div className="flex items-center gap-1.5">
            {stats && (
              <>
                <Badge variant="secondary" className="text-[10px]"><Triangle className="size-2.5 mr-1" /> {formatNumber(stats.triangles)} tris</Badge>
                <Badge variant="secondary" className="text-[10px]"><Box className="size-2.5 mr-1" /> {stats.materials} mats</Badge>
              </>
            )}
            {diff && (
              <>
                <DiffBadge label="Δ" value={diff.triangles} positiveIsGood={false} />
                <DiffBadge label="Δ%" value={diff.trianglesPct} positiveIsGood={false} />
              </>
            )}
          </div>
        </div>
      </CardHeader>
      {expanded && (
        <CardContent className="grid gap-4 p-3 pt-0">
          <Separator />
          {round.evidence && (
            <div className="rounded-md bg-emerald-500/10 border border-emerald-500/20 p-3 text-sm">
              <p className="font-medium text-emerald-300 mb-1">Approved: “{round.evidence}”</p>
            </div>
          )}
          {stats && (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard icon={<Triangle className="size-4" />} label="Triangles" value={formatNumber(stats.triangles)} diff={diff?.triangles} diffPct={diff?.trianglesPct} />
              <StatCard icon={<Box className="size-4" />} label="Materials" value={stats.materials} diff={diff?.materials} />
              <StatCard icon={<ImageIcon className="size-4" />} label="Vertex Colors" value={stats.vertexColors ? "Yes" : "No"} />
              <StatCard icon={<AlertTriangle className="size-4" />} label="UV Overlaps" value={stats.uvOverlaps} diff={diff ? 0 : undefined} positiveIsGood={false} />
            </div>
          )}
            {stats && (
            <div className="grid gap-2 sm:grid-cols-3">
              <StatCard icon={<Box className="size-4" />} label="Bounds X" value={stats.bounds.x.toFixed(3) + "m"} diff={diff?.bounds.x} />
              <StatCard icon={<Box className="size-4" />} label="Bounds Y" value={stats.bounds.y.toFixed(3) + "m"} diff={diff?.bounds.y} />
              <StatCard icon={<Box className="size-4" />} label="Bounds Z" value={stats.bounds.z.toFixed(3) + "m"} diff={diff?.bounds.z} />
            </div>
          )}
          {round.sheets.length > 0 && (
            <div>
              <h4 className="text-xs font-medium text-muted-foreground mb-2">Review Sheets</h4>
              <div className="flex flex-wrap gap-2">
                {round.sheets.slice(0, 6).map((sheet) => (
                  <a key={sheet} href={fileUrl(sheet)} target="_blank" rel="noopener noreferrer" className="group">
                    <img src={fileUrl(sheet)} alt={sheet} className="h-20 w-auto object-contain rounded border border-transparent group-hover:border-primary/50 transition" />
                  </a>
                ))}
                {round.sheets.length > 6 && <span className="text-xs text-muted-foreground self-center">+{round.sheets.length - 6} more</span>}
              </div>
            </div>
          )}
          {round.models.length > 0 && (
            <div className="flex items-center gap-2 text-xs">
              <span className="text-muted-foreground">Model:</span>
              {round.models.map((m) => (
                <a key={m} href={fileUrl(m)} target="_blank" rel="noopener noreferrer" className="font-mono text-primary hover:underline">
                  {m.split("/").pop()}
                </a>
              ))}
            </div>
          )}
          {round.logs.length > 0 && (
            <div className="flex items-center gap-2 text-xs">
              <span className="text-muted-foreground">Logs:</span>
              {round.logs.map((l) => (
                <a key={l} href={fileUrl(l)} target="_blank" rel="noopener noreferrer" className="font-mono text-primary hover:underline">
                  {l.split("/").pop()}
                </a>
              ))}
            </div>
          )}
          {round.reviewerPrompt && (
            <div className="flex items-center gap-2 text-xs">
              <a href={fileUrl(round.reviewerPrompt)} target="_blank" rel="noopener noreferrer" className="font-mono text-primary hover:underline">
                reviewer.md
              </a>
            </div>
          )}
        </CardContent>
      )}
    </Card>
  );
}

function StatCard({ icon, label, value, diff, diffPct, positiveIsGood = true }: { icon: React.ReactNode; label: string; value: string | number; diff?: number; diffPct?: number; positiveIsGood?: boolean }) {
  return (
    <div className="rounded-lg border p-3">
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground mb-1">
        {icon}
        <span>{label}</span>
      </div>
      <div className="flex items-baseline gap-1.5">
        <span className="font-mono font-semibold text-sm">{value}</span>
        {diff !== undefined && diff !== 0 && (
          <Badge variant={diff > 0 === positiveIsGood ? "default" : "destructive"} className="text-[10px]">
            {diff > 0 ? "+" : ""}{diffPct !== undefined ? diffPct.toFixed(1) + "%" : diff}
          </Badge>
        )}
      </div>
    </div>
  );
}

export function ModelHistory({ modelName, rounds }: ModelHistoryProps) {
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);

  if (!rounds.length) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-muted-foreground">
          No review rounds yet. Run <kbd className="px-1.5 py-0.5 rounded bg-muted">model review</kbd> to create the first one.
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="grid gap-4">
      <div className="flex items-center justify-between">
        <h3 className="font-medium">Build History ({rounds.length} round{rounds.length !== 1 ? "s" : ""})</h3>
        <Button variant="outline" size="sm" onClick={() => setExpandedIndex(expandedIndex === null ? 0 : null)}>
          {expandedIndex === null ? "Expand all" : "Collapse all"}
        </Button>
      </div>
      <div className="grid gap-3">
        {rounds.map((round, index) => (
          <RoundCard
            key={round.name}
            round={round}
            index={index}
            expanded={expandedIndex === index}
            onToggle={() => setExpandedIndex(expandedIndex === index ? null : index)}
          />
        ))}
      </div>
    </div>
  );
}