"use client"

import { useTranslation } from "react-i18next"
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@workspace/ui/components/tabs"
import { PageTitle } from "@/components/studio/common"
import { Downloads } from "@/components/studio/downloads"
import { ConnectedApps } from "@/components/studio/tools/connected-apps"
import { Providers } from "@/components/studio/tools/providers"

export default function ToolsPage() {
  const { t } = useTranslation("studio")
  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={t("toolsPage.title")}
        description={t("toolsPage.description")}
      />
      <Tabs defaultValue="engines">
        <TabsList>
          <TabsTrigger value="engines">{t("toolsPage.engines")}</TabsTrigger>
          <TabsTrigger value="downloads">
            {t("toolsPage.downloads")}
          </TabsTrigger>
          <TabsTrigger value="apps">{t("toolsPage.apps")}</TabsTrigger>
        </TabsList>
        <TabsContent value="engines" className="pt-2">
          <Providers />
        </TabsContent>
        <TabsContent value="downloads" className="pt-2">
          <Downloads />
        </TabsContent>
        <TabsContent value="apps" className="pt-2">
          <ConnectedApps />
        </TabsContent>
      </Tabs>
    </div>
  )
}
