"use client"

import * as React from "react"
import Link from "next/link"
import { useTranslation } from "react-i18next"
import { XIcon } from "lucide-react"

import { api } from "@workspace/api-client"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Checkbox } from "@workspace/ui/components/checkbox"
import { Input } from "@workspace/ui/components/input"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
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
import { Textarea } from "@workspace/ui/components/textarea"

import { Criteria, Team } from "@/components/dashboard/overview-cards"
import { AgentState, PRIORITIES } from "./board"
import { Confirm, Muted } from "./common"
import { useStudio } from "@/lib/studio/api"
import type { AssetSummary, Task, TeamRole } from "@/lib/studio/types"

type Change = (body: Partial<Task>) => Promise<boolean>

/** A field saved when it is left, if it changed. */
function Field({
  value,
  save,
  multiline,
  ...props
}: {
  value: string
  save: (value: string) => Promise<boolean>
  multiline?: boolean
  "aria-label": string
  maxLength: number
}) {
  const [text, setText] = React.useState<string | null>(null)
  const shared = {
    ...props,
    placeholder: props["aria-label"],
    value: text ?? value,
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setText(e.target.value),
    onBlur: async () => {
      if (text === null) return
      if (text === value || (await save(text))) setText(null)
    },
  }
  return multiline ? (
    <Textarea {...shared} className="min-h-24" />
  ) : (
    <Input {...shared} />
  )
}

function Subtasks({ task, change }: { task: Task; change: Change }) {
  const { t } = useTranslation("studio")
  const [title, setTitle] = React.useState("")
  const items = task.subtasks ?? []
  return (
    <section className="grid gap-2">
      <h3 className="flex items-center gap-2 font-medium">
        {t("board.subtasks")}
        {items.length ? (
          <Badge variant="secondary">
            {t("board.subtaskCount", {
              done: items.filter((s) => s.done).length,
              total: items.length,
            })}
          </Badge>
        ) : null}
      </h3>
      {items.map((item, i) => (
        <div key={i} className="flex items-center gap-2">
          <Checkbox
            aria-label={item.title}
            checked={item.done}
            onCheckedChange={(checked) =>
              void change({
                subtasks: items.map((s, n) =>
                  n === i ? { ...s, done: checked === true } : s
                ),
              })
            }
          />
          <span className="min-w-0 flex-1 break-words">{item.title}</span>
          <Button
            type="button"
            size="icon-xs"
            variant="ghost"
            aria-label={t("board.removeSubtask", { title: item.title })}
            onClick={() =>
              void change({ subtasks: items.filter((_, n) => n !== i) })
            }
          >
            <XIcon />
          </Button>
        </div>
      ))}
      <form
        onSubmit={async (e) => {
          e.preventDefault()
          if (!title.trim()) return
          if (await change({ subtasks: [...items, { title, done: false }] }))
            setTitle("")
        }}
      >
        <Input
          aria-label={t("board.newSubtask")}
          placeholder={t("board.newSubtask")}
          maxLength={300}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
      </form>
    </section>
  )
}

function Assets({ task, change }: { task: Task; change: Change }) {
  const { t } = useTranslation("studio")
  const { data } = useStudio<{ assets: AssetSummary[] }>("/assets")
  const linked = task.assets ?? []
  const library = data?.assets ?? []
  return (
    <div className="grid gap-2">
      {linked.map((id) => {
        const asset = library.find((a) => a.id === id)
        const name = asset?.name ?? t("board.missingAsset", { id })
        return (
          <div key={id} className="flex items-center gap-2">
            {asset ? (
              <Link
                className="min-w-0 flex-1 break-words underline"
                href={`/assets/view/?id=${encodeURIComponent(id)}`}
              >
                {name}
              </Link>
            ) : (
              <span className="min-w-0 flex-1 break-words">{name}</span>
            )}
            {asset ? <Badge variant="outline">{asset.category}</Badge> : null}
            <Button
              type="button"
              size="icon-xs"
              variant="ghost"
              aria-label={t("board.unlink", { name })}
              onClick={() =>
                void change({ assets: linked.filter((a) => a !== id) })
              }
            >
              <XIcon />
            </Button>
          </div>
        )
      })}
      {linked.length ? null : <Muted>{t("board.noAssets")}</Muted>}
      <NativeSelect
        aria-label={t("board.linkAsset")}
        value=""
        onChange={(e) => void change({ assets: [...linked, e.target.value] })}
      >
        <NativeSelectOption value="">{t("board.linkAsset")}</NativeSelectOption>
        {library
          .filter((a) => !linked.includes(a.id))
          .map((a) => (
            <NativeSelectOption key={a.id} value={a.id}>
              {a.name}
            </NativeSelectOption>
          ))}
      </NativeSelect>
    </div>
  )
}

/** The agent's last tool calls in the task's chat, kept up to date while it works. */
function useCalls(chat: string | undefined, live: boolean) {
  const [calls, setCalls] = React.useState<
    { id: string; name: string; status: string }[]
  >([])
  React.useEffect(() => {
    if (!chat) return
    let cancelled = false
    const load = async () => {
      const { data } = await api.GET(
        "/api/ai/conversations/{conversation_id}/chat",
        { params: { path: { conversation_id: chat } } }
      )
      if (cancelled || !data) return
      setCalls(
        data.messages
          .flatMap((m) => m.parts)
          .flatMap((p) =>
            p.type === "tool"
              ? [{ id: p.id, name: p.name, status: p.status ?? "" }]
              : []
          )
          .slice(-12)
      )
    }
    void load()
    const timer = live ? setInterval(load, 3000) : undefined
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [chat, live])
  return calls
}

function Agent({
  task,
  start,
  stop,
  send,
}: {
  task: Task
  start: () => void
  stop: () => void
  send: (text: string) => Promise<boolean>
}) {
  const { t } = useTranslation("studio")
  const [text, setText] = React.useState("")
  const agent = task.agent
  const running = agent?.state === "running"
  // A reply while the chat waits is its status, too: keep looking.
  const calls = useCalls(
    agent?.conversation_id,
    running || agent?.state === "waiting"
  )
  const review = task.build ? (
    <Button
      variant="outline"
      nativeButton={false}
      render={
        <Link href={`/build/?id=${task.build}`}>{t("board.review")}</Link>
      }
    />
  ) : null
  if (!agent)
    return (
      <div className="grid justify-items-start gap-2">
        <Muted>{t("board.noAgent")}</Muted>
        {task.status === "done" ? null : (
          <Button onClick={start}>{t("board.start")}</Button>
        )}
        {review}
      </div>
    )
  return (
    <div className="grid gap-3">
      <AgentState task={task} />
      <h3 className="font-medium">{t("board.activity")}</h3>
      {calls.length ? (
        <ul className="grid gap-1 font-mono text-xs">
          {calls.map((call) => (
            <li key={call.id} className="flex gap-2">
              <span className="min-w-0 flex-1 break-all">{call.name}</span>
              <span className="text-muted-foreground">{call.status}</span>
            </li>
          ))}
        </ul>
      ) : (
        <Muted>{t("board.noActivity")}</Muted>
      )}
      <div className="flex flex-wrap gap-2">
        {running ? (
          <Button variant="outline" onClick={stop}>
            {t("board.stop")}
          </Button>
        ) : null}
        <Button
          variant="outline"
          nativeButton={false}
          render={
            <Link href={`/assistant/?chat=${agent.conversation_id}`}>
              {t("board.chat")}
            </Link>
          }
        />
        {review}
      </div>
      {running ? null : (
        <form
          className="grid gap-2"
          onSubmit={async (e) => {
            e.preventDefault()
            if (await send(text.trim())) setText("")
          }}
        >
          <Textarea
            aria-label={t("board.prompt")}
            placeholder={t("board.prompt")}
            maxLength={4000}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <Button
            type="submit"
            className="justify-self-end"
            disabled={!text.trim()}
          >
            {t("board.send")}
          </Button>
        </form>
      )}
    </div>
  )
}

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
}) {
  const { t } = useTranslation("studio")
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
              <Field
                aria-label={t("board.taskTitle")}
                maxLength={200}
                value={task.title}
                save={async (title) =>
                  title.trim() ? change({ title }) : false
                }
              />
              <div className="flex flex-wrap gap-2">
                <NativeSelect
                  size="sm"
                  aria-label={t("overview.statusOf", { title: task.title })}
                  value={task.status}
                  // A branch moves it: merged or discarded from the review.
                  disabled={!!task.build}
                  onChange={(e) =>
                    void change({ status: e.target.value as Task["status"] })
                  }
                >
                  {(["todo", "doing", "done"] as const).map((s) => (
                    <NativeSelectOption key={s} value={s}>
                      {t(`overview.status.${s}`)}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
                <NativeSelect
                  size="sm"
                  aria-label={t("board.priority")}
                  value={task.priority ?? ""}
                  onChange={(e) =>
                    void change({
                      priority: e.target.value as Task["priority"],
                    })
                  }
                >
                  <NativeSelectOption value="">
                    {t("board.noPriority")}
                  </NativeSelectOption>
                  {PRIORITIES.map((p) => (
                    <NativeSelectOption key={p} value={p}>
                      {t(`board.priorities.${p}`)}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
                <div className="w-48">
                  <Field
                    aria-label={t("board.assignee")}
                    maxLength={80}
                    value={task.assignee ?? ""}
                    save={(assignee) => change({ assignee })}
                  />
                </div>
              </div>
              <Team
                task={task}
                tasks={tasks}
                roles={roles}
                save={(body) => void change(body)}
              />
              <Field
                multiline
                aria-label={t("board.detail")}
                maxLength={4000}
                value={task.detail ?? ""}
                save={(detail) => change({ detail })}
              />
              <Subtasks task={task} change={change} />
              <section className="grid gap-1">
                <h3 className="font-medium">{t("board.criteria")}</h3>
                <Criteria
                  task={task}
                  save={(criteria) => change({ criteria })}
                />
              </section>
              {task.notes?.length ? (
                <section className="grid gap-1">
                  <h3 className="font-medium">{t("board.notes")}</h3>
                  <ul className="list-disc pl-5 text-muted-foreground">
                    {task.notes.map((note, i) => (
                      <li key={i} className="break-words">
                        {note.text}
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
              <Button
                variant="destructive"
                className="justify-self-start"
                disabled={!!task.build}
                onClick={() => setDeleting(true)}
              >
                {t("board.delete")}
              </Button>
            </TabsContent>
            <TabsContent value="assets" className="pt-2">
              <Assets task={task} change={change} />
            </TabsContent>
            <TabsContent value="agent" className="pt-2">
              <Agent task={task} start={start} stop={stop} send={send} />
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
