"use client"

import * as React from "react"

import { useTranslation } from "react-i18next"

import { errorMessage } from "@workspace/api-client"
import { api, type Schemas } from "@workspace/app-shell/api"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@workspace/ui/components/collapsible"
import { Field, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Skeleton } from "@workspace/ui/components/skeleton"
import { Spinner } from "@workspace/ui/components/spinner"
import { toast } from "@workspace/ui/components/toast"

type Found = Schemas["SkillJobs"]
type Proposed = Record<string, string[]>

const split = (text: string) =>
  text
    .split(",")
    .map((job) => job.trim())
    .filter(Boolean)
    .slice(0, 5)

/** Settings → Catalog (admins only): which skill agents use where two do the same job. */
export function SkillJobsSettings() {
  const { t } = useTranslation("settings")
  const [found, setFound] = React.useState<Found | null>(null)
  const [loadError, setLoadError] = React.useState<string | null>(null)
  const [proposed, setProposed] = React.useState<Proposed | null>(null)
  const [busy, setBusy] = React.useState(false)
  // Which the choices shown are for; empty is all of them.
  const [scope, setScope] = React.useState("")
  const [compared, setCompared] = React.useState<Record<string, string[]>>({})

  const load = React.useCallback(async () => {
    const { data, error } = await api.GET("/api/ai/skill-jobs")
    if (data) {
      setFound(data)
      setLoadError(null)
    } else setLoadError(errorMessage(error, t("skillJobs.loadFailed")))
  }, [t])

  React.useEffect(() => {
    void load()
  }, [load])

  const failed = (error: unknown) =>
    toast.add({
      type: "error",
      title: t("catalog.failed"),
      description: errorMessage(error, ""),
    })

  async function prefer(job: string, skill: string) {
    setBusy(true)
    const { error } = await api.PUT("/api/ai/skill-jobs/preferred", {
      body: { job, skill, scope },
    })
    if (error) failed(error)
    await load()
    setBusy(false)
  }

  const tag = (name: string, jobs: string[]) =>
    api.PUT("/api/ai/skill-jobs/{name}", {
      params: { path: { name } },
      body: { jobs },
    })

  async function retag(name: string, before: string[], text: string) {
    const jobs = split(text)
    if (jobs.join() === before.join()) return
    setBusy(true)
    const { error } = await tag(name, jobs)
    if (error) failed(error)
    await load()
    setBusy(false)
  }

  async function compare(job: string) {
    setBusy(true)
    const { data, error } = await api.POST("/api/ai/skill-jobs/compare", {
      body: { job },
    })
    if (data) setCompared((before) => ({ ...before, [job]: data }))
    else failed(error)
    setBusy(false)
  }

  async function suggest() {
    setBusy(true)
    const { data, error } = await api.POST("/api/ai/skill-jobs/suggest")
    if (data) {
      // Only what would change something.
      const now = new Map(found?.skills.map((s) => [s.name, s.jobs.join()]))
      setProposed(
        Object.fromEntries(
          Object.entries(data).filter(
            ([name, jobs]) => now.get(name) !== jobs.join()
          )
        )
      )
    } else failed(error)
    setBusy(false)
  }

  async function save(proposed: Proposed) {
    setBusy(true)
    let refused = false
    for (const [name, jobs] of Object.entries(proposed)) {
      const { error } = await tag(name, jobs)
      if (error) {
        failed(error)
        refused = true
        break
      }
    }
    // On a failure the proposals stay, to be saved again without asking the model.
    if (!refused) setProposed(null)
    await load()
    setBusy(false)
    if (!refused) toast.add({ type: "success", title: t("skillJobs.saved") })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("skillJobs.title")}</CardTitle>
        <CardDescription>{t("skillJobs.description")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {loadError ? (
          <p className="text-sm text-destructive">{loadError}</p>
        ) : !found ? (
          <Skeleton className="h-16 w-full" />
        ) : (
          <>
            {Object.keys(found.scopes).length ? (
              <Field>
                <FieldLabel htmlFor="skill-scope">
                  {t("skillJobs.scope")}
                </FieldLabel>
                <NativeSelect
                  id="skill-scope"
                  value={scope}
                  onChange={(e) => setScope(e.target.value)}
                >
                  <NativeSelectOption value="">
                    {t("skillJobs.everywhere")}
                  </NativeSelectOption>
                  {Object.entries(found.scopes).map(([id, label]) => (
                    <NativeSelectOption key={id} value={id}>
                      {label}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              </Field>
            ) : null}

            {!found.jobs.length ? (
              <p className="text-sm text-muted-foreground">
                {t("skillJobs.none")}
              </p>
            ) : (
              found.jobs.map(({ job, skills, preferred, scoped }) => (
                <Field key={job}>
                  <FieldLabel htmlFor={`job-${job}`}>
                    {t("skillJobs.choose", { job })}
                  </FieldLabel>
                  <NativeSelect
                    id={`job-${job}`}
                    value={scope ? (scoped[scope] ?? "") : preferred}
                    disabled={busy}
                    onChange={(e) => void prefer(job, e.target.value)}
                  >
                    <NativeSelectOption value="">
                      {scope
                        ? t("skillJobs.sameAsEverywhere")
                        : t("skillJobs.noChoice")}
                    </NativeSelectOption>
                    {skills.map((name) => (
                      <NativeSelectOption key={name} value={name}>
                        {name}
                      </NativeSelectOption>
                    ))}
                  </NativeSelect>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="self-start"
                    aria-label={t("skillJobs.compareName", { job })}
                    disabled={busy}
                    onClick={() => void compare(job)}
                  >
                    {t("skillJobs.compare")}
                  </Button>
                  {compared[job] ? (
                    compared[job].length ? (
                      <ul className="list-disc pl-5 text-sm wrap-anywhere">
                        {compared[job].map((found) => (
                          <li key={found}>{found}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-sm text-muted-foreground">
                        {t("skillJobs.noConflicts")}
                      </p>
                    )
                  ) : null}
                </Field>
              ))
            )}

            <div className="flex flex-col items-start gap-2">
              <Button
                variant="outline"
                disabled={busy || !found.skills.length}
                onClick={() => void suggest()}
              >
                {busy ? <Spinner data-icon="inline-start" /> : null}
                {t("skillJobs.suggest")}
              </Button>
              <p className="text-sm text-muted-foreground">
                {t("skillJobs.suggestHelp")}
              </p>
            </div>

            {proposed ? (
              <div className="flex flex-col gap-2 text-sm">
                <h3 className="font-medium">{t("skillJobs.suggested")}</h3>
                {!Object.keys(proposed).length ? (
                  <p className="text-muted-foreground">
                    {t("skillJobs.nothing")}
                  </p>
                ) : (
                  <ul className="flex max-h-[40svh] flex-col gap-1 overflow-y-auto wrap-anywhere">
                    {Object.entries(proposed).map(([name, jobs]) => (
                      <li key={name}>
                        <span className="font-medium">{name}</span>:{" "}
                        {jobs.join(", ")}
                      </li>
                    ))}
                  </ul>
                )}
                <div className="flex gap-2">
                  {Object.keys(proposed).length ? (
                    <Button
                      size="sm"
                      disabled={busy}
                      onClick={() => void save(proposed)}
                    >
                      {t("skillJobs.save")}
                    </Button>
                  ) : null}
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setProposed(null)}
                  >
                    {t("skillJobs.discard")}
                  </Button>
                </div>
              </div>
            ) : null}

            <Collapsible>
              <CollapsibleTrigger render={<Button variant="ghost" size="sm" />}>
                {t("skillJobs.each", { total: found.skills.length })}
              </CollapsibleTrigger>
              <CollapsibleContent>
                <p className="pt-2 text-sm text-muted-foreground">
                  {t("skillJobs.jobsHelp")}
                </p>
                <ul className="flex flex-col gap-3 pt-2">
                  {found.skills.map((skill) => (
                    <li key={skill.name} className="flex flex-col gap-1">
                      <span className="flex items-center gap-2 text-sm font-medium wrap-anywhere">
                        {skill.name}
                        {skill.enabled ? null : (
                          <Badge variant="outline">{t("skillJobs.off")}</Badge>
                        )}
                      </span>
                      <Input
                        // Redrawn with what was kept, which may be spelled differently.
                        key={skill.jobs.join()}
                        aria-label={t("skillJobs.jobsOf", { name: skill.name })}
                        defaultValue={skill.jobs.join(", ")}
                        disabled={busy}
                        onBlur={(e) =>
                          void retag(skill.name, skill.jobs, e.target.value)
                        }
                      />
                    </li>
                  ))}
                </ul>
              </CollapsibleContent>
            </Collapsible>
          </>
        )}
      </CardContent>
    </Card>
  )
}
