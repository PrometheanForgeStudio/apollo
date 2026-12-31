"""claude-agent-acp on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.claude_acp import install as claude_acp_setup


def claude_chat() -> Component:
    here = claude_acp_setup.installed()
    return Component("claude-agent-acp", "Claude Code in the chat (claude-agent-acp)", "tool",
                     "lets Claude Code answer in Apollo's chat, with your own Claude sign-in",
                     "Adapter Apache-2.0; Claude Agent SDK and Claude Code: Anthropic's terms, not open source",
                     "https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp", claude_acp_setup.SIZE_GB,
                     here, str(claude_acp_setup.folder()), used(claude_acp_setup.folder()) if here else None, ["node"],
                     "" if here else "not downloaded", installable=not here,
                     removable=claude_acp_setup.ours().is_file(),
                     hint=f"Needs Node.js {claude_acp_setup.NODE_MAJOR} or newer. Anthropic's terms: "
                          "https://code.claude.com/docs/en/legal-and-compliance")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1300, claude_chat),)
RECIPES = {"claude-agent-acp": Recipe(setup_module("claude_acp_setup"), lambda c, folder: claude_acp_setup.remove())}
