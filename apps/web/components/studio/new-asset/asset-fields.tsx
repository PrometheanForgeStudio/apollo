"use client"

import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Checkbox } from "@workspace/ui/components/checkbox"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Spinner } from "@workspace/ui/components/spinner"
import { Textarea } from "@workspace/ui/components/textarea"
import { Choice } from "@/components/studio/common"
import { MeantFields, type Meant } from "@/components/studio/meant"
import { CATEGORIES, ENGINES } from "@/lib/studio/asset-kinds"
import { MODEL_CATEGORIES } from "./types"

export function AssetFields({
  assistant,
  name,
  setName,
  category,
  setCategory,
  engine,
  setEngine,
  brief,
  setBrief,
  meant,
  setMeant,
  asDefault,
  setAsDefault,
  setPicture,
  busy,
  ask,
}: {
  assistant: boolean
  name: string
  setName: (name: string) => void
  category: string
  setCategory: (category: string) => void
  engine: string
  setEngine: (engine: string) => void
  brief: string
  setBrief: (brief: string) => void
  meant: Meant
  setMeant: (meant: Meant) => void
  asDefault: boolean
  setAsDefault: (asDefault: boolean) => void
  setPicture: (picture: File | null) => void
  busy: boolean
  ask: () => void
}) {
  const { t } = useTranslation("studio")
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("newAssetPage.theAsset")}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4 sm:grid-cols-2">
        <div className="grid gap-1.5 sm:col-span-2">
          <Label htmlFor="name">{t("newAssetPage.name")}</Label>
          <Input
            id="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("newAssetPage.namePlaceholder")}
            autoFocus
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="category">{t("newAssetPage.category")}</Label>
          <Choice
            id="category"
            value={category}
            choices={(assistant ? MODEL_CATEGORIES : CATEGORIES).map((c) => ({
              value: c,
              label: c,
            }))}
            onChange={setCategory}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="engine">{t("newAssetPage.engine")}</Label>
          <Choice
            id="engine"
            value={engine}
            choices={ENGINES.map((e) => ({
              value: e,
              label: t(`newAssetPage.engines.${e}`),
            }))}
            onChange={setEngine}
          />
        </div>
        <div className="grid gap-1.5 sm:col-span-2">
          <Label htmlFor="brief">{t("newAssetPage.brief")}</Label>
          <Textarea
            id="brief"
            value={brief}
            onChange={(e) => setBrief(e.target.value)}
            rows={2}
            placeholder={t("newAssetPage.briefPlaceholder")}
          />
        </div>
        <MeantFields value={meant} onChange={setMeant} />
        <label className="flex items-center gap-2 text-sm sm:col-span-2">
          <Checkbox
            checked={asDefault}
            onCheckedChange={(on) => setAsDefault(on === true)}
          />
          {t("newAssetPage.keepDefault")}
        </label>
        <div className="grid gap-1.5 sm:col-span-2">
          <Label htmlFor="picture">{t("newAssetPage.picture")}</Label>
          <Input
            id="picture"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            onChange={(e) => setPicture(e.target.files?.[0] ?? null)}
          />
        </div>
        {assistant ? (
          <Button
            type="button"
            className="justify-self-start sm:col-span-2"
            disabled={busy || !name.trim()}
            onClick={ask}
          >
            {busy ? <Spinner data-icon="inline-start" /> : null}
            {t("newAssetPage.makeWithAssistant")}
          </Button>
        ) : null}
      </CardContent>
    </Card>
  )
}
