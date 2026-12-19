"use client";

import { Bot, Wrench } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { elapsed, JobProgress } from "@/components/job-view";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { usePoll } from "@/hooks/use-poll";
import type { Job } from "@/lib/types";

export default function JobsPage() {
  const params = useSearchParams();
  const project = params.get("project") ?? "";
  const url = `/api/jobs?limit=200${project ? `&project=${project}` : ""}`;
  const { data: jobs } = usePoll<Job[]>(url, 3000);
  return (
    <>
      <PageHeader title="Jobs" description="Every tool run and agent turn started from the Studio. They keep running if the Studio restarts. Heavy work (3D, images, music, Blender builds, Unreal) runs one job at a time; the rest waits its turn." />
      <div className="p-4">
        {jobs && jobs.length === 0 && <p className="text-sm text-muted-foreground">Nothing has run yet. Start something from Create asset, Agents or All tools.</p>}
        {jobs && jobs.length > 0 && (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-10" />
                <TableHead>What</TableHead>
                <TableHead className="w-44">Status</TableHead>
                <TableHead className="w-24">Time</TableHead>
                <TableHead className="w-40">Started</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {jobs.map((job) => (
                <TableRow key={job.id}>
                  <TableCell>{job.kind === "agent" ? <Bot className="size-4 text-muted-foreground" /> : <Wrench className="size-4 text-muted-foreground" />}</TableCell>
                  <TableCell className="max-w-0">
                    <Link href={job.kind === "agent" && job.threadId ? `/agents/${job.threadId}?project=${project}` : `/jobs/${job.id}?project=${project}`} className="block truncate font-mono text-xs hover:text-primary">
                      {job.title}
                    </Link>
                  </TableCell>
                  <TableCell className="grid gap-1">
                    <StatusBadge status={job.status} />
                    {job.queuePosition ? <span className="text-[11px] text-muted-foreground">number {job.queuePosition} in line</span> : null}
                    <JobProgress job={job} />
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">{elapsed(job)}</TableCell>
                  <TableCell className="text-xs text-muted-foreground">{new Date(job.createdAt).toLocaleString()}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </div>
    </>
  );
}
