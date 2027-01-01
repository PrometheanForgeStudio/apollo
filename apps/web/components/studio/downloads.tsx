"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { useRouter } from "next/navigation"
import { DownloadIcon, RefreshCwIcon, Trash2Icon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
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

import { runHref, studio, useStudio } from "@workspace/studio-web/api"
import type { Component, Run } from "@/lib/studio/types"
import { AddOns } from "./addons"
import { MarketKeys } from "./market/keys"
import { Confirm, Muted, Problem, failed } from "@workspace/studio-web/ui"

const GROUPS: {
  title: "downloads.models" | "downloads.dependencies"
  kinds: Component["kind"][]
}[] = [
  { title: "downloads.models", kinds: ["model"] },
  { title: "downloads.dependencies", kinds: ["python", "tool"] },
]

/** Every model, tool and dependency: what is here, and installing or removing the rest after consent. */
export function Downloads() {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const [refresh, setRefresh] = React.useState(0)
  const { data, error } = useStudio<Component[]>(
    `/components${refresh ? `?n=${refresh}` : ""}`
  )
  const [installing, setInstalling] = React.useState<Component | null>(null)
  const [removing, setRemoving] = React.useState<Component | null>(null)
  const [agreeing, setAgreeing] = React.useState<Component | null>(null)
  const [country, setCountry] = React.useState("")
  const name = (id: string) => data?.find((c) => c.id === id)?.name ?? id
  const waitsFor = (c: Component) =>
    c.needs.filter((id) => !data?.find((n) => n.id === id)?.installed)

  return (
    <div className="grid gap-4">
      <div className="flex justify-end">
        <Button
          variant="outline"
          size="sm"
          onClick={() => setRefresh((n) => n + 1)}
        >
          <RefreshCwIcon data-icon="inline-start" /> {t("downloads.checkAgain")}
        </Button>
      </div>
      <Problem error={error} />
      {!data && !error ? <Muted>{t("downloads.checking")}</Muted> : null}
      {data
        ? GROUPS.map((group) => (
            <section key={group.title} className="grid gap-2">
              <h2 className="text-sm font-semibold">{t(group.title)}</h2>
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                {data
                  .filter((c) => group.kinds.includes(c.kind))
                  .map((c) => (
                    <Card key={c.id}>
                      <CardHeader>
                        <CardTitle className="flex flex-wrap items-center gap-2 text-sm">
                          {c.name}
                          <Badge
                            variant={c.installed ? "secondary" : "outline"}
                          >
                            {t(
                              c.installed
                                ? "downloads.installed"
                                : "downloads.notInstalled"
                            )}
                          </Badge>
                        </CardTitle>
                        <CardDescription>{c.purpose}</CardDescription>
                        <CardAction className="flex gap-2">
                          {c.terms && !c.agreed ? (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                setCountry("")
                                setAgreeing(c)
                              }}
                            >
                              {t("downloads.readTerms")}
                            </Button>
                          ) : null}
                          {!c.installed && c.installable ? (
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={waitsFor(c).length > 0}
                              onClick={() => setInstalling(c)}
                            >
                              <DownloadIcon data-icon="inline-start" />{" "}
                              {t("downloads.install")}
                            </Button>
                          ) : null}
                          {c.removable ? (
                            <Button
                              size="sm"
                              variant="ghost"
                              aria-label={t("downloads.removeLabel", {
                                name: c.name,
                              })}
                              onClick={() => setRemoving(c)}
                            >
                              <Trash2Icon />
                            </Button>
                          ) : null}
                        </CardAction>
                      </CardHeader>
                      <CardContent className="grid gap-1 text-xs break-words text-muted-foreground">
                        <span>
                          {[
                            c.used_gb != null
                              ? t("downloads.onDisk", { size: c.used_gb })
                              : !c.installed && c.size_gb
                                ? t("downloads.toDownload", { size: c.size_gb })
                                : "",
                            c.licence,
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                        </span>
                        {!c.installed && c.missing ? (
                          <span>
                            {t("downloads.missing", { missing: c.missing })}
                          </span>
                        ) : null}
                        {!c.installed && waitsFor(c).length ? (
                          <span>
                            {t("downloads.installFirst", {
                              names: waitsFor(c).map(name).join(", "),
                            })}
                          </span>
                        ) : null}
                        {c.hint && (!c.installed || !c.removable) ? (
                          <span>{c.hint}</span>
                        ) : null}
                        {c.agreed ? (
                          <span>
                            {t("downloads.agreed", { country: c.agreed })}{" "}
                            <button
                              type="button"
                              className="underline underline-offset-4"
                              onClick={async () => {
                                try {
                                  await studio(`/components/${c.id}/revoke`, {
                                    method: "POST",
                                  })
                                  setRefresh((n) => n + 1)
                                } catch (e) {
                                  failed(e)
                                }
                              }}
                            >
                              {t("downloads.turnOff")}
                            </button>
                          </span>
                        ) : null}
                        {c.source ? (
                          <a
                            href={c.source}
                            target="_blank"
                            rel="noreferrer"
                            className="underline underline-offset-4"
                          >
                            {c.source}
                          </a>
                        ) : null}
                        {c.location ? (
                          <span
                            className="truncate font-mono"
                            title={c.location}
                          >
                            {c.location}
                          </span>
                        ) : null}
                      </CardContent>
                    </Card>
                  ))}
              </div>
            </section>
          ))
        : null}
      <MarketKeys />
      <AddOns />
      <Confirm
        open={!!agreeing}
        title={t("downloads.termsTitle", { name: agreeing?.name })}
        description={agreeing?.terms}
        action={t("downloads.accept")}
        onClose={() => setAgreeing(null)}
        onConfirm={async () => {
          await studio(`/components/${agreeing?.id}/accept`, {
            method: "POST",
            body: { country: country.trim() },
          })
          setRefresh((n) => n + 1)
        }}
      >
        <div className="grid gap-2 text-sm">
          <a
            href={agreeing?.source}
            target="_blank"
            rel="noreferrer"
            className="underline underline-offset-4"
          >
            {t("downloads.wholeLicence")}
          </a>
          <label htmlFor="optin-country">{t("downloads.country")}</label>
          <Input
            id="optin-country"
            value={country}
            onChange={(e) => setCountry(e.target.value)}
            maxLength={2}
            className="w-24 uppercase"
          />
        </div>
      </Confirm>
      <Confirm
        open={!!installing}
        title={t("downloads.installTitle", { name: installing?.name })}
        description={t("downloads.installDescription", {
          downloads: installing?.size_gb
            ? t("downloads.downloadsAbout", { size: installing.size_gb })
            : t("downloads.downloads"),
          source: installing?.source,
          licence: installing?.licence || t("downloads.ownLicence"),
          runs: installing?.command
            ? t("downloads.runs", { command: installing.command })
            : "",
        })}
        action={t("downloads.downloadAndInstall")}
        onClose={() => setInstalling(null)}
        onConfirm={async () => {
          const run = await studio<Run>(
            `/components/${installing?.id}/install`,
            { method: "POST" }
          )
          router.push(runHref(run.id))
        }}
      />
      <Confirm
        open={!!removing}
        destructive
        title={t("downloads.removeTitle", { name: removing?.name })}
        description={t("downloads.removeDescription", {
          location: removing?.location,
        })}
        action={t("downloads.remove")}
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          await studio(`/components/${removing?.id}/remove`, { method: "POST" })
          setRefresh((n) => n + 1)
        }}
      />
    </div>
  )
}
