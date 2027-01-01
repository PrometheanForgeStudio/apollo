import Link from "next/link"
import { useTranslation } from "react-i18next"

/** An agent step that goes no further until a person answers in its chat. */
export function WaitingForYou({ chat }: { chat: string }) {
  const { t } = useTranslation("studioWeb")
  return (
    <p className="text-xs text-amber-600 dark:text-amber-300">
      {t("panels.waitingForYou")}{" "}
      <Link
        href={`/assistant/?chat=${encodeURIComponent(chat)}`}
        className="font-medium underline underline-offset-2"
      >
        {t("panels.openChat")}
      </Link>
    </p>
  )
}
