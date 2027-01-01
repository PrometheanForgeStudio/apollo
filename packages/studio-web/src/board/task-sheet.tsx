"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@workspace/ui/components/sheet"
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@workspace/ui/components/tabs"
import { Confirm } from "@workspace/studio-web/ui"
import type { Task, TeamRole } from "@workspace/studio-web/types/tasks"
import { AgentTab } from "@workspace/studio-web/board/agent-tab"
import { DetailsTab } from "@workspace/studio-web/board/details-tab"
import { LinkedAssets } from "@workspace/studio-web/board/linked-assets"
import type { Change } from "@workspace/studio-web/board/types"

export function TaskSheet({
  task,
  tasks,
  roles,
  onClose,
  change,
  remove,
  start,
  stop,
  send,
  reviewHref,
}: {
  task: Task
  tasks: Task[]
  roles: TeamRole[]
  onClose: () => void
  change: Change
  remove: () => Promise<void>
  start: () => void
  stop: () => void
  send: (text: string) => Promise<boolean>
  reviewHref: (build: string) => string
}) {
  const { t } = useTranslation("studioWeb")
  const [deleting, setDeleting] = React.useState(false)
  return (
    <Sheet open onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-2xl">
        <SheetHeader>
          <SheetTitle className="pr-8 break-words">{task.title}</SheetTitle>
          <SheetDescription>
            {task.id}
            {task.build ? ` · ${t("build.title")} ${task.build}` : ""}
          </SheetDescription>
        </SheetHeader>
        <div className="grid gap-4 px-4 pb-4 text-sm">
          <Tabs defaultValue={task.agent ? "agent" : "details"}>
            <TabsList>
              {(["details", "assets", "agent"] as const).map((tab) => (
                <TabsTrigger key={tab} value={tab}>
                  {t(`board.tabs.${tab}`)}
                </TabsTrigger>
              ))}
            </TabsList>
            <TabsContent value="details" className="grid gap-4 pt-2">
              <DetailsTab
                task={task}
                tasks={tasks}
                roles={roles}
                change={change}
                onDelete={() => setDeleting(true)}
              />
            </TabsContent>
            <TabsContent value="assets" className="pt-2">
              <LinkedAssets task={task} change={change} />
            </TabsContent>
            <TabsContent value="agent" className="pt-2">
              <AgentTab
                task={task}
                start={start}
                stop={stop}
                send={send}
                reviewHref={reviewHref}
              />
            </TabsContent>
          </Tabs>
        </div>
        <Confirm
          open={deleting}
          title={t("board.deleteTitle")}
          description={t("board.deleteDescription")}
          action={t("board.delete")}
          destructive
          onClose={() => setDeleting(false)}
          onConfirm={remove}
        />
      </SheetContent>
    </Sheet>
  )
}
