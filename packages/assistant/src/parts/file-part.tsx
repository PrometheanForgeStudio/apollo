import { FileTextIcon } from "lucide-react"

import type { Part } from "@workspace/assistant/message-parts"

/** A file the person attached: a picture, or the name of a text file. */
export function FilePart({ part }: { part: Part }) {
  if (!part.url)
    return (
      <div className="flex items-center gap-2 self-end text-sm">
        <FileTextIcon className="size-4 text-muted-foreground" />
        {part.name}
      </div>
    )
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={part.url}
      alt=""
      className="max-h-48 self-end rounded-lg border"
    />
  )
}
