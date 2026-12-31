"""Loading and sampling nodes, without torch or a model: stand-in checkpoint headers, and the
worker's command checked but not run."""

from __future__ import annotations

import json
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse import diffusion
from hephaestus import workflow
from apollo_games.game_templates import GAME_TEMPLATES
from hephaestus.providers import default_registry
from hephaestus.workflow import packs
from hephaestus.workflow.registry import NODE_TYPES

TEXT_KEY = "model.diffusion_model.input_blocks.1.1.transformer_blocks.0.attn2.to_k.weight"
UNET_KEY = "model.diffusion_model.input_blocks.0.0.weight"


def checkpoint(path: Path, width: int = 768, channels: int = 4) -> None:
    header = json.dumps({TEXT_KEY: {"shape": [320, width]}, UNET_KEY: {"shape": [320, channels, 3, 3]}}).encode()
    path.write_bytes(struct.pack("<Q", len(header)) + header)


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.models = self.root / "checkpoints"
        self.models.mkdir()
        env = mock.patch.dict(os.environ, {"APOLLO_CHECKPOINTS": str(self.models),
                                           "HF_HOME": str(self.root / "hf")})
        env.start()
        self.addCleanup(env.stop)
        before = dict(NODE_TYPES)
        self.addCleanup(NODE_TYPES.update, before)

    def settings(self) -> None:
        folder = (self.root / "hf" / "hub" / ("models--" + diffusion.CONFIG_REPO.replace("/", "--"))
                  / "snapshots" / diffusion.CONFIG_REVISION / "unet")
        folder.mkdir(parents=True)
        (folder / "config.json").write_text("{}", encoding="utf-8")

    def graph(self, name: str = "text-to-picture", **asked) -> dict:
        data = {"schema": "apollo.workflow/1", "id": name, **json.loads(json.dumps(GAME_TEMPLATES[name][3]))}
        for key, value in asked.items():
            data["inputs"][key]["default"] = value
        return data

    def stages(self, **params):
        packs.load_packs(None)
        return workflow.compile_workflow(self.graph()).build(
            {"checkpoint": "a.safetensors", "prompt": "a tree", "seed": 5, **params})


class Checkpoints(Fixture):
    def test_only_safetensors_of_stable_diffusion_1_are_run(self):
        self.settings()
        checkpoint(self.models / "a.safetensors")
        checkpoint(self.models / "two.safetensors", width=1024)
        checkpoint(self.models / "inpaint.safetensors", channels=9)
        (self.models / "old.ckpt").write_bytes(b"pickle")
        (self.models / "bad.safetensors").write_bytes(b"no")
        self.assertEqual(diffusion.checkpoints(),
                         ("a.safetensors", "bad.safetensors", "inpaint.safetensors", "two.safetensors"))
        self.assertTrue(diffusion.checkpoint("a.safetensors")["file"].endswith("a.safetensors"))
        for name, said in (("two.safetensors", "1.x"), ("inpaint.safetensors", "1.x"),
                           ("bad.safetensors", "not a safetensors"), ("old.ckpt", "no checkpoint"),
                           ("../a.safetensors", "no checkpoint")):
            with self.assertRaisesRegex(ValueError, said):
                diffusion.checkpoint(name)

    def test_licence_is_unknown_until_said_and_a_blocked_one_does_not_run(self):
        self.settings()
        checkpoint(self.models / "a.safetensors")
        self.assertEqual(diffusion.checkpoint("a.safetensors")["licence"]["classification"], "unknown")
        said = self.models / "a.licence.json"
        said.write_text('{"licence": "conditional", "weights_licence": "OpenRAIL-M"}', encoding="utf-8")
        self.assertEqual(diffusion.checkpoint("a.safetensors")["licence"]["weights_licence"], "OpenRAIL-M")
        said.write_text('{"licence": "non-commercial"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "does not run"):
            diffusion.checkpoint("a.safetensors")

    def test_without_the_settings_it_says_where_to_get_them(self):
        checkpoint(self.models / "a.safetensors")
        with self.assertRaisesRegex(ValueError, "Downloads"):
            diffusion.checkpoint("a.safetensors")


class Graphs(Fixture):
    def setUp(self):
        super().setUp()
        self.settings()
        checkpoint(self.models / "a.safetensors")

    def test_the_loading_and_sampling_nodes_are_one_stage(self):
        stages = self.stages()
        self.assertEqual([s.id for s in stages], ["model"])
        stage = stages[0]
        self.assertEqual((stage.capability, stage.provider), ("diffusion.run", "diffusers"))
        nodes = {n["id"]: n for n in stage.params["graph"]}
        self.assertEqual(list(nodes), ["model", "positive", "negative", "latent", "sampler", "decode"])
        self.assertEqual(nodes["sampler"]["params"]["seed"], 5)
        self.assertEqual(nodes["sampler"]["params"]["sampler_name"], "euler")
        self.assertEqual(nodes["positive"]["params"]["text"], "a tree")
        self.assertEqual(nodes["model"]["licence"]["classification"], "unknown")
        self.assertNotIn("licence", nodes["model"]["params"])

    def test_a_picture_goes_in_as_a_file(self):
        packs.load_packs(None)
        picture = self.root / "in.png"
        picture.write_bytes(b"png")
        built = workflow.compile_workflow(self.graph("picture-to-picture", picture=str(picture))).build(
            {"checkpoint": "a.safetensors", "prompt": "snow", "seed": 1})
        self.assertEqual([s.id for s in built], ["picture", "model"])
        self.assertEqual(built[1].inputs, {"latent.pixels": "picture:source"})

    def test_the_decoded_picture_is_the_versions_file(self):
        packs.load_packs(None)
        self.assertEqual(workflow.compile_workflow(self.graph()).main_artifact, "model:decode.image")

    def test_a_replaced_checkpoint_changes_the_stage(self):
        first = self.stages()[0].params["graph"][0]["params"]["identity"]
        with (self.models / "a.safetensors").open("ab") as handle:
            handle.write(b"more")
        self.assertNotEqual(self.stages()[0].params["graph"][0]["params"]["identity"], first)

    def test_settings_out_of_range_and_missing_checkpoints_are_refused(self):
        with self.assertRaisesRegex(ValueError, "no checkpoint|is one of"):
            self.stages(checkpoint="b.safetensors")
        (self.models / "a.safetensors").unlink()
        with self.assertRaisesRegex(ValueError, "put a .safetensors file there"):
            self.stages()

    def test_the_provider_runs_apollos_code_in_the_ai_python(self):
        provider = default_registry().get("diffusers")
        with mock.patch("muse.models.diffusion.provider.ai_python", lambda: None):
            status = provider.detect()
        self.assertFalse(status.installed)
        self.assertIn("the AI Python environment", status.missing)
        self.assertEqual(provider.environment()["HF_HUB_OFFLINE"], "1")
        self.assertTrue(all((diffusion.RUNTIME / f"{kind.worker.split('.')[0]}.py").is_file()
                            for kind in NODE_TYPES.values() if kind.worker))

    def test_a_mask_goes_into_an_inpaint_as_a_file(self):
        packs.load_packs(None)
        picture = self.root / "in.png"
        picture.write_bytes(b"png")
        data = self.graph("picture-to-picture", picture=str(picture))
        data["nodes"] = [n for n in data["nodes"] if n["id"] != "latent"] + [
            {"id": "mask", "type": "basic.load-image-mask", "params": {"path": str(picture)}},
            {"id": "latent", "type": "diffusion.vae-encode-for-inpaint"}]
        data["edges"].append({"source": "mask", "sourcePort": "mask", "target": "latent", "targetPort": "mask"})
        built = workflow.compile_workflow(data).build({"checkpoint": "a.safetensors", "prompt": "snow", "seed": 1})
        stage = next(s for s in built if s.id == "model")
        self.assertEqual(sorted(stage.inputs), ["latent.mask", "latent.pixels"])
        latent = next(n for n in stage.params["graph"] if n["id"] == "latent")
        self.assertEqual(latent["params"]["grow_mask_by"], 6)

    def test_upscale_models_are_listed_with_their_licence(self):
        empty = self.root / "none"
        with mock.patch.dict(os.environ, {"APOLLO_REALESRGAN_DIR": str(empty)}):
            self.assertEqual(diffusion.upscalers(), {})
            with self.assertRaisesRegex(ValueError, "Downloads"):
                diffusion.upscaler("RealESRGAN_x4plus.pth")
            own = self.root / "upscale_models"
            own.mkdir()
            (own / "mine.pth").write_bytes(b"weights")
            self.assertEqual(diffusion.upscaler("mine.pth")["licence"]["classification"], "unknown")
            (own / "mine.licence.json").write_text('{"licence": "non-commercial"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not run"):
                diffusion.upscaler("mine.pth")

    def add_ons(self) -> None:
        for name, file in (("loras", "lcm-lora-sdv1-5.safetensors"),
                           ("controlnet", "control_v11p_sd15_scribble.fp16.safetensors")):
            (self.root / name).mkdir()
            (self.root / name / file).write_bytes(struct.pack("<Q", 2) + b"{}")

    def test_a_lora_goes_between_the_checkpoint_and_what_uses_it(self):
        self.add_ons()
        packs.load_packs(None)
        data = self.graph("text-to-picture-fast")
        stage = workflow.compile_workflow(data).build(
            {"checkpoint": "a.safetensors", "prompt": "a chest", "seed": 1})[0]
        nodes = {n["id"]: n for n in stage.params["graph"]}
        self.assertEqual(nodes["sampler"]["inputs"]["model"]["node"], "lora")
        self.assertEqual(nodes["positive"]["inputs"]["clip"]["node"], "lora")
        self.assertEqual(nodes["sampler"]["params"]["steps"], 4)
        self.assertEqual(nodes["lora"]["licence"]["classification"], "unknown")

    def test_a_controlnet_steers_both_conditionings(self):
        self.add_ons()
        packs.load_packs(None)
        picture = self.root / "in.png"
        picture.write_bytes(b"png")
        built = workflow.compile_workflow(self.graph("sketch-to-picture", drawing=str(picture))).build(
            {"checkpoint": "a.safetensors", "prompt": "a house", "seed": 1})
        nodes = {n["id"]: n for n in next(s for s in built if s.id == "model").params["graph"]}
        self.assertEqual({nodes["sampler"]["inputs"][p]["node"] for p in ("positive", "negative")}, {"steer"})
        self.assertIn("image", nodes["steer"]["inputs"])


if __name__ == "__main__":
    unittest.main()
