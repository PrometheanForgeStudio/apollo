"""The few routes of a ComfyUI server Apollo uses. Loopback only; nothing goes through a proxy."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Callable

DEFAULT_URL = "http://127.0.0.1:8188"
_LOOPBACK = ("127.0.0.1", "localhost", "::1")
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
FILE_LIMIT = 200_000_000


def address() -> str:
    """Where ComfyUI listens: `APOLLO_COMFY_URL` for another port, on this computer only."""
    url = os.environ.get("APOLLO_COMFY_URL", DEFAULT_URL).rstrip("/")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "http" or parsed.hostname not in _LOOPBACK:
        raise RuntimeError("APOLLO_COMFY_URL must be an http address on this computer (127.0.0.1)")
    return url


def _open(path: str, data: bytes | None = None, content_type: str = "application/json",
          timeout_s: float = 30) -> bytes:
    # ComfyUI serves every route under /api and calls the bare ones deprecated.
    request = urllib.request.Request(f"{address()}/api{path}", data=data,
                                     headers={"Content-Type": content_type} if data else {})
    try:
        with _OPENER.open(request, timeout=timeout_s) as response:
            body = response.read(FILE_LIMIT + 1)
    except urllib.error.HTTPError as e:
        with e:
            said = e.read(4000).decode(errors="replace")
        raise RuntimeError(f"ComfyUI refused {path.partition('?')[0]} ({e.code}): {_reason(said)}") from e
    except OSError as e:
        raise RuntimeError(f"ComfyUI did not answer at {address()}: {e}") from e
    if len(body) > FILE_LIMIT:
        raise RuntimeError("ComfyUI sent a file that is too large")
    return body


def _reason(said: str) -> str:
    """What is wrong with a workflow, from ComfyUI's error answer."""
    try:
        data = json.loads(said)
        found = [str(data["error"].get("message", ""))]
        for nid, node in (data.get("node_errors") or {}).items():
            found += [f"node {nid} ({node.get('class_type')}): {e.get('message')} {e.get('details', '')}".strip()
                      for e in node.get("errors", [])]
        return "; ".join(f for f in found if f)
    except (ValueError, KeyError, TypeError, AttributeError):
        return said[:500]


def get(path: str, timeout_s: float = 30) -> dict:
    return json.loads(_open(path, timeout_s=timeout_s) or b"{}")


def node_info(name: str) -> dict | None:
    """What ComfyUI says of a node class, or None when it has none of that name."""
    return get(f"/object_info/{urllib.parse.quote(name, safe='')}").get(name)


def upload(picture: Path) -> str:
    """Put a picture in ComfyUI's input folder; returns the name a LoadImage input takes."""
    boundary = uuid.uuid4().hex
    name = f"apollo-{uuid.uuid4().hex[:12]}{picture.suffix.lower()}"
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n").encode()
    body += picture.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    said = json.loads(_open("/upload/image", body, f"multipart/form-data; boundary={boundary}"))
    return f"{said['subfolder']}/{said['name']}" if said.get("subfolder") else said["name"]


def queue(workflow: dict) -> str:
    said = json.loads(_open("/prompt", json.dumps({"prompt": workflow}).encode()))
    if said.get("node_errors"):
        raise RuntimeError(f"ComfyUI would run only part of the workflow: {said['node_errors']}")
    return str(uuid.UUID(said["prompt_id"]))


def _cancel(prompt_id: str) -> None:
    """Take this run off the queue, or stop it. Others' runs are left alone."""
    for path, body in (("/queue", {"delete": [prompt_id]}), ("/interrupt", {"prompt_id": prompt_id})):
        try:
            _open(path, json.dumps(body).encode(), timeout_s=5)
        except RuntimeError:
            pass


def wait(prompt_id: str, timeout_s: float, cancelled: Callable[[], bool], pause_s: float = 1.0) -> dict:
    """The history entry of a finished run. Raises RuntimeError when it failed or took too long."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if cancelled():
            _cancel(prompt_id)
            raise RuntimeError("cancelled")
        entry = get(f"/history/{prompt_id}").get(prompt_id)
        if entry:
            status = entry.get("status") or {}
            if status.get("status_str") == "error":
                why = [f"{m[1].get('node_type')}: {m[1].get('exception_message')}"
                       for m in status.get("messages", []) if m[0] == "execution_error"]
                raise RuntimeError("ComfyUI failed: " + ("; ".join(why) or "see its own log"))
            return entry
        time.sleep(pause_s)
    _cancel(prompt_id)
    raise RuntimeError(f"ComfyUI did not finish within {timeout_s:.0f} seconds")


def view(file: dict) -> bytes:
    query = {"filename": file["filename"], "subfolder": file.get("subfolder", ""),
             "type": file.get("type", "output")}
    return _open("/view?" + urllib.parse.urlencode(query), timeout_s=120)
