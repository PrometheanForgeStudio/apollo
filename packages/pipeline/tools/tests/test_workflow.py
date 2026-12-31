"""apollo.workflow/1: what it refuses, what it compiles to, and what a built-in pipeline exports."""

import copy
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.core.workflow import versions, writing
from tools.core import audio_pipelines, build_scripts, pipelines, surface_pipelines, workflow, workflow_library  # noqa: F401
from tools.core.pipelines import PIPELINES
from tools.core.approvals import set_approval
from tools.core.assets import Library
from tools.core.pipeline import PlanError, Stage, StageFailed, run
from tools.core.providers.birefnet import BirefNet
from tools.core.providers.pixal3d import Pixal3D
from tools.core.providers.pixel_match import PixelMatch
from tools.core.providers import (Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput,
                                  default_registry)
from tools.core.pipeline import Pipeline
from tools.core.pipelines.steps.rigged_version import _four_legged
from tools.core.pipelines.steps import rigged_version


def node(nid: str, kind: str, **more) -> dict:
    return {"id": nid, "type": kind, **more}


def edge(source: str, out: str, target: str, port: str) -> dict:
    return {"source": source, "sourcePort": out, "target": target, "targetPort": port}


def graph(nodes: list[dict], edges: list[dict]) -> dict:
    return {"schema": workflow.SCHEMA, "id": "toy", "nodes": nodes, "edges": edges}


GOOD = graph([node("measure", "mesh.inspect"), node("file", "file.mesh", params={"path": "a.glb"})],
             [edge("file", "mesh", "measure", "mesh")])


class Templates(unittest.TestCase):
    def test_a_template_takes_the_budget_of_the_assets_detail_tier(self):
        def budget(asset):
            graph = workflow_library.build("prop-3d", asset)
            return next(n for n in graph["nodes"] if n["type"] == "mesh.process")["params"]["max_triangles"]

        plain = budget(None)
        self.assertNotEqual(budget({"category": "prop", "tier": "detailed"}), plain)
        self.assertNotEqual(budget({"category": "prop", "tier": "detailed", "kind": "hero"}),
                            budget({"category": "prop", "tier": "detailed"}))
        self.assertEqual(budget({"category": "prop", "tier": "detailed", "target": "print"}), plain)

    def test_templates_that_need_a_version_say_so(self):
        needs = {t["id"] for t in workflow_library.listing() if t["needs_version"]}
        self.assertLessEqual({"animate-3d", "change-3d", "finishes-3d"}, needs)
        self.assertNotIn("prop-3d", needs)


class Check(unittest.TestCase):
    def refused(self, why: str, change) -> None:
        data = copy.deepcopy(GOOD)
        change(data)
        with self.assertRaisesRegex(PlanError, why):
            workflow.compile_workflow(data)

    def test_stages_come_in_the_order_of_the_connections(self):
        pipe = workflow.compile_workflow(GOOD)
        self.assertEqual([s.id for s in pipe.build({})], ["file", "measure"])
        self.assertEqual(pipe.id, "workflow-toy")
        self.assertEqual(pipe.main_artifact, "file:source")

    def test_what_is_refused(self):
        self.refused("schema", lambda d: d.update(schema="apollo.workflow/2"))
        self.refused("id must be", lambda d: d.update(id="../up"))
        self.refused("no node type", lambda d: d["nodes"][0].update(type="shell"))
        self.refused("cache is not supported", lambda d: d["nodes"][0].update(cache=True))
        self.refused("made_in_apollo is not supported",
                     lambda d: d["nodes"][1]["params"].update(made_in_apollo=True))
        self.refused("path is required", lambda d: d["nodes"][1].update(params={}))
        self.refused("reserved", lambda d: d["nodes"].append(node("lods", "file.mesh", params={"path": "b"})))
        self.refused("nothing is connected", lambda d: d.update(edges=[]))
        self.refused("two connections", lambda d: d["edges"].append(d["edges"][0]))
        self.refused("does not fit", lambda d: d.update(
            nodes=[*d["nodes"], node("cut", "image.remove-background")],
            edges=[*d["edges"], edge("file", "mesh", "cut", "image")]))
        self.refused("circle", lambda d: d.update(
            nodes=[node("a", "mesh.process"), node("b", "mesh.process")],
            edges=[edge("a", "mesh", "b", "mesh"), edge("b", "mesh", "a", "mesh")]))

    def test_run_params_take_only_what_names_the_run(self):
        params = workflow.run_params({}, {}, {"engine": "unity"}, {"name": "Crate"})
        self.assertEqual(params, {"engine": "unity", "name": "Crate"})
        with self.assertRaisesRegex(ValueError, "in its file"):
            workflow.run_params({}, {}, {"max_triangles": "10"}, {"name": "Crate"})


class ForAnEditor(unittest.TestCase):
    def test_every_node_type_is_described(self):
        types = workflow.node_types()
        self.assertEqual(set(types), set(workflow.NODE_TYPES))
        self.assertEqual(types["mesh.inspect"]["inputs"], {"mesh": "mesh"})
        self.assertIn("commercial-clear", types["file.mesh"]["params"]["licence"]["choices"])
        self.assertTrue(types["file.mesh"]["params"]["path"]["required"])
        for kind in types.values():
            self.assertTrue(kind["title"])
        self.assertTrue(types["text.script"]["params"]["script"]["lines"])
        self.assertFalse(types["file.mesh"]["params"]["path"]["lines"])
        json.dumps(types)  # the server passes it on as it is
        # A script node's name is fixed, so a workflow has one of each.
        self.assertEqual((types["text.script"]["only"], types["mesh.change"]["only"]), ("script", "change"))


class Export(unittest.TestCase):
    def test_the_export_builds_the_same_stages(self):
        def shape(stages):
            return [(s.id, s.title, s.capability, s.provider, s.inputs, s.approval, s.marks, s.optional, s.timeout_s,
                     {k: v for k, v in s.params.items() if v is not None}) for s in stages]

        for source in ({"source": "procedural"}, {"source": "import", "path": "a.glb"}):
            params = {**source, "name": "crate", "seed": 7, "engine": "godot"}
            data = writing.export(pipelines.get("prop-3d"), params)
            built = pipelines.get("prop-3d").build(dict(params))
            again = workflow.compile_workflow(data).build(dict(params))
            self.assertEqual(shape(again), shape(built))

    def test_a_stage_with_no_node_type_is_named_not_left_out(self):
        made = Pipeline("odd", "Odd", "prop", "", [], lambda p: [
            Stage("first", capability="mesh.knit", provider="knitter"),
            Stage("second", capability="mesh.knit", provider="knitter")], "first:mesh")
        with self.assertRaisesRegex(PlanError, "no node type for first, second"):
            writing.export(made, {})

    def test_the_2d_and_audio_pipelines_are_workflows(self):
        def shape(stages, seeded):
            return [(s.id, s.title, s.capability, s.provider, s.inputs, s.approval, s.marks, s.optional, s.timeout_s,
                     getattr(s.builtin, "__qualname__", None),
                     {k: v for k, v in s.params.items() if v is not None and (seeded or k != "seed")}) for s in stages]

        parts = [{"name": "arm", "box": [0.1, 0.2, 0.4, 0.6]},
                 {"name": "leg", "box": [0.5, 0.5, 0.9, 0.9], "from": "v0001"}]
        cases = {
            "sprite-2d": [{"prompt": "a knight", "variations": 3}, {"source": "import", "image": "a.png"},
                          {"prompt": "a knight", "style": "pixel", "redraw": "yes"},
                          {"parts_version": "v0001", "parts": parts}],
            "tileset-2d": [{"prompt": "grass\nstone path"}, {"prompt": "grass", "style": "pixel", "engine": "generic"},
                           {"source": "import", "image": "a.png"}],
            "texture-pbr": [{"prompt": "oak planks"}, {"source": "import", "image": "a.png"}],
            "music": [{"prompt": "boss fight"}, {"source": "import", "audio": "a.wav", "loop": "no"}],
            "sfx": [{"variations": 3}, {"source": "prompt", "prompt": "door", "variations": 2},
                    {"source": "import", "audio": "a.wav"}],
        }
        for name, given in cases.items():
            for case in given:
                with self.subTest(name, **{"case": str(case)}):
                    params = {"name": "thing", "engine": "godot", **case}
                    data = writing.export(pipelines.get(name), params)
                    seeded = "parts_version" not in case    # those steps do not take the run's seed
                    built = pipelines.get(name).build({**params, "seed": 41})
                    again = workflow.compile_workflow(data)
                    stages = again.build({"name": "thing", "engine": params["engine"], "seed": 41})
                    self.assertEqual(shape(stages, seeded), shape(built, seeded))
                    self.assertEqual(again.main_artifact, pipelines.get(name).main_artifact)

    def test_a_framed_prompt_is_asked_for_without_its_frame(self):
        data = writing.export(pipelines.get("texture-pbr"), {"prompt": "oak planks"})
        self.assertEqual(data["inputs"]["prompt"]["default"], "oak planks")
        drawn = workflow.compile_workflow(data).build({"prompt": "slate"})[0]
        self.assertIn("slate, flat surface material", drawn.params["prompt"])
        self.assertEqual(drawn.title, "Draw slate")


class Inputs(unittest.TestCase):
    def data(self, inputs=None, **params) -> dict:
        given = {"path": {"input": "model"}, **params}
        return {**graph([node("file", "file.mesh", params=given)], []),
                "inputs": {"model": {"title": "Model"}} if inputs is None else inputs}

    def params(self, data: dict, **given) -> dict:
        return workflow.compile_workflow(data).build(given)[0].params

    def test_a_run_gives_what_the_file_leaves_open(self):
        self.assertEqual(self.params(self.data(), model="a.glb")["path"], "a.glb")
        with self.assertRaisesRegex(ValueError, r"give model \(Model\)"):
            self.params(self.data())
        self.assertEqual(self.params(self.data({"model": {"default": "d.glb"}}))["path"], "d.glb")
        self.assertEqual(workflow.placeholders(self.data()), {"model": "<model>"})

    def test_a_number_given_for_text_stays_as_typed(self):
        self.assertEqual(self.params(self.data(), model=42)["path"], "42")

    def test_what_is_refused(self):
        cases = [(self.data({}), "not declared"),
                 (self.data({"model": {}, "other": {}}), "not used"),
                 (self.data({"model": {"default": 3}}), "default must be str"),
                 (self.data({"model": {"kind": "x"}}), "kind is not supported")]
        for data, message in cases:
            with self.subTest(message), self.assertRaisesRegex(PlanError, message):
                workflow.compile_workflow(data)

    def test_a_licence_does_not_follow_to_another_file(self):
        fixed = self.data({"model": {"default": "mine.glb"}}, licence="own")
        self.assertEqual(self.params(fixed)["licence"], "own")
        self.assertEqual(self.params(fixed, model="theirs.glb")["licence"], "unknown")
        asked = self.data({"model": {}, "licence": {"default": "own"}}, licence={"input": "licence"})
        self.assertEqual(self.params(asked, model="a.glb")["licence"], "unknown")
        self.assertEqual(self.params(asked, model="a.glb", licence="cc0")["licence"], "cc0")
        carried = {"model": "a.glb", "licence": "cc0"}
        again = workflow.run_params(asked, carried, {"model": "b.glb"}, {"name": "x"})
        self.assertNotIn("licence", again)
        self.assertEqual(workflow.run_params(asked, carried, {}, {"name": "x"})["licence"], "cc0")

    def test_an_exported_file_is_asked_for_at_run_time(self):
        data = writing.export(pipelines.get("prop-3d"), {"source": "import", "path": "a.glb"})
        self.assertEqual(data["inputs"]["path"]["default"], "a.glb")
        self.assertEqual(self.params(data, path="b.glb")["path"], "b.glb")


class Props(unittest.TestCase):
    def test_the_prop_pipelines_are_workflows(self):
        def shape(stages):
            return [(s.id, s.title, s.capability, s.provider, s.inputs, s.approval, s.marks, s.optional, s.timeout_s,
                     getattr(s.builtin, "__qualname__", None),
                     {k: v for k, v in s.params.items() if v is not None}) for s in stages]

        brushes = [{"on": "front", "mask": "m.png", "text": "a hat"}, {"on": "back", "mask": "n.png", "text": "a bag"}]
        picture = {"source": "image", "image": "a.png"}
        cases = {
            "prop-3d": [{}, {"source": "kiln", "kiln_source": "a.kiln.yaml"},
                        {"source": "addon", "addon": "x", "addon_tool": "y"}, {"source": "import", "path": "a.glb"},
                        picture, {"lods": "2", "web_copy": "yes"}, {"engine": "generic"},
                        {**picture, "back_view": "draw", "side_view": "draw", "approve_cutout": "yes",
                         "brushes": brushes},
                        {**picture, "back_image": "b.png", "right_image": "r.png", "left_image": "l.png",
                         "image_licence": "cc0"}],
            "prop-3d-from-brief": [{"brief": "a red barrel"}, {"brief": "a barrel", "views": "none"},
                                   {"brief": "a barrel", "picture_model": "qwen", "lods": "1"}],
            "prop-sheet-3d": [{"image": "a.png"}, {"source": "import", "path": "a.glb", "web_copy": "yes"}],
        }
        # What is installed decides some steps: try both, on any machine.
        for installed in (True, False):
            with mock.patch.object(BirefNet, "detect", lambda self: ProviderStatus(installed)), \
                    mock.patch.object(PixelMatch, "detect", lambda self: ProviderStatus(installed)), \
                    mock.patch.object(Pixal3D, "detect", lambda self: ProviderStatus(False)):
                for name, given in cases.items():
                    for case in given:
                        with self.subTest(name, installed=installed, case=str(case)):
                            params = {"name": "thing", "engine": "godot", **case}
                            data = writing.export(pipelines.get(name), dict(params))
                            built = pipelines.get(name).build({**params, "seed": 41})
                            pipe = workflow.compile_workflow(data)
                            again = pipe.build({"name": "thing", "engine": params["engine"], "seed": 41})
                            self.assertEqual(shape(again), shape(built))
                            self.assertEqual(pipe.main_artifact, pipelines.get(name).main_artifact)

    def test_each_file_has_its_own_licence_input(self):
        data = writing.export(pipelines.get("prop-3d"), {"source": "image", "image": "a.png",
                                                          "back_image": "b.png", "image_licence": "cc0"})
        stages = {s.id: s for s in workflow.compile_workflow(data).build({"back-path": "other.png"})}
        self.assertEqual(stages["reference"].params["licence"], "cc0")
        self.assertEqual(stages["back"].params["licence"], "unknown")

    def test_the_web_gives_a_tool_that_reads_files_none(self):
        for kind, params, why in (("mesh.addon", {"addon": "x", "tool": "y", "inputs": "f=/etc/x"}, "add-on"),
                                  ("mesh.kiln", {"source": "/x.kiln.yaml"}, "Kiln source")):
            stages = workflow.compile_workflow(graph([node("m", kind, params=params)], [])).build({})
            with self.subTest(kind), self.assertRaisesRegex(PlanError, why):
                workflow.refuse_files(stages, ["."])

    def test_a_brush_mask_is_only_a_mask(self):
        data = graph([node("m", "file.mask", params={"path": "m.png"}), node("c", "image.remove-background")],
                     [edge("m", "mask", "c", "image")])
        with self.assertRaisesRegex(PlanError, "does not fit"):
            workflow.compile_workflow(data)


class Characters(unittest.TestCase):
    def test_the_character_pipelines_are_workflows(self):
        def shape(stages):
            return [(s.id, s.title, s.capability, s.provider, s.inputs, s.approval, s.marks, s.optional, s.timeout_s,
                     getattr(s.builtin, "__qualname__", None),
                     # "auto" is what the clean-up does when nothing is said.
                     {k: v for k, v in s.params.items() if v is not None and (k, v) != ("cleanup", "auto")})
                    for s in stages]

        picture = {"source": "image", "image": "a.png"}
        cases = {
            "character-3d": [
                {"path": "a.glb"},
                {"path": "a.glb", "provider.rig": "skintokens", "motions": "walk,idle", "bone_names": "unity",
                 "web_copy": "yes", "facing": "left", "lids": "L,R"},
                {"path": "a.glb", "body": "quadruped", "motions": "walk", "period": 20},
                picture, {**picture, "back_view": "draw", "side_view": "draw"},
                {**picture, "hero_face": "yes", "neck_cut": 80},
                {"from_version": "v0001"},
                {"graft_version": "v0001"},
                {"joint_version": "v0001", "joints": "Head=0,1,0", "provider.rig": "skintokens"}],
            "animate-3d": [
                {"from_version": "v0001", "motions": "walk,idle"},
                {"from_version": "v0001", "motions": "walk", "body": "quadruped", "web_copy": "yes"},
                {"from_version": "v0001", "text_motions": "An object waves."},
                {"from_version": "v0001", "text_motions": "An object waves.", "text_seed": 4}],
        }
        for installed in (True, False):
            with mock.patch.object(BirefNet, "detect", lambda self: ProviderStatus(installed)), \
                    mock.patch.object(PixelMatch, "detect", lambda self: ProviderStatus(installed)), \
                    mock.patch.object(Pixal3D, "detect", lambda self: ProviderStatus(False)):
                for name, given in cases.items():
                    for case in given:
                        with self.subTest(name, installed=installed, case=str(case)):
                            params = {"name": "thing", "engine": "godot", "seed": 41, **case}
                            data = writing.export(pipelines.get(name), dict(params))
                            built = pipelines.get(name).build(dict(params))
                            pipe = workflow.compile_workflow(data)
                            again = pipe.build({"name": "thing", "engine": "godot", "seed": 41})
                            self.assertEqual(shape(again), shape(built))
                            checked = next(s.inputs["mesh"] for s in built if s.id == "validate")
                            self.assertEqual(pipe.main_artifact, checked)

    def test_a_text_motion_keeps_the_tools_own_seed(self):
        data = writing.export(pipelines.get("animate-3d"),
                               {"from_version": "v0001", "text_motions": "An object waves."})
        stages = {s.id: s for s in workflow.compile_workflow(data).build({"seed": 41})}
        self.assertIsNone(stages["animate"].params.get("seed"))

    def test_a_rig_a_workflow_made_is_still_known_to_stand_on_four_legs(self):
        old = {"main_artifact": "rig:mesh", "artifacts": {"rig:mesh": {"kind": "mesh.glb"}}, "params": {},
               "workflow": graph([node("rig", "mesh.rig", params={"body": "quadruped"})], [])}
        state = mock.Mock(record={"asset_id": "dog"})
        state.library.get_version.return_value = old
        ctx = mock.Mock(params={"version": "v0001", "rigged": "humanoid"})
        with mock.patch.object(rigged_version, "take", return_value=(old, {"mesh": "m.glb"}, {}, [])), \
                mock.patch.object(rigged_version.glb, "load", return_value=({"skins": [1]}, b"")):
            with self.assertRaisesRegex(StageFailed, "four legs"):
                rigged_version.rigged_version(state, ctx)

    def test_four_legs_are_known_however_a_workflow_said_them(self):
        def version(node_params, given=None, default=None):
            rig = graph([node("rig", "mesh.rig", params=node_params)], [])
            if default:
                rig["inputs"] = {"legs": {"default": default}}
            return {"params": given or {}, "workflow": rig}

        legs = {"body": {"input": "legs"}}
        self.assertTrue(_four_legged(version(legs, given={"legs": "quadruped"})))
        self.assertTrue(_four_legged(version(legs, default="quadruped")))
        self.assertTrue(_four_legged(version({"rigged": "quadruped"})))
        self.assertFalse(_four_legged(version(legs, given={"legs": "humanoid"}, default="quadruped")))
        self.assertFalse(_four_legged(version({})))

    def test_a_web_copy_is_packaged_whatever_its_node_is_called(self):
        data = graph([node("a", "file.mesh", params={"path": "a.glb"}), node("small", "mesh.compress"),
                      node("out", "engine.export")],
                     [edge("a", "mesh", "small", "mesh"), edge("a", "mesh", "out", "mesh"),
                      edge("small", "mesh", "out", "web")])
        stages = {s.id: s for s in workflow.compile_workflow(data).build({})}
        self.assertEqual(stages["package"].inputs, {"web": "small:mesh"})


class Changes(unittest.TestCase):
    def test_the_change_pipelines_are_workflows(self):
        def shape(stages):
            # "auto" and "" are what these do when nothing is said.
            return [(s.id, s.title, s.capability, s.provider, s.inputs, s.approval, s.marks, s.optional, s.timeout_s,
                     getattr(s.builtin, "__qualname__", None),
                     {k: v for k, v in s.params.items()
                      if v is not None and (k, v) not in (("cleanup", "auto"), ("textures", ""))})
                    for s in stages]

        fix = {"fix_version": "v0001", "spots": "fill,0,0,0,small"}
        skin = {"skin_version": "v0001", "skin": "make it gold", "skin_seed": 5}
        cases = {
            "change-3d": [{"change_version": "v0001", "script": "print(1)"},
                          {"change_version": "v0001", "script": "print(1)", "textures": "wood:1k",
                           "engine": "generic"}],
            "create-3d": [{"script": "print(1)"}],
            "copy-3d": [{"path": "a.glb"}, {"path": "a.glb", "base_version": "v0001"},
                        {"from_asset": "x", "from_version": "v0002", "max_triangles": 100}],
            "finishes-3d": [{"change_version": "v0001",
                             "finishes": '[{"name": "Red", "materials": {"Paint": [1, 0, 0]}}]'}],
            "prop-3d": [fix, skin, {**skin, "back_view": "draw", "web_copy": "yes", "lods": "2"}],
            "character-3d": [fix, skin, {**skin, "back_view": "draw", "web_copy": "yes"},
                             {**fix, "provider.rig": "skintokens", "motions": "walk"}],
        }
        for installed in (True, False):
            with mock.patch.object(BirefNet, "detect", lambda self: ProviderStatus(True)), \
                    mock.patch.object(PixelMatch, "detect", lambda self: ProviderStatus(installed)), \
                    mock.patch.object(Pixal3D, "detect", lambda self: ProviderStatus(False)):
                for name, given in cases.items():
                    for case in given:
                        with self.subTest(name, installed=installed, case=str(case)):
                            params = {"name": "thing", "engine": "godot", "seed": 41, **case}
                            data = writing.export(pipelines.get(name), dict(params))
                            built = pipelines.get(name).build(dict(params))
                            pipe = workflow.compile_workflow(data)
                            again = pipe.build({"name": "thing", "engine": params["engine"], "seed": 41})
                            self.assertEqual(shape(again), shape(built))
                            ids = {s.id for s in built}
                            self.assertEqual([r for s in built for r in s.inputs.values()
                                              if r.split(":")[0] not in ids], [])

    def script(self, step: str = "change", text: str = "script", **more) -> dict:
        return graph([node(text, "text.script", params={"script": "print(1)"}), node(step, "mesh.change", **more)],
                     [edge(text, "script", step, "script")])

    def test_a_script_always_waits_for_a_person(self):
        stages = {s.id: s for s in workflow.compile_workflow(self.script()).build({})}
        self.assertEqual(stages["change"].approval, "before")
        with self.assertRaisesRegex(PlanError, "approval cannot be 'none'"):
            workflow.compile_workflow(self.script(approval="none"))

    def test_a_script_node_cannot_hide_under_another_name(self):
        # The server keeps agents from approving `change`, and the asset page shows `script`.
        with self.assertRaisesRegex(PlanError, "must be called 'change'"):
            workflow.compile_workflow(self.script(step="tidy"))
        with self.assertRaisesRegex(PlanError, "must be called 'script'"):
            workflow.compile_workflow(self.script(text="notes"))

    def test_the_web_cannot_copy_a_model_from_outside_the_project(self):
        stages = workflow.compile_workflow(graph([node("c", "mesh.copy", params={"path": "/elsewhere/a.glb"})],
                                                 [])).build({})
        with self.assertRaisesRegex(PlanError, "not inside the project"):
            workflow.refuse_files(stages, ["."])

    def test_only_a_copy_over_a_version_has_a_before(self):
        data = graph([node("c", "mesh.copy", params={"path": "a.glb"}), node("k", "rig.still-there")],
                     [edge("c", "before", "k", "before"), edge("c", "mesh", "k", "after")])
        with self.assertRaisesRegex(PlanError, "before needs base_version"):
            workflow.compile_workflow(data)


class Market(unittest.TestCase):
    def test_the_marketplace_pipeline_is_a_workflow(self):
        def shape(stages):
            return [(s.id, s.title, s.capability, s.provider, s.inputs, s.approval, s.marks, s.optional, s.timeout_s,
                     getattr(s.builtin, "__qualname__", None),
                     {k: v for k, v in s.params.items() if v is not None}) for s in stages]

        params = {"name": "thing", "engine": "godot", "seed": 41, "source": "sketchfab", "model_id": "abc123"}
        data = writing.export(pipelines.get("market-3d"), dict(params))
        pipe = workflow.compile_workflow(data)
        self.assertEqual(shape(pipe.build({"seed": 41, "engine": "godot"})),
                         shape(pipelines.get("market-3d").build(dict(params))))
        self.assertEqual(pipe.main_artifact, "download:mesh")
        other = {s.id: s for s in pipe.build({"model_id": "def456"})}
        self.assertEqual(other["listing"].params["model_id"], "def456")

    def fetch(self, listing: str = "listing", download: str = "download", **more) -> dict:
        return graph([node(listing, "market.listing", params={"source": "sketchfab", "model_id": "abc"}),
                      node(download, "market.download", **more)],
                     [edge(listing, "listing", download, "listing")])

    def test_a_download_always_waits_for_a_person_who_can_see_the_listing(self):
        stages = {s.id: s for s in workflow.compile_workflow(self.fetch()).build({})}
        self.assertEqual(stages["download"].approval, "before")
        with self.assertRaisesRegex(PlanError, "approval cannot be 'none'"):
            workflow.compile_workflow(self.fetch(approval="none"))
        with self.assertRaisesRegex(PlanError, "must be called 'download'"):
            workflow.compile_workflow(self.fetch(download="get"))
        with self.assertRaisesRegex(PlanError, "must be called 'listing'"):
            workflow.compile_workflow(self.fetch(listing="page"))

    def test_source_offers_the_marketplaces_only_on_a_listing(self):
        types = workflow.node_types()
        self.assertIn("polypizza", types["market.listing"]["params"]["source"]["choices"])
        self.assertEqual(types["mesh.kiln"]["params"]["source"]["choices"], [])


class StartingPoints(unittest.TestCase):
    def test_what_another_run_gives_another_of_is_asked_for(self):
        finishes = '[{"name": "Red", "materials": {"Paint": [1, 0, 0]}}]'
        for name, params, asked in (
                ("animate-3d", {"from_version": "v0001", "motions": "walk"}, {"version", "motions"}),
                ("change-3d", {"change_version": "v0001", "script": "print(1)"}, {"version", "script"}),
                ("create-3d", {"script": "print(1)"}, {"script"}),
                ("finishes-3d", {"change_version": "v0001", "finishes": finishes}, {"version", "finishes"})):
            with self.subTest(name):
                data = writing.export(pipelines.get(name), params)
                self.assertEqual(set(data["inputs"]), asked)

    def test_a_run_gives_the_version_and_the_script(self):
        data = writing.export(pipelines.get("change-3d"), {"change_version": "v0001", "script": "print(1)"})
        stages = {s.id: s for s in workflow.compile_workflow(data).build(
            {"version": "v0007", "script": "print(2)\nprint(3)"})}
        self.assertEqual(stages["base"].params["version"], "v0007")
        self.assertEqual(stages["script"].params["script"], "print(2)\nprint(3)")
        self.assertEqual(stages["change"].approval, "before")
        with self.assertRaisesRegex(ValueError, "at most"):
            workflow.compile_workflow(data).build({"script": "x" * 20_001})


class Connections(unittest.TestCase):
    def test_the_module_imports_on_its_own(self):
        root = Path(__file__).resolve().parents[2]
        done = subprocess.run([sys.executable, "-c", "import tools.core.workflow"], cwd=root, capture_output=True)
        self.assertEqual(done.returncode, 0, done.stderr.decode())

    def test_what_is_refused(self):
        audio = node("a", "file.audio", params={"path": "a.wav"})
        cases = [
            (graph([node("t", "image.tiles")], []), r"connected to image_\*"),
            (graph([audio, node("c", "check.audio")], [edge("a", "audio", "c", "audio_x")]), "no such port"),
            (graph([audio, node("c", "check.audio"), node("d", "check.audio")],
                   [edge("a", "audio", "c", "audio_1"), edge("a", "audio", "d", "audio_1")]), "one check node"),
            (graph([node("m", "file.picture", params={"path": "a.png"}), node("maps", "image.material"),
                    node("c", "check.tileset")],
                   [edge("m", "image", "maps", "image"), edge("maps", "layout", "c", "layout")]), "does not fit"),
        ]
        for data, message in cases:
            with self.subTest(message), self.assertRaisesRegex(PlanError, message):
                workflow.compile_workflow(data)


class Run(unittest.TestCase):
    def test_a_version_keeps_its_workflow_and_resumes_from_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.png"
            src.write_bytes(b"picture")
            data = graph([node("file", "file.picture", params={"path": str(src)}, approval="after")], [])
            lib = Library(Path(tmp) / "lib")
            asset = lib.create("Crate")["id"]
            pipe = workflow.compile_workflow(data)
            record = lib.new_version(asset, pipe.id, {})
            record["workflow"] = data
            lib.save_version(record)
            done = run(lib, asset, record["version"], versions.pipeline_of(record), default_registry(),
                       log=lambda m: None)
            self.assertEqual(done["status"], "awaiting-approval")
            self.assertEqual(versions.pipeline_of(done).id, "workflow-toy")
            self.assertEqual(done["main_artifact"], "file:source")


class Toy(Provider):
    """Writes what it is told after what it is given, and counts how often it ran."""
    id, name, kind, homepage = "toy-process", "Toy", "local-process", ""
    capabilities = [Capability("mesh.process", "toy")]
    requirements = Requirements()
    licences: list = []
    ran = 0

    def detect(self) -> ProviderStatus:
        return ProviderStatus(True, version="1")

    def run(self, ctx: StageContext) -> StageOutput:
        Toy.ran += 1
        out, report = ctx.work_dir / "out.glb", ctx.work_dir / "report.json"
        out.write_bytes(ctx.inputs["mesh"].read_bytes() + str(ctx.params["max_triangles"]).encode())
        report.write_text("{}")
        return StageOutput({"mesh": out, "report": report})


class Cache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        src = Path(tmp.name) / "a.glb"
        src.write_bytes(b"mesh")
        self.src = src
        self.lib = Library(Path(tmp.name) / "lib")
        self.asset = self.lib.create("Crate")["id"]
        self.registry = default_registry()
        self.registry.register(Toy())
        Toy.ran = 0

    def data(self, first: int = 10, **second) -> dict:
        step = {"provider": "toy-process"}
        return graph([node("file", "file.mesh", params={"path": str(self.src)}),
                      node("a", "mesh.process", params={"max_triangles": first}, **step),
                      node("b", "mesh.process", **step, **second)],
                     [edge("file", "mesh", "a", "mesh"), edge("a", "mesh", "b", "mesh")])

    def go(self, data: dict, **order) -> dict:
        pipe = workflow.compile_workflow(data, order.get("until"))
        record = self.lib.new_version(self.asset, pipe.id, {})
        record.update(workflow=data, **order)
        self.lib.save_version(record)
        return run(self.lib, self.asset, record["version"], pipe, self.registry, log=lambda m: None)

    def test_a_second_run_takes_what_the_first_made(self):
        self.go(self.data())
        again = self.go(self.data())
        self.assertEqual((Toy.ran, again["status"]), (2, "completed"))
        self.assertEqual(again["stages"]["b"]["from"], "v0001")
        self.assertNotIn("seconds", again["stages"]["b"])
        made = self.lib.version_dir(self.asset, again["version"]) / again["artifacts"]["b:mesh"]["path"]
        self.assertEqual(made.read_bytes(), b"mesh1020000")

    def test_a_change_runs_the_node_and_what_it_feeds(self):
        self.go(self.data())
        self.go(self.data(first=11))
        self.assertEqual(Toy.ran, 4)
        self.go(self.data(first=11, params={"max_triangles": 5}))
        self.assertEqual(Toy.ran, 5)
        self.src.write_bytes(b"other")
        self.go(self.data())
        self.assertEqual(Toy.ran, 7)

    def test_a_licence_declared_differently_is_not_reused(self):
        self.go(self.data())
        data = self.data()
        data["nodes"][0]["params"]["licence"] = "non-commercial"
        record = self.go(data)
        self.assertEqual(Toy.ran, 4)
        self.assertEqual(record["artifacts"]["b:mesh"]["licence"]["classification"], "non-commercial")

    def test_changed_files_and_fresh_nodes_are_made_again(self):
        first = self.go(self.data())
        (self.lib.version_dir(self.asset, "v0001") / first["artifacts"]["b:mesh"]["path"]).write_bytes(b"edited")
        self.go(self.data())
        self.assertEqual(Toy.ran, 3)
        self.go(self.data(), fresh=["b"])
        self.assertEqual(Toy.ran, 4)
        self.go(self.data(), fresh=["*"])
        self.assertEqual(Toy.ran, 6)

    def test_until_leaves_what_follows(self):
        record = self.go(self.data(), until="a")
        self.assertEqual((Toy.ran, sorted(record["stages"])), (1, ["a", "file"]))
        self.assertEqual(record["main_artifact"], "a:mesh")
        self.assertEqual([s.id for s in versions.pipeline_of(record).build({})], ["file", "a"])
        with self.assertRaisesRegex(PlanError, "no node"):
            workflow.compile_workflow(self.data(), "nope")

    def test_an_approval_of_the_same_outputs_holds_and_a_pending_one_asks_again(self):
        data = self.data(approval="after")
        self.assertEqual(self.go(data)["status"], "awaiting-approval")
        self.assertEqual(self.go(data)["status"], "awaiting-approval")
        record = self.lib.get_version(self.asset, "v0001")
        set_approval(record, "b", "after", "approved")
        self.lib.save_version(record)
        done = self.go(data)
        self.assertEqual((done["status"], Toy.ran), ("completed", 2))

    def test_a_gate_in_front_is_not_passed_by_an_older_run(self):
        self.go(self.data())
        record = self.go(self.data(approval="before"))
        self.assertEqual((record["status"], record["stages"]["b"]["status"]),
                         ("awaiting-approval", "awaiting-approval"))

    def test_a_forgotten_node_is_made_again_and_its_files_stay(self):
        first = self.go(self.data())
        self.assertEqual(workflow.forget(self.lib, self.asset, "b"), 1)
        self.go(self.data())
        self.assertEqual(Toy.ran, 3)
        made = self.lib.version_dir(self.asset, "v0001") / first["artifacts"]["b:mesh"]["path"]
        self.assertTrue(made.is_file())


class Files(unittest.TestCase):
    """What a run from the web may import."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "game"
        self.root.mkdir()

    def stages(self, path: Path) -> list:
        data = graph([node("file", "file.mesh", params={"path": str(path)})], [])
        return workflow.compile_workflow(data).build({})

    def glb(self, name: str, doc: dict) -> Path:
        body = json.dumps(doc).encode()
        body += b" " * (-len(body) % 4)
        path = self.root / name
        path.write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(body)) + struct.pack("<I4s", len(body), b"JSON")
                         + body)
        return path

    def test_a_file_given_as_an_input_is_held_to_the_project_too(self):
        data = {**graph([node("file", "file.mesh", params={"path": {"input": "model"}})], []),
                "inputs": {"model": {}}}
        pipe = workflow.compile_workflow(data)
        with self.assertRaisesRegex(PlanError, "not inside"):
            workflow.refuse_files(pipe.build({"model": str(self.root.parent / "a.glb")}), [str(self.root)])

    def test_only_files_inside_the_project(self):
        ok = self.glb("ok.glb", {"images": [{"uri": "textures/a.png"}, {"uri": "data:image/png;base64,AA=="}]})
        workflow.refuse_files(self.stages(ok), [str(self.root)])
        outside = self.root.parent / "secret.png"
        outside.write_bytes(b"x")
        link = self.root / "link.png"
        link.symlink_to(outside)
        for path, why in ((outside, "not inside"), (link, "not inside"),
                          (self.root / ".." / "secret.png", "not inside"),
                          (self.glb("out.glb", {"images": [{"uri": "%2E%2E/secret.png"}]}), "not inside"),
                          (self.root / "a.gltf", "command line"), (self.root / "a.blend", "command line")):
            with self.subTest(path=path.name), self.assertRaisesRegex(PlanError, why):
                workflow.refuse_files(self.stages(path), [str(self.root)])


class VersionGraphTest(unittest.TestCase):
    """What is edited from a version."""

    def version(self, root: Path, params: dict, **record) -> dict:
        (root / "stages" / "source").mkdir(parents=True)
        (root / "stages" / "source" / "mesh.glb").write_bytes(b"glTF")
        return {"pipeline": "copy-3d", "params": params,
                "artifacts": {"source:mesh": {"path": "stages/source/mesh.glb"}}, **record}

    def test_a_built_in_version_reads_its_own_copy_of_an_imported_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = self.version(Path(tmp), {"path": "/gone/chair.glb", "engine": "godot"})
            data = versions.editable(record, Path(tmp))
            self.assertEqual(data["inputs"]["path"]["default"],
                             str((Path(tmp) / "stages/source/mesh.glb").resolve()))
            workflow.compile_workflow(data)

    def test_a_workflow_version_keeps_what_was_given_and_its_seed(self):
        graph = {"schema": workflow.SCHEMA, "id": "w", "inputs": {"what": {"default": "a chair"}},
                 "nodes": [{"id": "draw", "type": "image.generate", "params": {"prompt": {"input": "what"}}}],
                 "edges": []}
        record = {"pipeline": "workflow-w", "params": {"what": "a stool", "seed": 7},
                  "artifacts": {}, "workflow": graph}
        data = versions.editable(record, Path("."))
        self.assertEqual(data["inputs"]["what"]["default"], "a stool")
        self.assertEqual(data["nodes"][0]["params"]["seed"], 7)
        self.assertNotIn("seed", graph["nodes"][0]["params"])   # the version's own is not touched


class BuildStepsTest(unittest.TestCase):
    """A model that an agent's build scripts made is edited as a node for each script."""

    def record(self, root: Path, path: str, **params) -> dict:
        return {"pipeline": "copy-3d", "params": {"path": path, **params}, "created_at": "2100-01-01T00:00:00Z",
                "artifacts": {"source:mesh": {"path": "stages/source/mesh.glb", "sha256": "abc"}}}

    def scripts(self, root: Path, *steps: tuple[str, str]) -> None:
        folder = root / "scripts"
        folder.mkdir(exist_ok=True)
        for name, start in steps:
            (folder / f"{name}.py").write_text(
                build_scripts.HEADER.format(asset_id="a", start=start) + f"# {name}\n", encoding="utf-8")

    def test_each_script_of_the_last_chain_is_a_step_that_waits_for_a_person(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.scripts(root, ("001-old", "an empty scene"), ("002-top", "an empty scene"),
                         ("003-leg", "the previous script"))
            data = versions.graph_of(self.record(root, "/game/apollo/incoming/table.glb"), root)
            steps = [n for n in data["nodes"] if n["type"] == "mesh.build"]
            self.assertEqual([(n["id"], n["title"], n["approval"]) for n in steps],
                             [("build", "top", "before"), ("build-2", "leg", "before")])
            self.assertEqual(steps[0]["params"]["script"], "# 002-top\n")

    def test_the_hash_names_the_chain_and_a_version_it_started_from_is_taken(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.scripts(root, ("001-taller", "v0001"), ("002-later", "an empty scene"))
            (root / "scripts" / "handed.json").write_text(
                json.dumps({"abc": {"start": "v0001", "scripts": ["001-taller.py"]}}), encoding="utf-8")
            data = versions.graph_of(self.record(root, "/elsewhere/table.glb", base_version="v0001"), root)
            self.assertEqual([n["type"] for n in data["nodes"]][:2], ["version.edit", "mesh.build"])
            self.assertIn("rig.still-there", [n["type"] for n in data["nodes"]])
            self.assertNotIn("mesh.copy", [n["type"] for n in data["nodes"]])

    def test_a_file_no_script_made_keeps_the_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.scripts(root, ("001-top", "an empty scene"))
            data = versions.graph_of(self.record(root, "/downloads/chair.glb"), root)
            self.assertIn("mesh.copy", [n["type"] for n in data["nodes"]])

    def test_a_build_step_cannot_hide_under_another_name(self):
        data = {"schema": workflow.SCHEMA, "id": "w", "edges": [],
                "nodes": [{"id": "harmless", "type": "mesh.build", "params": {"script": "pass"}}]}
        with self.assertRaises(PlanError):
            workflow.compile_workflow(data)


class LibraryTest(unittest.TestCase):
    def test_every_template_compiles_and_asks_for_what_it_has_no_value_for(self):
        for entry in workflow_library.listing():
            data = workflow_library.build(entry["id"])
            workflow.compile_workflow(data)
            self.assertEqual(data["id"], entry["id"])
            for _, name in workflow_library.TEMPLATES[entry["id"]].asked.values():
                self.assertNotIn("default", data["inputs"][name], entry["id"])

    def test_every_built_in_pipeline_has_a_template(self):
        self.assertEqual({t.pipeline for t in workflow_library.TEMPLATES.values() if not t.graph}, set(PIPELINES))

    def test_there_is_no_such_template(self):
        with self.assertRaises(ValueError):
            workflow_library.build("nothing")


if __name__ == "__main__":
    unittest.main()
