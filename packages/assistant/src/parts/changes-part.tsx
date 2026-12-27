"use client"

import * as React from "react"

import { CodeViewer } from "@workspace/chat/code-viewer"
import { FileTree } from "@workspace/chat/elements/file-tree"
import { changedFiles, type Part } from "@workspace/assistant/message-parts"

/** The files a reply changed, and what was written to the one picked. */
export function ChangesPart({ parts }: { parts: Part[] }) {
  const [picked, setPicked] = React.useState<string>()
  const files = changedFiles(parts)
  if (!files.size) return null
  return (
    <div className="flex w-full min-w-0 flex-col gap-2 rounded-lg border p-2">
      <FileTree
        paths={[...files.keys()]}
        selected={picked}
        onSelect={setPicked}
      />
      {picked && <CodeViewer title={picked} code={files.get(picked) ?? ""} />}
    </div>
  )
}
