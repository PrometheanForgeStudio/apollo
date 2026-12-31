"""What may name an asset, a version, a stage or a parameter."""

import re

ASSET_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
VERSION = re.compile(r"^v\d{4,}$")
STAGE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
PIPELINE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
PARAM = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")
PARAM_LIMIT = 20_000


def check(pattern: re.Pattern[str], value: str, what: str) -> str:
    # Also keeps a value from being read as an option: none of these may start with "-".
    if not pattern.fullmatch(value):
        raise ValueError(f"Bad {what}: {value[:80]!r}")
    return value
