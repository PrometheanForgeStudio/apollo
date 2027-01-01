"use client"

import { useTranslation } from "react-i18next"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Textarea } from "@workspace/ui/components/textarea"
import { Choice } from "@/components/studio/common"
import { FileField } from "@/components/studio/param-form"
import type { AssetDetail } from "@/lib/studio/types"
import { type Graph, type NodeKinds } from "@workspace/flow-editor/model/workflow"
import { takenBy } from "./workflow-inputs"

export function InputsCard({
  graph,
  inputs,
  types,
  asset,
  valueOf,
  given,
  setGiven,
}: {
  graph: Graph
  inputs: [string, NonNullable<Graph["inputs"]>[string]][]
  types: { types: NodeKinds } | undefined
  asset: AssetDetail | undefined
  valueOf: (input: string) => string
  given: Record<string, string>
  setGiven: (given: Record<string, string>) => void
}) {
  const { t } = useTranslation("studio")
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("newAssetPage.inputs")}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4">
        {inputs.map(([input, spec]) => {
          const id = `input-${input}`
          const param = takenBy(graph, input)
          const kind =
            param && types?.types[param.node.type]?.params[param.param]
          const value = valueOf(input)
          const set = (v: string) => setGiven({ ...given, [input]: v })
          return (
            <div key={input} className="grid gap-1.5">
              <Label htmlFor={id}>
                {spec.title ?? input}
                {spec.default === undefined ? " *" : ""}
              </Label>
              {param?.param === "path" ? (
                <FileField id={id} value={value} onChange={set} />
              ) : param?.param === "version" ? (
                <Choice
                  id={id}
                  value={value}
                  choices={(asset?.versions_detail ?? []).map((v) => ({
                    value: v.version,
                    label: v.version,
                  }))}
                  onChange={set}
                />
              ) : kind?.lines ? (
                <Textarea
                  id={id}
                  className="max-h-64"
                  value={value}
                  placeholder={String(spec.default ?? "")}
                  onChange={(e) => set(e.target.value)}
                />
              ) : (
                <Input
                  id={id}
                  value={value}
                  placeholder={String(spec.default ?? "")}
                  onChange={(e) => set(e.target.value)}
                />
              )}
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}
