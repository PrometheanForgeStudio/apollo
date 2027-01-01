/**
 * `window.PluginSDK`: what a plugin's script builds with. It is the app's own React and
 * components, so a plugin ships none of them. A change that breaks plugins raises the
 * version, here and in the server's `prometheus.plugins.SDK`.
 */
import * as React from "react"
import * as ReactDOM from "react-dom"
import * as jsxRuntime from "react/jsx-runtime"
import { useTranslation } from "react-i18next"

import { getCsrfToken } from "@workspace/api-client"
import * as badge from "@workspace/ui/components/badge"
import * as button from "@workspace/ui/components/button"
import * as card from "@workspace/ui/components/card"
import * as dialog from "@workspace/ui/components/dialog"
import * as input from "@workspace/ui/components/input"
import * as label from "@workspace/ui/components/label"
import * as spinner from "@workspace/ui/components/spinner"
import * as switchControl from "@workspace/ui/components/switch"
import * as table from "@workspace/ui/components/table"
import * as tabs from "@workspace/ui/components/tabs"
import * as textarea from "@workspace/ui/components/textarea"
import { toast } from "@workspace/ui/components/toast"

import { PluginDialogContent, usePluginName } from "@workspace/plugin-sdk/name"
import { register } from "@workspace/plugin-sdk/registry"
import { requireShared, share } from "@workspace/plugin-sdk/shared"
import { useText } from "@workspace/plugin-sdk/text"

/** The app's language, such as "pt-BR". */
function useLanguage(): string {
  return useTranslation().i18n.language
}

/** `fetch` for the app's own API, as the signed-in person. */
function apiFetch(path: `/api/${string}`, init: RequestInit = {}) {
  const headers = new Headers(init.headers)
  const token = getCsrfToken()
  if (token) headers.set("X-CSRF-Token", token)
  return fetch(path, { ...init, headers })
}

export const SDK = {
  version: 1,
  React,
  ReactDOM,
  jsxRuntime,
  components: {
    ...badge,
    ...button,
    ...card,
    ...dialog,
    DialogContent: PluginDialogContent,
    ...input,
    ...label,
    ...spinner,
    ...switchControl,
    ...table,
    ...tabs,
    ...textarea,
  },
  toast,
  useLanguage,
  usePluginName,
  useText,
  fetch: apiFetch,
  register,
  share,
  require: requireShared,
}

export type PluginSDK = typeof SDK

declare global {
  interface Window {
    PluginSDK?: PluginSDK
  }
}
