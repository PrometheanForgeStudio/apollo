"""Templates of one agent step that reads skills a person added in the catalog. The agent step needs
a model or agent from Settings, AI, so these run from the app."""

from __future__ import annotations


def _with_skills(skills: str, asked: str, instructions: str) -> dict:
    return {
        "inputs": {"asked": {"title": asked}},
        "nodes": [{"id": "agent", "type": "agent.run",
                   "params": {"prompt": {"input": "asked"}, "skills": skills, "instructions": instructions}}],
        "edges": [],
    }


# id -> category, title, description, graph
SKILL_TEMPLATES: dict[str, tuple[str, str, str, dict]] = {
    "skill-sprite": (
        "sprite", "Sprite sheet (agent sprite forge)",
        "An agent makes the sheet. Add agent sprite forge in Settings, Catalog, and use an external agent.",
        _with_skills("generate2dsprite", "What to draw, and its movements",
                     "Write the finished sheet as a .png and its frame data as a .json file."),
    ),
    "skill-vfx": (
        "vfx", "Game effect (Effekseer)",
        "An agent writes the effect. Add the Effekseer skills in Settings, Catalog, and use an external agent.",
        _with_skills("effekseer-vfx, vfx-review", "The effect", "Say where the files are and what was checked."),
    ),
}
