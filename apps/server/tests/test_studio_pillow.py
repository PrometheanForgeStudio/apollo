"""The server runs the pipeline with its own Python, so picture steps need Pillow in it."""

from __future__ import annotations

import subprocess

from prometheus.studio.env import pipeline_settings


def test_the_picture_steps_run_on_the_servers_python() -> None:
    settings = pipeline_settings()
    code = (
        "from tools.core.providers import default_registry;"
        "print(default_registry().get('2d').detect().installed)"
    )
    done = subprocess.run(
        [settings.python, "-B", "-c", code],
        cwd=settings.pipeline_dir,
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.strip() == "True", done.stdout
