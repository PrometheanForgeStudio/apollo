import { configureI18n } from "@workspace/i18n"

import { appEnglish, appLoaders } from "@/app-locales"
import { APP } from "@/lib/app"

configureI18n({
  name: APP.name,
  envPrefix: APP.envPrefix,
  english: appEnglish,
  loaders: appLoaders,
})

export * from "@workspace/i18n"
export { default } from "@workspace/i18n"
