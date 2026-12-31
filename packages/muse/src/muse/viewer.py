"""One web page that shows a model: turn it, zoom, hide parts and pull them apart.

Everything is in the file, so it opens with no server and fetches nothing. It draws base colour and
texture with one light, and plays bone and node animations. It does not play shape keys or read
compressed (Draco, meshopt) models.
"""

from __future__ import annotations

import base64
import html
import json
import struct
from pathlib import Path

LIMIT = 64 * 1024 * 1024
UNREAD = ("KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_texture_basisu")


def page(model: Path, title: str) -> str:
    data = model.read_bytes()
    if len(data) > LIMIT:
        raise ValueError(f"a page holds a model of up to {LIMIT // 1024 // 1024} MB")
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError("the model is not a GLB file")
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    if unread := [name for name in UNREAD if name in doc.get("extensionsRequired", [])]:
        raise ValueError(f"the page cannot read {', '.join(unread)}: connect the model before it is compressed")
    script = (Path(__file__).parent / "viewer.js").read_text(encoding="utf-8")
    return (PAGE.replace("__TITLE__", html.escape(title)).replace("__SCRIPT__", script)
            .replace("__MODEL__", base64.b64encode(data).decode("ascii")))


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>__TITLE__</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
html,body{margin:0;height:100%;background:#1b1d22;color:#e8e8ea;font:14px system-ui,sans-serif}
canvas{width:100%;height:100%;display:block;touch-action:none}
#panel{position:fixed;top:12px;left:12px;max-height:80%;overflow:auto;background:#000a;padding:12px;border-radius:8px}
label{display:block;margin:4px 0}
</style></head><body>
<canvas id="view"></canvas>
<div id="panel"><strong>__TITLE__</strong>
<label>Pull apart <input id="explode" type="range" min="0" max="2" step="0.01" value="0"></label>
<div id="motion" hidden><label>Clip <select id="clip"></select></label><label><input id="play" type="checkbox" checked> Play</label></div>
<div id="parts"></div></div>
<script id="model" type="application/octet-stream">__MODEL__</script>
<script>
__SCRIPT__
</script></body></html>
"""
