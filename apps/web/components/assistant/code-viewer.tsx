"use client"

import {
  CodeBlock,
  CodeBlockActions,
  CodeBlockContent,
  CodeBlockCopyButton,
  CodeBlockHeader,
  CodeBlockLine,
  CodeBlockTitle,
} from "@workspace/ui/components/code-block"
import { cn } from "@workspace/ui/lib/utils"

import { highlight, knows } from "@/components/assistant/highlight"

/** Code or a tool's output, with its name, line numbers if wanted, and a copy button. */
export function CodeViewer({
  code,
  title,
  lines,
  language,
  className,
}: {
  code: string
  title?: string
  lines?: boolean
  /** Coloured when it is one we know. */
  language?: string
  className?: string
}) {
  return (
    <CodeBlock size="sm">
      {title ? (
        <CodeBlockHeader>
          <CodeBlockTitle>{title}</CodeBlockTitle>
          <CodeBlockActions>
            <CodeBlockCopyButton value={code} />
          </CodeBlockActions>
        </CodeBlockHeader>
      ) : (
        <CodeBlockActions>
          <CodeBlockCopyButton value={code} />
        </CodeBlockActions>
      )}
      <CodeBlockContent
        wrap={!lines}
        lineNumbers={lines}
        className={cn("max-h-72", className)}
      >
        {!knows(language)
          ? code
          : lines
            ? code
                .split("\n")
                .map((line, i) => (
                  <CodeBlockLine key={i}>
                    {line && highlight(line, language!)}
                  </CodeBlockLine>
                ))
            : code.split("\n").map((line, i) => (
                <span key={i} className="block min-h-lh">
                  {highlight(line, language!)}
                </span>
              ))}
      </CodeBlockContent>
    </CodeBlock>
  )
}
