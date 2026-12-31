"""Models that live in the Hugging Face cache: their row and how they are downloaded."""

from __future__ import annotations

from pathlib import Path

from hephaestus.components.model import Component, Recipe
from muse.lib.ai_defaults import hf_hub_cache, mlx_venv_python


def _snapshot(repo: str, revision: str) -> Path:
    return hf_hub_cache() / ("models--" + repo.replace("/", "--")) / "snapshots" / revision


def row(cid: str, name: str, purpose: str, repo: str, revision: str, size: float, licence: str, probe: str,
        needs: tuple[str, ...] = ()) -> Component:
    folder = _snapshot(repo, revision)
    here = (folder / probe).is_file()
    return Component(cid, name, "model", purpose, licence, f"https://huggingface.co/{repo}", size, here,
                     str(folder), None, ["python-packages", *needs], "" if here else "weights not downloaded",
                     installable=True,
                     hint="Kept in the Hugging Face cache, which other programs share: remove it there.")


def download(repo: str, revision: str, patterns: list[str] | None) -> Recipe:
    def command(c: Component) -> list[str]:
        code = ("import sys; from huggingface_hub import snapshot_download; "
                f"print(snapshot_download({repo!r}, revision={revision!r}, allow_patterns={patterns!r}))")
        return [mlx_venv_python(), "-u", "-c", code]

    def env(env: dict, location_of) -> None:
        env.pop("HF_HUB_OFFLINE", None)
        env.pop("HF_HOME", None)          # the cache the providers read

    return Recipe(command, env=env)
