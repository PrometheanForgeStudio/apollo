"""Models that are off until the person using this machine agrees to their licence.

For models whose licence covers only part of the world. Apollo cannot check where somebody is, so
it records what they declare, refuses the excluded countries, and keeps every output marked.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

EU = ("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE").split()


class OptIn:
    def __init__(self, id: str, name: str, excluded: tuple[str, ...], terms: str, licence_url: str):
        self.id, self.name, self.excluded, self.terms, self.licence_url = id, name, excluded, terms, licence_url


HUNYUAN3D = OptIn(
    "hunyuan3d", "Hunyuan3D", (*EU, "GB", "KR"),
    "Tencent's Hunyuan3D licence does not apply in the European Union, the United Kingdom or South Korea. "
    "The models, and everything made with them, may not be used or distributed there, so nothing made with "
    "them may ship in a game sold there. You also agree to Tencent's acceptable use policy, and need their "
    "permission if your products had over 1 million monthly users when the model was released.",
    "https://huggingface.co/tencent/Hunyuan3D-2/blob/main/LICENSE")

OPT_INS = {o.id: o for o in (HUNYUAN3D,)}


def path() -> Path:
    override = os.environ.get("APOLLO_OPTINS")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "opt-ins.json"


def _read() -> dict:
    try:
        data = json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}          # unreadable means nobody has agreed
    return data if isinstance(data, dict) else {}


def _write(data: dict) -> None:
    path().parent.mkdir(parents=True, exist_ok=True)
    tmp = path().with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path())


def accepted(optin_id: str) -> dict | None:
    record = _read().get(optin_id)
    ok = isinstance(record, dict) and record.get("country") not in (None, *OPT_INS[optin_id].excluded)
    return record if ok else None


def accept(optin_id: str, country: str) -> dict:
    optin = OPT_INS[optin_id]
    code = country.strip().upper()
    code = {"UK": "GB", "EL": "GR"}.get(code, code)
    if len(code) != 2 or not code.isascii() or not code.isalpha() or code == "EU":
        raise ValueError("give the two-letter code of the country you are in, such as US or BR")
    if code in optin.excluded:
        raise ValueError(f"{optin.name} is not licensed in {code}: it stays off")
    record = {"country": code, "accepted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "licence": optin.licence_url}
    _write({**_read(), optin_id: record})
    return record


def revoke(optin_id: str) -> None:
    OPT_INS[optin_id]
    data = _read()
    if data.pop(optin_id, None) is not None:
        _write(data)
