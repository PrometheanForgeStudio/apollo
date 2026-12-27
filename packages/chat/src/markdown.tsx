"use client"

import * as React from "react"
import ReactMarkdown, { type Components } from "react-markdown"
import remarkGfm from "remark-gfm"

import { CodeViewer } from "@workspace/chat/code-viewer"
import { InlineCitation } from "@workspace/chat/elements/inline-citation"

const MARKDOWN =
  "flex min-w-0 flex-col gap-2 [&_a]:underline [&_code]:font-mono [&_code]:text-[0.9em] [&_h1]:font-bold [&_h2]:font-bold [&_h3]:font-bold [&_ol]:list-decimal [&_ol]:pl-5 [&_table]:block [&_table]:overflow-auto [&_td]:border [&_td]:px-2 [&_th]:border [&_th]:px-2 [&_ul]:list-disc [&_ul]:pl-5"

function text(node: React.ReactNode): string {
  if (typeof node === "string") return node
  if (Array.isArray(node)) return node.map(text).join("")
  return React.isValidElement<{ children?: React.ReactNode }>(node)
    ? text(node.props.children)
    : ""
}

const COMPONENTS: Components = {
  a: ({ href, children }) =>
    href && /^https?:\/\//.test(href) ? (
      <InlineCitation href={href}>{children}</InlineCitation>
    ) : (
      <a href={href}>{children}</a>
    ),
  // A model writes these: loading a picture from anywhere would send it what's in the address.
  img: ({ alt }) => <span className="text-muted-foreground">[{alt}]</span>,
  pre: ({ children }) => {
    const code = React.isValidElement<{ className?: string }>(children)
      ? children.props.className?.replace("language-", "")
      : undefined
    return (
      <CodeViewer
        code={text(children).replace(/\n$/, "")}
        title={code}
        language={code}
      />
    )
  },
}

export function Markdown({ children }: { children: string }) {
  return (
    <div className={MARKDOWN}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={COMPONENTS}>
        {children}
      </ReactMarkdown>
    </div>
  )
}
