import { describe, expect, it } from "vitest";
import { runner, RUNNERS } from "@/lib/runners";

const jsonl = (...events: unknown[]) => events.map((e) => (typeof e === "string" ? e : JSON.stringify(e))).join("\n");

const ctx = {
  prompt: "Say hi",
  first: true,
  threadId: "6f1c3a52-6a51-4d55-9a54-0f6c1a3a9b11",
  sessionId: null,
  model: "",
  mode: "",
  instructions: "Be brief.",
};

describe("Claude Code", () => {
  const claude = runner("claude");

  it("pairs tool calls with their results and reads the reply", () => {
    const log = jsonl(
      { type: "system", subtype: "init", model: "claude-sonnet-5-5", mcp_servers: [{ name: "studio", status: "connected" }, { name: "unreal", status: "failed" }] },
      { type: "assistant", message: { content: [{ type: "tool_use", id: "t1", name: "Bash", input: { command: "ls" } }] } },
      { type: "user", message: { content: [{ type: "tool_result", tool_use_id: "t1", content: [{ type: "text", text: "docs\nstudio" }] }] } },
      { type: "assistant", message: { content: [{ type: "text", text: "Two folders." }] } },
      { type: "result", subtype: "success", total_cost_usd: 0.01, duration_ms: 4200 },
    );
    const blocks = claude.parse(log);
    expect(blocks[0]).toMatchObject({ type: "init", model: "claude-sonnet-5-5", detail: expect.stringContaining("not connected: unreal") });
    expect(blocks[1]).toMatchObject({ type: "tool", name: "Bash", result: "docs\nstudio", error: false });
    expect(blocks[2]).toMatchObject({ type: "tool_result", name: "Bash", result: "docs\nstudio", success: true });
    expect(blocks[3]).toEqual({ type: "text", text: "Two folders." });
    expect(blocks[4]).toMatchObject({ type: "result", cost: 0.01, seconds: 4, error: false });
  });

  it("keeps lines that are not JSON", () => {
    expect(claude.parse("Error: something broke")).toEqual([{ type: "raw", text: "Error: something broke" }]);
  });

  it("starts a session with our id, resumes it later, and asks the Studio for permissions", () => {
    const first = claude.argv({ ...ctx, mode: "default", permissionServer: "{}" });
    expect(first).toContain("--session-id");
    expect(first).toContain(ctx.threadId);
    expect(first).toContain("--permission-prompt-tool");
    const later = claude.argv({ ...ctx, first: false, mode: "auto" });
    expect(later).toContain("--resume");
    expect(later).not.toContain("--permission-prompt-tool");
  });
});

describe("OpenCode", () => {
  const opencode = runner("opencode");
  const log = jsonl(
    { type: "step_start", timestamp: 1000, sessionID: "ses_abc", part: { type: "step-start" } },
    { type: "text", timestamp: 1500, sessionID: "ses_abc", part: { type: "text", text: "GRIFFIN" } },
    { type: "step_finish", timestamp: 2000, sessionID: "ses_abc", part: { type: "step-finish", reason: "stop", cost: 0 } },
  );

  it("reads the session id it chose", () => {
    expect(opencode.sessionFromLog(log)).toBe("ses_abc");
  });

  it("reads the reply", () => {
    expect(opencode.parse(log).filter((b) => b.type === "text")).toEqual([{ type: "text", text: "GRIFFIN" }]);
  });

  it("continues its session on later turns", () => {
    expect(opencode.argv({ ...ctx, first: false, sessionId: "ses_abc", mode: "ask" })).toEqual(expect.arrayContaining(["--session", "ses_abc"]));
  });
});

describe("Hermes", () => {
  const hermes = runner("hermes");
  const log = [
    JSON.stringify({ type: "system", subtype: "init", model: "", session_id: "" }),
    "Session: local-123",
    JSON.stringify({ type: "text", text: "GRIFFIN" }),
    JSON.stringify({ type: "result", session_id: "local-123", exit_code: 0, text: "GRIFFIN", duration_ms: 2918 }),
    "",
    "session_id: local-123",
  ].join("\n");

  it("reads the reply without the session banner lines", () => {
    const blocks = hermes.parse(log);
    expect(blocks.some((b) => b.type === "raw")).toBe(false);
    expect(blocks.filter((b) => b.type === "text")).toEqual([{ type: "text", text: "GRIFFIN" }]);
  });

  it("keeps one named conversation per thread", () => {
    expect(hermes.argv({ ...ctx, mode: "safe" }).join(" ")).toContain(`studio-${ctx.threadId}`);
  });
});

describe("oh-my-pi", () => {
  const omp = runner("omp");
  it("joins streamed text deltas into the reply", () => {
    const log = jsonl(
      { type: "session", version: 3, id: "bd83" },
      { type: "message_start", message: { role: "assistant", content: [], model: "kilo-auto/free" } },
      { type: "message_update", assistantMessageEvent: { type: "text_start", contentIndex: 0 } },
      { type: "message_update", assistantMessageEvent: { type: "text_delta", contentIndex: 0, delta: "GRIF" } },
      { type: "message_update", assistantMessageEvent: { type: "text_delta", contentIndex: 0, delta: "FIN" } },
      { type: "message_end", message: { role: "assistant", content: [{ type: "text", text: "GRIFFIN" }] } },
      { type: "agent_end" },
    );
    const text = omp
      .parse(log)
      .filter((b) => b.type === "text")
      .map((b) => (b as { text: string }).text)
      .join("");
    expect(text).toBe("GRIFFIN");
  });

  it("uses our id as its session id", () => {
    expect(omp.argv({ ...ctx, mode: "default" })).toEqual(expect.arrayContaining(["--session-id", ctx.threadId]));
  });
});

it("every runner has at least one permission mode", () => {
  for (const r of RUNNERS) expect(r.modes.length).toBeGreaterThan(0);
});
