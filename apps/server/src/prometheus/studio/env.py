"""Where the pipeline is and how to start it. Overridable with APOLLO_PIPELINE_DIR / _PYTHON."""

import sys
from pathlib import Path

from pydantic_settings import BaseSettings

from prometheus.identity import APP

# apps/server/src/prometheus/studio/env.py -> the repository root.
REPO = Path(__file__).resolve().parents[5]


class PipelineSettings(BaseSettings):
    model_config = {"env_prefix": APP.env_prefix, "extra": "ignore"}

    pipeline_dir: Path = REPO / "packages" / "pipeline"
    pipeline_python: str = ""

    @property
    def python(self) -> str:
        # Not `python3` from PATH: macOS ships 3.9 there, too old for the pipeline.
        return self.pipeline_python or sys.executable


def pipeline_settings() -> PipelineSettings:
    return PipelineSettings()
