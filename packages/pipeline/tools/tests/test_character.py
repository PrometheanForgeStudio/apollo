"""character-3d choices and the Unity bone names, without the rigger or any weights."""

from __future__ import annotations

import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.core import glb, pipelines
from tools.core.providers import ProviderStatus
from tools.core.providers.birefnet import BirefNet
from tools.core.providers.pixel_match import PixelMatch
from tools.core.pipelines.steps.unity_bone_names import _UNITY_NAMES


class CharacterPipelineTest(unittest.TestCase):
    def build(self, **params):
        return {s.id: s for s in pipelines.get("character-3d").build({"name": "x", "path": "a.glb", **params})}

    def test_rigify_stays_the_default(self):
        stages = self.build()
        self.assertEqual(stages["rig"].provider, "blender-rigify")
        self.assertNotIn("animate", stages)
        self.assertEqual(stages["validate"].inputs["mesh"], "rig:mesh")

    def test_motions_and_unity_names_follow_the_rig(self):
        stages = self.build(**{"provider.rig": "skintokens"}, motions=" idle, walk ,", bone_names="unity")
        self.assertEqual(stages["animate"].params["motions"], "idle,walk")
        self.assertEqual(stages["bone-names"].inputs["mesh"], "animate:mesh")
        self.assertEqual(stages["package"].params["main"], "bone-names:mesh")

    def test_a_generated_character_is_not_tipped_to_fit_a_box(self):
        def upright(**params):
            stages = self.build(source="image", image="a.png", **params)
            return stages["process"].params["upright"]
        self.assertEqual((upright(), upright(upright="yes")), (False, True))

    def test_a_picture_is_painted_back_unless_turned_off(self):
        with mock.patch.object(PixelMatch, "detect", return_value=ProviderStatus(True)):
            for name in ("character-3d", "prop-3d", "prop-sheet-3d"):
                stages = {s.id: s for s in pipelines.get(name).build(
                    {"name": "x", "source": "image", "image": "a.png"})}
                self.assertEqual(stages["pixel-match"].inputs["mesh"], "source:raw", name)
                after = stages["props" if name == "prop-sheet-3d" else "process"]
                self.assertEqual(after.inputs["mesh"], "pixel-match:mesh", name)
            off = pipelines.get("prop-3d").build({"name": "x", "source": "image", "image": "a.png",
                                                  "pixel_match": "no"})
            self.assertNotIn("pixel-match", [s.id for s in off])

    def test_a_back_picture_builds_from_two_views(self):
        with mock.patch.object(PixelMatch, "detect", return_value=ProviderStatus(True)):
            drawn = pipelines.get("character-3d").build(
                {"name": "x", "source": "image", "image": "a.png", "back_view": "draw"})
            given = pipelines.get("prop-3d").build(
                {"name": "x", "source": "image", "image": "a.png", "back_image": "b.png"})
        for stages, provider in ((drawn, "flux2-back-view"), (given, "file-import")):
            by_id = {s.id: s for s in stages}
            self.assertEqual(by_id["back"].provider, provider)
            self.assertEqual(by_id["source"].capability, "mesh.generate.from-views")
            self.assertEqual(by_id["source"].inputs["back"], "back-cutout:image")
            self.assertEqual(by_id["pixel-match"].inputs["picture_back"], "source:picture_back")
        with self.assertRaisesRegex(ValueError, "needs Pixal3D"):
            pipelines.get("prop-3d").build({"name": "x", "source": "image", "image": "a.png",
                                            "back_view": "draw", "provider.source": "meshy"})

    def test_side_views_need_a_back_and_mirror_without_a_left(self):
        base = {"name": "x", "source": "image", "image": "a.png"}
        with mock.patch.object(PixelMatch, "detect", return_value=ProviderStatus(True)):
            stages = {s.id: s for s in pipelines.get("character-3d").build(
                {**base, "back_view": "draw", "side_view": "draw"})}
        self.assertEqual(stages["right"].capability, "image.draw-side")
        self.assertEqual(stages["source"].inputs["right"], "right-cutout:image")
        self.assertNotIn("left", stages["source"].inputs)
        for params, why in (({"side_view": "draw"}, "go with a back view"),
                            ({"back_view": "draw", "left_image": "l.png"}, "right_image")):
            with self.assertRaisesRegex(ValueError, why):
                pipelines.get("prop-3d").build({**base, **params})

    def test_spot_fix_reuses_a_version_and_keeps_the_rest(self):
        stages = pipelines.get("character-3d").build(
            {"name": "x", "fix_version": "v0001", "spots": "fill,0,1,0.1,small", "provider.rig": "skintokens"})
        self.assertEqual([s.id for s in stages][:3], ["source", "process", "rig"])
        self.assertEqual(stages[1].provider, "spot-fix")
        with self.assertRaisesRegex(ValueError, "a spot is"):
            pipelines.get("prop-3d").build({"name": "x", "fix_version": "v0001", "spots": "fill,0,1"})

    def test_the_brush_changes_a_picture_before_anything_is_made_from_it(self):
        brushes = json.dumps([{"on": "front", "mask": "m.png", "text": "a pouch"},
                              {"on": "back", "mask": "n.png", "text": "plain leather"}])
        base = {"name": "x", "source": "image", "image": "a.png", "back_view": "draw", "brushes": brushes}
        with mock.patch.object(BirefNet, "detect", return_value=ProviderStatus(True)):
            stages = {s.id: s for s in pipelines.get("character-3d").build(dict(base))}
        self.assertEqual(stages["brush-front-1"].approval, "after")
        for later in ("cutout", "back"):
            self.assertEqual(stages[later].inputs["image"], "brush-front-1:image" if later == "cutout" else "cutout:image")
        self.assertEqual(stages["back-cutout"].inputs["image"], "brush-back-1:image")
        as_list = pipelines.get("character-3d").build({**base, "brushes": json.loads(brushes)})
        self.assertIn("brush-back-1", [s.id for s in as_list])
        with self.assertRaisesRegex(ValueError, "no back picture"):
            pipelines.get("prop-3d").build({**base, "back_view": "none"})

    def test_the_cut_out_waits_for_approval_only_when_asked(self):
        base = {"name": "x", "source": "image", "image": "a.png"}
        for installed in (True, False):
            with mock.patch.object(BirefNet, "detect", return_value=ProviderStatus(installed)):
                for name in ("prop-3d", "character-3d", "prop-sheet-3d"):
                    stages = {s.id: s for s in pipelines.get(name).build({**base, "approve_cutout": "yes"})}
                    self.assertEqual(stages["cutout"].approval, "after", name)
                plain = {s.id: s for s in pipelines.get("prop-3d").build(dict(base))}
            self.assertEqual("cutout" in plain, installed)
            if installed:
                self.assertIsNone(plain["cutout"].approval)

    def test_a_skin_repaints_the_saved_shape_and_keeps_the_rig(self):
        params = {"name": "x", "source": "image", "image": "a.png", "back_view": "draw", "skin_version": "v0001",
                  "skin": "make the boots white", "provider.rig": "skintokens", "motions": "walk",
                  "bone_names": "unity"}
        with mock.patch.object(PixelMatch, "detect", return_value=ProviderStatus(True)), \
                mock.patch.object(BirefNet, "detect", return_value=ProviderStatus(True)):
            stages = {s.id: s for s in pipelines.get("character-3d").build(params)}
        self.assertEqual(list(stages)[:6], ["base", "skin-front", "front-cutout", "skin-back", "back-cutout", "source"])
        self.assertEqual(stages["skin-front"].approval, "after")
        self.assertEqual(stages["source"].capability, "mesh.repaint.shape")
        self.assertEqual(stages["source"].inputs["original_back"], "base:input_back")
        self.assertEqual(stages["process"].inputs["paint"], "pixel-match:mesh")
        self.assertEqual(stages["rig"].inputs["final"], "base:final")
        self.assertNotIn("animate", stages)          # the rig and its motions come with the old model
        self.assertEqual((stages["validate"].inputs["mesh"], stages["package"].params["main"]),
                         ("rig:mesh", "rig:mesh"))
        self.assertIsNotNone(params["skin_seed"])
        with mock.patch.object(BirefNet, "detect", return_value=ProviderStatus(True)):
            prop = [s.id for s in pipelines.get("prop-3d").build({"name": "x", "skin_version": "v0001", "skin": "red"})]
            self.assertNotIn("rig", prop)
            self.assertNotIn("skin-back", prop)
            with self.assertRaisesRegex(ValueError, "what to change"):
                pipelines.get("prop-3d").build({"name": "x", "skin_version": "v0001"})

    def test_new_paint_leaves_the_rest_of_the_model_alone(self):
        def build(colour: bytes) -> bytes:
            mesh, weights = b"\x01\x02\x03\x04" * 2, b"\x09" * 8
            binary = mesh + colour.ljust(8, b"\0") + weights
            doc = {"buffers": [{"byteLength": len(binary)}],
                   "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 8},
                                   {"buffer": 0, "byteOffset": 8, "byteLength": len(colour)},
                                   {"buffer": 0, "byteOffset": 16, "byteLength": 8}],
                   "images": [{"bufferView": 1, "mimeType": "image/png"}], "textures": [{"source": 0}],
                   "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}]}
            body = json.dumps(doc).encode()
            body += b" " * (-len(body) % 4)
            return (struct.pack("<4sII", b"glTF", 2, 28 + len(body) + len(binary)) + struct.pack("<I4s", len(body), b"JSON")
                    + body + struct.pack("<I4s", len(binary), b"BIN\0") + binary)

        with tempfile.TemporaryDirectory() as tmp:
            old, new, out = (Path(tmp) / n for n in ("old.glb", "new.png", "out.glb"))
            old.write_bytes(build(b"old"))
            new.write_bytes(b"a longer new picture")
            glb.repaint(old, out, {"colour": new, "orm": new})     # no roughness map: colour only
            doc, binary = glb.load(out)
        views = [binary[v["byteOffset"]:v["byteOffset"] + v["byteLength"]] for v in doc["bufferViews"]]
        self.assertEqual(views, [b"\x01\x02\x03\x04" * 2, b"a longer new picture", b"\x09" * 8])
        self.assertTrue(all(v["byteOffset"] % 4 == 0 for v in doc["bufferViews"]))

    def test_motions_need_the_learned_rig(self):
        for params in ({"motions": "walk"}, {"bone_names": "unity"}):
            with self.assertRaises(ValueError):
                self.build(**params)

    def test_unity_names_stay_unique_on_the_rig_chain(self):
        rig = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head", "LeftShoulder", "LeftArm", "LeftForeArm",
               "LeftHand", "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase"]
        names = [_UNITY_NAMES.get(n, n) for n in rig]
        self.assertEqual(len(set(names)), len(names))
        self.assertEqual(names[1:4], ["Spine", "Chest", "UpperChest"])

    def test_renaming_bones_changes_names_only(self):
        body = json.dumps({"nodes": [{"name": "LeftUpLeg"}, {"name": "Head"}],
                           "animations": [{"channels": [{"target": {"node": 0}}]}]}).encode()
        body += b" " * (-len(body) % 4)
        data = struct.pack("<4sIII4s", b"glTF", 2, 20 + len(body), len(body), b"JSON") + body
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "a.glb", Path(tmp) / "b.glb"
            source.write_bytes(data)
            self.assertEqual(glb.rename_nodes(source, target, _UNITY_NAMES), 1)
            out = target.read_bytes()
            doc = json.loads(out[20:20 + struct.unpack_from("<I", out, 12)[0]])
            self.assertEqual([n["name"] for n in doc["nodes"]], ["LeftUpperLeg", "Head"])
            self.assertEqual(doc["animations"][0]["channels"][0]["target"]["node"], 0)
            self.assertEqual(glb.rename_nodes(target, target, {None: "x"}, kind="animations"), 1)


if __name__ == "__main__":
    unittest.main()
