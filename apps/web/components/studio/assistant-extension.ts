import { useTranslation } from "react-i18next"

import { studioAssistant } from "@workspace/studio-web/chat/studio-extension"

/** What an empty chat offers to do in a game's project. */
function useSuggestions() {
  const { t } = useTranslation("assistant")
  return [
    t("suggestions.make"),
    t("suggestions.latest"),
    t("suggestions.library"),
    t("suggestions.breakDown"),
    t("suggestions.blockers"),
  ]
}

export const apolloAssistant = studioAssistant({
  name: "Apollo",
  useSuggestions,
})
