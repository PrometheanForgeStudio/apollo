"""Search and download models on Sketchfab, Poly Pizza and Fab, with the licence each one declares.

Sketchfab searches without a key; downloading needs the person's API token. Poly Pizza needs its key
for everything. Apollo ships no key. The download parts follow the services' documentation and have
not been tried with a real account.

Fab is read through its Agent API (https://www.fab.com/llms.txt) within these limits: free glTF
listings only; never one its seller closed to AI (`isAiForbidden`), since an agent and its models
see what is in the library; and a download only after a person has approved it, which accepts that
listing's licence (the pipeline's `download` gate, which only a person opens). Fab downloads have not been tried with a real listing.

A licence here is what the uploader declared: it is never taken as checked, so nothing from these
services is recorded as commercial-clear.

Every call takes `get(url, max_bytes, auth) -> bytes`, so tests run without a network.
"""

from __future__ import annotations

import io
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Callable

from hephaestus.licensing import LicenceRecord

SOURCES = ("sketchfab", "polypizza", "fab")
KEYS = {"sketchfab": "SKETCHFAB_API_TOKEN", "polypizza": "POLYPIZZA_API_KEY"}
"""The environment variable each service's key is read from."""
SKETCHFAB = "https://api.sketchfab.com/v3"
POLYPIZZA = "https://api.poly.pizza/v1.1"
FAB = "https://www.fab.com/p/agents/listings"
USER_AGENT = "apollo-pipeline"
MAX_BYTES = 300 * 1024 * 1024
MAX_JSON_BYTES = 10 * 1024 * 1024
MAX_UNPACKED_BYTES = 600 * 1024 * 1024
MAX_FILES = 2000
LIMIT = 20
_UNPACK = {".gltf", ".glb", ".bin", ".png", ".jpg", ".jpeg", ".webp", ".ktx2", ".txt"}
_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
# Where the files are served from. Sketchfab's are on its own storage bucket.
_HOSTS = re.compile(r"((.+\.)?sketchfab\.com|sketchfab[a-z0-9.-]*\.amazonaws\.com|(.+\.)?poly\.pizza"
                    r"|(.+\.)?fab\.com|(.+\.)?epicgames\.com)")

Get = Callable[..., bytes]


class MarketError(ValueError):
    pass


def _check_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    if (parts.scheme != "https" or parts.username or parts.password or "\\" in url
            or not _HOSTS.fullmatch(parts.hostname or "")):
        raise MarketError(f"refused URL, not https on Sketchfab, Poly Pizza or Fab: {url[:200]}")
    return url


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_get(url: str, max_bytes: int, auth: tuple[str, str] | None = None) -> bytes:
    request = urllib.request.Request(_check_url(url), headers={"User-Agent": USER_AGENT})
    if auth:
        request.add_unredirected_header(*auth)   # a key never follows a redirect
    try:
        with urllib.request.build_opener(_CheckedRedirects).open(request, timeout=60) as response:
            data = response.read(max_bytes + 1)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise MarketError(f"{urllib.parse.urlsplit(url).hostname} says to slow down: try again in "
                              f"{(e.headers or {}).get('Retry-After') or 'a few'} seconds") from None
        if e.code in (401, 403):
            raise MarketError(f"{urllib.parse.urlsplit(url).hostname} refused the key, or one is needed "
                              f"(HTTP {e.code}). Add it on the Models & tools page.") from None
        raise MarketError(f"{urllib.parse.urlsplit(url).hostname} answered HTTP {e.code}") from None
    if len(data) > max_bytes:
        raise MarketError(f"the file is larger than {max_bytes // 1024 // 1024} MB")
    return data


def _auth(source: str, required: bool) -> tuple[str, str] | None:
    key = os.environ.get(KEYS[source], "").strip()
    if not key:
        if required:
            raise MarketError(f"add your {source} key on the Models & tools page (or set {KEYS[source]})")
        return None
    return ("Authorization", f"Token {key}") if source == "sketchfab" else ("x-auth-token", key)


def _json(url: str, get: Get, auth) -> dict:
    try:
        data = json.loads(get(url, MAX_JSON_BYTES, auth))
    except json.JSONDecodeError:
        raise MarketError(f"unexpected answer from {urllib.parse.urlsplit(url).hostname}") from None
    if not isinstance(data, dict):
        raise MarketError(f"unexpected answer from {urllib.parse.urlsplit(url).hostname}")
    return data


def _check(source: str, model_id: str | None = None) -> None:
    if source not in SOURCES:
        raise MarketError(f"source is one of {', '.join(SOURCES)}, not {source!r}")
    if model_id is not None and not _ID.fullmatch(str(model_id)):
        raise MarketError(f"refused model id {str(model_id)[:80]!r}")


def _text(value, limit: int = 200) -> str:
    return str(value or "")[:limit]


def _sketchfab(row: dict) -> dict:
    user, licence = row.get("user") or {}, row.get("license") or {}
    images = (row.get("thumbnails") or {}).get("images") or []
    wide = sorted((i for i in images if i.get("url")), key=lambda i: i.get("width") or 0)
    return {"source": "sketchfab", "id": _text(row.get("uid")), "name": _text(row.get("name")),
            "author": _text(user.get("displayName") or user.get("username")),
            "url": _text(row.get("viewerUrl"), 500), "licence": _text(licence.get("label")),
            "licence_slug": _text(licence.get("slug")), "faces": row.get("faceCount"),
            "size": ((row.get("archives") or {}).get("gltf") or {}).get("size"),
            "thumbnail": next((i["url"] for i in wide if (i.get("width") or 0) >= 200), None)}


def _slug(label: str) -> str:
    """'CC-BY 3.0' -> 'by'. Unrecognised text stays empty: unknown."""
    words = re.sub(r"[^a-z0-9]+", " ", label.lower()).split()
    if "cc0" in words or words[:2] == ["cc", "0"]:
        return "cc0"
    if words[:2] == ["cc", "by"]:
        return "-".join(["by"] + [w for w in words[2:] if w in ("sa", "nc", "nd")])
    return ""


def _polypizza(row: dict) -> dict:
    model_id = _text(row.get("ID"))
    return {"source": "polypizza", "id": model_id, "name": _text(row.get("Title")),
            "author": _text((row.get("Creator") or {}).get("Username")),
            "url": f"https://poly.pizza/m/{urllib.parse.quote(model_id)}",
            "licence": _text(row.get("Licence")), "licence_slug": _slug(_text(row.get("Licence"))),
            "faces": row.get("Tri Count"), "size": None, "thumbnail": row.get("Thumbnail")}


def _fab(row: dict) -> dict:
    licences = [lic for lic in row.get("licenses") or [] if isinstance(lic, dict)]
    slugs = [str(lic.get("slug") or "") for lic in licences]
    # The freest one that is offered for nothing.
    slug = next((s for s in ("cc-0", "cc-by", "personal", "professional") if s in slugs), "")
    gltf = next((f for f in row.get("assetFormats") or []
                 if (f.get("assetFormatType") or {}).get("code") == "gltf"), {})
    faces = ((gltf.get("technicalSpecs") or {}).get("polygonsCountRange") or {}).get("upper")
    images = [i for t in row.get("thumbnails") or [] for i in t.get("images") or [] if i.get("url")]
    wide = sorted(images, key=lambda i: i.get("width") or 0)
    model_id = _text(row.get("uid"))
    return {"source": "fab", "id": model_id, "name": _text(row.get("title")),
            "author": _text((row.get("user") or {}).get("sellerName")),
            "url": f"https://www.fab.com/listings/{urllib.parse.quote(model_id)}",
            "licence": ", ".join(_text(lic.get("name")) for lic in licences),
            "licence_slug": {"cc-0": "cc0", "cc-by": "by", "personal": "fab",
                             "professional": "fab"}.get(slug, ""),
            "faces": faces, "size": None,
            "thumbnail": next((i["url"] for i in wide if (i.get("width") or 0) >= 200), None)}


def _fab_info(model_id: str, get: Get) -> dict:
    """The listing as Fab states it now, if it is one Apollo may bring in."""
    row = _json(f"{FAB}/{model_id}", get, None)
    if row.get("isAiForbidden") is not False:
        raise MarketError("its seller does not allow this listing to be used with AI")
    if not row.get("isFree") or row.get("isMature"):
        raise MarketError("Apollo brings in only free Fab listings that are not marked mature")
    formats = [(f.get("assetFormatType") or {}).get("code") for f in row.get("assetFormats") or []]
    if "gltf" not in formats:
        raise MarketError("this Fab listing offers no glTF download")
    return _fab(row)


def search(source: str, query: str, get: Get = http_get) -> list[dict]:
    """Up to 20 downloadable models matching the words."""
    _check(source)
    query = str(query).strip()[:100]
    if not query:
        raise MarketError("say what to look for")
    if source == "sketchfab":
        url = f"{SKETCHFAB}/search?" + urllib.parse.urlencode(
            {"type": "models", "downloadable": "true", "q": query, "count": LIMIT})
        rows = _json(url, get, _auth(source, False)).get("results") or []
        return [_sketchfab(r) for r in rows[:LIMIT]]
    if source == "fab":
        url = f"{FAB}/search?" + urllib.parse.urlencode(
            {"q": query, "is_free": "true", "is_ai_forbidden": "false", "asset_formats": "gltf",
             "count": LIMIT})
        rows = _json(url, get, None).get("results") or []
        # Asked for above; a mature listing has no parameter and is left out here.
        return [_fab(r) for r in rows[:LIMIT] if not r.get("isMature")]
    url = f"{POLYPIZZA}/search/{urllib.parse.quote(query, safe='')}"
    rows = _json(url, get, _auth(source, True)).get("results") or []
    return [_polypizza(r) for r in rows[:LIMIT]]


def info(source: str, model_id: str, get: Get = http_get) -> dict:
    """One model's name, author, declared licence and size, as the service states them now."""
    _check(source, model_id)
    if source == "fab":
        return _fab_info(model_id, get)
    if source == "sketchfab":
        row = _json(f"{SKETCHFAB}/models/{model_id}", get, _auth(source, False))
        if not row.get("isDownloadable"):
            raise MarketError("its author does not offer this model for download")
        return _sketchfab(row)
    row = _json(f"{POLYPIZZA}/model/{model_id}", get, _auth(source, True))
    if not row.get("ID"):
        raise MarketError("Poly Pizza has no such model")
    return _polypizza(row)


def licence(listing: dict) -> LicenceRecord:
    slug = listing.get("licence_slug") or ""
    label = listing.get("licence") or "none stated"
    author = listing.get("author") or "unknown author"
    credit = f"Credit {author}: {listing.get('url')} ({label})"
    conditions: list[str] = []
    if slug == "cc0":
        classification = "conditional"
        conditions = ["Declared CC0 by the uploader: check that it was theirs to give"]
    elif slug in ("by", "by-sa", "by-nd"):
        classification, conditions = "conditional", [credit]
        if slug == "by-sa":
            conditions.append("Share changed versions under the same licence")
        if slug == "by-nd":
            conditions.append("No derivatives: do not distribute a changed version")
    elif slug.startswith("by-nc"):
        classification, conditions = "non-commercial", [credit]
    elif slug == "fab":
        classification = "conditional"
        conditions = ["Fab Standard licence: use it in your game, never pass on its files by themselves",
                      "Which tier applies to you, Personal or Professional, is in the Fab EULA"]
    elif slug in ("st", "free-st"):
        classification = "conditional"
        conditions = ["Sketchfab Standard licence: read its terms before shipping"]
    else:
        classification = "unknown"
    return LicenceRecord(f"{listing.get('name')} by {author} ({listing.get('source')})", classification,
                         output_terms=label, source_url=listing.get("url"), verified_on=date.today().isoformat(),
                         conditions=conditions, notes="As declared by the uploader; nobody has checked it.")


def _inside(root: Path, relative: str) -> Path:
    pure = PurePosixPath(relative)
    if (not pure.parts or pure.is_absolute() or ".." in pure.parts or "\\" in relative or ":" in relative
            or "\0" in relative):
        raise MarketError(f"refused file path in the download: {relative[:200]!r}")
    return root.joinpath(*pure.parts)


def _check_model(path: Path) -> None:
    """A .gltf or .glb may name other files; Blender would open whatever it names, and what it reads
    ends up in the asset."""
    try:
        content = path.read_bytes()
        if path.suffix.lower() == ".glb":     # the JSON is its first chunk
            if content[:4] != b"glTF" or content[16:20] != b"JSON":
                raise ValueError("not a GLB")
            content = content[20:20 + int.from_bytes(content[12:16], "little")]
        data = json.loads(content.decode("utf-8"))
        entries = [*data.get("buffers", []), *data.get("images", [])]
        uris = [e["uri"] for e in entries if "uri" in e]
    except (ValueError, AttributeError, TypeError, KeyError):
        raise MarketError("the downloaded model cannot be read") from None
    for uri in uris:
        if not isinstance(uri, str):
            raise MarketError("the downloaded model cannot be read")
        if uri.startswith("data:"):
            continue
        plain = urllib.parse.unquote(uri)
        if urllib.parse.urlsplit(uri).scheme:
            raise MarketError(f"the model points outside its download: {uri[:200]!r}")
        _inside(path.parent, plain)


def unpack(data: bytes, dest: Path) -> Path:
    """Unpack a glTF archive into an empty folder and return its .gltf or .glb."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise MarketError("the download is not a ZIP") from None
    members = [m for m in archive.infolist() if not m.is_dir()]
    if len(members) > MAX_FILES:
        raise MarketError("the download holds too many files")
    left = MAX_UNPACKED_BYTES
    for member in members:
        target = _inside(dest, member.filename)
        if target.suffix.lower() not in _UNPACK:
            continue
        with archive.open(member) as source:
            content = source.read(left + 1)      # the header's size is not believed
        left -= len(content)
        if left < 0:
            raise MarketError("the download unpacks to too much")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    found = sorted(dest.rglob("*.gltf"), key=lambda p: len(p.parts)) or sorted(dest.rglob("*.glb"))
    if not found:
        raise MarketError("the download holds no glTF model")
    for path in dest.rglob("*"):
        if path.suffix.lower() in (".gltf", ".glb"):
            _check_model(path)
    return found[0]


def download(source: str, model_id: str, dest: Path, get: Get = http_get, accepted: str | None = None) -> Path:
    """The model's file in `dest`: a .glb, or a .gltf with its textures.

    Fab only: `accepted` is the licence the person saw when they approved this download."""
    _check(source, model_id)
    dest.mkdir(parents=True, exist_ok=True)
    if source == "fab":
        return _fab_download(model_id, dest, get, accepted)
    if source == "sketchfab":
        answer = _json(f"{SKETCHFAB}/models/{model_id}/download", get, _auth(source, True))
        url = (answer.get("gltf") or {}).get("url")
        if not url:
            raise MarketError("Sketchfab offers no glTF download for this model")
        return unpack(get(url, MAX_BYTES), dest)        # a signed link: the key is not sent with it
    row = _json(f"{POLYPIZZA}/model/{model_id}", get, _auth(source, True))
    if not row.get("Download"):
        raise MarketError("Poly Pizza offers no download for this model")
    data = get(row["Download"], MAX_BYTES)
    if data[:4] != b"glTF":
        raise MarketError("the download is not a GLB")
    return _save_glb(data, dest)


def _save_glb(data: bytes, dest: Path) -> Path:
    path = dest / "model.glb"
    path.write_bytes(data)
    _check_model(path)
    return path


def _fab_download(model_id: str, dest: Path, get: Get, accepted: str | None) -> Path:
    if not accepted:
        raise MarketError("this Fab listing showed no licence, so there is none to accept")
    if _fab_info(model_id, get)["licence"] != accepted:
        raise MarketError("the licence changed since you approved it: add the model again to read it")
    query = urllib.parse.urlencode({"asset_format": "gltf", "user_accepted_eula": "true"})
    files = _json(f"{FAB}/{model_id}/download-info?{query}", get, None).get("downloadInfo") or []
    found = [f for f in files if f.get("downloadUrl")]
    if not found:
        raise MarketError("Fab gave no file to download")
    main = next((f for f in found if f.get("isMainFile")), found[0])
    data = get(main["downloadUrl"], MAX_BYTES)
    if data[:4] == b"glTF":
        return _save_glb(data, dest)
    return unpack(data, dest)
