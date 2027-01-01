"use client"

import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import type { Task } from "@workspace/studio-web/types/tasks"
import { PRIORITIES } from "@workspace/studio-web/board/columns"
import type { BoardFilterState } from "@workspace/studio-web/board/use-board-filters"

export function BoardFilters({
  tasks,
  titled,
  filters,
}: {
  tasks: Task[]
  titled: (name?: string) => string | undefined
  filters: BoardFilterState
}) {
  const { t } = useTranslation(["studioWeb", "common"])
  const {
    search,
    setSearch,
    role,
    setRole,
    priority,
    setPriority,
    person,
    setPerson,
    searchBox,
  } = filters
  const used = [
    ...new Set(tasks.map((x) => x.role).filter(Boolean)),
  ] as string[]
  const people = [
    ...new Set(tasks.map((x) => x.assignee).filter(Boolean)),
  ] as string[]
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Input
        ref={searchBox}
        type="search"
        className="w-64"
        aria-label={t("board.search")}
        placeholder={t("board.search")}
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      {used.length ? (
        <div
          role="group"
          aria-label={t("board.roles")}
          className="flex flex-wrap gap-1"
        >
          {[null, ...used].map((name) => (
            <Button
              key={name ?? ""}
              size="sm"
              variant={role === name ? "default" : "outline"}
              aria-pressed={role === name}
              onClick={() => setRole(name)}
            >
              {name === null ? t("board.all") : titled(name)}
            </Button>
          ))}
        </div>
      ) : null}
      <NativeSelect
        size="sm"
        aria-label={t("board.priority")}
        value={priority}
        onChange={(e) => setPriority(e.target.value)}
      >
        <NativeSelectOption value="">
          {t("board.anyPriority")}
        </NativeSelectOption>
        {PRIORITIES.map((p) => (
          <NativeSelectOption key={p} value={p}>
            {t(`board.priorities.${p}`)}
          </NativeSelectOption>
        ))}
      </NativeSelect>
      {people.length ? (
        <NativeSelect
          size="sm"
          aria-label={t("board.assignee")}
          value={person}
          onChange={(e) => setPerson(e.target.value)}
        >
          <NativeSelectOption value="">{t("board.anyone")}</NativeSelectOption>
          {people.map((name) => (
            <NativeSelectOption key={name} value={name}>
              {name}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      ) : null}
    </div>
  )
}
