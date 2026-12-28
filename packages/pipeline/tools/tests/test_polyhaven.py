import hashlib
import argparse
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.core import polyhaven
from tools.core.assets import Library
from tools.core.cli import add_parsers, handle


def cli(argv):
    parser = argparse.ArgumentParser()
    add_parsers(parser.add_subparsers(dest="domain"))
    with contextlib.redirect_stdout(io.StringIO()):
        return handle(parser.parse_args(argv))

DL = "https://dl.polyhaven.org/file/"


def item(url, data):
    return {"url": url, "md5": hashlib.md5(data).hexdigest(), "size": len(data)}


class Fake:
    def __init__(self, kind=2, include="textures/a.jpg"):
        self.blobs = {DL + "m_1k.gltf": b"gltf", DL + "a.jpg": b"jpg", DL + "s.hdr": b"hdr"}
        gltf = item(DL + "m_1k.gltf", b"gltf")
        gltf["include"] = {include: item(DL + "a.jpg", b"jpg")}
        data = {2: {"gltf": {"1k": {"gltf": gltf}}},
                1: {"Diffuse": {"1k": {"jpg": item(DL + "a.jpg", b"jpg")}}, "blend": {}},
                0: {"hdri": {"1k": {"hdr": item(DL + "s.hdr", b"hdr")}}}}[kind]
        self.json = {"/info/m": {"type": kind}, "/files/m": data}
        self.seen = []

    def __call__(self, url, max_bytes):
        self.seen.append(url)
        if url.startswith(polyhaven.API):
            return json.dumps(self.json[url.removeprefix(polyhaven.API)]).encode()
        return self.blobs[url]


class PolyHavenTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dest = Path(folder.name)

    def test_search(self):
        assets = {f"rock_{i}": {"name": f"Rock {i}", "tags": ["stone"], "download_count": i} for i in range(30)}
        assets["wood"] = {"name": "Wood", "tags": []}
        found = polyhaven.search("Stone rock", "textures", get=lambda u, n: json.dumps(assets).encode())
        self.assertEqual(len(found), 20)
        self.assertEqual(found[0], {"id": "rock_29", "name": "Rock 29", "tags": ["stone"], "type": "textures",
                                    "thumbnail": "https://cdn.polyhaven.com/asset_img/thumbs/rock_29.png?width=128",
                                    "url": "https://polyhaven.com/a/rock_29"})
        with self.assertRaises(ValueError):
            polyhaven.search("x", "brushes", get=Fake())

    def test_the_command_downloads_beside_the_models_scripts(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"APOLLO_LIBRARY": folder}):
            asset = Library().create("Crate")["id"]
            with mock.patch.object(polyhaven, "fetch", return_value={"paths": {}}) as fetch:
                self.assertEqual(cli(["polyhaven", "fetch", "brick", f"--asset={asset}", "--json"]), 0)
                self.assertEqual(cli(["polyhaven", "fetch", "brick", "--asset=nothing", "--json"]), 1)
            fetch.assert_called_once_with("brick", "1k", Library().asset_dir(asset) / "scripts" / "polyhaven" / "1k")

    def test_fetch_each_type(self):
        for kind, names in ((2, {"gltf", "textures/a.jpg"}), (1, {"Diffuse"}), (0, {"hdri"})):
            with self.subTest(kind):
                result = polyhaven.fetch("m", "1k", self.dest / str(kind), get=Fake(kind))
                self.assertEqual(set(result["paths"]), names)
                self.assertTrue(all(Path(p).is_file() for p in result["paths"].values()))
                self.assertEqual(result["licence"], "CC0-1.0")
                self.assertEqual(result["source_url"], "https://polyhaven.com/a/m")

    def test_keeps_same_file_and_never_overwrites(self):
        polyhaven.fetch("m", "1k", self.dest, get=Fake())
        again = Fake()
        polyhaven.fetch("m", "1k", self.dest, get=again)
        self.assertTrue(all(u.startswith(polyhaven.API) for u in again.seen))
        (self.dest / "m" / "textures" / "a.jpg").write_bytes(b"mine")
        with self.assertRaisesRegex(ValueError, "not overwriting"):
            polyhaven.fetch("m", "1k", self.dest, get=Fake())

    def test_bad_md5_leaves_nothing(self):
        fake = Fake(0)
        fake.blobs[DL + "s.hdr"] = b"tampered"
        with self.assertRaisesRegex(ValueError, "md5"):
            polyhaven.fetch("m", "1k", self.dest, get=fake)
        self.assertEqual(list(self.dest.rglob("*.*")), [])

    def test_refuses_ids_paths_urls_and_sizes(self):
        for bad in ("../m", "a/b", ".", "", "m\n"):
            with self.subTest(bad), self.assertRaisesRegex(ValueError, "asset id"):
                polyhaven.fetch(bad, "1k", self.dest, get=Fake())
        for bad in ("../x", "/etc/x", "a/../../x", "a\\..\\x", "C:/x"):
            with self.subTest(bad), self.assertRaisesRegex(ValueError, "file path"):
                polyhaven.fetch("m", "1k", self.dest, get=Fake(include=bad))
        for url in ("http://dl.polyhaven.org/a", "https://polyhaven.org.evil.test/a",
                    "https://evilpolyhaven.com/a", "https://u@polyhaven.com/a", "file:///etc/passwd"):
            with self.subTest(url), self.assertRaisesRegex(ValueError, "refused URL"):
                polyhaven.http_get(url, 10)
        fake = Fake(0)
        fake.json["/files/m"]["hdri"]["1k"]["hdr"]["size"] = polyhaven.MAX_BYTES + 1
        with self.assertRaisesRegex(ValueError, "larger than"):
            polyhaven.fetch("m", "1k", self.dest, get=fake)
        with self.assertRaisesRegex(ValueError, "no files"):
            polyhaven.files("m", "64k", get=Fake())

    def test_link_out_of_the_folder(self):
        outside = self.dest / "outside"
        outside.mkdir()
        root = self.dest / "d" / "m"
        root.mkdir(parents=True)
        try:
            (root / "textures").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("cannot make links here")
        with self.assertRaisesRegex(ValueError, "leaves the asset folder"):
            polyhaven.fetch("m", "1k", self.dest / "d", get=Fake())
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
