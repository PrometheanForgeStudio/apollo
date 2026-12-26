import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tools.core import market, pipelines


def answers(*pairs):
    """A `get` that answers by the start of the URL and remembers what was sent."""
    sent = []

    def get(url, max_bytes, auth=None):
        sent.append((url, auth))
        for start, body in pairs:
            if url.startswith(start):
                return body if isinstance(body, bytes) else json.dumps(body).encode()
        raise AssertionError(url)

    get.sent = sent
    return get


def zipped(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return out.getvalue()


ROW = {"uid": "abc123", "name": "Barrel", "isDownloadable": True, "viewerUrl": "https://sketchfab.com/m/abc123",
       "user": {"displayName": "Ana"}, "license": {"slug": "by", "label": "CC Attribution"}, "faceCount": 900}


class MarketTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        env = mock.patch.dict(os.environ, {"SKETCHFAB_API_TOKEN": "", "POLYPIZZA_API_KEY": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_sketchfab_searches_without_a_key(self):
        get = answers((market.SKETCHFAB + "/search", {"results": [ROW]}))
        found = market.search("sketchfab", "old barrel", get)
        self.assertEqual(("Barrel", "Ana", "CC Attribution", 900),
                         (found[0]["name"], found[0]["author"], found[0]["licence"], found[0]["faces"]))
        self.assertIsNone(get.sent[0][1])
        self.assertIn("downloadable=true", get.sent[0][0])

    def test_a_missing_key_is_said_not_sent(self):
        for call in (lambda g: market.search("polypizza", "barrel", g),
                     lambda g: market.download("sketchfab", "abc123", self.dir, g)):
            get = answers()
            with self.assertRaisesRegex(market.MarketError, "key"):
                call(get)
            self.assertEqual([], get.sent)

    def test_the_key_goes_to_the_api_and_not_to_the_file(self):
        os.environ["SKETCHFAB_API_TOKEN"] = "test-token"
        archive = zipped({"scene.gltf": '{"buffers": [{"uri": "scene.bin"}]}', "scene.bin": b"0",
                          "run.sh": "echo no"})
        link = "https://sketchfab-prod-media.s3.amazonaws.com/x.zip"
        get = answers((market.SKETCHFAB + "/models/abc123/download", {"gltf": {"url": link}}), (link, archive))
        model = market.download("sketchfab", "abc123", self.dir / "out", get)
        self.assertEqual("scene.gltf", model.name)
        self.assertFalse((self.dir / "out" / "run.sh").exists())
        self.assertEqual([("Authorization", "Token test-token"), None], [auth for _, auth in get.sent])

    def test_a_download_cannot_write_or_read_outside_its_folder(self):
        for bad in ({"../evil.gltf": "{}"}, {"/tmp/evil.gltf": "{}"},
                    {"scene.gltf": '{"images": [{"uri": "../../secret.png"}]}'},
                    {"scene.gltf": '{"images": [{"uri": "%2e%2e/secret.png"}]}'},
                    {"scene.gltf": '{"buffers": [{"uri": "file:///etc/passwd"}]}'}):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as out:
                with self.assertRaises(market.MarketError):
                    market.unpack(zipped(bad), Path(out).resolve())
        self.assertFalse((self.dir.parent / "evil.gltf").exists())

    def test_other_hosts_and_odd_ids_are_refused(self):
        for url in ("http://api.sketchfab.com/v3", "https://evil.example/x", "https://sketchfab.com.evil.example/x",
                    "https://u:p@sketchfab.com/x", "file:///etc/passwd"):
            with self.subTest(url=url), self.assertRaises(market.MarketError):
                market._check_url(url)
        with self.assertRaises(market.MarketError):
            market.info("sketchfab", "../me", answers())
        with self.assertRaises(market.MarketError):
            market.search("elsewhere", "barrel", answers())

    def test_nothing_from_a_marketplace_is_cleared(self):
        for label, expected in (("CC0 1.0", "conditional"), ("CC-BY 3.0", "conditional"),
                                ("CC-BY-NC 4.0", "non-commercial"), ("Something else", "unknown"), ("", "unknown")):
            record = market.licence({"name": "B", "author": "Ana", "url": "https://poly.pizza/m/1",
                                     "licence": label, "licence_slug": market._slug(label)})
            self.assertEqual(expected, record.classification, label)
        self.assertIn("Credit Ana", market.licence({"author": "Ana", "licence_slug": "by"}).conditions[0])

    def test_the_download_waits_for_a_person(self):
        stages = pipelines.PIPELINES["market-3d"].build({"source": "sketchfab", "model_id": "abc123"})
        self.assertEqual("before", next(s for s in stages if s.id == "download").approval)
        with self.assertRaises(ValueError):
            pipelines.PIPELINES["market-3d"].build({"source": "sketchfab"})


if __name__ == "__main__":
    unittest.main()
