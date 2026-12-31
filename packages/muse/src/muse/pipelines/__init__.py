"""Pipeline definitions and the engine-internal stages they use. See docs/PIPELINES.md.

`params` reads what a run is given, `steps/` does what a stage does, `builtin/` has one module for
each built-in pipeline and `registry` lists them.
"""

from muse.pipelines.params import FROM_TIER, ONE_OFF, REDUCES, SOURCES, run_params
from muse.pipelines.registry import PIPELINES, get
from muse.pipelines.steps.change import SCRIPT_LIMIT

__all__ = ["FROM_TIER", "ONE_OFF", "PIPELINES", "REDUCES", "SCRIPT_LIMIT", "SOURCES", "get", "run_params"]
