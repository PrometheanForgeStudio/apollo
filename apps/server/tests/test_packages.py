"""The server's packages import only downwards: `assistant` and `automation` use `platform`."""

import ast
from pathlib import Path

import pytest

PACKAGES = Path(__file__).parent.parent / "packages"
MAY_USE = {"platform": set(), "assistant": {"platform"}, "automation": {"platform"}}


def modules(package: str) -> dict[str, Path]:
    root = PACKAGES / package / "src"
    return {
        ".".join(f.relative_to(root).with_suffix("").parts).removesuffix(".__init__"): f
        for f in root.rglob("*.py")
    }


def imports(file: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(file.read_text("utf-8"))):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found |= {node.module} | {f"{node.module}.{a.name}" for a in node.names}
    return found


OWNER = {module: package for package in MAY_USE for module in modules(package)}


@pytest.mark.parametrize("package", MAY_USE)
def test_a_package_imports_only_what_is_below_it(package: str) -> None:
    allowed = {package, *MAY_USE[package]}
    wrong = {
        f"{module} imports {name}"
        for module, file in modules(package).items()
        for name in imports(file)
        if name in OWNER and OWNER[name] not in allowed
    }
    assert not wrong
