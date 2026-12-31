// Written by the app into .opencode/plugins/. Edits are overwritten.
//
// OpenCode's Code Mode tells the model to "use search", but `search` only exists inside
// `execute`. Models call it directly and get 'No tool named "search"'. This is that tool.
//
// Code Mode also hides this app's tools inside `execute`: the chat then sees only `execute`, so
// it can't tell which tool ran and `show_ui` draws nothing. This app's server is taken out of it.
//
// It also takes away `generate_image` and `generate_video`: they bill the OpenCode account,
// even for models listed at cost 0, and nobody in the app approves them.

const APP = "__APP__"
const LIMIT = 10

const words = (text) => text.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean)

const member = (name) => (/^[A-Za-z_$][\w$]*$/.test(name) ? `.${name}` : `[${JSON.stringify(name)}]`)

function describe(tool) {
  const namespace = tool.options?.namespace
  const direct = tool.options?.codemode === false
  const path = [...(namespace ? namespace.split(".") : []), tool.name]
  return {
    path: path.join("."),
    call: direct ? `call the ${tool.id} tool directly` : `inside execute: tools${path.map(member).join("")}(input)`,
    description: tool.description,
    input: tool.input,
  }
}

export function find(tools, { query, namespace } = {}) {
  const all = tools
    .filter((tool) => tool.id !== "search")
    .map(describe)
    .filter((t) => !namespace || t.path.startsWith(`${namespace}.`))
  const wanted = words(query ?? "")
  // Nothing to rank by: names only, as every schema at once would fill the context.
  if (!wanted.length) return { total: all.length, tools: all.map((t) => t.path) }
  const found = all
    .map((tool) => {
      const name = tool.path.toLowerCase()
      const text = (tool.description ?? "").toLowerCase()
      const score = wanted.reduce((sum, w) => sum + (name.includes(w) ? 3 : text.includes(w) ? 1 : 0), 0)
      return { tool, score }
    })
    .filter((f) => f.score)
    .sort((a, b) => b.score - a.score)
  return { total: found.length, tools: found.slice(0, LIMIT).map((f) => f.tool) }
}

export default {
  id: "app-tool-search",
  async setup(ctx) {
    await ctx.mcp.transform((editor) => {
      for (const [name, server] of editor.list()) if (name === APP) server.codemode = false
    })
    await ctx.tool.transform((editor) => {
      editor.remove("generate_image")
      editor.remove("generate_video")
      editor.add({
        name: "search",
        description:
          "Find tools. With a query, returns the best matches with how to call each and its input. Without one, lists every tool's name.",
        input: {
          type: "object",
          properties: {
            query: { type: "string", description: "Words from a tool's name or description" },
            namespace: { type: "string", description: "Only tools under this namespace" },
          },
          additionalProperties: false,
        },
        options: { codemode: false },
        execute: async (input) => ({ content: JSON.stringify(find(await ctx.tool.list(), input)) }),
      })
    })
  },
}
