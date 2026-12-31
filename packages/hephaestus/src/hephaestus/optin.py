"""Models that are off until the person using this machine approves their licence.

For models whose licence does not cover every use: territory limits, non-commercial weights, a
revenue cap. Apollo cannot check where somebody is or what they will do with the output, so it
shows the warning, records who approved it from where, and keeps every output marked. The warning
never stops an approval (owner, 2026-12-26).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from hephaestus import profile

EU = ("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE").split()


class OptIn:
    def __init__(self, id: str, name: str, excluded: tuple[str, ...], terms: str, licence_url: str):
        """`excluded`: countries the licence does not cover; approving from one is warned about."""
        self.id, self.name, self.excluded, self.terms, self.licence_url = id, name, excluded, terms, licence_url


HUNYUAN3D = OptIn(
    "hunyuan3d", "Hunyuan3D", (*EU, "GB", "KR"),
    "Tencent's Hunyuan3D licence does not apply in the European Union, the United Kingdom or South Korea. "
    "The models, and everything made with them, may not be used or distributed there, so nothing made with "
    "them may ship in a game sold there. You also agree to Tencent's acceptable use policy, and need their "
    "permission if your products had over 1 million monthly users when the model was released. WARNING: if "
    "you are in one of those places, or sell there, the licence does not cover you, and approving means you "
    "take that on yourself.",
    "https://huggingface.co/tencent/Hunyuan3D-2/blob/main/LICENSE")

# No excluded countries: the limit is on the business, which the agreement states.
SF3D = OptIn(
    "sf3d", "Stable Fast 3D", (),
    "Stability AI's Community License is free only if your organisation makes under US$1M a year; above that "
    "you need a licence from Stability. Commercial users must register with Stability, show \"Powered by "
    "Stability AI\", and follow its acceptable use policy. The weights are gated: also accept them on Hugging "
    "Face and run `hf auth login`.",
    "https://huggingface.co/stabilityai/stable-fast-3d/blob/main/LICENSE.md")

QWEN_IMAGE = OptIn(
    "qwen-image", "Qwen-Image", (),
    "WARNING: Qwen-Image 2.1 is under the Qwen Research License, which does not cover commercial use of the "
    "model. image-to-3dlab reports that Qwen confirmed the pictures are yours; Apollo has not verified that. "
    "Say \"Built with Qwen\" where you use it. Read the licence; approving means you take that on yourself.",
    "https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE")

UNIMATE = OptIn(
    "unimate", "UniMate", (),
    "WARNING: UniMate's checkpoints are licensed CC BY-NC 4.0, for non-commercial use only. Motions made with "
    "them should not ship in a game or anything else you sell. The code is MIT. Read the licence; approving "
    "means you take that on yourself.",
    "https://huggingface.co/Linzhan/UniMate")

DIRECT3D_TEXTURE = OptIn(
    "direct3d-texture", "Direct3D-V3 painting", (),
    "WARNING: Direct3D-V3 paints its colour with NVIDIA's nvdiffrast, which is licensed for non-commercial use "
    "only (research or evaluation). Colour painted this way should not ship in a game or anything else you "
    "sell. The geometry does not use it. Read the licence; approving means you take that on yourself.",
    "https://github.com/NVlabs/nvdiffrast/blob/main/LICENSE.txt")

VECSHAPE = OptIn(
    "direct3d-vecshape", "VecShape", (*EU, "GB", "KR"),
    "Parts of VecShape come from Tencent's FlashVDM, whose licence does not apply in the European Union, the "
    "United Kingdom or South Korea. It, and everything made with it, may not be used or distributed there, so "
    "nothing made with it may ship in a game sold there. You also agree to Tencent's acceptable use policy, may "
    "not use its outputs to improve another AI model, and need Tencent's permission if your products had over "
    "1 million monthly users when it was released. WARNING: if you are in one of those places, or sell there, "
    "the licence does not cover you, and approving means you take that on yourself.",
    "https://github.com/DreamTechAI/VecShape/blob/main/NOTICE")

DIRECT3D_QWEN = OptIn(
    "direct3d-qwen", "Qwen-Image 2.1 Turbo", (),
    "WARNING: Qwen-Image 2.1 Turbo is under the Qwen Research License, which allows non-commercial research "
    "and evaluation only; commercial use needs a licence from Qwen. Do not ship what is made from its normal "
    "maps in a game you sell without one. Say \"Built with Qwen\" where you use it. Read the licence; "
    "approving means you take that on yourself.",
    "https://huggingface.co/Qwen/Qwen-Image-2.1-Turbo/blob/main/LICENSE")

OPT_INS = {o.id: o for o in (HUNYUAN3D, SF3D, QWEN_IMAGE, UNIMATE, DIRECT3D_TEXTURE, VECSHAPE, DIRECT3D_QWEN)}


def path() -> Path:
    override = profile.env("OPTINS")
    return Path(override).expanduser() if override else profile.home() / "opt-ins.json"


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
    return record if isinstance(record, dict) and record.get("country") else None


def accept(optin_id: str, country: str, optin: OptIn | None = None) -> dict:
    """Record an approval. `optin` describes a model that is not one of OPT_INS."""
    optin = optin or OPT_INS[optin_id]
    code = country.strip().upper()
    code = {"UK": "GB", "EL": "GR"}.get(code, code)
    if len(code) != 2 or not code.isascii() or not code.isalpha() or code == "EU":
        raise ValueError("give the two-letter code of the country you are in, such as US or BR")
    record = {"country": code, "outside_licence": code in optin.excluded, "accepted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "licence": optin.licence_url}
    _write({**_read(), optin_id: record})
    return record


def revoke(optin_id: str) -> None:
    data = _read()
    if data.pop(optin_id, None) is not None:
        _write(data)
