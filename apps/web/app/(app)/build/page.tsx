"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  CodeBlock,
  CodeBlockContent,
  CodeBlockLine,
} from "@workspace/ui/components/code-block"

import {
  Confirm,
  Muted,
  PageTitle,
  Problem,
  done,
  failed,
} from "@workspace/studio-web/ui"
import { studio, useStudio } from "@workspace/studio-web/api"
import type { Build } from "@/lib/studio/types"

const variant = (line: string) =>
  line.startsWith("+") && !line.startsWith("+++")
    ? "added"
    : line.startsWith("-") && !line.startsWith("---")
      ? "removed"
      : line.startsWith("@@") || line.startsWith("diff --git")
        ? "highlighted"
        : "default"

function Diff({ text }: { text: string }) {
  return (
    <CodeBlock size="sm">
      <CodeBlockContent className="max-h-[70vh]">
        {text
          .replace(/\n$/, "")
          .split("\n")
          .map((line, index) => {
            const kind = variant(line)
            return (
              <CodeBlockLine key={index} variant={kind}>
                {/* The line draws its own + or -. */}
                {kind === "added" || kind === "removed" ? line.slice(1) : line}
              </CodeBlockLine>
            )
          })}
      </CodeBlockContent>
    </CodeBlock>
  )
}

function Review() {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const id = useSearchParams().get("id") ?? ""
  const { data, error, reload } = useStudio<Build>(
    id ? `/builds/${encodeURIComponent(id)}` : null,
    5000
  )
  const [confirming, setConfirming] = React.useState<
    "merge" | "discard" | null
  >(null)
  if (!data) return <Problem error={error} />
  const open = data.status === "open"
  const notPassed = data.checks.filter((c) => c.state !== "passed").length
  return (
    <div className="flex flex-col gap-4">
      <Problem error={error} />
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="min-w-0 flex-1 text-lg font-semibold break-words">
          {data.title}
        </h2>
        <Badge variant="outline">{t(`build.status.${data.status}`)}</Badge>
        {open && data.conversation_id ? (
          <Button
            variant="outline"
            nativeButton={false}
            render={
              <Link href={`/assistant/?chat=${data.conversation_id}`}>
                {t("build.chat")}
              </Link>
            }
          />
        ) : null}
        {open ? (
          <>
            <Button
              variant="outline"
              nativeButton={false}
              render={
                <Link href={`/play/?build=${data.id}`}>{t("build.play")}</Link>
              }
            />
            <Button
              variant="destructive"
              onClick={() => setConfirming("discard")}
            >
              {t("build.discard")}
            </Button>
            <Button
              disabled={!data.files.length}
              onClick={() => setConfirming("merge")}
            >
              {t("build.merge")}
            </Button>
          </>
        ) : null}
      </div>
      <Muted>
        {t(open ? "build.branches" : "build.branch", {
          branch: data.branch,
          base: data.base_branch,
        })}
      </Muted>
      {open ? <Muted>{t("build.notSandboxed")}</Muted> : null}
      {data.checks.length ? (
        <div className="grid gap-1 text-sm">
          <span className="font-medium">{t("build.criteria")}</span>
          <ul className="grid gap-1">
            {data.checks.map((check, i) => (
              <li key={i} className="flex flex-wrap items-baseline gap-2">
                {open ? (
                  <Badge
                    variant={
                      check.state === "failed"
                        ? "destructive"
                        : check.state === "passed"
                          ? "default"
                          : "outline"
                    }
                  >
                    {t(`build.check.${check.state}`)}
                  </Badge>
                ) : null}
                <span className="min-w-0 break-words">{check.criterion}</span>
                <code className="text-xs text-muted-foreground">
                  {check.key}
                </code>
              </li>
            ))}
          </ul>
          {open ? <Muted>{t("build.checkAbout")}</Muted> : null}
        </div>
      ) : null}
      {open && data.tests ? (
        <Muted>
          {t(
            data.tests.current === false
              ? "build.testsStale"
              : data.tests.exit_code
                ? "build.testsFailed"
                : data.tests.current
                  ? "build.testsPassed"
                  : "build.testsUnknown"
          )}
        </Muted>
      ) : null}
      {open && data.blocked ? (
        <div className="grid gap-2 text-sm">
          <span className="font-medium text-destructive">
            {t("build.blocked", { count: data.failed_tests })}
          </span>
          <Diff text={data.blocked} />
          <Button
            variant="outline"
            className="justify-self-start"
            onClick={async () => {
              try {
                await studio(`/builds/${data.id}/retry`, { method: "POST" })
                reload()
              } catch (e) {
                failed(e)
              }
            }}
          >
            {t("build.retry")}
          </Button>
        </div>
      ) : null}
      {open && !data.files.length ? <Muted>{t("build.nothing")}</Muted> : null}
      {data.files.length ? (
        <ul className="grid gap-1 font-mono text-xs">
          {data.files.map((file) => (
            <li key={file.path} className="break-all">
              <span className="text-muted-foreground">{file.status}</span>{" "}
              {file.path}
            </li>
          ))}
        </ul>
      ) : null}
      {data.truncated ? <Muted>{t("build.truncated")}</Muted> : null}
      {data.diff ? <Diff text={data.diff} /> : null}
      <Confirm
        open={confirming === "merge"}
        title={t("build.mergeTitle")}
        description={[
          t("build.mergeDescription", { base: data.base_branch }),
          notPassed ? t("build.mergeUnchecked", { count: notPassed }) : "",
        ]
          .filter(Boolean)
          .join(" ")}
        action={t("build.merge")}
        onClose={() => setConfirming(null)}
        onConfirm={async () => {
          try {
            await studio(`/builds/${data.id}/merge`, {
              method: "POST",
              body: { version: data.version },
            })
          } catch (e) {
            reload() // it may have been refused because the branch moved on
            throw e
          }
          done(t("build.merged"))
          reload()
        }}
      />
      <Confirm
        open={confirming === "discard"}
        title={t("build.discardTitle")}
        description={t("build.discardDescription")}
        action={t("build.discard")}
        destructive
        onClose={() => setConfirming(null)}
        onConfirm={async () => {
          try {
            await studio(`/builds/${data.id}`, { method: "DELETE" })
            router.push("/")
          } catch (e) {
            failed(e)
          }
        }}
      />
    </div>
  )
}

export default function BuildPage() {
  const { t } = useTranslation("studio")
  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={t("build.title")}
        description={t("build.description")}
      />
      <React.Suspense>
        <Review />
      </React.Suspense>
    </div>
  )
}
