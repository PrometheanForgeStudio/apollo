/**
 * The agent programs the Studio can run, behind one interface: how to start a turn,
 * how a later turn finds the same session, which permission modes each offers, and how
 * its JSON output becomes the same transcript blocks. Shared by server and browser.
 *
 * Formats were read from each program's own output (2026-12-17):
 *   claude   `-p --output-format stream-json --verbose`  Anthropic stream-json
 *   opencode `run --format json`                        step_start / text / tool_use / step_finish
 *   omp      `-p --mode json`                           session / message_end / tool_execution_end / turn_end
 *   hermes   `chat -q --format stream-json`             system / text / tool_use / tool_result / result
 */

export type RunnerId = "claude" | "opencode" | "omp" | "hermes";

/** Declared permission boundaries for an agent program, mirroring its own AGENTS.md contract.
 * The Studio shows these and can validate a turn's output against them. */
export type Permissions = {
  /** May the agent edit files? */
  edit: boolean;
  /** May the agent fetch web pages / search? */
  webfetch: boolean;
  /** May the agent run shell commands? */
  shell: boolean;
};

export type ToolBlock = { type: "tool"; id: string; name: string; input: unknown; result?: string; error?: boolean };
export type Block =
  | { type: "text"; text: string }
  | ToolBlock
  | { type: "init"; model: string; detail?: string }
  | { type: "result"; cost?: number; seconds?: number; error: boolean }
  | { type: "progress"; step: string; progress: number; costUsd?: number; durationSec?: number }
  | { type: "error"; text: string; detail?: string }
  | { type: "tool_result"; name: string; result: string; success: boolean; costUsd?: number; durationSec?: number }
  | { type: "raw"; text: string };

export interface TurnContext {
  prompt: string;
  first: boolean;
  /** Our thread id: a UUID. */
  threadId: string;
  /** The runner's own session id, once known. */
  sessionId: string | null;
  model: string;
  mode: string;
  /** Role and Studio instructions for the agent. */
  instructions: string;
  /** For Claude Code: an MCP config with the Studio's permission server. */
  permissionServer?: string;
}

export interface Runner {
  id: RunnerId;
  name: string;
  binary: string;
  summary: string;
  /** Declared permission boundaries (from the program's own AGENTS.md contract). */
  permissions: Permissions;
  /** Hint describing the expected structure of the agent's turn output, e.g.
   * "VERDICT / CRITICAL-MAJOR-MINOR defects / test table / fps". */
  reportFormat?: string;
  /** Suggested models; any text is accepted. Empty means the program's own default. */
  models: { id: string; name: string }[];
  modes: { id: string; name: string; summary: string }[];
  argv(ctx: TurnContext): string[];
  /** The session id to store after the first turn, read from its output (null when we chose it). */
  sessionFromLog(log: string): string | null;
  parse(log: string): Block[];
}

// Each program's events are free-form JSON; the parsers check every field they read.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Event = Record<string, any>;

function lines(log: string): { event: Event | null; line: string }[] {
  return log
    .split("\n")
    .filter((l) => l.trim())
    .map((line) => {
      try {
        const event = JSON.parse(line);
        return { event: event && typeof event === "object" ? event : null, line };
      } catch {
        return { event: null, line };
      }
    });
}

function contentText(content: unknown): string {
  if (typeof content === "string") return content;
  if (Array.isArray(content))
    return content
      .map((c) => (c?.type === "text" ? c.text : c?.type === "image" ? "[picture]" : ""))
      .filter(Boolean)
      .join("\n");
  return content === undefined ? "" : JSON.stringify(content);
}

/** Prepend instructions to the first message, for programs without a system prompt flag. */
function withInstructions(ctx: TurnContext): string {
  return ctx.first ? `${ctx.instructions}\n\n---\n\n${ctx.prompt}` : ctx.prompt;
}

const claude: Runner = {
  id: "claude",
  name: "Claude Code",
  binary: "claude",
  summary: "Anthropic's agent, with this project's skills, CLAUDE.md and every MCP server",
  permissions: { edit: true, webfetch: true, shell: true },
  models: [
    { id: "opus", name: "Opus" },
    { id: "sonnet", name: "Sonnet" },
    { id: "haiku", name: "Haiku" },
  ],
  modes: [
    { id: "auto", name: "Auto", summary: "Acts on its own; a classifier blocks risky actions" },
    { id: "default", name: "Ask me", summary: "Asks you here, with Allow and Deny, before anything not already allowed" },
    { id: "acceptEdits", name: "Edit files", summary: "Edits files; commands outside the allow list are refused" },
    { id: "plan", name: "Plan only", summary: "Reads and plans; changes nothing" },
    { id: "bypassPermissions", name: "No checks", summary: "Everything allowed. Only for work you trust completely" },
  ],
  argv: (ctx) => [
    "claude",
    "-p",
    ctx.prompt,
    "--output-format",
    "stream-json",
    "--verbose",
    "--permission-mode",
    ctx.mode,
    ...(ctx.model ? ["--model", ctx.model] : []),
    "--append-system-prompt",
    ctx.instructions,
    ...(ctx.permissionServer ? ["--mcp-config", ctx.permissionServer, "--permission-prompt-tool", "mcp__studio__approve"] : []),
    ...(ctx.first ? ["--session-id", ctx.threadId] : ["--resume", ctx.sessionId ?? ctx.threadId]),
  ],
  reportFormat: "free-form; no enforced structure",
  sessionFromLog: () => null,
  parse(log) {
    const blocks: Block[] = [];
    const tools = new Map<string, ToolBlock>();
    for (const { event, line } of lines(log)) {
      if (!event) {
        blocks.push({ type: "raw", text: line });
        continue;
      }
      if (event.type === "system" && event.subtype === "init") {
        const mcp = (event.mcp_servers ?? []) as { name: string; status: string }[];
        const off = mcp.filter((m) => m.status !== "connected").map((m) => m.name);
        blocks.push({
          type: "init",
          model: event.model,
          detail: `${mcp.length - off.length}/${mcp.length} tool servers connected${off.length ? ` (not connected: ${off.join(", ")})` : ""}`,
        });
      } else if (event.type === "assistant" && !event.parent_tool_use_id) {
        for (const c of event.message?.content ?? []) {
          if (c.type === "text" && c.text.trim()) blocks.push({ type: "text", text: c.text });
          if (c.type === "tool_use") {
            const block: ToolBlock = { type: "tool", id: c.id, name: c.name, input: c.input };
            tools.set(c.id, block);
            blocks.push(block);
          }
        }
      } else if (event.type === "user") {
        for (const c of event.message?.content ?? []) {
          const block = c.type === "tool_result" ? tools.get(c.tool_use_id) : undefined;
          if (block) {
            block.result = contentText(c.content);
            block.error = !!c.is_error;
            blocks.push({
              type: "tool_result",
              name: block.name,
              result: block.result,
              success: !block.error,
            });
          }
        }
      } else if (event.type === "result") {
        blocks.push({
          type: "result",
          cost: event.total_cost_usd,
          seconds: event.duration_ms ? Math.round(event.duration_ms / 1000) : undefined,
          error: !!event.is_error || event.subtype !== "success",
        });
        if (event.is_error || event.subtype !== "success") {
          blocks.push({ type: "error", text: event.message ?? "Agent reported an error", detail: event.subtype });
        }
      }
    }
    return blocks;
  },
};

const opencode: Runner = {
  id: "opencode",
  name: "OpenCode",
  binary: "opencode",
  summary: "Open-source agent; any provider and model from your OpenCode setup",
  permissions: { edit: true, webfetch: true, shell: true },
  models: [],
  modes: [
    { id: "ask", name: "Careful", summary: "Permissions your OpenCode config does not allow are refused" },
    { id: "auto", name: "Auto-approve", summary: "Approves every permission that is not explicitly denied" },
  ],
  argv: (ctx) => [
    "opencode",
    "run",
    "--format",
    "json",
    ...(ctx.mode === "auto" ? ["--auto"] : []),
    ...(ctx.model ? ["--model", ctx.model] : []),
    ...(ctx.sessionId ? ["--session", ctx.sessionId] : ["--title", `Studio: ${ctx.prompt.slice(0, 60)}`]),
    withInstructions(ctx),
  ],
  reportFormat: "free-form; no enforced structure",
  sessionFromLog(log) {
    for (const { event } of lines(log)) if (typeof event?.sessionID === "string") return event.sessionID;
    return null;
  },
  parse(log) {
    const blocks: Block[] = [];
    const tools = new Map<string, ToolBlock>();
    let cost = 0;
    let started: number | null = null;
    let ended: number | null = null;
    let finished = false;
    for (const { event, line } of lines(log)) {
      if (!event) {
        blocks.push({ type: "raw", text: line });
        continue;
      }
      started ??= event.timestamp ?? null;
      ended = event.timestamp ?? ended;
      const part = event.part ?? {};
      if (event.type === "text" && part.text?.trim()) blocks.push({ type: "text", text: part.text });
      else if (event.type === "tool_use") {
        const id = part.id ?? part.callID ?? String(blocks.length);
        const state = part.state ?? {};
        let block = tools.get(id);
        if (!block) {
          block = { type: "tool", id, name: part.tool ?? "tool", input: state.input };
          tools.set(id, block);
          blocks.push(block);
        }
        block.input = state.input ?? block.input;
        if (state.status === "completed" || state.status === "error") {
          block.result = contentText(state.output ?? state.error ?? "");
          block.error = state.status === "error";
          blocks.push({
            type: "tool_result",
            name: block.name,
            result: block.result,
            success: !block.error,
          });
        }
      } else if (event.type === "step_finish") {
        cost += part.cost ?? 0;
        finished = part.reason === "stop";
      } else if (event.type === "error") {
        blocks.push({ type: "error", text: event.error?.data?.message ?? event.error?.message ?? JSON.stringify(event.error ?? event) });
      }
    }
    if (finished) blocks.push({ type: "result", cost, seconds: started && ended ? Math.round((ended - started) / 1000) : undefined, error: false });
    return blocks;
  },
};

const omp: Runner = {
  id: "omp",
  name: "oh-my-pi",
  binary: "omp",
  summary: "The pi coding agent with oh-my-pi's tools, models and presets",
  permissions: { edit: true, webfetch: true, shell: true },
  models: [],
  modes: [{ id: "default", name: "As configured", summary: "Uses your oh-my-pi settings for approvals" }],
  argv: (ctx) => [
    "omp",
    "-p",
    "--mode",
    "json",
    "--session-id",
    ctx.threadId,
    ...(ctx.model ? ["--model", ctx.model] : []),
    "--append-system-prompt",
    ctx.instructions,
    ctx.prompt,
  ],
  reportFormat: "free-form; no enforced structure",
  sessionFromLog: () => null,
  parse(log) {
    const blocks: Block[] = [];
    const tools = new Map<string, ToolBlock>();
    let cost = 0;
    for (const { event, line } of lines(log)) {
      if (!event) {
        blocks.push({ type: "raw", text: line });
        continue;
      }
      if (event.type === "message_end" && event.message?.role === "assistant") {
        const m = event.message;
        if (!blocks.some((b) => b.type === "init")) blocks.push({ type: "init", model: [m.provider, m.model].filter(Boolean).join("/") });
        cost += m.usage?.cost?.total ?? 0;
        for (const c of m.content ?? []) {
          if (c.type === "text" && c.text?.trim()) blocks.push({ type: "text", text: c.text });
          if (c.type === "toolCall") {
            const block: ToolBlock = { type: "tool", id: c.id, name: c.name, input: c.arguments };
            tools.set(c.id, block);
            blocks.push(block);
          }
        }
        if (m.stopReason === "error" && m.errorMessage) blocks.push({ type: "error", text: m.errorMessage });
      } else if (event.type === "message_end" && event.message?.role === "toolResult") {
        const block = tools.get(event.message.toolCallId);
        if (block) {
          block.result = contentText(event.message.content);
          block.error = !!event.message.isError;
          blocks.push({
            type: "tool_result",
            name: block.name,
            result: block.result,
            success: !block.error,
          });
        }
      } else if (event.type === "agent_end") {
        blocks.push({ type: "result", cost, error: false });
      }
    }
    return blocks;
  },
};

const hermes: Runner = {
  id: "hermes",
  name: "Hermes",
  binary: "hermes",
  summary: "Nous Research's Hermes Agent, with its toolsets and skills",
  permissions: { edit: true, webfetch: true, shell: true },
  models: [],
  modes: [
    { id: "safe", name: "Ask first", summary: "Dangerous commands are refused (no one is there to approve them)" },
    { id: "yolo", name: "No checks", summary: "Runs dangerous commands without asking" },
  ],
  argv: (ctx) => [
    "hermes",
    "chat",
    "-q",
    withInstructions(ctx),
    "--format",
    "stream-json",
    "-c",
    `studio-${ctx.threadId}`,
    "--create-if-missing",
    ...(ctx.mode === "yolo" ? ["--yolo"] : []),
    ...(ctx.model ? ["-m", ctx.model] : []),
  ],
  reportFormat: "free-form; no enforced structure",
  sessionFromLog(log) {
    for (const { event } of lines(log)) if (event?.type === "result" && event.session_id) return event.session_id;
    return null;
  },
  parse(log) {
    const blocks: Block[] = [];
    const tools = new Map<string, ToolBlock>();
    for (const { event, line } of lines(log)) {
      if (!event) {
        if (!/^(Session|session_id):/.test(line.trim())) blocks.push({ type: "raw", text: line });
        continue;
      }
      if (event.type === "system" && event.subtype === "init") blocks.push({ type: "init", model: event.model || "default model" });
      else if (event.type === "text" && event.text?.trim()) blocks.push({ type: "text", text: event.text.trim() });
      else if (event.type === "tool_use") {
        const block: ToolBlock = { type: "tool", id: event.tool_call_id, name: event.name, input: event.input };
        tools.set(event.tool_call_id, block);
        blocks.push(block);
      } else if (event.type === "tool_result") {
        const block = tools.get(event.tool_call_id);
        if (block) {
          block.result = contentText(event.output);
          block.error = !!event.is_error;
          blocks.push({
            type: "tool_result",
            name: block.name,
            result: block.result,
            success: !block.error,
          });
        }
      } else if (event.type === "result") {
        blocks.push({ type: "result", seconds: event.duration_ms ? Math.round(event.duration_ms / 1000) : undefined, error: event.exit_code !== 0 });
        if (event.exit_code !== 0) blocks.push({ type: "error", text: "Agent exited with error", detail: `exit code ${event.exit_code}` });
      } else if (event.type === "error") {
        blocks.push({ type: "error", text: event.message ?? JSON.stringify(event) });
      }
    }
    return blocks;
  },
};

export const RUNNERS: Runner[] = [claude, opencode, omp, hermes];

export function runner(id: string): Runner {
  return RUNNERS.find((r) => r.id === id) ?? claude;
}
