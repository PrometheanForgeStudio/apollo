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
  /** The context meter and the model selector. */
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
      <InputGroup className="has-disabled:[&:not(:has([popover]_:disabled))]:bg-transparent has-disabled:[&:not(:has([popover]_:disabled))]:opacity-100 dark:has-disabled:[&:not(:has([popover]_:disabled))]:bg-input/30">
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
