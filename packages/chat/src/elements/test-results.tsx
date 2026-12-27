"use client"

import { useTranslation } from "react-i18next"
import {
  CheckIcon,
  CircleDashedIcon,
  FlaskConicalIcon,
  XIcon,
} from "lucide-react"

import {
  CodeBlock,
  CodeBlockContent,
} from "@workspace/ui/components/code-block"
import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceDescription,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@workspace/ui/components/trace"

import type { Check } from "@workspace/chat/types"

function TestLine({ check }: { check: Check }) {
  const { t } = useTranslation("assistant")
  const failed = check.status === "fail"
  // A warning is shown as failed without turning the line red.
  const error = failed && check.severity === "error"
  const line = (
    <TraceLine status={error ? "error" : undefined}>
      <TraceIcon>
        {failed ? (
          <XIcon />
        ) : check.status === "skip" ? (
          <CircleDashedIcon />
        ) : (
          <CheckIcon />
        )}
      </TraceIcon>
      <TraceTitle>{check.label}</TraceTitle>
      {check.status === "skip" && (
        <TraceDescription>{t("tests.skipped")}</TraceDescription>
      )}
    </TraceLine>
  )
  if (!check.message || check.status === "skip") return line
  return (
    <TraceCollapsible defaultOpen={failed}>
      <TraceCollapsibleTrigger>{line}</TraceCollapsibleTrigger>
      <TraceCollapsibleContent>
        <CodeBlock size="sm">
          <CodeBlockContent wrap className="max-h-64">
            {check.message}
          </CodeBlockContent>
        </CodeBlock>
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}

/** A run of checks, with its failures open. */
export function TestResults({ found }: { found: Check[] }) {
  const { t } = useTranslation("assistant")
  const failed = found.filter((c) => c.status === "fail")
  const errors = failed.some((c) => c.severity === "error")
  return (
    <TraceCollapsible defaultOpen={errors}>
      <TraceCollapsibleTrigger>
        <TraceLine status={errors ? "error" : undefined}>
          <TraceIcon>
            <FlaskConicalIcon />
          </TraceIcon>
          <TraceTitle>
            {t("tests.title", { count: found.length, failed: failed.length })}
          </TraceTitle>
        </TraceLine>
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent keepMounted>
        <Trace>
          {found.map((check, i) => (
            <TestLine key={i} check={check} />
          ))}
        </Trace>
      </TraceCollapsibleContent>
    </TraceCollapsible>
  )
}
