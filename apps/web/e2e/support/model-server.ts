/**
 * A stand-in for a model provider, speaking OpenAI's chat completions.
 *
 * It decides nothing. A test registers steps under a key and writes `[[key]]` in its message;
 * the n-th request of that reply gets the n-th step. So it proves that Apollo offers tools,
 * asks before running them and hands their results back, and says nothing about real models.
 */
import http from "node:http"

export type Step =
  | { say: string }
  | { tool: string; args?: Record<string, unknown> }
  | { tools: { tool: string; args?: Record<string, unknown> }[] }

/** A step of the scripted outside agent (`fixtures/agent.py`), which runs all of them. */
export type AgentStep =
  | { say: string }
  /** A tool of Apollo, over the MCP endpoint the chat gives the agent. */
  | { tool: string; args?: Record<string, unknown> }
  /** A file in the agent's folder, after asking permission. */
  | { write: string; text: string }
  /** A question for the person, with these answers to pick from. */
  | { ask: string; options: string[] }

export type Asked = {
  /** The names of the tools Apollo offered in this request. */
  tools: string[]
  /** What Apollo's tools answered so far in this reply, in order. */
  results: { tool: string; text: string }[]
  system: string
}

type Message = {
  role: string
  content?: string | { type: string; text?: string }[] | null
  tool_calls?: { id: string; function: { name: string } }[]
  tool_call_id?: string
}

export const MODEL = "scripted"
/** Apollo holds most tools back until the model searches for them. The script searches by itself,
 * and neither counts that as a step nor records it. */
const SEARCH = "search_tools"
const KEY = /\[\[([\w-]+)\]\]/

const text = (m: Message) =>
  typeof m.content === "string"
    ? m.content
    : (m.content ?? []).map((part) => part.text ?? "").join("")

export async function startModelServer(port = 0) {
  const scripts = new Map<string, (Step | AgentStep)[]>()
  const asked = new Map<string, Asked[]>()

  /** The step for this request, found from the messages alone. */
  function next(messages: Message[], tools: string[]): Step {
    let start = -1
    let key = ""
    for (let i = messages.length - 1; i >= 0 && !key; i--) {
      if (messages[i]!.role !== "user") continue
      key = text(messages[i]!).match(KEY)?.[1] ?? ""
      start = i
    }
    const steps = scripts.get(key) as Step[] | undefined
    if (!steps) return { say: "OK." }

    const reply = messages.slice(start + 1)
    const names = new Map(
      reply.flatMap((m) => m.tool_calls ?? []).map((c) => [c.id, c.function.name])
    )
    const results = reply
      .filter((m) => m.role === "tool")
      .map((m) => ({ tool: names.get(m.tool_call_id ?? "") ?? "", text: text(m) }))
      .filter((r) => r.tool !== SEARCH)
    const searched = (m: Message) =>
      !!m.tool_calls?.length && m.tool_calls.every((c) => c.function.name === SEARCH)
    const done = reply.filter((m) => m.role === "assistant" && !searched(m)).length
    const step = steps[done] ?? { say: "The script has no more steps." }
    const wanted = "tool" in step ? [step] : "tools" in step ? step.tools : []
    const hidden = wanted.map((c) => c.tool).filter((t) => !tools.includes(t))
    const last = reply.filter((m) => m.role === "assistant").at(-1)
    // Once: a tool that searching doesn't bring is called anyway, and refused.
    if (hidden.length && tools.includes(SEARCH) && !(last && searched(last)))
      return { tool: SEARCH, args: { queries: hidden } }
    const system = messages.filter((m) => m.role === "system").map(text).join("\n")
    asked.set(key, [...(asked.get(key) ?? []), { tools, results, system }])

    return step
  }

  const server = http.createServer((req, res) => {
    let body = ""
    req.on("data", (chunk) => (body += chunk))
    req.on("end", () => {
      const json = (status: number, value: unknown) => {
        res.writeHead(status, { "Content-Type": "application/json" })
        res.end(JSON.stringify(value))
      }
      const path = (req.url ?? "").split("?")[0]!
      if (req.method === "GET" && path === "/v1/models")
        return json(200, { data: [{ id: MODEL, object: "model" }] })
      if (req.method === "POST" && path === "/scripts") {
        const { key, steps } = JSON.parse(body) as { key: string; steps: (Step | AgentStep)[] }
        scripts.set(key, steps)
        asked.delete(key)
        return json(200, {})
      }
      // The scripted outside agent reads its own steps here.
      if (req.method === "GET" && path.startsWith("/scripts/"))
        return json(200, scripts.get(path.slice("/scripts/".length)) ?? [])
      if (req.method === "GET" && path.startsWith("/asked/"))
        return json(200, asked.get(path.slice("/asked/".length)) ?? [])
      if (req.method !== "POST" || path !== "/v1/chat/completions")
        return json(404, { error: "not found" })

      const request = JSON.parse(body) as {
        messages: Message[]
        stream?: boolean
        tools?: { function: { name: string } }[]
      }
      const step = next(request.messages, (request.tools ?? []).map((t) => t.function.name))
      const calls = "tool" in step ? [step] : "tools" in step ? step.tools : []
      const toolCalls = calls.map((call, i) => ({
        index: i,
        id: `call_${Date.now().toString(36)}_${request.messages.length}_${i}`,
        type: "function",
        function: { name: call.tool, arguments: JSON.stringify(call.args ?? {}) },
      }))
      const content = "say" in step ? step.say : null
      const finish = calls.length ? "tool_calls" : "stop"
      const usage = { prompt_tokens: 100, completion_tokens: 10, total_tokens: 110 }
      const base = { id: "scripted", created: Math.floor(Date.now() / 1000), model: MODEL }

      if (!request.stream)
        return json(200, {
          ...base,
          object: "chat.completion",
          usage,
          choices: [
            {
              index: 0,
              finish_reason: finish,
              message: { role: "assistant", content, tool_calls: calls.length ? toolCalls : undefined },
            },
          ],
        })

      res.writeHead(200, { "Content-Type": "text/event-stream" })
      const send = (value: unknown) => res.write(`data: ${JSON.stringify(value)}\n\n`)
      const chunk = (delta: unknown, reason: string | null = null) =>
        send({
          ...base,
          object: "chat.completion.chunk",
          choices: [{ index: 0, delta, finish_reason: reason }],
        })
      chunk({ role: "assistant", ...(calls.length ? { tool_calls: toolCalls } : { content }) })
      chunk({}, finish)
      send({ ...base, object: "chat.completion.chunk", choices: [], usage })
      res.end("data: [DONE]\n\n")
    })
  })

  await new Promise<void>((resolve) => server.listen(port, "127.0.0.1", resolve))
  const address = server.address() as { port: number }
  return {
    url: `http://127.0.0.1:${address.port}`,
    close: () => new Promise((resolve) => server.close(resolve)),
  }
}
