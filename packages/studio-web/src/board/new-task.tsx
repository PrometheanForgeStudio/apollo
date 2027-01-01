"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { XIcon } from "lucide-react"
import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Textarea } from "@workspace/ui/components/textarea"
import type { Task, TeamRole } from "@workspace/studio-web/types/tasks"
import { PRIORITIES } from "@workspace/studio-web/board/columns"

export function NewTask({
  tasks,
  roles,
  onClose,
  add,
}: {
  tasks: Task[]
  roles: TeamRole[]
  onClose: () => void
  add: (body: Record<string, string | string[]>) => Promise<boolean>
}) {
  const { t } = useTranslation("studioWeb")
  const [form, setForm] = React.useState({
    title: "",
    detail: "",
    priority: "",
    role: "",
  })
  const set = (key: keyof typeof form) => (value: string) =>
    setForm((f) => ({ ...f, [key]: value }))
  const [depends, setDepends] = React.useState<string[]>([])
  const open = tasks.filter(
    (x) => x.status !== "done" && !depends.includes(x.id)
  )
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("board.new")}</DialogTitle>
        </DialogHeader>
        <form
          className="grid gap-3"
          onSubmit={async (e) => {
            e.preventDefault()
            if (await add({ ...form, depends_on: depends })) onClose()
          }}
        >
          <Input
            aria-label={t("board.taskTitle")}
            placeholder={t("board.taskTitle")}
            maxLength={200}
            value={form.title}
            onChange={(e) => set("title")(e.target.value)}
          />
          <Textarea
            aria-label={t("board.detail")}
            placeholder={t("board.detail")}
            maxLength={4000}
            value={form.detail}
            onChange={(e) => set("detail")(e.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <NativeSelect
              aria-label={t("board.priority")}
              value={form.priority}
              onChange={(e) => set("priority")(e.target.value)}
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
            <NativeSelect
              aria-label={t("overview.roleOf", { title: form.title })}
              value={form.role}
              onChange={(e) => set("role")(e.target.value)}
            >
              <NativeSelectOption value="">
                {t("overview.noRole")}
              </NativeSelectOption>
              {roles.map((r) => (
                <NativeSelectOption key={r.name} value={r.name}>
                  {r.title}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            {open.length ? (
              <NativeSelect
                aria-label={t("overview.dependsOf", { title: form.title })}
                value=""
                onChange={(e) => setDepends([...depends, e.target.value])}
              >
                <NativeSelectOption value="">
                  {t("overview.addDependency")}
                </NativeSelectOption>
                {open.map((x) => (
                  <NativeSelectOption key={x.id} value={x.id}>
                    {x.title}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            ) : null}
          </div>
          {depends.length ? (
            <div className="flex flex-wrap gap-1">
              {depends.map((id) => {
                const title = tasks.find((x) => x.id === id)?.title ?? id
                return (
                  <Button
                    key={id}
                    type="button"
                    size="xs"
                    variant="secondary"
                    aria-label={t("overview.removeDependency", { title })}
                    onClick={() => setDepends(depends.filter((d) => d !== id))}
                  >
                    {t("overview.after", { title })}
                    <XIcon />
                  </Button>
                )
              })}
            </div>
          ) : null}
          <Button
            type="submit"
            className="justify-self-end"
            disabled={!form.title.trim()}
          >
            {t("board.create")}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  )
}
