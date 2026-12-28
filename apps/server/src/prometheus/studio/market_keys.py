"""The person's Sketchfab, Poly Pizza and Hugging Face keys, sealed in
`<data dir>/studio/market-keys`.

They reach the pipeline as environment variables and are never sent back to a browser or an agent.
A key saved here wins over one already in the server's environment.
"""

import json
import os
from pathlib import Path

from prometheus.crypto import SecretBox, SecretError

VARIABLES = {
    "sketchfab": "SKETCHFAB_API_TOKEN",
    "polypizza": "POLYPIZZA_API_KEY",
    "huggingface": "APOLLO_HF_TOKEN",  # its own name, so that a token in HF_TOKEN is not used
}
"""The names the pipeline reads."""
MARKETS = ("sketchfab", "polypizza", "fab")
"""The ones that are searched for models. Fab takes no key."""


def _file(data_dir: Path) -> Path:
    return data_dir.resolve() / "studio" / "market-keys"


def _saved(data_dir: Path) -> dict[str, str]:
    try:
        sealed = _file(data_dir).read_text("ascii")
        return json.loads(SecretBox(data_dir.resolve()).decrypt(sealed))
    except (OSError, ValueError, SecretError):
        return {}  # none yet, or unreadable: enter them again


def env(data_dir: Path) -> dict[str, str]:
    saved = _saved(data_dir)
    return {VARIABLES[source]: key for source, key in saved.items() if source in VARIABLES}


def state(data_dir: Path) -> list[dict]:
    """Which services have a key, and from where. Never the key."""
    saved = _saved(data_dir)
    return [
        {
            "source": source,
            "variable": variable,
            "key": "apollo"
            if saved.get(source)
            else "environment"
            if os.environ.get(variable)
            else None,
        }
        for source, variable in VARIABLES.items()
    ]


def save(data_dir: Path, source: str, key: str) -> None:
    """Keep the key, or forget it when empty."""
    if source not in VARIABLES:
        raise ValueError(f"source is one of {', '.join(VARIABLES)}")
    key = key.strip()
    if not all(32 < ord(c) < 127 for c in key):
        raise ValueError("A key is plain characters without spaces")
    saved = _saved(data_dir)
    saved.pop(source, None)
    if key:
        saved[source] = key
    path = _file(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".tmp")
    partial.write_text(SecretBox(data_dir.resolve()).encrypt(json.dumps(saved)), "ascii")
    partial.replace(path)
