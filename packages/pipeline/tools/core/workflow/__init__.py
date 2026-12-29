"""`apollo.workflow/1`: a pipeline written as a JSON graph of nodes and typed connections.

A workflow compiles to an ordinary `Pipeline`, so the engine gives it the same locks, approvals,
resume and licence records as a built-in one. The built-in pipelines stay in Python, because their
stages depend on their parameters; `export` writes down the graph one of them builds for a given
set of parameters.

What changes from run to run is declared under `inputs`, and a node's parameter takes one with
`{"input": name}`. An input without a `default` has to be given.

A workflow can read any file its nodes name, so only the command line runs a file. A version keeps
its workflow in its record, which is what `resume` and a run from a stage read.

The package, by concern: `catalog/` (one file per node type), `node_type`, `schema` (reading and
checking), `compiler`, `packs` (custom nodes), `editor`, `records` (a version's graph), `writing`
(a built-in as a graph) and `guard` (files a web run may read). Import from here.
"""

from tools.core.workflow.catalog import NODE_TYPES
from tools.core.workflow.compiler import PREFIX, compile_workflow, placeholders
from tools.core.workflow.editor import node_types
from tools.core.workflow.guard import refuse_files
from tools.core.workflow.node_type import APPROVALS, CUSTOM, ENGINE_EXPORT, NodeType
from tools.core.workflow.packs import groups, load_packs, register_packs
from tools.core.workflow.records import (
    editable,
    forget,
    graph_of,
    last_seed,
    node_stages,
    pipeline_of,
    run_params,
    scripted,
)
from tools.core.workflow.schema import SCHEMA, input_types
from tools.core.workflow.writing import export

__all__ = [
    "APPROVALS",
    "CUSTOM",
    "ENGINE_EXPORT",
    "NODE_TYPES",
    "PREFIX",
    "SCHEMA",
    "NodeType",
    "compile_workflow",
    "editable",
    "export",
    "forget",
    "graph_of",
    "groups",
    "input_types",
    "last_seed",
    "load_packs",
    "node_stages",
    "node_types",
    "pipeline_of",
    "placeholders",
    "refuse_files",
    "register_packs",
    "run_params",
    "scripted",
]
