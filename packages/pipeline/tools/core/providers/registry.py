"""The providers there are: the built-in ones and those plugins add."""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
from pkgutil import iter_modules

from tools.core.providers.contract import KINDS, Provider


class Registry:
    def __init__(self) -> None:
        self._providers: dict[str, Provider] = {}

    def register(self, provider: Provider) -> None:
        if provider.kind not in KINDS:
            raise ValueError(f"{provider.id}: unknown kind {provider.kind}")
        if provider.id in self._providers:
            raise ValueError(f"provider {provider.id} registered twice")
        self._providers[provider.id] = provider

    # Ids that saved plans may still name, and what replaced them.
    RENAMED = {"assetfurnace-pixal3d": "pixal3d"}

    def get(self, provider_id: str) -> Provider:
        provider_id = self.RENAMED.get(provider_id, provider_id)
        try:
            return self._providers[provider_id]
        except KeyError:
            raise KeyError(f"no provider {provider_id!r}; known: {', '.join(sorted(self._providers))}") from None

    def all(self) -> list[Provider]:
        return list(self._providers.values())

    def for_capability(self, cap_id: str) -> list[Provider]:
        return [p for p in self._providers.values() if p.capability(cap_id)]


def builtin_providers() -> list[Provider]:
    """What every module of this package names in its `PROVIDERS`, by each provider's `order`: the
    first of those that can do a capability is the one a stage gets when it names none."""
    found = []
    for module in sorted(iter_modules([str(Path(__file__).parent)]), key=lambda m: m.name):
        found += [cls() for cls in getattr(import_module(f"{__package__}.{module.name}"), "PROVIDERS", ())]
    return sorted(found, key=lambda p: p.order)


def default_registry() -> Registry:
    """Every built-in provider, and those plugins add (see docs/PLUGIN_SDK.md)."""
    from tools.core.plugins import load_plugins

    reg = Registry()
    for provider in builtin_providers():
        reg.register(provider)
    load_plugins(reg)
    return reg
