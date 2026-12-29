"""Pipeline definitions and the engine-internal stages they use. See docs/PIPELINES.md.

`params` reads what a run is given, `steps/` does what a stage does, `builtin/` has one module for
each built-in pipeline and `registry` lists them.
"""

from tools.core.pipelines.params import FROM_TIER, ONE_OFF, REDUCES, SOURCES, run_params
from tools.core.pipelines.registry import PIPELINES, get
from tools.core.pipelines.steps.change import SCRIPT_LIMIT

__all__ = ["FROM_TIER", "ONE_OFF", "PIPELINES", "REDUCES", "SCRIPT_LIMIT", "SOURCES", "get", "run_params"]
