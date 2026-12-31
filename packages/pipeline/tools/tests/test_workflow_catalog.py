"""One node type, one module: adding a node is a new file and its line in the catalog."""

import unittest
from importlib import import_module
from pathlib import Path

from hephaestus import workflow
from muse.workflow import catalog
from apollo_games.workflow import game_catalog

_MODULES = (*catalog._MODULES, *game_catalog._MODULES)


class CatalogTest(unittest.TestCase):
    def test_every_module_is_listed_once(self):
        root = Path(catalog.__file__).parent
        games = Path(game_catalog.__file__).parent / "catalog"
        found = {".".join(p.relative_to(base).with_suffix("").parts) for base in (root, games)
                 for p in base.glob("*/*.py") if p.name != "__init__.py"}
        self.assertEqual(sorted(found), sorted(_MODULES))

    def test_a_module_is_named_after_its_node(self):
        for module in _MODULES:
            owner = game_catalog.__package__ + ".catalog" if module in game_catalog._MODULES else catalog.__name__
            kind = import_module(f"{owner}.{module}").TYPE
            self.assertEqual(module, kind.replace("-", "_"))
        self.assertEqual(len(catalog.NODE_TYPES) + len(game_catalog.NODE_TYPES), len(_MODULES))

    def test_the_compiler_names_no_node(self):
        """What sets a node apart is said in its own module (`NodeType`'s flags and hooks)."""
        root = Path(workflow.__file__).parent
        names = [n for n in workflow.NODE_TYPES if n != workflow.ENGINE_EXPORT]
        for path in (root / "compiler.py", root / "schema.py", root / "editor.py", root / "packs.py"):
            text = path.read_text("utf-8")
            self.assertEqual([n for n in names if f'"{n}"' in text], [], path.name)


if __name__ == "__main__":
    unittest.main()
