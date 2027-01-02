import * as React from "react"
import { SparklesIcon } from "lucide-react"

import { fetch, register, useText } from "@workspace/plugin-sdk"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogTrigger,
} from "@workspace/ui/components/dialog"

function Hello() {
  const t = useText()
  const [said, setSaid] = React.useState("")
  async function greet() {
    const response = await fetch("/api/plugins/hello/greet", { method: "POST" })
    const { name, times } = await response.json()
    setSaid(`Hello ${name}, ${times}`)
  }

  return (
    <div className="flex flex-col items-start gap-4">
      <p className="hello-banner rounded-lg p-4 text-lg font-semibold">Hello</p>
      <Button variant="outline" onClick={() => void greet()}>
        {t("ask")}
      </Button>
      <p>{said}</p>
      <Dialog>
        <DialogTrigger render={<Button />}>
          <SparklesIcon /> Open
        </DialogTrigger>
        <DialogContent>
          <DialogTitle>From a plugin</DialogTitle>
          <p className="rotate-1 text-2xl text-emerald-600">Styled in a pop-up</p>
        </DialogContent>
      </Dialog>
    </div>
  )
}

register("hello", (plugin) => {
  plugin.translations({
    en: { ask: "Ask the server", Hello: "Hello" },
    de: { ask: "Server fragen", Hello: "Hallo" },
  })
  plugin.page("main", { title: "Hello", component: Hello })
  plugin.menu({ page: "main", title: "Hello" })
  plugin.slot("dashboard", () => (
    <Card>
      <CardContent className="hello-banner">Hello</CardContent>
    </Card>
  ))
})
