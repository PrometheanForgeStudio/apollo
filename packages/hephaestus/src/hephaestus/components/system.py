"""Programs of the machine: their rows, and installing them with its package manager.

A project lists its own as `TOOLS`: id -> (place on the Downloads tab, name, what for, download page, licence)."""

from __future__ import annotations

from collections.abc import Callable

from hephaestus import locate, system_packages
from hephaestus.components.model import Component, Recipe


def rows(tools: dict) -> tuple[tuple[int, Callable[[], Component]], ...]:
    return tuple((place, _row(cid, *about)) for cid, (place, *about) in tools.items())


def _row(cid: str, name: str, purpose: str, url: str, licence: str) -> Callable[[], Component]:
    def row() -> Component:
        found = locate.find(cid, env_var=f"APOLLO_{cid.upper()}")
        argv = None if found else system_packages.command(cid)
        return Component(cid, name, "tool", purpose, licence, url, installed=bool(found), location=found or "",
                         missing="" if found else "not found on this machine", installable=argv is not None,
                         hint="" if found or argv else system_packages.why_not(cid),
                         command=" ".join(argv or []))
    return row


def _package_manager(c: Component) -> list[str]:
    if c.id in system_packages.PACKAGES:
        argv = system_packages.command(c.id)
        if argv:
            return argv
    raise RuntimeError(f"Apollo does not install {c.name}: {c.hint or c.source}")


# The recipe of every component without one of its own.
SYSTEM = Recipe(_package_manager)
