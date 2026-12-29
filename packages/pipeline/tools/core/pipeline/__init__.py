"""The pipeline engine: an explicit stage DAG, run with persistent state. See docs/PIPELINES.md.

A run belongs to one asset version. The resolved plan is written before anything runs; every
stage transition is saved atomically; a cancelled or failed version can be resumed, and stages
whose recorded outputs still match their checksums are not run again.

`model` says what a pipeline is, `planning` resolves it for a run, `engine` runs it and `records`
keeps what each stage made.
"""

from tools.core.pipeline.engine import AWAITING_APPROVAL, REMOTE_ALLOWED, run
from tools.core.pipeline.model import (Builtin, ParamSpec, Pipeline, PlanError, RunState, Stage, StageFailed,
                                       validate_dag)
from tools.core.pipeline.planning import REQUEST_GATE, plan
from tools.core.pipeline.records import outputs_intact

__all__ = ["AWAITING_APPROVAL", "REMOTE_ALLOWED", "REQUEST_GATE", "Builtin", "ParamSpec", "Pipeline", "PlanError",
           "RunState", "Stage", "StageFailed", "outputs_intact", "plan", "run", "validate_dag"]
