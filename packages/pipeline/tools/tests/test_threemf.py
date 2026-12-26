import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from tools.core import threemf
from tools.tests.test_finishes import make_glb

# a unit right triangle in the glTF x/y plane (facing +z)
CORNERS = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]


def triangle(positions=CORNERS, indices=None, stride=12, node=None, mode=4):
    binary = b"".join(struct.pack("<3f", *p).ljust(stride, b"\xff") for p in positions)
    views = [{"buffer": 0, "byteOffset": 0, "byteLength": len(binary), "byteStride": stride}]
    accessors = [{"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3"}]
    primitive = {"attributes": {"POSITION": 0}, "mode": mode}
    if indices:
        data = struct.pack(f"<{len(indices)}H", *indices)
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)})
        accessors.append({"bufferView": 1, "componentType": 5123, "count": len(indices), "type": "SCALAR"})
        primitive["indices"] = 1
        binary += data + b"\0" * (-len(data) % 4)
    return ({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
             "nodes": [{"mesh": 0, **(node or {})}], "meshes": [{"primitives": [primitive]}],
             "buffers": [{"byteLength": len(binary)}], "bufferViews": views, "accessors": accessors}, binary)


class ThreeMfTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.glb = self.dir / "a.glb"

    def stl(self, doc, binary):
        make_glb(self.glb, doc, binary)
        report = threemf.glb_to_stl(self.glb, self.dir / "a.stl")
        data = (self.dir / "a.stl").read_bytes()
        count = struct.unpack_from("<I", data, 80)[0]
        self.assertEqual(len(data), 84 + 50 * count)
        return report, [struct.unpack_from("<12f", data, 84 + 50 * i) for i in range(count)]

    def test_axes_units_and_transforms(self):
        parent = {"translation": [0, 0, 2], "scale": [2, 2, 2]}
        _, faces = self.stl(*triangle(node=parent))
        self.assertEqual(faces[0][:3], (0, -1, 0))  # glTF +z is z-up -y
        self.assertEqual(faces[0][3:], (0, -2000, 0, 2000, -2000, 0, 0, -2000, 2000))

    def test_interleaved_indexed_and_shared_vertices(self):
        quad = [*CORNERS, (1, 0, 0), (1, 1, 0), (0, 1, 0)]
        report, faces = self.stl(*triangle(quad, stride=24))
        self.assertEqual((report["triangles"], report["vertices"], len(faces)), (2, 4, 2))
        self.assertEqual(report["size_mm"], [1000, 0, 1000])
        report, _ = self.stl(*triangle([*CORNERS, (1, 1, 0)], indices=[0, 1, 2, 1, 3, 2], stride=16))
        self.assertEqual((report["triangles"], report["vertices"]), (2, 4))

    def test_strip_and_mirror_keep_the_face_side(self):
        _, faces = self.stl(*triangle([*CORNERS, (1, 1, 0)], mode=5))
        self.assertEqual([f[:3] for f in faces], [(0, -1, 0)] * 2)
        _, faces = self.stl(*triangle(node={"scale": [-1, 1, 1]}))
        self.assertEqual(faces[0][:3], (0, -1, 0))

    def test_3mf(self):
        make_glb(self.glb, *triangle())
        threemf.glb_to_3mf(self.glb, self.dir / "a.3mf")
        ns = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
        with zipfile.ZipFile(self.dir / "a.3mf") as archive:
            self.assertEqual(archive.namelist(), ["[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"])
            for name in archive.namelist():
                ET.fromstring(archive.read(name))
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
        self.assertEqual(model.get("unit"), "millimeter")
        self.assertEqual(len(model.findall(f".//{ns}vertex")), 3)
        self.assertEqual(model.find(f".//{ns}triangle").attrib, {"v1": "0", "v2": "1", "v3": "2"})

    def test_clear_errors(self):
        def draco(doc):
            doc["meshes"][0]["primitives"][0]["extensions"] = {"KHR_draco_mesh_compression": {}}

        def meshopt(doc):
            doc["bufferViews"][0]["extensions"] = {"EXT_meshopt_compression": {}}

        def sparse(doc):
            doc["accessors"][0]["sparse"] = {"count": 1}

        def quantized(doc):
            doc["accessors"][0]["componentType"] = 5122

        def short(doc):
            doc["bufferViews"][0]["byteLength"] = 4

        def lines(doc):
            doc["meshes"][0]["primitives"][0]["mode"] = 1

        for change, message in ((draco, "Draco"), (meshopt, "meshopt"), (sparse, "sparse"),
                                (quantized, "float VEC3"), (short, "past its"), (lines, "no triangles")):
            doc, binary = triangle()
            change(doc)
            make_glb(self.glb, doc, binary)
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                threemf.glb_to_stl(self.glb, self.dir / "a.stl")


if __name__ == "__main__":
    unittest.main()
