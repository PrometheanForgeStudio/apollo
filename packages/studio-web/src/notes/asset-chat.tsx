"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import { Spinner } from "@workspace/ui/components/spinner"

import { api } from "@workspace/assistant/api"
import { studio, useStudio } from "@workspace/studio-web/api"
import { Muted, failed } from "@workspace/studio-web/ui"

type AssetChatState = {
  conversation_id: string | null
  estimate: { low: number; high: number; chats: number } | null
}

const usd = (value: number) =>
  `$${value < 0.01 ? value.toFixed(4) : value.toFixed(2)}`

/** Opens the asset's own assistant chat, made the first time, with `ask` typed in but not sent. */
export function AssetChat({ asset, ask }: { asset: string; ask?: string }) {
  const { t } = useTranslation("studioWeb")
  const [busy, setBusy] = React.useState(false)
  const { data } = useStudio<AssetChatState>(`/assets/${asset}/conversation`)

  async function open() {
    setBusy(true)
    try {
      // Asked again: another tab may have made the chat since this page loaded.
      let { conversation_id: id } = await studio<AssetChatState>(
        `/assets/${asset}/conversation`
      )
      if (!id) {
        const model = (await api.GET("/api/settings/ai")).data?.default_model
        const made = await api.POST("/api/ai/conversations", {
          body: {
            title: `Asset ${asset}`,
            provider_id: model?.provider_id,
            model: model?.model,
          },
        })
        if (!made.data) throw new Error(t("assetChat.notMade"))
        id = made.data.id
        await studio(`/assets/${asset}/conversation`, {
          method: "PUT",
          body: { conversation_id: id },
        })
      }
      const query = new URLSearchParams({ chat: id!, ...(ask ? { ask } : {}) })
      // A full load: the assistant reads the address as it starts, before a client-side
      // navigation has changed it.
      window.location.assign(`/assistant/?${query}`)
    } catch (e) {
      failed(e)
      setBusy(false)
    }
  }

  const estimate = data?.estimate
  return (
    <div className="grid gap-1">
      <Button size="sm" className="w-fit" disabled={busy} onClick={open}>
        {busy ? <Spinner data-icon="inline-start" /> : null}
        {t(ask ? "assetChat.work" : "assetChat.chat")}
      </Button>
      {estimate ? (
        <Muted>
          {t("assetChat.estimate", {
            cost:
              usd(estimate.low) +
              (estimate.high > estimate.low ? `–${usd(estimate.high)}` : ""),
            count: estimate.chats,
          })}
        </Muted>
      ) : null}
    </div>
  )
}
