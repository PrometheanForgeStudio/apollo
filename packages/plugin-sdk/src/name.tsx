"use client"

/** Which plugin a component belongs to, for what is drawn outside its place in the page. */
import * as React from "react"

import { DialogContent } from "@workspace/ui/components/dialog"

export const PluginName = React.createContext("")

/** For a plugin's own portals: put `data-plugin={name}` on what they draw. */
export const usePluginName = () => React.useContext(PluginName)

/** A pop-up is drawn at the end of the page: it takes the name along, for its styles. */
export function PluginDialogContent(
  props: React.ComponentProps<typeof DialogContent>
) {
  return <DialogContent data-plugin={usePluginName()} {...props} />
}
