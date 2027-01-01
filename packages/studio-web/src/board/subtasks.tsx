"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { XIcon } from "lucide-react"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Checkbox } from "@workspace/ui/components/checkbox"
import { Input } from "@workspace/ui/components/input"
import type { Task } from "@workspace/studio-web/types/tasks"
import type { Change } from "@workspace/studio-web/board/types"

export function Subtasks({ task, change }: { task: Task; change: Change }) {
  const { t } = useTranslation("studioWeb")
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
