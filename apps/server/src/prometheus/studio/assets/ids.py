"""What may name an asset, a version or a stage, and how long pipeline commands get."""

import json
import re

ASSET_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
VERSION = re.compile(r"^v\d{4,}$")
STAGE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
PIPELINE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
PARAM = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")
PARAM_LIMIT = 20_000
SLOW = 1900
BUILD = 3600  # a script and its pictures
"""Seconds for a command that runs Blender."""
NOTE = re.compile(r"^n\d{1,6}$")
MARKET_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def check(pattern: re.Pattern[str], value: str, what: str) -> str:
    # Also keeps a value from being read as an option: none of these may start with "-".
    if not pattern.fullmatch(value):
        raise ValueError(f"Bad {what}: {value[:80]!r}")
    return value


def json_arg(value: dict) -> str:
    text = json.dumps(value)
    if len(text) > 100_000:
        raise ValueError("too much")
    return text
