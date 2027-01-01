"use client"

import { useTranslation } from "react-i18next"
import { DownloadIcon } from "lucide-react"
import { LicenceBadge } from "@workspace/studio-web/assets/badges"
import { Muted } from "@workspace/studio-web/ui"
import type { Outputs } from "./use-outputs"

/** What was said about the files just made, and every file made from this version. */
export function ConvertedFiles({ outputs }: { outputs: Outputs }) {
  const { t } = useTranslation("studio")
  const { made, converted, download } = outputs
  return (
    <>
      {Object.values(converted).map((file) => (
        <div key={file.name} className="grid gap-1 text-sm">
          {file.warnings?.map((w) => (
            <p key={w} className="text-amber-600 dark:text-amber-300">
              {t("outputsPanel.arWarning", {
                name: file.name,
                warning: w,
              })}
            </p>
          ))}
          {file.format === "usdz" ? (
            <Muted>
              {!file.arkit_checked
                ? t("outputsPanel.arNotChecked", { name: file.name })
                : file.arkit_skipped?.length
                  ? t("outputsPanel.arCheckedExcept", {
                      name: file.name,
                      skipped: file.arkit_skipped.join(", "),
                    })
                  : t("outputsPanel.arChecked", { name: file.name })}
            </Muted>
          ) : null}
          {file.report ? (
            <p>
              {t(
                file.report.after.open_edges +
                  file.report.after.nonmanifold_edges
                  ? "outputsPanel.flattenedHoles"
                  : "outputsPanel.flattened",
                {
                  name: file.name,
                  faces: file.report.regions_flattened,
                  percent: file.report.area_flattened_pct,
                  move: file.report.max_move_mm,
                }
              )}
            </p>
          ) : null}
        </div>
      ))}
      {made?.files.length ? (
        <ul className="grid gap-1">
          {made.files.map((file) => (
            <li key={file.name} className="flex items-center gap-2">
              <a
                href={download(file.name)}
                download={file.name}
                className="flex items-center gap-1.5 text-sm underline underline-offset-4"
              >
                <DownloadIcon className="size-3.5" /> {file.name}
              </a>
              <span className="text-xs text-muted-foreground">
                {Math.ceil(file.bytes / 1024)} KB
              </span>
              {converted[file.name] ? (
                <LicenceBadge classification={converted[file.name]!.licence} />
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
    </>
  )
}
