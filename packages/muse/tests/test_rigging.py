"""Rigging and motions: what the pipelines refuse, and the vendored tools run on a small made rig."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse import glb, pipelines

from hephaestus.components import installer as components
from hephaestus.providers import ProviderStatus, StageContext, approval_needed
from muse.models.kiln_rig import provider as kiln_rig
from muse.providers.blender import blender_exe
from muse.pipelines.steps.bind_parts import bind_parts

MAKE_RIG = r'''
import sys, bpy
from mathutils import Vector
out, kind = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
B = {}
def add(n, p, h, t): B[n] = (p, Vector(h), Vector(t))
if kind == "humanoid":
    add("Hips", None, (0,0,1.0), (0,0,1.12)); add("Spine1","Hips",(0,0,1.12),(0,0,1.3)); add("Spine2","Spine1",(0,0,1.3),(0,0,1.45))
    add("Neck","Spine2",(0,0,1.45),(0,0,1.55)); add("Head","Neck",(0,0,1.55),(0,0,1.75))
    for s,x in (("Left",1),("Right",-1)):
        add(s+"Shoulder","Spine2",(.03*x,0,1.42),(.18*x,0,1.42)); add(s+"Arm",s+"Shoulder",(.18*x,0,1.42),(.45*x,0,1.42))
        add(s+"ForeArm",s+"Arm",(.45*x,0,1.42),(.7*x,0,1.42)); add(s+"Hand",s+"ForeArm",(.7*x,0,1.42),(.82*x,0,1.42))
        add(s+"UpLeg","Hips",(.11*x,0,1.0),(.11*x,-.01,.55)); add(s+"Leg",s+"UpLeg",(.11*x,-.01,.55),(.11*x,0,.1))
        add(s+"Foot",s+"Leg",(.11*x,0,.1),(.11*x,-.13,.02)); add(s+"ToeBase",s+"Foot",(.11*x,-.13,.02),(.11*x,-.2,.02))
else:
    add("Hips", None, (0,.3,.5), (0,.1,.5)); add("Spine1","Hips",(0,.1,.5),(0,-.25,.52)); add("Neck","Spine1",(0,-.25,.52),(0,-.38,.65)); add("Head","Neck",(0,-.38,.65),(0,-.55,.66))
    for s,x in (("Left",1),("Right",-1)):
        add(s+"Arm","Spine1",(.12*x,-.22,.5),(.12*x,-.19,.28)); add(s+"ForeArm",s+"Arm",(.12*x,-.19,.28),(.12*x,-.22,.06)); add(s+"Hand",s+"ForeArm",(.12*x,-.22,.06),(.12*x,-.28,.02))
        add(s+"UpLeg","Hips",(.12*x,.3,.5),(.12*x,.24,.28)); add(s+"Leg",s+"UpLeg",(.12*x,.24,.28),(.12*x,.34,.08)); add(s+"Foot",s+"Leg",(.12*x,.34,.08),(.12*x,.26,.02))
    add("Tail1","Hips",(0,.3,.52),(0,.5,.6))
arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig")); bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
for n,(p,h,t) in B.items():
    e = arm.data.edit_bones.new(n); e.head, e.tail = h, t
    if p: e.parent = arm.data.edit_bones[p]
bpy.ops.object.mode_set(mode="OBJECT")
import bmesh
from mathutils import Matrix
parts = []
for n,(p,h,t) in B.items():
    bm = bmesh.new(); d = t - h
    r = .09 if n in ("Hips","Spine1","Spine2","Head") else .04
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r, radius2=r, depth=d.length*.98,
        matrix=Matrix.Translation((h+t)/2) @ d.to_track_quat("Z","Y").to_matrix().to_4x4())
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(n, me); bpy.context.collection.objects.link(o)
    o.vertex_groups.new(name=n).add(range(len(me.vertices)), 1.0, "REPLACE"); parts.append(o)
bpy.ops.object.select_all(action="DESELECT")
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join()
body = parts[0]; body.name = "Body"; body.parent = arm
body.modifiers.new("A","ARMATURE").object = arm
# a rigid part hung off the head
bpy.ops.mesh.primitive_uv_sphere_add(radius=.02, location=(0,-.12 if kind=="humanoid" else -.55,1.65 if kind=="humanoid" else .7))
eye = bpy.context.object; eye.name = "Eye"
mw = eye.matrix_world.copy(); eye.parent = arm; eye.parent_type = "BONE"; eye.parent_bone = "Head"; eye.matrix_world = mw
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_animations=True)
'''

# Stands in for unimate.py: the "motion" is the asset itself, given back as two samples.
FAKE_UNIMATE = '''
import shutil, sys
from pathlib import Path
args = sys.argv
out = Path(args[args.index("--out") + 1]) / "samples"
out.mkdir(parents=True)
for n in (0, 1):
    shutil.copy(args[args.index("--asset") + 1], out / f"waves-rep_{n}-0.glb")
'''


def _build(pipeline, **params):
    return {s.id: s for s in pipelines.get(pipeline).build(params)}


class BuildTests(unittest.TestCase):
    def test_every_preset_has_its_clips(self):
        found = kiln_rig.catalogue()
        self.assertEqual(len(found), 22)
        for name, row in found.items():
            for take in row["takes"]:
                file = name if take == "A" else f"{name}_b"
                self.assertTrue((kiln_rig.KILN / "motions" / f"{file}.npz").is_file(), file)

    def test_an_existing_rig_is_animated_without_rigging_again(self):
        stages = _build("animate-3d", from_version="v0002", motions="walk,wave", take="b", speed="1.5", calm="yes")
        self.assertNotIn("rig", stages)
        self.assertEqual(stages["animate"].params["take"], "B")
        self.assertEqual(stages["animate"].params["speed"], 1.5)
        self.assertEqual(stages["animate"].inputs["mesh"], "bind:mesh")
        self.assertEqual(stages["validate"].inputs["mesh"], "animate:mesh")

    def test_a_quadruped_gets_gait_options(self):
        stages = _build("animate-3d", from_version="v0002", body="quadruped", motions="walk", lid_blink="Y:114",
                        period="24")
        self.assertEqual(stages["animate"].provider, "kiln-quadruped")
        self.assertEqual((stages["animate"].params["lid_blink"], stages["animate"].params["period"]), ("Y:114", 24))

    def test_a_described_motion_goes_to_unimate(self):
        stages = _build("animate-3d", from_version="v0002", text_motions="An object waves.\n\nAn object bows.")
        self.assertEqual(stages["animate"].provider, "unimate")
        self.assertEqual(stages["animate"].params["prompts"], "An object waves.\nAn object bows.")

    def test_what_cannot_be_asked(self):
        for params, why in (({}, "name the motions"), ({"motions": "moonwalk"}, "no preset motion"),
                            ({"motions": "walk,walk"}, "twice"), ({"motions": "walk", "take": "C"}, "take"),
                            ({"motions": "walk", "text_motions": "x"}, "separate versions"),
                            ({"motions": "walk", "body": "quadruped", "lid_blink": "up"}, "lid_blink")):
            with self.subTest(params), self.assertRaisesRegex(ValueError, why):
                _build("animate-3d", from_version="v0001", **params)

    def test_a_version_can_be_rigged(self):
        stages = _build("character-3d", from_version="v0001", allow_missing="RightHand",
                        **{"provider.rig": "skintokens"})
        self.assertEqual(stages["source"].params, {"version": "v0001"})
        self.assertEqual(stages["rig"].params["allow_missing"], "RightHand")


class UniMateLicenceTests(unittest.TestCase):
    def test_it_waits_for_the_person_and_installs_from_apollos_copy(self):
        self.assertEqual(approval_needed(kiln_rig.UniMate()).id, "unimate")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {
                "APOLLO_OPTINS": str(Path(tmp) / "o.json"), "KILN_UNIMATE_HOME": str(Path(tmp) / "uni")}):
            row = components.get("unimate")
            self.assertFalse(row.installable)
            self.assertIn("non-commercial", row.terms)
            with self.assertRaisesRegex(RuntimeError, "does not install"):
                components.install("unimate")
            self.assertEqual(components.command(row)[2:], [str(kiln_rig.KILN / "unimate.py"), "setup"])


@unittest.skipUnless(blender_exe(), "needs Blender")
class BlenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        script = cls.dir / "make.py"
        script.write_text(MAKE_RIG, encoding="utf-8")
        for kind in ("humanoid", "quadruped"):
            subprocess.run([blender_exe(), "--background", "--factory-startup", "--python-exit-code", "1",
                            "--python", str(script), "--", str(cls.dir / f"{kind}.glb"), kind],
                           check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def context(self, mesh, **params):
        work = Path(tempfile.mkdtemp(dir=self.dir))
        (work / "log.txt").touch()
        import dataclasses
        values = {"work_dir": work, "inputs": {"mesh": mesh}, "params": params, "log": work / "log.txt",
                  "timeout_s": 900, "cancelled": lambda: False}
        return StageContext(**{f.name: values.get(f.name) for f in dataclasses.fields(StageContext)})

    def clips(self, path):
        return sorted(a.get("name") for a in glb.read(path).animations)

    def test_loose_parts_are_bound_then_presets_add_and_replace_clips(self):
        rig = self.dir / "humanoid.glb"
        self.assertEqual(glb.rigid_parts(rig), ["Eye"])
        bound = bind_parts(None, self.context(rig)).artifacts["mesh"]
        self.assertEqual(glb.rigid_parts(bound), [])
        one = kiln_rig.KilnMotions().run(self.context(bound, motions="walk,wave")).artifacts["mesh"]
        self.assertEqual(self.clips(one), ["walk_full", "walk_loop", "wave"])
        two = kiln_rig.KilnMotions().run(self.context(one, motions="walk,jump")).artifacts["mesh"]
        self.assertEqual(self.clips(two), ["jump", "walk_full", "walk_loop", "wave"])

    def test_gaits_replace_their_own_clips(self):
        one = kiln_rig.KilnGaits().run(self.context(self.dir / "quadruped.glb", motions="idle,walk"))
        two = kiln_rig.KilnGaits().run(self.context(one.artifacts["mesh"], motions="walk"))
        self.assertEqual(self.clips(two.artifacts["mesh"]), ["idle_loop", "walk_loop"])

    def test_described_motions_end_in_one_file(self):
        fake = self.dir / "fake_unimate.py"
        fake.write_text(FAKE_UNIMATE, encoding="utf-8")
        animated = kiln_rig.KilnMotions().run(self.context(self.dir / "humanoid.glb", motions="wave"))
        ready = ProviderStatus(True, location=str(fake))
        with mock.patch.object(kiln_rig.UniMate, "detect", return_value=ready):
            made = kiln_rig.UniMate().run(self.context(animated.artifacts["mesh"], loop="no", reps=2,
                                                       prompts="An object waves.\nAn object bows."))
        self.assertEqual(self.clips(made.artifacts["mesh"]), ["bows", "waves"])
        self.assertEqual(sorted(made.artifacts), ["mesh", "sample_1_1", "sample_1_2", "sample_2_1", "sample_2_2"])

    def test_motion_is_measured(self):
        animated = kiln_rig.KilnMotions().run(self.context(self.dir / "humanoid.glb", motions="idle", loop="no"))
        out = self.dir / "motion.json"
        subprocess.run([blender_exe(), "--background", "--factory-startup", "--python-exit-code", "1", "--python",
                        str(kiln_rig.KILN / "measure_clips.py"), "--", str(animated.artifacts["mesh"]), str(out)],
                       check=True, capture_output=True)
        self.assertIn("foot_slide", json.loads(out.read_text())["idle"])


if __name__ == "__main__":
    unittest.main()
