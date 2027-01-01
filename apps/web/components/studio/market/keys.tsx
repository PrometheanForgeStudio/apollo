"use client"

import * as React from "react"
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
import { studio, useStudio } from "@workspace/studio-web/api"
import { Muted, Problem, done, failed } from "@workspace/studio-web/ui"

const SERVICES = {
  sketchfab: { label: "Sketchfab", about: "market.aboutSketchfab" },
  polypizza: { label: "Poly Pizza", about: "market.aboutPolypizza" },
  huggingface: { label: "Hugging Face", about: "market.aboutHuggingface" },
} as const

type KeyState = {
  source: string
  variable: string
  key: "apollo" | "environment" | null
}

/** The person's own marketplace keys. They are stored encrypted and never shown again. */
export function MarketKeys() {
  const { t } = useTranslation("studio")
  const [changed, setChanged] = React.useState<KeyState[]>()
  const [typed, setTyped] = React.useState<Record<string, string>>({})
  const { data, error } = useStudio<KeyState[]>("/market")
  const rows = changed ?? data

  async function save(source: string, key: string) {
    try {
      setChanged(
        await studio<KeyState[]>(`/market/${source}/key`, {
          method: "PUT",
          body: { key },
        })
      )
      setTyped((all) => ({ ...all, [source]: "" }))
      done(t(key ? "market.keySaved" : "market.keyForgotten"))
    } catch (e) {
      failed(e)
    }
  }

  return (
    <section className="grid gap-2">
      <h2 className="text-sm font-semibold">{t("market.services")}</h2>
      <Problem error={error} />
      <div className="grid gap-3 md:grid-cols-2">
        {rows?.map((row) => {
          const service = SERVICES[row.source as keyof typeof SERVICES] as
            (typeof SERVICES)[keyof typeof SERVICES] | undefined
          return (
            <Card key={row.source}>
              <CardHeader>
                <CardTitle className="text-sm">{service?.label}</CardTitle>
                <CardDescription>
                  {service ? t(service.about) : null}
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-2">
                <Muted>
                  {row.key === "apollo"
                    ? t("market.hasKey")
                    : row.key === "environment"
                      ? t("market.fromEnvironment", {
                          variable: row.variable,
                        })
                      : t("market.noKey")}
                </Muted>
                <form
                  className="flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault()
                    if (typed[row.source]?.trim())
                      save(row.source, typed[row.source]!)
                  }}
                >
                  <Input
                    type="password"
                    autoComplete="off"
                    value={typed[row.source] ?? ""}
                    onChange={(e) =>
                      setTyped((all) => ({
                        ...all,
                        [row.source]: e.target.value,
                      }))
                    }
                    aria-label={t("market.keyLabel", {
                      source: row.source,
                    })}
                  />
                  <Button
                    type="submit"
                    variant="outline"
                    disabled={!typed[row.source]?.trim()}
                  >
                    {t("save", { ns: "common" })}
                  </Button>
                  {row.key === "apollo" ? (
                    <Button
                      type="button"
                      variant="ghost"
                      onClick={() => save(row.source, "")}
                    >
                      {t("market.forget")}
                    </Button>
                  ) : null}
                </form>
              </CardContent>
            </Card>
          )
        })}
      </div>
    </section>
  )
}
