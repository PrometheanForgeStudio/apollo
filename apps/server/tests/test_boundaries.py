"""The template's part of the server never imports Apollo's studio, so it can move back to the
template as packages (ADR 0013). The studio plugs in through `features/studio.py`."""

import ast
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "src" / "prometheus"


def _imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.ImportFrom) and not node.level and node.module:
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
    return found


def test_only_the_feature_imports_the_studio():
    plug = SOURCE / "features" / "studio.py"
    wrong = [
        str(path.relative_to(SOURCE))
        for path in SOURCE.rglob("*.py")
        if path != plug
        and "studio" not in path.relative_to(SOURCE).parts[:1]
        and any(f"{name}.".startswith("prometheus.studio.") for name in _imports(path))
    ]
    assert wrong == []


@pytest.mark.parametrize("package", ["engine-server", "studio-server"])
def test_the_shared_packages_know_nothing_of_apollo(package: str):
    """Each takes what it needs through its `host`, so it can move out."""
    source = SOURCE.parents[3] / "packages" / package / "src"
    files = list(source.rglob("*.py"))
    # The engine is below the studio, so never imports it either.
    above = ["prometheus.studio", *(["muse_studio"] if package == "engine-server" else [])]
    wrong = [
        str(path.relative_to(source))
        for path in files
        for name in _imports(path)
        if any(f"{name}.".startswith(f"{module}.") for module in above)
    ]
    assert files and wrong == []
