"""The mesh nodes, on a real Blender. Skipped without one."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.core import workflow
from tools.core.assets import Library
from tools.core.imageops.base import Image
from tools.core.pipeline import run
from tools.core.providers import default_registry
from tools.core.providers.blender import blender_exe


def graph(*nodes, wires):
    return {"schema": workflow.SCHEMA, "id": "mesh",
            "nodes": [{"id": n, "type": t, "params": p} for n, t, p in nodes],
            "edges": [{"source": a.split(":")[0], "sourcePort": a.split(":")[1], "target": b.split(":")[0],
                       "targetPort": b.split(":")[1]} for a, b in wires]}


@unittest.skipIf(blender_exe() is None, "Blender is not installed")
class MeshNodes(unittest.TestCase):
    def run_graph(self, data):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        library = Library(Path(tmp.name))
        asset = library.create("Crate")["id"]
        pipe = workflow.compile_workflow(data)
        record = library.new_version(asset, pipe.id, {})
        record["workflow"] = data
        library.save_version(record)
        done = run(library, asset, record["version"], pipe, default_registry(), log=lambda m: None)
        self.assertEqual(done["status"], "completed", done["stages"])
        files = {name: library.asset_dir(asset) / "versions" / record["version"] / a["path"]
                 for name, a in done["artifacts"].items()}
        if not all(f.is_file() for f in files.values()):
            files = {name: next(library.asset_dir(asset).rglob(a["path"])) for name, a in done["artifacts"].items()}
        report = lambda node: json.loads(files[f"{node}:report"].read_text(encoding="utf-8"))
        return done, files, report

    def test_a_prop_leaves_at_a_set_size_as_fbx(self):
        done, files, report = self.run_graph(graph(
            ("make", "mesh.procedural", {"recipe": "crate"}), ("size", "mesh.fit", {"height": 2.5}),
            ("foot", "mesh.origin", {"x": "min"}), ("turn", "mesh.face", {"axis": "+x"}),
            ("out", "mesh.convert", {}),
            wires=[("make:mesh", "size:mesh"), ("size:mesh", "foot:mesh"), ("foot:mesh", "turn:mesh"),
                   ("turn:mesh", "out:mesh")]))
        self.assertAlmostEqual(report("size")["after"]["size_m"][1], 2.5, places=3)
        self.assertEqual(done["artifacts"]["out:file"]["kind"], "mesh.fbx")
        self.assertTrue(files["out:file"].read_bytes().startswith(b"Kaydara FBX Binary"))

    def test_maps_are_taken_and_put_back_and_the_shape_is_closed(self):
        names = ("base_color", "roughness", "metallic", "normal", "ao")
        done, files, report = self.run_graph(graph(
            ("make", "mesh.procedural", {"recipe": "barrel"}), ("uv", "mesh.unwrap", {}),
            ("take", "mesh.extract-textures", {}), ("put", "mesh.apply-textures", {}),
            ("up", "mesh.level", {}), ("close", "mesh.watertight", {"voxel_percent": 2, "flat_base": True}),
            ("stl", "mesh.convert", {"format": "stl"}),
            wires=[("make:mesh", "uv:mesh"), ("make:mesh", "take:mesh"), ("uv:mesh", "put:mesh"),
                   *((f"take:{m}", f"put:{m}") for m in names), ("put:mesh", "up:mesh"),
                   ("up:mesh", "close:mesh"), ("close:mesh", "stl:mesh")]))
        for name in names:
            self.assertTrue(files[f"take:{name}"].read_bytes().startswith(b"\x89PNG"), name)
        self.assertIn("applied", report("put")["actions"][0])
        self.assertEqual(report("close")["after"]["open_or_non_manifold_edges"], 0)
        self.assertEqual(done["artifacts"]["stl:file"]["kind"], "mesh.stl")

    def test_the_axes_are_the_ones_an_engine_shows(self):
        _, _, report = self.run_graph(graph(
            ("make", "mesh.procedural", {"recipe": "crate"}),
            ("size", "mesh.fit", {"width": 3, "height": 2, "depth": 1, "keep_proportions": False}),
            ("corner", "mesh.origin", {"x": "min", "y": "max", "z": "min"}), ("turn", "mesh.face", {"axis": "+x"}),
            wires=[("make:mesh", "size:mesh"), ("size:mesh", "corner:mesh"), ("corner:mesh", "turn:mesh")]))
        corner, turned = report("corner")["after"], report("turn")["after"]
        for got, wanted in ((corner["min_m"], (0, -2, 0)), (corner["max_m"], (3, 0, 1)),
                            # The front, +Z, now points to +X: what was depth is width, and +X went to -Z.
                            (turned["min_m"], (0, -2, -3)), (turned["max_m"], (1, 0, 0))):
            for a, b in zip(got, wanted):
                self.assertAlmostEqual(a, b, places=3, msg=f"{got} != {wanted}")

    @unittest.skipIf(Image is None, "Pillow is not installed")
    def test_the_maps_applied_are_the_maps_taken(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        colours = {"base_color": (200, 40, 40), "roughness": (64, 64, 64), "metallic": (192, 192, 192),
                   "normal": (128, 100, 255), "ao": (220, 220, 220)}
        pictures = []
        for name, colour in colours.items():
            path = Path(tmp.name) / f"{name}.png"
            Image.new("RGB", (16, 16), colour).save(path)
            pictures.append((name, "file.picture", {"path": str(path)}))
        _, files, _ = self.run_graph(graph(
            ("make", "mesh.procedural", {"recipe": "crate"}), *pictures,
            ("put", "mesh.apply-textures", {"normal_convention": "directx"}), ("take", "mesh.extract-textures", {}),
            wires=[("make:mesh", "put:mesh"), *((f"{m}:image", f"put:{m}") for m in colours),
                   ("put:mesh", "take:mesh")]))
        for name, colour in {**colours, "normal": (128, 155, 255)}.items():    # green up again
            got = Image.open(files[f"take:{name}"]).convert("RGB").getpixel((8, 8))
            self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(got, colour)), f"{name}: {got} != {colour}")


if __name__ == "__main__":
    unittest.main()
