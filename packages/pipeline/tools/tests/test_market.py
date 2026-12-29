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


def glb(document):
    body = json.dumps(document).encode()
    body += b" " * (-len(body) % 4)
    return (b"glTF" + (2).to_bytes(4, "little") + (20 + len(body)).to_bytes(4, "little")
            + len(body).to_bytes(4, "little") + b"JSON" + body)


ROW = {"uid": "abc123", "name": "Barrel", "isDownloadable": True, "viewerUrl": "https://sketchfab.com/m/abc123",
       "user": {"displayName": "Ana"}, "license": {"slug": "by", "label": "CC Attribution"}, "faceCount": 900}


FAB_ROW = {"uid": "1a57-77", "title": "Fuel barrel", "isFree": True, "isAiForbidden": False,
           "isMature": False, "user": {"sellerName": "Rail"},
           "licenses": [{"name": "Personal", "slug": "personal"}],
           "assetFormats": [{"assetFormatType": {"code": "gltf"},
                             "technicalSpecs": {"polygonsCountRange": {"upper": 5859}}}]}


class FabTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()

    def test_search_asks_only_for_free_gltf_open_to_ai(self):
        get = answers((market.FAB + "/search", {"results": [FAB_ROW]}))
        [found] = market.search("fab", "barrel", get)
        self.assertEqual(("Fuel barrel", "Rail", "Personal", 5859),
                         (found["name"], found["author"], found["licence"], found["faces"]))
        for wanted in ("is_free=true", "is_ai_forbidden=false", "asset_formats=gltf"):
            self.assertIn(wanted, get.sent[0][0])
        self.assertEqual("conditional", market.licence(found).classification)

    def test_a_listing_closed_to_ai_or_paid_is_refused(self):
        for change in ({"isAiForbidden": True}, {"isAiForbidden": None}, {"isFree": False},
                       {"isMature": True}, {"assetFormats": []}):
            get = answers((market.FAB, {**FAB_ROW, **change}))
            with self.assertRaises(market.MarketError, msg=change):
                market.info("fab", "1a57-77", get)

    def test_a_download_needs_the_licence_the_person_saw(self):
        get = answers()
        with self.assertRaisesRegex(market.MarketError, "none to accept"):
            market.download("fab", "1a57-77", self.dir, get)
        self.assertEqual([], get.sent)
        signed = "https://media.fab.com/files/barrel.zip"
        get = answers(
            (market.FAB + "/1a57-77/download-info",
             {"downloadInfo": [{"downloadUrl": signed, "isMainFile": True}]}),
            (market.FAB + "/1a57-77", FAB_ROW),
            (signed, zipped({"barrel.gltf": b"{}"})),
        )
        with self.assertRaisesRegex(market.MarketError, "licence changed"):
            market.download("fab", "1a57-77", self.dir, get, accepted="CC BY")
        self.assertEqual(1, len(get.sent))  # only the listing was read
        model = market.download("fab", "1a57-77", self.dir, get, accepted="Personal")
        self.assertEqual("barrel.gltf", model.name)
        self.assertIn("user_accepted_eula=true", get.sent[2][0])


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

    def test_a_glb_cannot_name_a_file_outside_its_folder(self):
        os.environ["POLYPIZZA_API_KEY"] = "test-key"
        link = "https://static.poly.pizza/x.glb"
        row = (market.POLYPIZZA + "/model/abc", {"Download": link})
        outside = ({"images": [{"uri": "../../secret.png"}]}, {"images": [{"uri": "/home/me/secret.png"}]},
                   {"buffers": [{"uri": "%2e%2e/secret.bin"}]}, {"buffers": [{"uri": "file:///etc/passwd"}]})
        for number, document in enumerate(outside):
            with self.subTest(document=document):
                # Alone, as Poly Pizza and Fab may send it, and inside an archive.
                with self.assertRaises(market.MarketError):
                    market.download("polypizza", "abc", self.dir / f"direct{number}",
                                    answers(row, (link, glb(document))))
                for name in ("model.glb", "MODEL.GLB"):
                    with self.assertRaises(market.MarketError):
                        market.unpack(zipped({"scene.gltf": "{}", name: glb(document)}), self.dir / f"{name}{number}")
        with self.assertRaisesRegex(market.MarketError, "cannot be read"):
            market.download("polypizza", "abc", self.dir / "broken", answers(row, (link, b"glTF")))

    def test_a_glb_may_hold_its_files_or_keep_them_beside_it(self):
        document = {"buffers": [{"byteLength": 4}], "images": [{"uri": "data:image/png;base64,AA=="},
                                                             {"uri": "textures/wood.png"}]}
        model = market.unpack(zipped({"model.glb": glb(document)}), self.dir / "out")
        self.assertEqual("model.glb", model.name)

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
