"use client"

import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Choice } from "@/components/studio/common"
import type { Outputs } from "./use-outputs"

/** What the chosen formats can be told: texture size for the web, the joint of a coupon. */
export function FormatOptions({ outputs }: { outputs: Outputs }) {
  const { t } = useTranslation("studio")
  const { chosen, maxTexture, setMaxTexture, coupon, setCoupon } = outputs
  return (
    <>
      {chosen.includes("web") ? (
        <div className="grid content-start gap-1.5">
          <Label htmlFor="max-texture">
            {t("outputsPanel.download.maxTexture")}
          </Label>
          <Choice
            id="max-texture"
            value={maxTexture}
            choices={[
              { value: "full", label: t("outputsPanel.download.asItIs") },
              { value: "2048", label: "2048 px" },
              { value: "1024", label: "1024 px" },
              { value: "512", label: "512 px" },
            ]}
            onChange={setMaxTexture}
          />
        </div>
      ) : null}
      {chosen.includes("coupon") ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="grid content-start gap-1.5">
            <Label htmlFor="coupon-shape">
              {t("outputsPanel.coupon.joint")}
            </Label>
            <Choice
              id="coupon-shape"
              value={coupon.shape}
              choices={[
                {
                  value: "diamond",
                  label: t("outputsPanel.coupon.diamond"),
                },
                { value: "round", label: t("outputsPanel.coupon.round") },
              ]}
              onChange={(shape) => setCoupon({ ...coupon, shape })}
            />
          </div>
          <div className="grid content-start gap-1.5">
            <Label htmlFor="coupon-peg">
              {t("outputsPanel.coupon.pegSize")}
            </Label>
            <Input
              id="coupon-peg"
              type="number"
              min="1"
              step="any"
              value={coupon.peg_mm}
              onChange={(e) => setCoupon({ ...coupon, peg_mm: e.target.value })}
            />
          </div>
        </div>
      ) : null}
    </>
  )
}
