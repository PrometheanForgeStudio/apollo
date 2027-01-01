import type { ParseKeys } from "i18next"
import type { LucideIcon } from "lucide-react"
import type { ComponentType } from "react"

/** The sidebar's areas, in order. Items without one come first. */
export const AREAS = ["build", "assets", "activity", "tools"] as const

export type NavItem = {
  /** Key in the `nav` locale namespace. */
  titleKey: ParseKeys<"nav">
  url: string
  icon: LucideIcon
  /** Hidden from users who aren't admins. Undefined means always shown. */
  adminOnly?: boolean
  external?: boolean
  area?: (typeof AREAS)[number]
}

/** Every section with a name in the `settings` strings, the app's own included. */
type SectionOf<K> = K extends `sections.${infer Name}` ? Name : never
/** Plain `string` where the app's strings are not known: inside this package. */
type SettingsKey = string extends ParseKeys<"settings">
  ? string
  : SectionOf<ParseKeys<"settings">>

export type SettingsSection = {
  /** Key under `sections` in the `settings` locale namespace. */
  key: SettingsKey
  url: string
  icon: LucideIcon
  adminOnly?: boolean
}

export type DashboardCard = {
  Card: ComponentType
  adminOnly?: boolean
}

/** What an optional feature adds to the UI. Its pages live under app/(app). */
export type Feature = {
  /** Matches the module in the server's `prometheus/features`. */
  id: string
  nav?: NavItem[]
  settings?: SettingsSection[]
  dashboard?: DashboardCard[]
  /** Controls shown at the right of the page header. */
  header?: ComponentType[]
  /** Shown above the page on every page: banners, drop targets. */
  overlays?: ComponentType[]
  /** Panels docked at the right of the page. */
  panels?: ComponentType[]
}
