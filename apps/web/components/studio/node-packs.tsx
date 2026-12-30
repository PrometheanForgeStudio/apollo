"use client"

import { useTranslation } from "react-i18next"

import { Approvals, type Approvable } from "@/components/studio/approvals"

type Pack = Approvable & {
  files: string[]
  nodes: string[]
  licence: string
}

/** Custom node packs. Their code runs only after a person approved these exact files. */
export function NodePacks() {
  const { t } = useTranslation("studio")
  return (
    <Approvals<Pack>
      endpoint="/node-packs"
      listKey="packs"
      heading={t("nodePacks.heading")}
      none={t("nodePacks.none")}
      description={t("nodePacks.approveDescription")}
      summary={(pack) => pack.nodes.join(", ")}
      details={(pack) => (
        <>
          <ul className="max-h-40 overflow-y-auto">
            {pack.files.map((file) => (
              <li key={file}>
                <code>{file}</code>
              </li>
            ))}
          </ul>
          <span className="text-muted-foreground">
            {t("nodePacks.licence", { licence: pack.licence })}
          </span>
        </>
      )}
    />
  )
}
