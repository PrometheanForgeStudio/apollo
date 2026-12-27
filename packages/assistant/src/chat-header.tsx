"use client"

import { useTranslation } from "react-i18next"
import { ChevronDownIcon, PlusIcon, Trash2Icon, XIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"

import type { Conversation } from "@workspace/assistant/use-chat"

/** The chats to pick from: a bar in the side panel, a column on the chat's own page. */
export function ChatHeader({
  chats,
  chatId,
  onSelect,
  onRemove,
  onClose,
}: {
  chats?: Conversation[] | null
  chatId: string | null
  onSelect: (id: string | null) => void
  onRemove: (chat: Conversation) => void
  /** Set in the side panel. */
  onClose?: () => void
}) {
  const { t } = useTranslation("assistant")
  const current = chats?.find((c) => c.id === chatId)
  if (onClose)
    return (
      <div className="flex items-center gap-1">
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <Button
                variant="ghost"
                size="sm"
                className="min-w-0 flex-1 justify-start"
              />
            }
          >
            <span className="truncate">{current?.title ?? t("chats")}</span>
            <ChevronDownIcon data-icon="inline-end" />
          </DropdownMenuTrigger>
          <DropdownMenuContent>
            {chats?.map((c) => (
              <DropdownMenuItem key={c.id} onClick={() => onSelect(c.id)}>
                <span className="truncate">{c.title}</span>
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={t("newChat")}
          title={t("newChat")}
          onClick={() => onSelect(null)}
        >
          <PlusIcon />
        </Button>
        {current && (
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={t("deleteChat", { title: current.title })}
            onClick={() => onRemove(current)}
          >
            <Trash2Icon />
          </Button>
        )}
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={t("closePanel")}
          title={t("closePanel")}
          onClick={onClose}
        >
          <XIcon />
        </Button>
      </div>
    )
  return (
    <aside
      aria-label={t("chats")}
      className="flex max-h-32 shrink-0 flex-col gap-1 overflow-y-auto lg:max-h-none lg:w-56"
    >
      <Button
        variant="outline"
        size="sm"
        className="shrink-0 justify-start"
        onClick={() => onSelect(null)}
      >
        <PlusIcon data-icon="inline-start" />
        {t("newChat")}
      </Button>
      {chats?.map((c) => (
        <div key={c.id} className="flex shrink-0 items-center gap-1">
          <Button
            variant={c.id === chatId ? "secondary" : "ghost"}
            size="sm"
            className="min-w-0 flex-1 justify-start"
            aria-current={c.id === chatId ? "page" : undefined}
            onClick={() => onSelect(c.id)}
          >
            <span className="truncate">{c.title}</span>
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={t("deleteChat", { title: c.title })}
            onClick={() => onRemove(c)}
          >
            <Trash2Icon />
          </Button>
        </div>
      ))}
    </aside>
  )
}
