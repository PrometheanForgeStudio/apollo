import json
import struct
import tempfile
import unittest
from pathlib import Path

from tools.core import finishes, glb


def make_glb(path, doc, binary=b""):
    body = json.dumps(doc).encode()
    body += b" " * (-len(body) % 4)
    chunk = struct.pack("<II", len(binary), glb.CHUNK_BIN) + binary if binary else b""
    path.write_bytes(struct.pack("<IIIII", glb.GLB_MAGIC, 2, 20 + len(body) + len(chunk), len(body),
                                 glb.CHUNK_JSON) + body + chunk)
    return chunk


class FinishesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.src, self.out = Path(folder.name, "a.glb"), Path(folder.name, "b.glb")
        doc = {"asset": {"version": "2.0"},
               "materials": [{"name": "paint", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 0.5]}},
                             {"name": "rubber"}, {"name": "spare"}],
               "meshes": [{"primitives": [{"attributes": {}, "material": 0}, {"attributes": {}, "material": 1}]}]}
        self.chunk = make_glb(self.src, doc, b"\x01\x02\x03\x04")

    def test_adds_variants_and_keeps_binary(self):
        report = finishes.add_finishes(self.src, self.out, [
            {"name": "Red", "materials": {"paint": [1, 0, 0.5]}},
            {"name": "Dark", "materials": {"rubber": [0, 0, 0], "spare": [0, 0, 0]}}])
        doc, rest = finishes._read(self.out)
        self.assertEqual(rest, self.chunk)
        self.assertEqual(struct.unpack_from("<I", self.out.read_bytes(), 8)[0], self.out.stat().st_size)
        self.assertEqual(report["variants"], ["Original", "Red", "Dark"])
        self.assertEqual(report["unused_materials"], ["spare"])
        self.assertIn("KHR_materials_variants", doc["extensionsUsed"])
        red = doc["materials"][3]["pbrMetallicRoughness"]["baseColorFactor"]
        self.assertEqual(red[:2] + red[3:], [1.0, 0.0, 0.5])
        self.assertAlmostEqual(red[2], 0.214041, places=5)
        first, second = (p["extensions"]["KHR_materials_variants"]["mappings"]
                         for p in doc["meshes"][0]["primitives"])
        self.assertEqual(first, [{"material": 0, "variants": [0, 2]}, {"material": 3, "variants": [1]}])
        self.assertEqual(second, [{"material": 1, "variants": [0, 1]}, {"material": 4, "variants": [2]}])
        self.assertEqual(doc["meshes"][0]["primitives"][0]["material"], 0)
        # A second lot is added beside the first; one of the same name replaces it.
        more = self.out.with_name("more.glb")
        named = finishes.variant_names(self.out)
        finishes.add_finishes(self.out, more, [{"name": "x", "materials": {"paint": {"roughness": 0.2}}}])
        self.assertEqual(finishes.variant_names(more), [*named, "x"])
        self.assertEqual(finishes.read_finishes(more)[-1]["materials"]["paint"]["roughness"], 0.2)
        finishes.only(more, self.out, "x")
        self.assertEqual(finishes.variant_names(self.out), [])

    def test_list_materials(self):
        self.assertEqual(finishes.list_materials(self.src), ["paint", "rubber", "spare"])

    def test_refuses_bad_input(self):
        ok = {"name": "Red", "materials": {"paint": [1, 0, 0]}}
        cases = {
            "'paint', 'rubber', 'spare'": [{"name": "x", "materials": {"glass": [0, 0, 0]}}],
            "is taken": [ok, dict(ok, name="red")],
            "reserved": [dict(ok, name="Original")],
            "at most 16": [dict(ok, name=str(i)) for i in range(17)],
            "from 0 to 1": [dict(ok, materials={"paint": [255, 0, 0]})],
            "at least one": [],
            "no mesh uses": [{"name": "x", "materials": {"spare": [0, 0, 0]}}],
        }
        for message, value in cases.items():
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                finishes.add_finishes(self.src, self.out, value)
        with self.assertRaisesRegex(ValueError, "new file"):
            finishes.add_finishes(self.src, self.src, [ok])
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
