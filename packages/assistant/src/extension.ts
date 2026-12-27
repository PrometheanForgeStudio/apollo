import type * as React from "react"

import type { ChatPart } from "@workspace/assistant/use-chat"

/** What an app adds to the assistant. Every part of it is optional. */
export type AssistantExtension = {
  /** Shown under a finished reply, such as buttons for what its calls made. */
  ReplyExtras?: React.ComponentType<{ parts: ChatPart[] }>
  /** The file or files of a `model`, `image`, `audio`, `video` or `gallery` block of
   * agent-drawn UI. */
  renderFile?: (block: Record<string, unknown>) => React.ReactNode
  /** Messages offered in an empty chat. A hook, so they can be translated. */
  useSuggestions?: () => string[]
}
