"use client"

import * as React from "react"
import type { TFunction } from "i18next"
import { useTranslation } from "react-i18next"
import { ChevronDownIcon } from "lucide-react"
import { cn } from "@workspace/ui/lib/utils"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxTrigger,
} from "@workspace/ui/components/combobox"

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"
import { InputGroupButton } from "@workspace/ui/components/input-group"

import { modelLabel, sameModel } from "@workspace/chat/models"
import type { Effort, ModelRef, ProviderModels } from "@workspace/chat/types"

type Choice = {
  key: string
  ref: ModelRef
  label: string
  provider: string
  /** False when the provider says the model can't call tools. */
  usable: boolean
  typed?: boolean
}

function choicesFor(
  providers: ProviderModels[],
  query: string,
  t: TFunction<"assistant">
): Choice[] {
  const out: Choice[] = []
  for (const p of providers) {
    for (const m of p.models) {
      out.push({
        key: `${p.provider_id}/${m.id}`,
        ref: { provider_id: p.provider_id, model: m.id },
        label: m.name && m.name !== m.id ? `${m.name} (${m.id})` : m.id,
        provider: p.provider_name,
        usable: m.tools !== false,
      })
    }
  }
  // Any id can be typed by hand, for each provider (Azure deployments, new models).
  const typed = query.trim()
  if (typed && !out.some((c) => c.ref.model === typed)) {
    for (const p of providers) {
      out.push({
        key: `${p.provider_id}/typed`,
        ref: { provider_id: p.provider_id, model: typed },
        label: t("model.use", { model: typed }),
        provider: p.provider_name,
        usable: true,
        typed: true,
      })
    }
  }
  return out
}

/**
 * The first of the two menus: the model. A searchable list of every provider's models,
 * on a Combobox rather than a menu because providers like OpenRouter list hundreds.
 * Models that can't call tools are shown but can't be picked.
 */
export function ModelSelector({
  providers,
  value,
  onChange,
  variant = "button",
  id,
  className,
}: {
  providers: ProviderModels[] | null
  value: ModelRef | null | undefined
  onChange: (ref: ModelRef) => void
  /** "button" sits in the prompt box; "field" is a full-width form control. */
  variant?: "button" | "field"
  id?: string
  className?: string
}) {
  const { t } = useTranslation("assistant")
  const [query, setQuery] = React.useState("")
  const items = React.useMemo(
    () => choicesFor(providers ?? [], query, t),
    [providers, query, t]
  )
  const selected = items.find((c) => sameModel(c.ref, value)) ?? null
  const label = value ? modelLabel(value, providers) : t("model.pick")

  return (
    <Combobox
      items={items}
      value={selected}
      onValueChange={(c: Choice | null) => {
        if (c && c.usable) onChange(c.ref)
      }}
      onInputValueChange={setQuery}
      itemToStringLabel={(c: Choice) => `${c.label} ${c.provider}`}
      itemToStringValue={(c: Choice) => c.key}
      filter={(c: Choice, q: string) =>
        !!c.typed ||
        `${c.ref.model} ${c.label} ${c.provider}`
          .toLowerCase()
          .includes(q.toLowerCase())
      }
    >
      <ComboboxTrigger
        id={id}
        aria-label={t("model.label", { label })}
        className={cn(
          "inline-flex min-w-0 items-center gap-1.5 rounded-md text-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
          variant === "button"
            ? "h-7 max-w-56 px-2 text-muted-foreground hover:bg-muted hover:text-foreground"
            : "h-9 w-full justify-between border border-input bg-transparent px-3 dark:bg-input/30",
          className
        )}
      >
        <span className="truncate">{label}</span>
      </ComboboxTrigger>
      <ComboboxContent
        className="w-80 max-w-[calc(100vw-2rem)]"
        side={variant === "button" ? "top" : "bottom"}
        align={variant === "button" ? "end" : "start"}
      >
        <ComboboxInput showTrigger={false} placeholder={t("model.search")} />
        <ComboboxEmpty>
          {providers?.length ? t("model.noMatch") : t("model.addProvider")}
        </ComboboxEmpty>
        <ComboboxList>
          {(c: Choice) => (
            <ComboboxItem key={c.key} value={c} disabled={!c.usable}>
              <span className="min-w-0 flex-1 truncate">{c.label}</span>
              <span className="shrink-0 text-xs text-muted-foreground">
                {c.usable ? c.provider : t("model.noTools")}
              </span>
            </ComboboxItem>
          )}
        </ComboboxList>
      </ComboboxContent>
    </Combobox>
  )
}

const EFFORTS = ["auto", "off", "low", "medium", "high"] as const

/** The second menu: how hard the model thinks. */
export function EffortSelector({
  effort,
  onEffort,
}: {
  effort: Effort
  onEffort: (effort: Effort) => void
}) {
  const { t } = useTranslation("assistant")
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <InputGroupButton
            type="button"
            size="sm"
            aria-label={`${t("effort.label")}: ${t(`effort.${effort}`)}`}
          />
        }
      >
        {t(`effort.${effort}`)}
        <ChevronDownIcon />
      </DropdownMenuTrigger>
      <DropdownMenuContent>
        <DropdownMenuGroup>
          <DropdownMenuLabel>{t("effort.label")}</DropdownMenuLabel>
          <DropdownMenuRadioGroup
            value={effort}
            onValueChange={(value) => onEffort(value as Effort)}
          >
            {EFFORTS.map((value) => (
              <DropdownMenuRadioItem key={value} value={value} closeOnClick>
                {t(`effort.${value}`)}
              </DropdownMenuRadioItem>
            ))}
          </DropdownMenuRadioGroup>
        </DropdownMenuGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
