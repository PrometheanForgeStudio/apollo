"""Search and download Poly Haven assets (CC0).

The assets are CC0. The API has its own terms (https://github.com/Poly-Haven/Public-API/blob/master/ToS.md):
free, commercial use included, with a User-Agent naming the app, and whatever shows Poly Haven content
from the live API must tell its users that it comes from Poly Haven.

Every call takes `get(url, max_bytes) -> bytes`, so tests run without a network.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath
from typing import Callable

API = "https://api.polyhaven.com"
USER_AGENT = "apollo-pipeline"
LICENCE = "CC0-1.0"
TYPES = ("textures", "models", "hdris")
MAX_BYTES = 300 * 1024 * 1024
MAX_JSON_BYTES = 50 * 1024 * 1024
LIMIT = 20
_HOSTS = ("polyhaven.com", "polyhaven.org")
_ID = re.compile(r"[A-Za-z0-9_-]+")
_TYPE_BY_NUMBER = {0: "hdris", 1: "textures", 2: "models"}
_NOT_MAPS = {"blend", "gltf", "mtlx", "usd", "fbx"}

Get = Callable[[str, int], bytes]


class PolyHavenError(ValueError):
    pass


def _check_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    if (parts.scheme != "https" or parts.username or parts.password or "\\" in url
            or not any(host == h or host.endswith("." + h) for h in _HOSTS)):
        raise PolyHavenError(f"refused URL, not https on a Poly Haven domain: {url}")
    return url


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_get(url: str, max_bytes: int) -> bytes:
    request = urllib.request.Request(_check_url(url), headers={"User-Agent": USER_AGENT})
    with urllib.request.build_opener(_CheckedRedirects).open(request, timeout=60) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise PolyHavenError(f"response larger than {max_bytes} bytes: {url}")
    return data


def _json(url: str, get: Get) -> dict:
    data = json.loads(get(url, MAX_JSON_BYTES))
    if not isinstance(data, dict):
        raise PolyHavenError(f"unexpected answer from {url}")
    return data


def _check_id(asset_id: str) -> str:
    if not isinstance(asset_id, str) or not _ID.fullmatch(asset_id):
        raise PolyHavenError(f"refused asset id {asset_id!r}: only letters, digits, _ and -")
    return asset_id


def search(query: str, type: str, get: Get = http_get) -> list[dict]:
    """Up to 20 {"id", "name", "tags", "type"} whose id, name, tags or categories hold every word of
    `query`, most downloaded first. `type` is "textures", "models" or "hdris"."""
    if type not in TYPES:
        raise PolyHavenError(f"type is one of {', '.join(TYPES)}, not {type!r}")
    words = query.casefold().split()
    found = []
    assets = _json(f"{API}/assets?type={type}", get)
    for asset_id, info in sorted(assets.items(), key=lambda item: (-item[1].get("download_count", 0), item[0])):
        text = " ".join([asset_id, info.get("name", ""), *info.get("tags", []),
                         *info.get("categories", [])]).casefold()
        if all(word in text for word in words):
            found.append({"id": asset_id, "name": info.get("name", asset_id),
                          "tags": info.get("tags", []), "type": type,
                          "thumbnail": f"https://cdn.polyhaven.com/asset_img/thumbs/{asset_id}.png?width=128",
                          "url": f"https://polyhaven.com/a/{asset_id}"})
            if len(found) == LIMIT:
                break
    return found


def _entry(name: str, path: str, item: dict) -> dict:
    if not item.get("url") or not item.get("md5"):
        raise PolyHavenError(f"Poly Haven gives no URL or md5 for {name}")
    return {"name": name, "path": path, "url": item["url"], "md5": item["md5"], "size": item.get("size", 0)}


def _basename(url: str) -> str:
    return urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])


def files(asset_id: str, resolution: str = "1k", get: Get = http_get) -> list[dict]:
    """What `fetch` would download: {"name", "path", "url", "md5", "size"} each.

    A model is its glTF and everything the glTF includes; an HDRI is its .hdr (else .exr); a texture
    is each of its maps as .jpg (else .png).
    """
    _check_id(asset_id)
    kind = _TYPE_BY_NUMBER.get(_json(f"{API}/info/{asset_id}", get).get("type"))
    data = _json(f"{API}/files/{asset_id}", get)
    out = []
    if kind == "models":
        main = data.get("gltf", {}).get(resolution, {}).get("gltf")
        if main:
            out.append(_entry("gltf", _basename(main.get("url", "")), main))
            out += [_entry(path, path, item) for path, item in main.get("include", {}).items()]
    elif kind == "hdris":
        formats = data.get("hdri", {}).get(resolution, {})
        item = formats.get("hdr") or formats.get("exr")
        if item:
            out.append(_entry("hdri", _basename(item.get("url", "")), item))
    elif kind == "textures":
        for name, resolutions in data.items():
            if name in _NOT_MAPS:
                continue
            formats = resolutions.get(resolution, {})
            item = formats.get("jpg") or formats.get("png")
            if item:
                out.append(_entry(name, _basename(item.get("url", "")), item))
    else:
        raise PolyHavenError(f"unknown kind of asset: {asset_id}")
    if not out:
        raise PolyHavenError(f"{asset_id} has no files at resolution {resolution!r}")
    return out


def _target(root: Path, relative: str) -> Path:
    pure = PurePosixPath(relative)
    if (not pure.parts or pure.is_absolute() or ".." in pure.parts or "\\" in relative or ":" in relative
            or "\0" in relative):
        raise PolyHavenError(f"refused file path {relative!r}")
    target = root.joinpath(*pure.parts)
    if not target.resolve().is_relative_to(root):  # a link inside the folder
        raise PolyHavenError(f"file path leaves the asset folder: {relative!r}")
    return target


def fetch(asset_id: str, resolution: str, dest_dir: Path, get: Get = http_get) -> dict:
    """Download an asset into dest_dir/<asset_id>/, each file checked against its md5.

    A file already there with that md5 is kept; a different one is never overwritten. Returns
    {"id", "paths": {name: path}, "licence", "source_url"}.
    """
    listed = files(asset_id, resolution, get)
    root = (Path(dest_dir) / asset_id).resolve()
    if not root.is_relative_to(Path(dest_dir).resolve()):
        raise PolyHavenError(f"the folder for {asset_id} leaves {dest_dir}")
    plan = [(item, _target(root, item["path"]), _check_url(item["url"])) for item in listed]
    if sum(item["size"] for item in listed) > MAX_BYTES:
        raise PolyHavenError(f"{asset_id} at {resolution} is larger than {MAX_BYTES // 1024 // 1024} MB")

    def md5(data: bytes) -> str:
        return hashlib.md5(data, usedforsecurity=False).hexdigest()

    left, paths = MAX_BYTES, {}
    for item, target, url in plan:
        if target.exists():
            data = target.read_bytes()
            if md5(data) != item["md5"]:
                raise PolyHavenError(f"{target} exists with other content; not overwriting it")
        else:
            data = get(url, left)
            if len(data) > left:
                raise PolyHavenError(f"{asset_id} is larger than {MAX_BYTES // 1024 // 1024} MB")
            if md5(data) != item["md5"]:
                raise PolyHavenError(f"md5 does not match for {item['path']}")
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            part.write_bytes(data)
            os.replace(part, target)
        left -= len(data)
        paths[item["name"]] = str(target)
    return {"id": asset_id, "paths": paths, "licence": LICENCE, "source_url": f"https://polyhaven.com/a/{asset_id}"}
