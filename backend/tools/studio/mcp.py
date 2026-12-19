"""A one-tool MCP server that sends Claude Code's permission questions to the Studio.

Claude Code is started with `--permission-prompt-tool mcp__studio__approve`. When it would ask
for permission, it calls `approve` with the tool and its input; this asks the owner in the
Studio and waits for Allow or Deny. Stdio JSON-RPC, newline-delimited, no dependencies.

    python -m tools.studio.mcp     (STUDIO_URL and STUDIO_THREAD_ID come from the environment)
"""

from __future__ import annotations

import json
import sys
import time

from tools.studio import StudioError, call, thread_id

TOOL = {
    "name": "approve",
    "description": "Ask the owner, in Apollo, whether a tool call may run.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "tool_name": {"type": "string"},
            "input": {"type": "object"},
            "tool_use_id": {"type": "string"},
        },
        "required": ["tool_name", "input"],
    },
}


def decide(tool_name: str, tool_input: dict, poll: float = 1.5) -> dict:
    """Wait for the owner's answer; the shape Claude Code expects from a permission prompt tool."""
    try:
        event = call(f"/api/threads/{thread_id()}/events",
                     {"type": "permission", "text": tool_name, "input": tool_input})
        while True:
            state = call(f"/api/threads/{thread_id()}/events/{event['id']}")
            answer = state.get("answer")
            if answer:
                if answer.get("allow"):
                    return {"behavior": "allow", "updatedInput": tool_input}
                return {"behavior": "deny", "message": answer.get("text") or "The owner said no."}
            time.sleep(poll)
    except StudioError as e:
        return {"behavior": "deny", "message": f"Could not ask the owner: {e}"}


def reply(msg_id, result=None, error=None) -> None:
    out = {"jsonrpc": "2.0", "id": msg_id}
    if error:
        out["error"] = error
    else:
        out["result"] = result
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        method, msg_id = msg.get("method"), msg.get("id")
        if msg_id is None:
            continue  # notifications need no answer
        if method == "initialize":
            reply(msg_id, {
                "protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "apollo", "version": "1.0.0"},
            })
        elif method == "tools/list":
            reply(msg_id, {"tools": [TOOL]})
        elif method == "tools/call":
            params = msg.get("params", {})
            if params.get("name") != "approve":
                reply(msg_id, error={"code": -32602, "message": "unknown tool"})
                continue
            args = params.get("arguments", {})
            result = decide(args.get("tool_name", "?"), args.get("input") or {})
            reply(msg_id, {"content": [{"type": "text", "text": json.dumps(result)}]})
        elif method == "ping":
            reply(msg_id, {})
        else:
            reply(msg_id, error={"code": -32601, "message": f"no method {method}"})


if __name__ == "__main__":
    main()
