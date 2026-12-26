"""The HTTP API of a public Gradio Space on Hugging Face, with the standard library.

Upload a file, join the queue for an endpoint, wait on the event stream, download what it made.
Requests are anonymous, against the Space's small public quota, unless the person gave Apollo a
token for this (APOLLO_HF_TOKEN). The token Hugging Face's own tools keep is never read.
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Callable

USER_AGENT = "apollo-pipeline"
MAX_BYTES = 300 * 1024 * 1024
MAX_EVENTS_BYTES = 5 * 1024 * 1024
_HOST = re.compile(r"[a-z0-9-]+\.hf\.space")


class GradioError(RuntimeError):
    pass


def _check(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    if (parts.scheme != "https" or parts.username or parts.password or "\\" in url
            or not _HOST.fullmatch(parts.hostname or "")):
        raise GradioError(f"refused URL, not https on a Hugging Face Space: {url[:200]}")
    return url


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http(url: str, data: bytes | None = None, headers: dict | None = None, timeout: float = 60):
    """An open response. Tests replace this."""
    request = urllib.request.Request(_check(url), data=data,
                                     headers={"User-Agent": USER_AGENT, **(headers or {})})
    token = os.environ.get("APOLLO_HF_TOKEN", "").strip()
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    try:
        return urllib.request.build_opener(_CheckedRedirects).open(request, timeout=timeout)
    except urllib.error.HTTPError as e:
        said = e.read(500).decode("utf-8", "replace")
        raise GradioError(f"the Space answered HTTP {e.code}: {said[:300]}") from None
    except urllib.error.URLError as e:
        raise GradioError(f"the Space cannot be reached: {e.reason}") from None


class Space:
    def __init__(self, name: str, open_url: Callable = http):
        """`name` is the subdomain: <name>.hf.space."""
        self.base = f"https://{name}.hf.space/gradio_api"
        self.open = open_url
        self.functions: dict | None = None
        self.session = uuid.uuid4().hex[:11]   # one for all calls: some endpoints write to its folder

    def upload(self, path: Path) -> dict:
        """Send one file. Returns the value an endpoint takes for it."""
        boundary = uuid.uuid4().hex
        kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="input{path.suffix}"\r\n'
                f"Content-Type: {kind}\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        with self.open(f"{self.base}/upload", body,
                       {"Content-Type": f"multipart/form-data; boundary={boundary}"}) as response:
            paths = json.loads(response.read(MAX_EVENTS_BYTES))
        return {"path": paths[0], "meta": {"_type": "gradio.FileData"}}

    def _json(self, url: str, data: dict | None = None) -> dict:
        body = None if data is None else json.dumps(data).encode()
        with self.open(url, body, {"Content-Type": "application/json"} if body else None) as response:
            return json.loads(response.read(MAX_EVENTS_BYTES))

    def _number(self, endpoint: str) -> int:
        """The Space's number for an endpoint, from its own description of itself."""
        if self.functions is None:
            dependencies = self._json(self.base.removesuffix("/gradio_api") + "/config").get("dependencies") or []
            self.functions = {d.get("api_name"): d.get("id", i) for i, d in enumerate(dependencies)}
        if endpoint not in self.functions:
            raise GradioError(f"the Space has no {endpoint} any more: it has changed")
        return self.functions[endpoint]

    def call(self, endpoint: str, data: list, timeout: float = 600, cancelled: Callable[[], bool] = lambda: False) -> list:
        """Run one endpoint and wait for its outputs, through the Space's queue.

        `data` has one value per input of the endpoint, with None where the Space keeps state.
        """
        event = self._json(f"{self.base}/queue/join", {"data": data, "fn_index": self._number(endpoint),
                                                       "session_hash": self.session}).get("event_id")
        if not event:
            raise GradioError("the Space did not accept the request")
        deadline, seen = time.monotonic() + timeout, 0
        # The stream sends a heartbeat every few seconds, so a long wait still comes back to us.
        with self.open(f"{self.base}/queue/data?session_hash={self.session}", timeout=90) as stream:
            for raw in stream:
                if cancelled():
                    raise GradioError("cancelled while waiting for the Space")
                seen += len(raw)
                if time.monotonic() > deadline or seen > MAX_EVENTS_BYTES:
                    break
                if not raw.startswith(b"data:"):
                    continue
                said = json.loads(raw[5:])
                if said.get("msg") == "unexpected_error":
                    raise GradioError(f"the Space failed: {str(said.get('message'))[:300]}")
                if said.get("msg") != "process_completed" or said.get("event_id") != event:
                    continue
                output = said.get("output") or {}
                if not said.get("success"):
                    detail = str(output.get("error") or "")[:300]
                    hint = (" A token saved on the Models & tools page has a larger quota."
                            if "quota" in detail.lower() or "limit" in detail.lower() else "")
                    raise GradioError("the Space failed. Its free quota may be used up, or the input "
                                      "was refused" + (f": {detail}" if detail else "") + hint)
                return output.get("data") or []
        raise GradioError("the Space did not finish in time")

    def download(self, result: dict, out: Path) -> Path:
        """One returned file, from this Space only."""
        url = result.get("url") if isinstance(result, dict) else None
        if not url or urllib.parse.urlsplit(url).hostname != urllib.parse.urlsplit(self.base).hostname:
            raise GradioError("the Space returned no file of its own")
        with self.open(url, timeout=300) as response:
            data = response.read(MAX_BYTES + 1)
        if not data or len(data) > MAX_BYTES:
            raise GradioError("the Space returned an empty or oversized file")
        out.write_bytes(data)
        return out
