import tempfile
import unittest
from pathlib import Path

from tools.core import glb
from tools.core.providers.blender import blender_exe
from tools.core.providers.importer import MODELS, take_model

# A tetrahedron 100 units on a side.
CORNERS = [(0, 0, 0), (100, 0, 0), (0, 100, 0), (0, 0, 100)]
FACES = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]


class ImportFormatsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_another_kind_of_file_is_refused(self):
        (self.dir / "a.txt").write_text("x")
        with self.assertRaisesRegex(ValueError, "model file"):
            take_model(self.dir / "a.txt", self.dir / "out.glb", self.dir)
        self.assertIn(".fbx", MODELS)

    @unittest.skipUnless(blender_exe(), "Blender not installed")
    def test_stl_and_obj_become_glb(self):
        stl = self.dir / "a.stl"
        stl.write_text("solid a\n" + "".join(
            "facet normal 0 0 0\nouter loop\n" + "".join("vertex %g %g %g\n" % CORNERS[i] for i in f)
            + "endloop\nendfacet\n" for f in FACES) + "endsolid a\n")
        obj = self.dir / "b.obj"
        obj.write_text("".join("v %g %g %g\n" % c for c in CORNERS)
                       + "".join("f %d %d %d\n" % tuple(i + 1 for i in f) for f in FACES))
        for source, size in ((stl, 0.1), (obj, 100)):   # an STL is read as millimetres
            out = self.dir / (source.stem + ".glb")
            take_model(source, out, self.dir)
            document = glb._load(out)[0]
            top = max(max(a["max"]) for a in document["accessors"] if a.get("max") and a["type"] == "VEC3")
            self.assertAlmostEqual(size, top, places=4, msg=source.name)


if __name__ == "__main__":
    unittest.main()
