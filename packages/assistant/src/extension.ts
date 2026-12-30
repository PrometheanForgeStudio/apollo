import type * as React from "react"

import type { ChatPart } from "@workspace/assistant/use-chat"

/** Text sent with a message, shown with it under its name, which starts with "@". */
export type ContextFile = { name: string; text: string }

/** Something a message can name as `@name`, which sends its text along. */
export type Reference = ContextFile & { label: string }

export type ChatContext = {
  /** What the person has on screen, sent from the side panel unless they take it off.
   * `attach` may first save what they see. */
  current?: { label: string; attach: () => Promise<ContextFile> }
  references: Reference[]
}

/** What an app adds to the assistant. Every part of it is optional. */
export type AssistantExtension = {
  /** Shown under a finished reply, such as buttons for what its calls made. */
  ReplyExtras?: React.ComponentType<{ parts: ChatPart[] }>
  /** The file or files of a `model`, `image`, `audio`, `video` or `gallery` block of
   * agent-drawn UI. */
  renderFile?: (block: Record<string, unknown>) => React.ReactNode
  /** Messages offered in an empty chat. A hook, so they can be translated. */
  useSuggestions?: () => string[]
  /** A hook. */
  useChatContext?: () => ChatContext
}
