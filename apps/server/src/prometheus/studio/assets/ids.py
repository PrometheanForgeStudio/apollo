"""What may name an asset, a note or a market entry, and how long pipeline commands get."""

import json
import re

from hephaestus_server.ids import (
    ASSET_ID,
    PARAM,
    PARAM_LIMIT,
    PIPELINE,
    STAGE,
    VERSION,
    check,
)

__all__ = [
    "ASSET_ID",
    "BUILD",
    "MARKET_ID",
    "NOTE",
    "PARAM",
    "PARAM_LIMIT",
    "PIPELINE",
    "SLOW",
    "STAGE",
    "VERSION",
    "check",
    "json_arg",
]

SLOW = 1900
BUILD = 3600  # a script and its pictures
"""Seconds for a command that runs Blender."""
NOTE = re.compile(r"^n\d{1,6}$")
MARKET_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def json_arg(value: dict) -> str:
    text = json.dumps(value)
    if len(text) > 100_000:
        raise ValueError("too much")
    return text
