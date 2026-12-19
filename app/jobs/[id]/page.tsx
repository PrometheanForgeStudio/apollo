"use client";

import { RotateCcw } from "lucide-react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { JobView } from "@/components/job-view";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { usePoll } from "@/hooks/use-poll";
import type { Job } from "@/lib/types";

export default function JobPage() {
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const project = params.get("project") ?? "";
  const proj = project ? `?project=${project}` : "";
  const { data } = usePoll<{ job: Job }>(`/api/jobs/${id}${proj}`, 0);
  const job = data?.job;
  return (
    <>
      <PageHeader title={job?.title ?? "Job"} description={job ? `Started ${new Date(job.createdAt).toLocaleString()}` : undefined}>
        {job?.command && (
          <Button variant="outline" size="sm" asChild>
            <Link href={`/tools?cmd=${job.command.join(".")}${proj}`}>
              <RotateCcw /> Open the tool
            </Link>
          </Button>
        )}
      </PageHeader>
      <div className="p-4">
        <JobView id={id} />
      </div>
    </>
  );
}
