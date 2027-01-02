import { CatalogSettings } from "@workspace/app-shell/settings/catalog-settings"
import { SkillJobsSettings } from "@workspace/app-shell/settings/skill-jobs-settings"

export default function CatalogSettingsPage() {
  return (
    <div className="flex flex-col gap-4">
      <CatalogSettings />
      <SkillJobsSettings />
    </div>
  )
}
