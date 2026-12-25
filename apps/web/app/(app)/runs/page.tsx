"use client"

import Link from "next/link"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table"

import { StatusBadge } from "@/components/studio/badges"
import { Muted, PageTitle, Problem } from "@/components/studio/common"
import { RunProgress, elapsed } from "@/components/studio/run-view"
import { currentLocale } from "@/lib/i18n"
import { runHref, useStudio } from "@/lib/studio/api"
import type { Run } from "@/lib/studio/types"
import { parseServerTime } from "@/lib/time"

export default function RunsPage() {
  const { data, error } = useStudio<Run[]>("/runs?limit=200", 3000)
  return (
    <div className="flex flex-col gap-4">
      <PageTitle title="Runs" description="Pipeline runs and commands. They keep running if Apollo restarts. Heavy work runs one at a time; the rest waits its turn." />
      <Problem error={error} />
      {data?.length === 0 ? <Muted>Nothing has run yet.</Muted> : null}
      {data?.length ? (
        <Table>
          <TableHeader>
            <TableRow><TableHead>What</TableHead><TableHead>Status</TableHead><TableHead>Time</TableHead><TableHead>Created</TableHead></TableRow>
          </TableHeader>
          <TableBody>
            {data.map((run) => (
              <TableRow key={run.id}>
                <TableCell className="max-w-0 w-full"><Link href={runHref(run.id)} className="block truncate font-mono text-xs hover:underline">{run.title}</Link></TableCell>
                <TableCell><div className="grid gap-1"><StatusBadge status={run.status} /><RunProgress run={run} /></div></TableCell>
                <TableCell>{elapsed(run)}</TableCell>
                <TableCell className="text-muted-foreground">{parseServerTime(run.created_at).toLocaleString(currentLocale())}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      ) : null}
    </div>
  )
}
