"""A model in AR on a phone: a QR code to a page this computer serves on the local network.

The app's own server is not opened up. This is a second, separate server, started when a person
asks for a link: it binds the local network, serves only one version's page and its AR files,
read only, under a random token, and closes after 15 minutes or when stopped.

Ported from studio/phoneshare.py of blender-kiln (MIT, see the pipeline's tools/kiln/LICENSE).
"""

import html
import os
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

from muse_studio.host import host

MINUTES = 15
TYPES = {"usdz": "model/vnd.usdz+zip", "glb": "model/gltf-binary"}
BIND = "APOLLO_PHONE_BIND"
"""The address to listen on. The default is every interface; tests use 127.0.0.1."""


def lan_ip() -> str | None:
    """This computer's address on the local network (no packet is sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))
            address = probe.getsockname()[0]
        except OSError:
            return None
    return None if address.startswith("127.") else address


class PhoneShare:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None
        self._timer: threading.Timer | None = None
        self._links: dict[str, dict] = {}

    def link(self, name: str, files: dict[str, Path], finishes: list[dict] | None = None) -> dict:
        """Serve these files of one model, and of each of its finishes ({"name", "files"}).
        Returns {"url", "expires", "ios", "android"}."""
        bind = os.environ.get(BIND) or "0.0.0.0"
        address = lan_ip() if bind == "0.0.0.0" else bind
        if not address:
            raise ValueError("This computer is on no local network, so a phone cannot reach it")
        files = {kind: path for kind, path in files.items() if kind in TYPES and path.is_file()}
        if not files:
            raise ValueError("There is no AR file to show")
        offered = [
            {
                "name": f["name"],
                "files": {k: p for k, p in f["files"].items() if k in TYPES and p.is_file()},
            }
            for f in finishes or []
        ]
        offered = [f for f in offered if f["files"]] if len(offered) > 1 else []
        token = secrets.token_urlsafe(16)
        until = time.time() + MINUTES * 60
        with self._lock:
            if self._server is None:
                self._server = ThreadingHTTPServer((bind, 0), _handler(self))
                threading.Thread(target=self._server.serve_forever, daemon=True).start()
            # One link at a time: the last one shown is the one that works.
            link = {"name": name, "files": files, "until": until, "finishes": offered}
            self._links = {token: link}
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(MINUTES * 60, self.stop)
            self._timer.daemon = True
            self._timer.start()
            url = f"http://{address}:{self._server.server_address[1]}/ar/{token}/"
        return {"url": url, "expires": until, "ios": "usdz" in files, "android": "glb" in files}

    def stop(self) -> None:
        """Forget the link and close the port."""
        with self._lock:
            server, self._server = self._server, None
            self._links = {}
            if self._timer:
                self._timer.cancel()
                self._timer = None
        if server:
            server.shutdown()
            server.server_close()

    def get(self, token: str) -> dict | None:
        with self._lock:
            found = self._links.get(token)
        return found if found and found["until"] > time.time() else None


def _intent(link: dict, base: str, file: str) -> str:
    """The address that opens a GLB in Android's Scene Viewer."""
    return html.escape(
        f"intent://arvr.google.com/scene-viewer/1.0?file={quote(base + file, safe='')}"
        f"&mode=ar_preferred&title={quote(link['name'])}#Intent;scheme=https;"
        "package=com.google.android.googlequicksearchbox;action=android.intent.action.VIEW;"
        f"S.browser_fallback_url={quote(base, safe='')};end;"
    )


def _page(link: dict, base: str) -> str:
    name = html.escape(link["name"])
    ios = android = ""
    if "usdz" in link["files"]:
        # Quick Look wants the link to hold an image.
        icon = "data:image/svg+xml," + quote('<svg xmlns="http://www.w3.org/2000/svg"/>')
        ios = '<a class="b ios" data-kind="usdz" rel="ar" href="model.usdz">'
        ios += f'<img src="{icon}" alt="">'
        ios += "View in AR: iPhone, iPad</a>"
    if "glb" in link["files"]:
        android = f'<a class="b android" data-kind="glb" href="{_intent(link, base, "model.glb")}">'
        android += "View in AR: Android</a>"
    picker = ""
    if link["finishes"]:
        buttons = []
        for n, finish in enumerate(link["finishes"]):
            targets = ""
            if "usdz" in finish["files"]:
                targets += f' data-usdz="model-{n}.usdz"'
            if "glb" in finish["files"]:
                targets += f' data-glb="{_intent(link, base, f"model-{n}.glb")}"'
            buttons.append(f'<button type="button"{targets}>{html.escape(finish["name"])}</button>')
        picker = f'<div class="f" role="group" aria-label="Finish">{"".join(buttons)}</div>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{name} in AR</title>
<style>
body{{margin:0;min-height:100vh;display:flex;flex-direction:column;justify-content:center;gap:14px;
padding:28px 22px;box-sizing:border-box;background:#0b0d11;color:#e6ebf2;
font:16px/1.45 -apple-system,system-ui,sans-serif}}
h1{{margin:0;font-size:24px}} p{{margin:0;color:#a3adbe}}
.b{{display:flex;align-items:center;justify-content:center;min-height:52px;border-radius:12px;
background:#e6ebf2;color:#0b0d11;font-weight:600;text-decoration:none}} .b img{{width:0;height:0}}
.f{{display:flex;flex-wrap:wrap;gap:8px}}
.f button{{min-height:44px;padding:0 14px;border-radius:10px;border:1px solid #39404d;
background:none;color:inherit;font:inherit}}
.f button[aria-pressed=true]{{border-color:#e6ebf2;background:#232936}}
</style></head><body>
<h1>{name}</h1><p>Open it in your room, on this phone.</p>{picker}{ios}{android}
<p>Shared from {host().name} on your computer, on this network only. <span id="left"></span></p>
<script>
var ua = navigator.userAgent;
var apple = /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
var other = apple ? '.android' : /Android/.test(ua) ? '.ios' : null;
if (other) document.querySelectorAll(other).forEach(function (e) {{ e.remove(); }});
var picks = document.querySelectorAll('.f button');
picks.forEach(function (b) {{
  b.addEventListener('click', function () {{
    picks.forEach(function (o) {{ o.setAttribute('aria-pressed', o === b); }});
    document.querySelectorAll('[data-kind]').forEach(function (a) {{
      var to = b.getAttribute('data-' + a.dataset.kind);
      if (to) a.setAttribute('href', to);
    }});
  }});
}});
var until = {int(link["until"] * 1000)};
(function tick() {{
  var s = Math.max(0, Math.round((until - Date.now()) / 1000));
  document.getElementById('left').textContent = s
    ? 'This link works for ' + Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2) + ' more.'
    : 'This link has expired: ask for a new one.';
  if (s) setTimeout(tick, 1000);
}})();
</script>
</body></html>"""


def _handler(share: PhoneShare) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        timeout = 60

        def log_message(self, format: str, *args: object) -> None:
            pass  # the address holds the token

        def do_HEAD(self) -> None:
            self.do_GET()

        def do_GET(self) -> None:
            parts = self.path.split("?")[0].strip("/").split("/")
            link = share.get(parts[1]) if len(parts) >= 2 and parts[0] == "ar" else None
            if not link:
                return self._send(404, b"Not found. The link may have expired.", "text/plain")
            if len(parts) == 2:
                host, port = self.server.server_address[:2]
                if host == "0.0.0.0":
                    host = lan_ip() or host
                page = _page(link, f"http://{host}:{port}/ar/{parts[1]}/")
                return self._send(200, page.encode(), "text/html; charset=utf-8")
            served = {f"model.{k}": (k, p) for k, p in link["files"].items()}
            for n, finish in enumerate(link["finishes"]):
                served |= {f"model-{n}.{k}": (k, p) for k, p in finish["files"].items()}
            if len(parts) != 3 or parts[2] not in served:
                return self._send(404, b"Not found.", "text/plain")
            kind, path = served[parts[2]]
            data = path.read_bytes()
            extra = {"Accept-Ranges": "bytes"}
            wanted = self.headers.get("Range", "")
            if not wanted.startswith("bytes="):  # Quick Look asks for ranges
                return self._send(200, data, TYPES[kind], extra)
            first, _, last = wanted[6:].split(",")[0].partition("-")
            try:
                start = int(first) if first else max(0, len(data) - int(last))
                end = min(int(last), len(data) - 1) if first and last else len(data) - 1
                if start > end or start >= len(data):
                    raise ValueError
            except ValueError:
                extra = {"Content-Range": f"bytes */{len(data)}"}
                return self._send(416, b"", TYPES[kind], extra)
            extra["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
            return self._send(206, data[start : end + 1], TYPES[kind], extra)

        def _send(self, code: int, body: bytes, kind: str, extra: dict | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for header, value in (extra or {}).items():
                self.send_header(header, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

    return Handler


SHARE = PhoneShare()
