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

import { useHighlightedCode } from "@workspace/ui/hooks/use-highlighted-code"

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
  /** Coloured when the highlighter knows it. */
  language?: string
  className?: string
}) {
  const highlighted = useHighlightedCode(code, language ?? "text")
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
        {highlighted.map((line, i) => (
          <CodeBlockLine key={i}>{line}</CodeBlockLine>
        ))}
      </CodeBlockContent>
    </CodeBlock>
  )
}
