"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { PlayIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Switch } from "@workspace/ui/components/switch"
import { cn } from "@workspace/ui/lib/utils"

import {
  Choice,
  Muted,
  PageTitle,
  Problem,
  failed,
} from "@workspace/studio-web/ui"
import { runHref, studio, useStudio } from "@workspace/studio-web/api"
import type { CliCommand, CliOption, Run } from "@/lib/studio/types"

const UNSET = "__unset__"
const leaves = (node: CliCommand): CliCommand[] =>
  node.commands.length ? node.commands.flatMap(leaves) : [node]

function initial(command: CliCommand): Record<string, string | boolean> {
  return Object.fromEntries(
    command.options.map((o) => [
      o.dest,
      o.kind === "flag"
        ? o.default === true
        : o.default === null || Array.isArray(o.default)
          ? ""
          : String(o.default ?? ""),
    ])
  )
}

function Field({
  option,
  value,
  onChange,
}: {
  option: CliOption
  value: string | boolean
  onChange: (v: string | boolean) => void
}) {
  const { t } = useTranslation("studio")
  const id = `opt-${option.dest}`
  const text = typeof value === "string" ? value : ""
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id} className="flex items-center gap-2 font-mono text-xs">
        {option.flag ?? option.dest}
        {option.required ? (
          <span className="font-sans text-primary">
            {t("commandsPage.required")}
          </span>
        ) : null}
      </Label>
      {option.kind === "flag" ? (
        <Switch id={id} checked={value === true} onCheckedChange={onChange} />
      ) : option.choices ? (
        <Choice
          id={id}
          value={text || UNSET}
          choices={[
            ...(option.required
              ? []
              : [{ value: UNSET, label: t("commandsPage.notSet") }]),
            ...option.choices.map((c) => ({
              value: String(c),
              label: String(c),
            })),
          ]}
          onChange={(v) => onChange(v === UNSET ? "" : v)}
        />
      ) : (
        <Input
          id={id}
          value={text}
          inputMode={option.kind === "number" ? "decimal" : undefined}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
      {option.help ? (
        <p className="text-xs text-muted-foreground">{option.help}</p>
      ) : null}
    </div>
  )
}

function CommandForm({ command }: { command: CliCommand }) {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const [values, setValues] = React.useState(() => initial(command))
  async function run() {
    try {
      const started = await studio<Run>("/runs", {
        method: "POST",
        body: { command: command.path, values },
      })
      router.push(runHref(started.id))
    } catch (e) {
      failed(e)
    }
  }
  return (
    <Card className="h-fit">
      <CardHeader>
        <CardTitle className="font-mono text-sm">
          python -m tools {command.path.join(" ")}
        </CardTitle>
        <CardDescription>{command.help}</CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            void run()
          }}
        >
          {command.options.map((o) => (
            <Field
              key={o.dest}
              option={o}
              value={values[o.dest]!}
              onChange={(v) => setValues((s) => ({ ...s, [o.dest]: v }))}
            />
          ))}
          <Button type="submit" className="w-fit">
            <PlayIcon data-icon="inline-start" /> {t("commandsPage.run")}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

export default function NewRunPage() {
  const { t } = useTranslation("studio")
  const { data, error } = useStudio<CliCommand>("/commands")
  const [filter, setFilter] = React.useState("")
  const [picked, setPicked] = React.useState("")
  const all = data ? leaves(data) : []
  const shown = all.filter((c) =>
    `${c.path.join(" ")} ${c.help ?? ""}`
      .toLowerCase()
      .includes(filter.toLowerCase())
  )
  const command = all.find((c) => c.path.join(" ") === picked)
  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={t("commandsPage.title")}
        description={t("commandsPage.description")}
      />
      <Problem error={error} />
      <div className="grid gap-4 md:grid-cols-[260px_minmax(0,1fr)]">
        <div className="grid content-start gap-1">
          <Input
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder={t("commandsPage.search")}
            aria-label={t("commandsPage.search")}
          />
          {shown.map((c) => {
            const name = c.path.join(" ")
            return (
              <button
                key={name}
                type="button"
                onClick={() => setPicked(name)}
                className={cn(
                  "rounded-md px-2 py-1 text-left font-mono text-xs hover:bg-muted",
                  name === picked && "bg-muted"
                )}
              >
                {name}
              </button>
            )
          })}
        </div>
        {command ? (
          <CommandForm key={picked} command={command} />
        ) : (
          <Muted>{t("commandsPage.pick")}</Muted>
        )}
      </div>
    </div>
  )
}
