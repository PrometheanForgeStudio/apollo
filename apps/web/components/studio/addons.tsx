"use client"

import * as React from "react"
import { Trans, useTranslation } from "react-i18next"
import { Trash2Icon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"

import { studio, useStudio } from "@workspace/studio-web/api"
import { Confirm, Muted, Problem, failed } from "@workspace/studio-web/ui"

type AddOn = {
  id: string
  name: string
  version: string
  author: string
  licence: string
  summary: string
  tier: string
  repo: string
  commit: string
  tools: { id: string; label: string }[]
}
type Plan = {
  name: string
  version: string
  author: string
  licence: string
  setup: string[]
  source: string
  warning: string
}

/** Other people's tools, pinned to a commit: the plan is shown before anything runs. */
export function AddOns() {
  const { t } = useTranslation("studio")
  const [refresh, setRefresh] = React.useState(0)
  const { data, error } = useStudio<AddOn[]>(
    `/addons${refresh ? `?n=${refresh}` : ""}`
  )
  const [source, setSource] = React.useState("")
  const [plan, setPlan] = React.useState<Plan | null>(null)
  const [removing, setRemoving] = React.useState<AddOn | null>(null)
  const [busy, setBusy] = React.useState(false)

  async function read(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    try {
      const done = await studio<{ plan: Plan }>("/addons", {
        method: "POST",
        body: { source: source.trim() },
      })
      setPlan(done.plan)
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="grid gap-2">
      <h2 className="text-sm font-semibold">{t("addons.title")}</h2>
      <Muted>{t("addons.about")}</Muted>
      <form onSubmit={read} className="flex flex-wrap gap-2">
        <Input
          aria-label={t("addons.sourceLabel")}
          placeholder="https://github.com/someone/tool.git@40-character-commit"
          value={source}
          onChange={(e) => setSource(e.target.value)}
          className="max-w-xl"
        />
        <Button
          type="submit"
          size="sm"
          variant="outline"
          disabled={busy || !source.trim()}
        >
          {t(busy ? "addons.reading" : "addons.readPlan")}
        </Button>
      </form>
      <Problem error={error} />
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {data?.map((addon) => (
          <Card key={addon.id}>
            <CardHeader>
              <CardTitle className="text-sm">
                {addon.name} {addon.version}
              </CardTitle>
              <CardDescription>{addon.summary}</CardDescription>
              <CardAction>
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label={t("addons.removeLabel", { name: addon.name })}
                  onClick={() => setRemoving(addon)}
                >
                  <Trash2Icon />
                </Button>
              </CardAction>
            </CardHeader>
            <CardContent className="grid gap-1 text-xs break-words text-muted-foreground">
              <span>
                {[addon.author, addon.licence, addon.tier].join(" · ")}
              </span>
              <span>
                <Trans
                  t={t}
                  i18nKey="addons.idTools"
                  values={{
                    id: addon.id,
                    tools: addon.tools.map((tool) => tool.id).join(", "),
                  }}
                  components={{ code: <code /> }}
                />
              </span>
              <span
                className="truncate font-mono"
                title={`${addon.repo}@${addon.commit}`}
              >
                {addon.repo}@{addon.commit.slice(0, 7)}
              </span>
            </CardContent>
          </Card>
        ))}
      </div>
      <Confirm
        open={!!plan}
        title={t("addons.installTitle", {
          name: plan?.name,
          version: plan?.version,
        })}
        description={
          plan
            ? t("addons.description", {
                warning: plan.warning,
                author: plan.author,
                licence: plan.licence,
                source: plan.source,
                runs: plan.setup.length
                  ? t("addons.runs", { setup: plan.setup.join(" ") })
                  : "",
              })
            : ""
        }
        action={t("addons.trust")}
        onClose={() => setPlan(null)}
        onConfirm={async () => {
          await studio("/addons", {
            method: "POST",
            body: { source: plan?.source, confirm: true },
          })
          setSource("")
          setRefresh((n) => n + 1)
        }}
      />
      <Confirm
        open={!!removing}
        destructive
        title={t("addons.removeTitle", { name: removing?.name })}
        description={t("addons.removeDescription")}
        action={t("addons.remove")}
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          await studio(`/addons/${removing?.id}/remove`, { method: "POST" })
          setRefresh((n) => n + 1)
        }}
      />
    </section>
  )
}
