"""The model and dependency manager: what it lists, and what it refuses to touch. No downloads."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse.models.claude_acp import install as claude_acp
from hephaestus.components import installer as components
from muse.models.kiln_rig import component as motion
from hephaestus.components import python_env
from muse.models.pixal3d import install as pixal
from muse.lib import ai_defaults


class ComponentsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = Path(tmp.name) / "engine"
        (self.engine / "build").mkdir(parents=True)
        patched = mock.patch.dict(os.environ, {"APOLLO_PIXAL3D_DIR": str(self.engine)})
        patched.start()
        self.addCleanup(patched.stop)
        # Nothing here may probe this machine's Python or caches.
        for module, name, value in ((python_env, "missing_python", []),
                                    (motion, "autorig_py", self.engine / "no-autorig.py")):
            fake = mock.patch.object(module, name, return_value=value)
            fake.start()
            self.addCleanup(fake.stop)

    def models(self):
        folder = self.engine / "models" / "pixal3d-sv"
        folder.mkdir(parents=True)
        (folder / pixal.MANIFEST).write_text(json.dumps({"files": [{"name": "a.gguf"}]}))
        return folder

    def test_a_set_counts_as_installed_only_when_whole_and_built(self):
        folder = self.models()
        self.assertFalse(components.get("pixal3d").installed)          # a file is missing
        (folder / "a.gguf").write_bytes(b"w")
        self.assertEqual(components.get("pixal3d").missing, "the engine is not built")
        pixal.cli_path().write_bytes(b"cli")
        self.assertTrue(components.get("pixal3d").installed)

    def test_what_depends_on_another_waits_for_it(self):
        with self.assertRaisesRegex(RuntimeError, "install Pixal3D first"):
            components.install("trellis2")

    def test_only_apollos_own_downloads_are_removed(self):
        folder = self.models()
        for other in ("blender", "flux2-klein"):
            with self.assertRaisesRegex(RuntimeError, "does not remove"):
                components.remove(other)
        self.assertFalse(components.remove("pixal3d").removable)
        self.assertFalse(folder.exists())

    def test_installing_runs_the_pinned_command(self):
        with mock.patch.object(components.subprocess, "run") as run, \
                mock.patch.object(components.shutil, "disk_usage", return_value=mock.Mock(free=10 ** 12)):
            components.install("pixal3d")
        argv = run.call_args.args[0]
        self.assertEqual(argv[2:], ["-m", "tools.core.pixal3d_setup", "--yes"])
        with mock.patch.object(components.shutil, "disk_usage", return_value=mock.Mock(free=10 ** 9)):
            with self.assertRaisesRegex(RuntimeError, "GB is free"):
                components.install("pixal3d")

    def bare_machine(self, platform, *programs):
        """No programs but `programs`, no AI environment; all paths in a temp folder."""
        home = self.engine.parent
        env = {"APOLLO_AI_ENV": str(home / "ai")}
        for patched in (mock.patch.dict(os.environ, env),
                        mock.patch.object(python_env.sys, "platform", platform),
                        mock.patch.object(python_env.locate, "find",
                                          side_effect=lambda name, **_: f"/x/{name}" if name in programs else None),
                        mock.patch.object(python_env, "mlx_venv_python", return_value="python")):
            patched.start()
            self.addCleanup(patched.stop)

    def test_system_programs_install_through_the_package_manager(self):
        self.bare_machine("darwin", "brew")
        self.assertEqual(components.get("blender").command, "/x/brew install --cask blender")
        with mock.patch.object(components.subprocess, "run") as run:
            components.install("cmake")
        self.assertEqual(run.call_args.args[0], ["/x/brew", "install", "cmake"])
        self.assertEqual(run.call_args.kwargs["stdin"], components.subprocess.DEVNULL)

    def test_windows_uses_winget_and_linux_has_no_casks(self):
        self.bare_machine("win32", "winget")
        self.assertIn("BlenderFoundation.Blender", components.get("blender").command)

    def test_without_a_package_manager_it_says_so(self):
        self.bare_machine("linux", "brew")
        self.assertFalse(components.get("godot").installable)          # casks are macOS only
        self.assertTrue(components.get("ffmpeg").installable)
        with self.assertRaisesRegex(RuntimeError, "does not install Godot"):
            components.install("godot")

    def test_the_ai_environment_comes_before_its_packages(self):
        self.bare_machine("darwin", "uv")
        python_env.missing_python.return_value = None          # no environment to look in
        with self.assertRaisesRegex(RuntimeError, "install AI Python environment first"):
            components.install("python-packages")
        self.assertIn("venv --seed --python 3.12", components.get("python-env").command)

    def test_a_folder_that_is_not_an_environment_is_left_alone(self):
        self.bare_machine("darwin", "uv")
        folder = self.engine.parent / "ai"
        folder.mkdir()
        (folder / "notes.txt").write_text("mine")
        self.assertFalse(components.get("python-env").installable)

    def test_skintokens_is_set_up_by_apollos_own_copy_of_the_rigger(self):
        row = components.Component("skintokens", "SkinTokens auto-rig", "model", "")
        with mock.patch.object(motion, "autorig_py", ai_defaults.autorig_py):
            self.assertEqual(Path(components.command(row)[2]).parent.name, "kiln")

    def test_the_claude_adapter_installs_only_into_its_own_folder(self):
        folder = self.engine.parent / "acp"
        with mock.patch.dict(os.environ, {"APOLLO_CLAUDE_ACP_DIR": str(folder)}), \
                mock.patch.object(claude_acp.locate, "find", return_value="/x/npm"), \
                mock.patch.object(claude_acp, "node_too_old", return_value=False), \
                mock.patch.object(claude_acp.subprocess, "run") as run:
            claude_acp.install()
            argv = run.call_args.args[0]
            self.assertEqual(argv[:2], ["/x/npm", "ci"])
            self.assertIn("--ignore-scripts", argv)
            self.assertTrue((folder / "package-lock.json").is_file())
            claude_acp.remove()
            self.assertFalse(folder.exists())
            folder.mkdir()
            (folder / "notes.txt").write_text("mine")
            with self.assertRaisesRegex(RuntimeError, "did not put there"):
                claude_acp.install()
            with self.assertRaisesRegex(RuntimeError, "not removed"):
                claude_acp.remove()

    def test_the_claude_adapter_is_pinned(self):
        lock = json.loads((claude_acp.LOCK / "package-lock.json").read_text())["packages"]
        self.assertEqual(lock["node_modules/@agentclientprotocol/claude-agent-acp"]["version"], claude_acp.VERSION)
        for name, found in lock.items():
            if name:
                self.assertIn("integrity", found, name)
                self.assertNotIn("hasInstallScript", found, name)


if __name__ == "__main__":
    unittest.main()
