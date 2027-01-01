"use client"

import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table"
import { TabsContent } from "@workspace/ui/components/tabs"
import { LicenceBadge } from "@workspace/studio-web/assets/badges"
import type { VersionManifest } from "@workspace/studio-web/types/assets"

export function ProvenanceTab({
  rec,
  onOpenFile,
}: {
  rec: VersionManifest
  onOpenFile: (path: string) => void
}) {
  const { t } = useTranslation("studioWeb")
  return (
    <TabsContent value="provenance" className="grid gap-4 pt-2">
      <Card>
        <CardHeader>
          <CardTitle>{t("assetViewPage.artifacts")}</CardTitle>
          <CardDescription>{t("assetViewPage.artifactsHint")}</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                {[
                  t("assetViewPage.artifact"),
                  t("assetViewPage.kind"),
                  t("assetViewPage.provider"),
                  t("assetViewPage.modelSeed"),
                  t("assetViewPage.fromColumn"),
                  t("assetViewPage.licence"),
                  "sha256",
                ].map((h) => (
                  <TableHead key={h}>{h}</TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {Object.entries(rec.artifacts).map(([key, a]) => (
                <TableRow key={key}>
                  <TableCell>
                    <button
                      type="button"
                      className="font-mono text-xs underline underline-offset-4"
                      onClick={() => onOpenFile(a.path)}
                    >
                      {key}
                    </button>
                  </TableCell>
                  <TableCell>{a.kind}</TableCell>
                  <TableCell>
                    {a.provider} {a.provider_version ?? ""}
                  </TableCell>
                  <TableCell>
                    {[a.model, a.seed]
                      .filter((x) => x !== null && x !== undefined)
                      .join(" · ")}
                  </TableCell>
                  <TableCell className="font-mono text-xs">
                    {a.parents.join(", ")}
                  </TableCell>
                  <TableCell>
                    <LicenceBadge classification={a.licence.classification} />
                  </TableCell>
                  <TableCell
                    className="font-mono text-xs text-muted-foreground"
                    title={a.sha256}
                  >
                    {a.sha256.slice(0, 12)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>{t("assetViewPage.settings")}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2">
          <pre className="overflow-x-auto rounded-lg bg-muted/40 p-3 text-xs">
            {JSON.stringify(rec.params, null, 2)}
          </pre>
          <Button
            variant="outline"
            size="sm"
            className="w-fit"
            onClick={() => onOpenFile("version.json")}
          >
            {t("assetViewPage.fullManifest")}
          </Button>
        </CardContent>
      </Card>
    </TabsContent>
  )
}
