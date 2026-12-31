"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { Trash2Icon } from "lucide-react"

import { errorMessage } from "@workspace/api-client"
import { api, type Schemas } from "@workspace/app-shell/api"
import { Button } from "@workspace/ui/components/button"
import { Badge } from "@workspace/ui/components/badge"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Checkbox } from "@workspace/ui/components/checkbox"
import {
  Field,
  FieldContent,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@workspace/ui/components/item"

import { useAuth } from "@workspace/app-shell/auth-provider"

export function McpTokens() {
  const { t, i18n } = useTranslation("settings")
  const { user } = useAuth()
  const [tokens, setTokens] = React.useState<Schemas["TokenOut"][]>([])
  const [name, setName] = React.useState("")
  const [fullControl, setFullControl] = React.useState(false)
  const [created, setCreated] = React.useState<string | null>(null)
  const [error, setError] = React.useState<string | null>(null)

  const load = React.useCallback(async () => {
    const { data } = await api.GET("/api/mcp/tokens")
    setTokens(data ?? [])
  }, [])
  React.useEffect(() => {
    if (user.is_admin) void load()
  }, [load, user.is_admin])

  if (!user.is_admin) return <p>{t("mcp.adminOnly")}</p>

  async function create(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    const { data, error } = await api.POST("/api/mcp/tokens", {
      body: { name, full_control: fullControl },
    })
    if (!data) return setError(errorMessage(error))
    setCreated(data.token)
    setName("")
    setFullControl(false)
    await load()
  }

  async function remove(id: number) {
    const { error } = await api.DELETE("/api/mcp/tokens/{token_id}", {
      params: { path: { token_id: id } },
    })
    if (error) return setError(errorMessage(error))
    setCreated(null)
    await load()
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("mcp.title")}</CardTitle>
        <CardDescription>
          {t("mcp.description")}{" "}
          <code className="break-all">
            {typeof window === "undefined" ? "" : window.location.origin}
            /api/mcp
          </code>
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <ItemGroup className="gap-2">
          {tokens.map((token) => (
            <Item key={token.id} variant="outline" size="sm">
              <ItemContent>
                <ItemTitle>
                  {token.name}
                  {token.full_control && (
                    <Badge variant="destructive">{t("mcp.fullControl")}</Badge>
                  )}
                </ItemTitle>
                <ItemDescription>
                  {token.last_used_at
                    ? t("mcp.lastUsed", {
                        when: new Date(
                          `${token.last_used_at.replace(/Z$/, "")}Z`
                        ).toLocaleString(i18n.language),
                      })
                    : t("mcp.neverUsed")}
                </ItemDescription>
              </ItemContent>
              <ItemActions>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={t("mcp.remove", { name: token.name })}
                  onClick={() => void remove(token.id)}
                >
                  <Trash2Icon />
                </Button>
              </ItemActions>
            </Item>
          ))}
        </ItemGroup>
        {created && (
          <Field>
            <FieldLabel htmlFor="mcp-new-token">{t("mcp.copyNow")}</FieldLabel>
            <Input
              id="mcp-new-token"
              readOnly
              value={created}
              className="font-mono"
              onFocus={(e) => e.target.select()}
            />
          </Field>
        )}
        <form onSubmit={(e) => void create(e)}>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="mcp-name">{t("mcp.name")}</FieldLabel>
              <Input
                id="mcp-name"
                value={name}
                required
                maxLength={64}
                onChange={(e) => setName(e.target.value)}
              />
            </Field>
            <Field orientation="horizontal">
              <Checkbox
                id="mcp-full-control"
                checked={fullControl}
                onCheckedChange={(checked) => setFullControl(checked === true)}
              />
              <FieldContent>
                <FieldLabel htmlFor="mcp-full-control">
                  {t("mcp.fullControl")}
                </FieldLabel>
                <FieldDescription>{t("mcp.fullControlHelp")}</FieldDescription>
              </FieldContent>
            </Field>
            {error && <p className="text-sm text-destructive">{error}</p>}
            <Button type="submit" className="self-start">
              {t("mcp.create")}
            </Button>
          </FieldGroup>
        </form>
      </CardContent>
    </Card>
  )
}
