"""Each project is a package, and imports only point down (ADR 0013):
`hephaestus` (engine) <- `muse` (shared by the creative apps) <- `apollo_games`.

A module named in a string counts too, since `import_module` takes one. Nothing in the packages
imports `tools`, the way in, which is above them all."""

import ast
import re
import unittest
from pathlib import Path

PACKAGES = Path(__file__).resolve().parents[3]
RANK = {"hephaestus": 0, "muse": 1, "apollo_games": 2, "tools": 3}
# Broken before the split: there is no such module. Unreal C++ tests in a running game need it.
KNOWN = {"apollo/src/apollo_games/test/unreal.py -> tools.unreal.runner"}
_MODULE = re.compile(r"(hephaestus|muse|apollo_games)(\.[a-z_][a-z0-9_]*)+")


def named(path: Path) -> set[str]:
    """The modules of the projects a file imports or names."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.ImportFrom) and not node.level and node.module:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and _MODULE.fullmatch(node.value):
            found.add(node.value)
    return {module for module in found if module.split(".")[0] in RANK}


class ProjectBoundaries(unittest.TestCase):
    def test_imports_point_down(self):
        upward, seen = [], 0
        for own in ("apollo_games",):  # the engine and muse have their own repositories
            for path in sorted((PACKAGES / own.removesuffix("_games") / "src").rglob("*.py")):
                seen += 1
                upward += [f"{path.relative_to(PACKAGES).as_posix()} -> {module}" for module in sorted(named(path))
                           if RANK[module.split(".")[0]] > RANK[own]]
        self.assertGreater(seen, 20, "the packages were not found")
        self.assertEqual([], sorted(set(upward) - KNOWN))


if __name__ == "__main__":
    unittest.main()
