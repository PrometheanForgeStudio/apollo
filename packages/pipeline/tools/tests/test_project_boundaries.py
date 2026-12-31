"""Which future project each module belongs to, and that imports only point down (ADR 0013):
`hephaestus` (engine) <- `muse` (shared by the creative apps) <- Apollo (games).

The imports that break this today are listed in `snapshots/boundaries.txt`. A new one fails, and so
does a listed one that is gone: the list only gets shorter. After fixing some, run
`UPDATE_SNAPSHOTS=1 python3 -m unittest tools.tests.test_project_boundaries`.
"""

import ast
import os
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
LISTED = Path(__file__).with_name("snapshots") / "boundaries.txt"
RANK = {"engine": 0, "muse": 1, "games": 2}

# Module prefixes; the longest one wins, and what neither list names is `muse`.
ENGINE = ("tools.lib", "tools.core.addons", "tools.core.agent_answer", "tools.core.approvals",
          "tools.core.assets", "tools.core.components", "tools.core.comfy", "tools.core.fetch",
          "tools.core.gpu", "tools.core.gradio", "tools.core.hardware", "tools.core.licensing",
          "tools.core.listfiles", "tools.core.locate", "tools.core.nodes", "tools.core.optin", "tools.core.pipeline",
          "tools.core.plugins", "tools.core.procs", "tools.core.profile", "tools.core.progress", "tools.core.providers",
          "tools.core.rerun", "tools.core.sandbox", "tools.core.stage_cache", "tools.core.storage",
          "tools.core.system_packages", "tools.core.trust", "tools.core.values", "tools.core.workflow")
# The engine's prefixes cover packages that also hold concrete models and nodes: those are not engine.
NOT_ENGINE = ("tools.core.pipelines", "tools.core.providers.", "tools.core.components.",
              "tools.core.workflow.catalog",
              "tools.core.workflow.versions", "tools.core.workflow.writing")
ENGINE_AGAIN = ("tools.core.providers.contract", "tools.core.providers.assessment",
                "tools.core.providers.registry", "tools.core.components.python_env",
                "tools.core.components.model")
GAMES = ("tools.core.apollo_profile", "tools.core.engines", "tools.core.game_templates", "tools.core.guided_templates",
         "tools.core.roblox", "tools.core.unreal_check", "tools.core.providers.godot",
         "tools.core.pipelines.steps.engine_verdicts",
         "tools.core.workflow.catalog.godot", "tools.core.workflow.catalog.engine",
         "tools.core.workflow.game_catalog", "tools.core.cli.asset.game",
         "tools.core.ai_scripts.roblox",
         "tools.manifest", "tools.test", "tools.validate")  # tooling for the game repository
# These list what there is, or hand on what others define, so they import from every project until each model registers itself.
LISTS = ("tools.core.workflow.catalog", "tools.core.components.installer",
         "tools.core.pipelines.registry", "tools.core.cli", "tools.lib.cli")


def _under(module: str, prefixes) -> int:
    return max((len(p) for p in prefixes
                if module == p.rstrip(".") and not p.endswith(".") or module.startswith(p.rstrip(".") + ".")),
               default=0)


def project(module: str) -> str:
    if _under(module, GAMES):
        return "games"
    engine = max(_under(module, ENGINE), _under(module, ENGINE_AGAIN))
    if engine and engine > _under(module, NOT_ENGINE):
        return "engine"
    return "muse"


def _exists(parts: list[str]) -> bool:
    """Whether `parts` names a module or package, matching case: macOS would take `Registry` for
    `registry.py`."""
    folder = PACKAGE
    for part in parts[1:-1]:
        folder = folder / part
    if len(parts) == 1:
        return True
    return folder.is_dir() and any(n in (parts[-1], f"{parts[-1]}.py") for n in os.listdir(folder))


def imports(path: Path, module: str) -> set[str]:
    """The `tools` modules a file imports, anywhere in it."""
    package = module.split(".") if path.name == "__init__.py" else module.split(".")[:-1]
    found = set()
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else []
            base = base + (node.module.split(".") if node.module else [])
            named = [[*base, alias.name] for alias in node.names]
        elif isinstance(node, ast.Import):
            named = [alias.name.split(".") for alias in node.names]
        else:
            continue
        for parts in named:
            if parts[0] != "tools":
                continue
            while len(parts) > 1 and not _exists(parts):
                parts = parts[:-1]
            found.add(".".join(parts))
    return found


def upward() -> list[str]:
    found = []
    for path in sorted(PACKAGE.rglob("*.py")):
        parts = list(path.relative_to(PACKAGE).with_suffix("").parts)
        if parts[0] == "tests":
            continue
        module = ".".join(["tools", *(parts[:-1] if parts[-1] == "__init__" else parts)])
        if module in LISTS or module.startswith("tools.core.cli.") and project(module) != "games":
            continue
        own = project(module)
        found += [f"{own} {module} -> {project(other)} {other}" for other in sorted(imports(path, module))
                  if RANK[project(other)] > RANK[own]]
    return sorted(found)


class ProjectBoundaries(unittest.TestCase):
    def test_imports_point_down(self):
        now = upward()
        if os.environ.get("UPDATE_SNAPSHOTS"):
            LISTED.write_text("".join(f"{line}\n" for line in now), encoding="utf-8")
        listed = LISTED.read_text("utf-8").splitlines()
        self.assertEqual([], sorted(set(now) - set(listed)), "new imports into a higher project")
        self.assertEqual([], sorted(set(listed) - set(now)), "fixed: take these off the list")

    def test_every_prefix_names_a_module(self):
        named = (*ENGINE, *ENGINE_AGAIN, *GAMES, *LISTS)
        self.assertEqual([], [p for p in named if not _exists(p.split("."))])


if __name__ == "__main__":
    unittest.main()
