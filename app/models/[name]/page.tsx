"use client";

import { Bot, ExternalLink, Hammer, ScanEye } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import Markdown from "react-markdown";
import { toast } from "sonner";
import { FileGrid, FileTile, FileDialog } from "@/components/file-preview";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { usePoll } from "@/hooks/use-poll";
import { fileUrl } from "@/lib/files";
import type { KilnNote } from "@/lib/server/integrations";
import type { FollowUp, FormValues, ModelRound, ModelRoundDetail, ModelSummary } from "@/lib/types";
import { ApprovalBadge } from "@/components/approval-badge";
import { CompareView } from "@/components/compare-view";
import { InstallCard } from "@/components/install-card";
import { ModelHistory } from "@/components/model-history";


type Detail = ModelSummary & { roundsDetail: ModelRound[]; log: string | null; finals: string[] };

function projParam(project: string): string {
  return project ? `?project=${project}` : "";
}

async function runTool(command: string[], values: FormValues, then?: FollowUp[], project?: string): Promise<string> {
  const res = await fetch("/api/jobs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ command, values, then, project }) });
  const body = await res.json();
  if (!res.ok) throw new Error(body.error);
  return body.id;
}

export default function ModelPage() {
  const { name } = useParams<{ name: string }>();
  const params = useSearchParams();
  const project = params.get("project") ?? "";
  const router = useRouter();
  const proj = projParam(project);
  const { data } = usePoll<{ model: Detail; kiln: { notes: KilnNote[]; url: string } | null }>(`/api/models/${name}${proj}`, 10000);
  const [round, setRound] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [comparing, setComparing] = useState(false);
  const { data: historyData } = usePoll<{ name: string; rounds: ModelRoundDetail[] }>(`/api/models/${name}/history${proj}`, 15000);
  const model = data?.model;
  const kiln = data?.kiln;
  if (!model) return <PageHeader title={name} />;
  const current = model.roundsDetail.find((r) => r.name === (round ?? model.rounds[0])) ?? null;
  const openNotes = kiln?.notes.filter((n) => n.status === "open") ?? [];

  async function start(command: string[], values: FormValues, then?: FollowUp[]) {
    try {
      const id = await runTool(command, values, then, project || undefined);
      router.push(`/jobs/${id}${proj}`);
    } catch (error) {
      toast.error((error as Error).message);
    }
  }

  async function freshReview(_r: ModelRound) {
    try {
      const id = await runTool(["model", "review", "--model", name], {}, undefined, project || undefined);
      router.push(`/jobs/${id}${proj}`);
    } catch (error) {
      toast.error((error as Error).message);
    }
  }

  function notesToAgent() {
    const prompt = `Review the model ${name} and its latest build.`;
    router.push(`/agents?prompt=${encodeURIComponent(prompt)}${proj}`);
  }

  return (
    <>
      <PageHeader title={name} description={`Model ${name}`} />
      <div className="grid gap-4 p-4">
        <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {model.refs.map((ref) => (
            <div key={ref} className="checker aspect-[4/3] overflow-hidden rounded-lg border">
              {ref && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={fileUrl(ref)} alt={ref} className="size-full object-contain" />
              )}
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
