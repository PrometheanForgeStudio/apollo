"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Textarea } from "@workspace/ui/components/textarea"

import {
  Muted,
  PageTitle,
  Problem,
  done,
  failed,
} from "@workspace/studio-web/ui"
import { studio, useStudio } from "@workspace/studio-web/api"
import type { DesignPages } from "@/lib/studio/types"

/** A full load: the assistant reads the address as it starts. */
const askAgent = (ask: string) => `/assistant/?${new URLSearchParams({ ask })}`

/** One page's text, saved when the person says so. */
function Editor({
  name,
  about,
  onSaved,
}: {
  name: string
  about?: string
  onSaved: () => void
}) {
  const { t } = useTranslation("studio")
  const { data, error } = useStudio<{ text: string }>(`/design/${name}`)
  const [typed, setTyped] = React.useState<string>()
  const [busy, setBusy] = React.useState(false)
  if (!data) return <Problem error={error} />
  const text = typed ?? data.text

  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={async (e) => {
        e.preventDefault()
        setBusy(true)
        try {
          await studio(`/design/${name}`, { method: "PUT", body: { text } })
          done(t("design.saved"))
          onSaved()
        } catch (err) {
          failed(err)
        } finally {
          setBusy(false)
        }
      }}
    >
      {about ? <Muted>{about}</Muted> : null}
      <Textarea
        aria-label={t("design.text", { page: name })}
        value={text}
        maxLength={100_000}
        className="min-h-[50vh] font-mono text-sm"
        onChange={(e) => setTyped(e.target.value)}
      />
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={busy || typed === undefined}>
          {t("design.save")}
        </Button>
        <a
          className="text-sm underline"
          href={askAgent(t("design.askPage", { page: name }))}
        >
          {t("design.draft")}
        </a>
      </div>
    </form>
  )
}

export default function DesignPage() {
  const { t } = useTranslation("studio")
  const { data, error, reload } = useStudio<DesignPages>("/design")
  const [picked, setPicked] = React.useState("")
  const [added, setAdded] = React.useState("")

  if (!data) return <Problem error={error} />
  const written = new Set(data.pages.map((p) => p.name))
  const names = [
    ...data.suggested.map((p) => p.name),
    ...data.pages.map((p) => p.name),
    picked,
  ].filter((n, i, all) => n && all.indexOf(n) === i)
  const name = picked || data.pages[0]?.name || names[0] || ""

  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={t("design.title")}
        description={t("design.description")}
      />
      {data.folder ? (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <NativeSelect
              aria-label={t("design.page")}
              value={name}
              onChange={(e) => setPicked(e.target.value)}
            >
              {names.map((n) => (
                <NativeSelectOption key={n} value={n}>
                  {written.has(n) ? n : t("design.empty", { page: n })}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            <form
              className="flex gap-2"
              onSubmit={(e) => {
                e.preventDefault()
                setPicked(added)
                setAdded("")
              }}
            >
              <Input
                aria-label={t("design.newPage")}
                placeholder={t("design.newPage")}
                value={added}
                maxLength={40}
                pattern="[a-z0-9][a-z0-9\\-]*"
                title={t("design.nameHelp")}
                onChange={(e) => setAdded(e.target.value)}
              />
              <Button type="submit" variant="outline" disabled={!added}>
                {t("design.add")}
              </Button>
            </form>
            <a
              className="text-sm underline"
              href={askAgent(t("design.askAll"))}
            >
              {t("design.withAgent")}
            </a>
            <a
              className="text-sm underline"
              href={askAgent(t("design.askPlan"))}
            >
              {t("design.plan")}
            </a>
          </div>
          <Editor
            key={name}
            name={name}
            about={data.suggested.find((p) => p.name === name)?.about}
            onSaved={reload}
          />
        </>
      ) : (
        <Muted>{t("design.noFolder")}</Muted>
      )}
    </div>
  )
}
