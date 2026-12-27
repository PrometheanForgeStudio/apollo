"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  ArrowUpIcon,
  ChevronDownIcon,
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
  AttachmentGroup,
  AttachmentMedia,
  AttachmentTitle,
} from "@workspace/ui/components/attachment"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"
import {
  HoverCard,
  HoverCardContent,
  HoverCardTrigger,
} from "@workspace/ui/components/hover-card"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupTextarea,
} from "@workspace/ui/components/input-group"
import { Progress } from "@workspace/ui/components/progress"
import { toast } from "@workspace/ui/components/toast"

import type { Effort, Picture, TextFile } from "@/components/assistant/use-chat"

const EFFORTS = ["auto", "off", "low", "medium", "high"] as const
const TYPES = ["image/png", "image/jpeg", "image/webp", "image/gif"]
const MOST = 4
const BYTES = 5 * 1024 * 1024

/** A picture, or a text file to be read. */
export type Attached =
  | (Picture & { name: string; text?: never })
  | (TextFile & { data?: never; media_type?: never })

const TEXT = /\.(txt|md|json|py|csv|ya?ml|ini|log|sh|js|ts|gd|cs|cpp|h)$/i
const CHARS = 100_000

export const extras = (attached: Attached[]) => ({
  pictures: attached.flatMap((a) =>
    a.data !== undefined ? [{ media_type: a.media_type, data: a.data }] : []
  ),
  files: attached.flatMap((a) =>
    a.text !== undefined ? [{ name: a.name, text: a.text }] : []
  ),
})

export const dataUrl = (p: Picture) => `data:${p.media_type};base64,${p.data}`

const fits = (file: File) =>
  TYPES.includes(file.type)
    ? file.size <= BYTES
    : TEXT.test(file.name) && file.size <= CHARS

function read(file: File): Promise<Attached> {
  if (!TYPES.includes(file.type))
    return file.text().then((text) => ({
      // The server takes no colon in a name.
      name: file.name.replaceAll(":", "-"),
      text,
    }))
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () =>
      resolve({
        name: file.name,
        media_type: file.type,
        data: String(reader.result).split(",")[1] ?? "",
      })
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(file)
  })
}

/** How much of the model's context window the chat takes. */
export function ContextMeter({
  context,
  cost,
}: {
  context: { used: number; limit: number }
  cost: number
}) {
  const { t, i18n } = useTranslation("assistant")
  const percent = Math.min(
    100,
    Math.round((context.used / context.limit) * 100)
  )
  const number = new Intl.NumberFormat(i18n.language, { notation: "compact" })
  return (
    <HoverCard>
      <HoverCardTrigger
        delay={10}
        closeDelay={100}
        render={<InputGroupButton type="button" size="xs" />}
      >
        {t("context.percent", { percent })}
      </HoverCardTrigger>
      <HoverCardContent className="flex w-64 flex-col gap-3">
        <div className="flex items-center justify-between gap-3 text-sm">
          <span className="font-medium">{t("context.title")}</span>
          <span className="text-muted-foreground">
            {number.format(context.used)} / {number.format(context.limit)}
          </span>
        </div>
        <Progress value={percent} aria-label={t("context.title")} />
        {cost > 0 && (
          <p className="text-xs text-muted-foreground">
            {t("context.cost", { cost: cost.toFixed(4) })}
          </p>
        )}
      </HoverCardContent>
    </HoverCard>
  )
}

/** The message box: pictures, effort, model, send and stop. */
export function Composer({
  ref,
  text,
  onText,
  pictures,
  onPictures,
  effort,
  onEffort,
  busy,
  onSubmit,
  onStop,
  children,
}: {
  ref: React.Ref<HTMLTextAreaElement>
  text: string
  onText: (text: string) => void
  pictures: Attached[]
  onPictures: (pictures: Attached[]) => void
  effort: Effort
  onEffort: (effort: Effort) => void
  busy: boolean
  onSubmit: () => void
  onStop: () => void
  /** The context meter and the model picker. */
  children: React.ReactNode
}) {
  const { t } = useTranslation("assistant")
  const files = React.useRef<HTMLInputElement>(null)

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
      <InputGroup className="has-disabled:bg-transparent has-disabled:opacity-100 dark:has-disabled:bg-input/30">
        {pictures.length > 0 && (
          <InputGroupAddon align="block-start">
            <AttachmentGroup>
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
            </AttachmentGroup>
          </InputGroupAddon>
        )}
        <InputGroupTextarea
          ref={ref}
          aria-label={t("message")}
          placeholder={t(busy ? "queue.placeholder" : "message")}
          value={text}
          rows={2}
          className="max-h-40"
          onChange={(e) => onText(e.target.value)}
          onPaste={(e) => {
            if (!e.clipboardData.files.length) return
            e.preventDefault()
            void add(e.clipboardData.files)
          }}
          onKeyDown={(e) => {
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
            variant="outline"
            aria-label={t("attach.add")}
            title={t("attach.add")}
            onClick={() => files.current?.click()}
          >
            {pictures.length ? <ImageIcon /> : <PlusIcon />}
          </InputGroupButton>
          <span className="ml-auto" />
          {children}
          <DropdownMenu>
            <DropdownMenuTrigger
              render={<InputGroupButton type="button" size="sm" />}
            >
              {t(`effort.${effort}`)}
              <ChevronDownIcon />
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuRadioGroup
                value={effort}
                onValueChange={(value) => onEffort(value as Effort)}
              >
                <DropdownMenuGroup>
                  <DropdownMenuLabel>{t("effort.label")}</DropdownMenuLabel>
                  {EFFORTS.map((value) => (
                    <DropdownMenuRadioItem
                      key={value}
                      value={value}
                      closeOnClick
                    >
                      {t(`effort.${value}`)}
                    </DropdownMenuRadioItem>
                  ))}
                </DropdownMenuGroup>
              </DropdownMenuRadioGroup>
            </DropdownMenuContent>
          </DropdownMenu>
          {busy && (
            <InputGroupButton
              type="button"
              size="icon-sm"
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
