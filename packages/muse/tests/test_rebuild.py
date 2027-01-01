"""Rebuilding a heavy mesh, in Blender."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from hephaestus import procs
from hephaestus.providers import StageContext
from muse.providers.blender import BlenderLods, BlenderProcessor

# A large ball with many loose ones a few voxels wide around it, as a decode leaves debris.
MAKE = """import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=1)
bpy.context.object.data.materials.append(bpy.data.materials.new("skin"))
skin = bpy.context.object.data.materials[0]
skin.use_nodes = True
for i in range(40):
    at = (1.3 + 0.05 * (i % 5), -0.5 + 0.1 * (i // 5), 0.04 * (i % 3))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.006 + 0.001 * (i % 8), location=at)
    bpy.context.object.data.materials.append(skin)
bpy.ops.export_scene.gltf(filepath={out!r}, export_format="GLB")
"""


@unittest.skipUnless(BlenderLods().detect().installed, "needs Blender")
class RebuildTest(unittest.TestCase):
    def test_tiny_loose_pieces_leave_no_open_edges(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            source, script = work / "debris.glb", work / "make.py"
            script.write_text(MAKE.format(out=str(source)))
            procs.run([BlenderLods().detect().location, "-b", "--factory-startup", "--python", script],
                      work / "log.txt")
            out = BlenderProcessor().run(StageContext(
                "process", "mesh.process", work, {"mesh": source},
                {"cleanup": "rebuild", "max_triangles": 2000, "max_texture_px": 256},
                work / "log.txt", lambda: False))
            self.assertTrue(any(a.startswith("rebuilt") for a in out.metadata["actions"]), out.metadata["actions"])
            self.assertEqual(out.metadata["after"]["open_or_non_manifold_edges"], 0)


if __name__ == "__main__":
    unittest.main()
