"""The GLB container: a header, a JSON chunk and a binary chunk."""

from __future__ import annotations

import json
import struct
from pathlib import Path


GLB_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
COMPONENT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
TYPE_SIZE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


class GlbError(ValueError):
    pass


def load(path) -> tuple[dict, bytes]:
    data = Path(path).read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    at = 20 + length
    binary = data[at + 8:at + 8 + struct.unpack_from("<I", data, at)[0]] if at + 8 <= len(data) else b""
    return doc, binary


def split_json(source) -> tuple[dict, bytes]:
    """The JSON of a GLB and everything after that chunk, as it is."""
    data = Path(source).read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + length]), data[20 + length:]


def json_chunk(doc: dict) -> bytes:
    body = json.dumps(doc, separators=(",", ":")).encode()
    return body + b" " * (-len(body) % 4)


def write_json(target, doc: dict, rest: bytes) -> None:
    """A GLB of this JSON followed by `rest`, the chunks `split_json` returned."""
    body = json_chunk(doc)
    header = struct.pack("<4sIII4s", b"glTF", 2, 20 + len(body) + len(rest), len(body), b"JSON")
    Path(target).write_bytes(header + body + rest)
