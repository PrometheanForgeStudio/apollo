"""Lets another agent answer in the chat: omp, Hermes, Claude Code, Codex and others that
speak the Agent Client Protocol (ACP). Off unless app.json names it.

Even then an admin has to add the agent as a provider. It runs on the server, as the server's
user, with its own tools, settings and sign-in: the chat's Approve and Deny cover only what
the agent itself asks permission for.
"""

from prometheus.features import AgentPreset, Feature

feature = Feature(
    agents=(
        # omp allows everything by default.
        AgentPreset("omp", "oh-my-pi (omp)", "omp --approval-mode=always-ask acp"),
        AgentPreset("hermes", "Hermes Agent", "hermes acp"),
        AgentPreset("claude-code", "Claude Code", "claude-agent-acp"),
        AgentPreset("codex", "Codex", "codex-acp"),
        AgentPreset("opencode", "OpenCode", "opencode acp"),
        AgentPreset("gemini", "Gemini CLI", "gemini --acp"),
        AgentPreset("goose", "Goose", "goose acp"),
        AgentPreset("pi", "Pi", "pi-acp"),
        AgentPreset("acp", "Other ACP agent", None),
    )
)
