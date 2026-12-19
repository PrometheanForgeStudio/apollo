"use client";

import { MessageSquare } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/page-header";
import { ApprovalBadge, type ModelRow } from "@/components/approval-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { usePoll } from "@/hooks/use-poll";
import { fileUrl } from "@/lib/files";

export default function ModelsPage() {
  const params = useSearchParams();
  const project = params.get("project") ?? "";
  const proj = project ? `?project=${project}` : "";
  const { data: models } = usePoll<ModelRow[]>(`/api/models${proj}`, 8000);
  return (
    <>
      <PageHeader title="Models" description="Every model made with python -m tools model: builds, review sheets, Kiln notes and approval">
        <Button size="sm" asChild>
          <Link href={`/create${proj}`}>New model</Link>
        </Button>
      </PageHeader>
      <div className="grid gap-4 p-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
        {models?.map((m) => (
          <Link key={m.name} href={`/models/${m.name}${proj}`} className="group overflow-hidden rounded-xl border bg-card transition hover:border-primary/50">
            <div className="checker aspect-[4/3] overflow-hidden">
              {m.thumbnail && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={`${fileUrl(m.thumbnail)}${proj}`} alt={m.name} className="size-full object-contain transition group-hover:scale-[1.02]" />
              )}
            </div>
            <div className="grid gap-2 p-3">
              <div className="flex items-center gap-2">
                <span className="font-medium">{m.name}</span>
                <span className="text-xs text-muted-foreground">{m.type}</span>
                {m.kilnOpenNotes ? (
                  <span className="ml-auto flex items-center gap-1 text-xs text-amber-300" title="Open notes in Kiln Studio">
                    <MessageSquare className="size-3.5" /> {m.kilnOpenNotes}
                  </span>
                ) : null}
              </div>
              <p className="line-clamp-2 text-xs text-muted-foreground">{m.brief}</p>
              <div className="flex flex-wrap gap-1.5">
                <ApprovalBadge model={m} />
                {m.height && <Badge variant="secondary">{m.height} m</Badge>}
              </div>
            </div>
          </Link>
        ))}
      </div>
    </>
  );
}
