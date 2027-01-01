import * as React from "react"
import { BookOpenIcon } from "lucide-react"

import { fetch, register, useText } from "@workspace/plugin-sdk"
import { Card, CardContent } from "@workspace/ui/components/card"

/** The runs the plugin's server part heard end. */
function Runs() {
  const t = useText()
  const [heard, setHeard] = React.useState<string[]>([])
  React.useEffect(() => {
    void fetch("/api/plugins/words/runs")
      .then((response) => response.json())
      .then(setHeard)
  }, [])
  if (!heard.length) return <p className="text-muted-foreground">{t("none")}</p>
  return (
    <ul className="grid gap-1 font-mono text-sm">
      {heard.map((line, i) => (
        <li key={i}>{line}</li>
      ))}
    </ul>
  )
}

function Lab() {
  const t = useText()
  return <p>{t("lab")}</p>
}

register("words", (plugin) => {
  plugin.translations({
    en: {
      Words: "Words",
      none: "No run has ended yet.",
      card: "Words plugin is on.",
      lab: "Quick tasks, as the words plugin shows them.",
    },
    "pt-PT": {
      Words: "Palavras",
      none: "Ainda não terminou nenhuma execução.",
      card: "O plugin das palavras está ativo.",
      lab: "As tarefas rápidas, mostradas pelo plugin das palavras.",
    },
  })
  plugin.page("runs", { title: "Words", component: Runs })
  plugin.menu({ page: "runs", title: "Words", icon: BookOpenIcon })
  plugin.slot("dashboard", function Said() {
    const t = useText()
    return (
      <Card>
        <CardContent>{t("card")}</CardContent>
      </Card>
    )
  })
  plugin.replace("/quick-tasks/", Lab)
})
