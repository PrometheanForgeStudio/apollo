"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  ArrowUpIcon,
  FileTextIcon,
  ImageIcon,
  PlusIcon,
  SquareIcon,
  XIcon,
} from "lucide-react"

import {
  Attachment,
  AttachmentAction,
  AttachmentActions,
  AttachmentContent,
  AttachmentMedia,
  AttachmentTitle,
} from "@workspace/ui/components/attachment"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupTextarea,
} from "@workspace/ui/components/input-group"
import { toast } from "@workspace/ui/components/toast"

import {
  dataUrl,
  fits,
  MOST,
  read,
  TYPES,
  type Attached,
} from "@workspace/chat/attachments"
import { typing } from "@workspace/chat/mentions"

/** The message field with attachments and a send button. */
export function PromptInput({
  ref,
  text,
  onText,
  pictures,
  onPictures,
  busy,
  onSubmit,
  onStop,
  references = [],
  children,
}: {
  ref: React.Ref<HTMLTextAreaElement>
  text: string
  onText: (text: string) => void
  pictures: Attached[]
  onPictures: (pictures: Attached[]) => void
  busy: boolean
  onSubmit: () => void
  onStop: () => void
  /** What `@` offers to name. */
  references?: { name: string; label: string }[]
  /** The context meter and the model selector. */
  children: React.ReactNode
}) {
  const { t } = useTranslation("assistant")
  const files = React.useRef<HTMLInputElement>(null)
  const [caret, setCaret] = React.useState(0)
  const [active, setActive] = React.useState(0)
  // Escape closes the list for the name being typed, not for the next one.
  const [dismissed, setDismissed] = React.useState<number | null>(null)
  const at = typing(text, caret)
  const query = at?.query.toLowerCase() ?? ""
  const offered =
    at && at.from !== dismissed
      ? references
          .filter((r) => `${r.name} ${r.label}`.toLowerCase().includes(query))
          .slice(0, 6)
      : []
  const chosen = Math.min(active, offered.length - 1)

  function pick(name: string) {
    if (!at) return
    const rest = text.slice(caret)
    onText(`${text.slice(0, at.from)}${name} ${rest}`)
    setCaret(at.from + name.length + 1)
    setActive(0)
  }

  async function add(list: Iterable<File>) {
    const found = [...list]
    const fit = found.filter(fits)
    if (fit.length < found.length || pictures.length + fit.length > MOST)
      toast.add({ title: t("attach.refused"), type: "error" })
    const read_ = await Promise.all(fit.map(read))
    onPictures([...pictures, ...read_].slice(0, MOST))
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        onSubmit()
      }}
    >
      {/* An empty box can't send, which is not the box being off. */}
      <InputGroup className="has-disabled:[&:not(:has([popover]_:disabled))]:bg-transparent has-disabled:[&:not(:has([popover]_:disabled))]:opacity-100 dark:has-disabled:[&:not(:has([popover]_:disabled))]:bg-input/30">
        {offered.length > 0 && (
          <InputGroupAddon align="block-start">
            <div
              role="listbox"
              aria-label={t("context.references")}
              className="flex w-full flex-col"
            >
              {offered.map((reference, i) => (
                <InputGroupButton
                  key={reference.name}
                  type="button"
                  role="option"
                  aria-selected={i === chosen}
                  variant={i === chosen ? "secondary" : "ghost"}
                  className="justify-start"
                  // Kept in the box, where the typing goes on.
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => pick(reference.name)}
                >
                  <span className="truncate">{reference.name}</span>
                  <span className="truncate text-muted-foreground">
                    {reference.label}
                  </span>
                </InputGroupButton>
              ))}
            </div>
          </InputGroupAddon>
        )}
        {pictures.length > 0 && (
          <InputGroupAddon align="block-start" className="flex-wrap">
            {pictures.map((picture, i) => (
              <Attachment key={i} size="sm">
                <AttachmentMedia
                  variant={picture.data !== undefined ? "image" : "icon"}
                >
                  {picture.data !== undefined ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={dataUrl(picture)} alt="" />
                  ) : (
                    <FileTextIcon />
                  )}
                </AttachmentMedia>
                <AttachmentContent>
                  <AttachmentTitle>{picture.name}</AttachmentTitle>
                </AttachmentContent>
                <AttachmentActions>
                  <AttachmentAction
                    aria-label={t("attach.remove", { name: picture.name })}
                    onClick={() =>
                      onPictures(pictures.filter((_, at) => at !== i))
                    }
                  >
                    <XIcon />
                  </AttachmentAction>
                </AttachmentActions>
              </Attachment>
            ))}
          </InputGroupAddon>
        )}
        <InputGroupTextarea
          ref={ref}
          aria-label={t("message")}
          placeholder={t(busy ? "queue.placeholder" : "message")}
          value={text}
          rows={2}
          className="max-h-40 p-3"
          onChange={(e) => {
            onText(e.target.value)
            setCaret(e.target.selectionStart)
            setDismissed(null)
          }}
          onSelect={(e) => setCaret(e.currentTarget.selectionStart)}
          onPaste={(e) => {
            if (!e.clipboardData.files.length) return
            e.preventDefault()
            void add(e.clipboardData.files)
          }}
          onKeyDown={(e) => {
            const reference = offered[chosen]
            if (reference) {
              const step = { ArrowDown: 1, ArrowUp: -1 }[e.key]
              if (step) {
                e.preventDefault()
                setActive((chosen + step + offered.length) % offered.length)
                return
              }
              if (e.key === "Tab" || e.key === "Enter") {
                e.preventDefault()
                pick(reference.name)
                return
              }
              if (e.key === "Escape") {
                e.preventDefault()
                setDismissed(at!.from)
                return
              }
            }
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault()
              onSubmit()
            }
          }}
        />
        <InputGroupAddon align="block-end" className="flex-wrap">
          <input
            ref={files}
            type="file"
            accept={[
              ...TYPES,
              "text/*",
              ".md,.json,.py,.gd,.cs,.yaml,.yml",
            ].join(",")}
            multiple
            hidden
            onChange={(e) => {
              void add(e.target.files ?? [])
              e.target.value = ""
            }}
          />
          <InputGroupButton
            type="button"
            size="icon-sm"
            className="rounded-full"
            variant="outline"
            aria-label={t("attach.add")}
            title={t("attach.add")}
            onClick={() => files.current?.click()}
          >
            {pictures.length ? <ImageIcon /> : <PlusIcon />}
          </InputGroupButton>
          <span className="ml-auto" />
          {children}
          {busy && (
            <InputGroupButton
              type="button"
              size="icon-sm"
              className="rounded-full"
              variant="outline"
              aria-label={t("stop")}
              onClick={onStop}
            >
              <SquareIcon />
            </InputGroupButton>
          )}
          <InputGroupButton
            type="submit"
            size="icon-sm"
            className="rounded-full"
            variant="default"
            aria-label={t(busy ? "queue.add" : "send")}
            disabled={!text.trim()}
          >
            <ArrowUpIcon />
          </InputGroupButton>
        </InputGroupAddon>
      </InputGroup>
    </form>
  )
}
