"""Asset library operations, shared by the API and the assistant's tools."""

import json
import os
import re
import tempfile
from pathlib import Path
from statistics import median
from typing import Any

from prometheus.studio import commands, market_keys, phone, qr
from prometheus.studio.pipeline import PipelineError, run_json, run_text
from prometheus.studio.projects import Project
from prometheus.studio.runs import RunStore

ASSET_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
VERSION = re.compile(r"^v\d{4,}$")
STAGE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
PIPELINE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
PARAM = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")
PARAM_LIMIT = 20_000
SLOW = 1900
BUILD = 3600  # a script and its pictures
"""Seconds for a command that runs Blender."""


def check(pattern: re.Pattern[str], value: str, what: str) -> str:
    # Also keeps a value from being read as an option: none of these may start with "-".
    if not pattern.fullmatch(value):
        raise ValueError(f"Bad {what}: {value[:80]!r}")
    return value


def param_args(params: dict[str, Any]) -> list[str]:
    args: list[str] = []
    for name, value in params.items():
        check(PARAM, name, "parameter name")
        if value is None or value == "":
            continue
        text = str(value).lower() if isinstance(value, bool) else str(value)
        if len(text) > PARAM_LIMIT:
            raise ValueError(f"{name} is too long")
        args.append(f"--param={name}={text}")
    return args


def list_assets(project: Project) -> dict:
    return run_json(project, "asset", "list")


def show(project: Project, asset_id: str, version: str | None = None) -> dict:
    args = ["asset", "show", check(ASSET_ID, asset_id, "asset id")]
    if version:
        args.append(f"--version={check(VERSION, version, 'version')}")
    return run_json(project, *args)


def create(project: Project, name: str, category: str, engine: str, brief: str) -> dict:
    if name.startswith("-"):
        raise ValueError("A name can't start with a dash")
    options = [f"--category={category}", f"--engine={engine}", f"--brief={brief}"]
    return run_json(project, "asset", "new", name, *options)


NOTE = re.compile(r"^n\d{1,6}$")
CHANGE_STAGE = "change"
"""The stage that runs an agent's Blender script. Only a person approves it (ADR 0008)."""
person_only = commands.person_only
"""Gates only a person opens: running a script, and fetching a model from a marketplace."""
MARKET_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def notes(project: Project, asset_id: str) -> list:
    return run_json(project, "asset", "note", "list", check(ASSET_ID, asset_id, "asset id"))


def add_note(
    project: Project,
    asset_id: str,
    version: str,
    text: str,
    point: list[float] | None,
    by: str,
    detail: dict | None = None,
) -> dict:
    args = [
        check(ASSET_ID, asset_id, "asset id"),
        f"--version={check(VERSION, version, 'version')}",
        f"--text={text}",
        f"--by={by}",
    ]
    if point:
        args.append("--point=" + ",".join(str(float(v)) for v in point))
    if detail:
        args.append("--detail=" + json.dumps(detail)[:2000])
    return run_json(project, "asset", "note", "add", *args)


def reply_note(project: Project, asset_id: str, note_id: str, text: str, by: str) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    return run_json(project, "asset", "note", "reply", *ids, f"--text={text}", f"--by={by}")


def set_note(project: Project, asset_id: str, note_id: str, status: str) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    if status not in ("open", "done", "declined"):
        raise ValueError("status is open, done or declined")
    return run_json(project, "asset", "note", "set", *ids, status)


def check_version(
    project: Project,
    asset_id: str,
    version: str,
    kind: str,
    process: str = "fdm",
    azimuth: float = 0.0,
    elevation: float = 0.0,
    options_in: dict[str, Any] | None = None,
) -> dict:
    args = [check(ASSET_ID, asset_id, "asset id"), check(VERSION, version, "version")]
    options = [
        f"--kind={check(PIPELINE, kind, 'check')}",
        f"--process={check(PIPELINE, process, 'process')}",
        f"--azimuth={float(azimuth)}",
        f"--elevation={float(elevation)}",
    ]
    wanted = {k: v for k, v in (options_in or {}).items() if v not in (None, False, [], "")}
    for named in wanted.get("assembly", []):
        other, _, other_version = str(named).partition("/")
        check(ASSET_ID, other, "asset id")
        check(VERSION, other_version, "version")
    if wanted:
        text = json.dumps(wanted)
        if len(text) > PARAM_LIMIT:
            raise ValueError("too many options")
        options.append(f"--options={text}")
    return run_json(project, "asset", "check", *args, *options, timeout=SLOW)


def project_photo(
    runs: RunStore,
    project: Project,
    asset_id: str,
    version: str,
    azimuth: float = 0.0,
    elevation: float = 0.0,
    exclude: list[str] | None = None,
    erase_stencil: list[str] | None = None,
    facing: float | None = None,
) -> dict:
    """Put the reference picture's own detail on a version, kept as a new version."""
    out = check_version(
        project,
        asset_id,
        version,
        "projection",
        azimuth=azimuth,
        elevation=elevation,
        options_in={"exclude": exclude, "erase_stencil": erase_stencil, "facing": facing},
    )
    params = {"path": out["report"]["model"], "engine": show(project, asset_id)["engine"]}
    run = start_run(runs, project, asset_id, "copy-3d", params)
    return run | {"warnings": out["report"].get("warnings") or [], "images": out["images"]}


def convert(
    project: Project,
    asset_id: str,
    version: str,
    to: str,
    formats: list[str] | None = None,
    finish: str | None = None,
    coupon: dict[str, Any] | None = None,
    max_texture: int | None = None,
) -> dict:
    args = [check(ASSET_ID, asset_id, "asset id"), check(VERSION, version, "version")]
    options = [f"--to={check(PIPELINE, to, 'format')}"]
    if formats:
        options.append("--formats=" + ",".join(check(PIPELINE, f, "format") for f in formats))
    if finish:
        options.append(f"--finish={finish[:100]}")
    given = {**(coupon or {}), "max_texture": max_texture}
    wanted = {k: v for k, v in given.items() if v not in (None, "", [])}
    if wanted:
        text = json.dumps(wanted)
        if len(text) > PARAM_LIMIT:
            raise ValueError("too many options")
        options.append(f"--options={text}")
    return run_json(project, "asset", "convert", *args, *options, timeout=SLOW)


PHONE_FINISHES = 8
"""Each finish is a Blender run for its iPhone file; a phone's screen holds no more anyway."""


def phone_link(project: Project, asset_id: str, version: str) -> dict:
    """A QR code to this version in AR, served on the local network for a while. A model with
    finishes offers them on the page."""
    glb = Path(convert(project, asset_id, version, "glb")["path"])

    def files(plain: Path, finish: str | None = None) -> dict:
        found = {"glb": plain}
        try:
            usdz = convert(project, asset_id, version, "usdz", finish=finish)
            found["usdz"] = Path(usdz["path"])
        except PipelineError:
            pass  # Android still works without it
        return found

    default = files(glb)
    try:  # Android's viewer loads the compressed copy much sooner
        web = Path(convert(project, asset_id, version, "web")["path"])
        if web.stat().st_size < glb.stat().st_size:
            default["glb"] = web
    except PipelineError:
        pass
    finishes = []
    for name in _finish_names(glb)[:PHONE_FINISHES]:
        try:
            one = Path(convert(project, asset_id, version, "glb", finish=name)["path"])
        except PipelineError:
            continue
        finishes.append({"name": name, "files": files(one, name)})
    out = phone.SHARE.link(show(project, asset_id)["name"], default, finishes)
    return out | {"qr": qr.svg(out["url"]), "finishes": [f["name"] for f in finishes]}


def _finish_names(glb: Path) -> list[str]:
    """The finishes a GLB offers (KHR_materials_variants), from its JSON chunk."""
    with glb.open("rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != b"glTF":
            return []
        doc = json.loads(f.read(int.from_bytes(head[12:16], "little")))
    variants = doc.get("extensions", {}).get("KHR_materials_variants", {}).get("variants", [])
    return [v["name"] for v in variants if v.get("name")]


LOG_LIMIT = 200_000


def read_log(project: Project, asset_id: str) -> str:
    """The asset's production log: intent, assumptions, review rounds, where the work stands."""
    show(project, asset_id)
    path = project.library / asset_id / "log.md"
    return path.read_text("utf-8") if path.is_file() else ""


def add_to_log(project: Project, asset_id: str, text: str) -> str:
    old = read_log(project, asset_id)
    text = text.strip()
    if not text or len(old) + len(text) > LOG_LIMIT:
        raise ValueError("write something, and keep the log under 200000 characters")
    new = f"{old}{chr(10) if old else ''}{text}{chr(10)}"
    (project.library / asset_id / "log.md").write_text(new, "utf-8")
    return new


def build(
    project: Project, asset_id: str, name: str, code: str, start: str, look: bool
) -> dict:
    """Run an agent's build script on the asset's work file, in a background Blender."""
    if start not in ("", "new"):
        check(VERSION, start, "version")
    with tempfile.TemporaryDirectory(prefix="apollo-build-") as folder:
        script = Path(folder) / "script.py"
        script.write_text(code, "utf-8")
        args = ["blender", check(ASSET_ID, asset_id, "asset id"), str(script)]
        args += [f"--name={name[:60]}"]
        args += [f"--start={start}"] if start else []
        args += [] if look else ["--no-look"]
        return run_json(project, *args, timeout=BUILD)


def reference(project: Project, asset_id: str) -> Path | None:
    check(ASSET_ID, asset_id, "asset id")
    found = sorted((project.library / asset_id).glob("reference.*"))
    return found[0] if found else None


def look_at_reference(project: Project, asset_id: str, box: list[float]) -> dict:
    text = ",".join(str(float(v)) for v in box)
    args = ["asset", "look", check(ASSET_ID, asset_id, "asset id"), f"--box={text}"]
    return run_json(project, *args, timeout=SLOW)


def set_reference(project: Project, asset_id: str, source: Path) -> dict:
    return run_json(
        project, "asset", "reference", check(ASSET_ID, asset_id, "asset id"), str(source)
    )


def note_shot(project: Project, asset_id: str, note_id: str, closeup: bool = False) -> Path | None:
    check(ASSET_ID, asset_id, "asset id")
    name = check(NOTE, note_id, "note id") + ("-close" if closeup else "")
    path = project.library / asset_id / "note-shots" / f"{name}.png"
    return path if path.is_file() else None


def set_note_shot(
    project: Project, asset_id: str, note_id: str, source: Path, closeup: bool = False
) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    extra = ["--closeup"] if closeup else []
    return run_json(project, "asset", "note", "shot", *ids, str(source), *extra)


def made_file(project: Project, asset_id: str, version: str, area: str, name: str) -> Path | None:
    """A file a check (`reviews`) or a conversion (`outputs`) wrote for one version."""
    check(ASSET_ID, asset_id, "asset id")
    root = (project.library / asset_id / area / check(VERSION, version, "version")).resolve()
    path = (root / name).resolve()
    return path if path.is_relative_to(root) and path.is_file() else None


MODEL_FILES = (".glb", ".gltf", ".fbx", ".obj", ".stl", ".blend")
"""The same as `tools.core.providers.importer.MODELS`."""


def project_models(project: Project) -> list[dict]:
    """Model files already in the project folder, outside Apollo's own, and the ones saved to
    apollo/incoming (work from an open Blender on its way in)."""
    if not project.folder:
        return []
    root, found = project.folder.resolve(), []
    for base in (root / "apollo" / "incoming", root):
        for folder, names, files in os.walk(base):
            names[:] = [
                n for n in names if n not in ("apollo", "node_modules") and not n.startswith(".")
            ]
            for name in files:
                path = Path(folder) / name
                if path.suffix.lower() in MODEL_FILES and path.resolve().is_relative_to(root):
                    found.append(
                        {"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size}
                    )
            if len(found) >= 200:
                break
    return sorted(found, key=lambda f: f["path"])[:200]


def _project_model(project: Project, path: str) -> Path:
    if path not in {m["path"] for m in project_models(project)}:
        raise ValueError(f"{path} is not a model in this project")
    return project.folder / path


def inspect_project_model(project: Project, path: str) -> dict:
    return run_json(project, "asset", "inspect", str(_project_model(project, path)), timeout=SLOW)


AGENT_REFUSED = ("brushes", "parts", "addon_inputs")
"""Parameters that can name files anywhere on this machine."""


def ask_run(
    runs: RunStore, project: Project, asset_id: str, pipeline: str, params: dict[str, Any], by: str
) -> dict:
    """Queue a run for an agent. Nothing happens until a person approves it, and the files it
    may name are the project's own."""
    pipelines = run_json(project, "pipeline", "list")
    pipelines = pipelines["pipelines"] if isinstance(pipelines, dict) else pipelines
    known = next((p for p in pipelines if p["id"] == pipeline), None)
    if not known:
        raise ValueError(f"No pipeline {pipeline[:64]!r}; see list_pipelines")
    kinds = {p["name"]: p["kind"] for p in known["params"]}
    roots = [p.resolve() for p in (project.folder, project.library, project.source_assets) if p]
    for name, value in params.items():
        if value in (None, ""):
            continue
        if name in AGENT_REFUSED:
            raise ValueError(f"{name} can only be set by the person, on the asset's page")
        if kinds.get(name) == "file":
            path = Path(str(value)).expanduser()
            if not path.is_absolute() and project.folder:
                path = project.folder / path
            path = path.resolve()
            if not any(path.is_relative_to(root) for root in roots):
                raise ValueError(f"{name} must be a file inside the project")
            params = params | {name: str(path)}
    return start_run(runs, project, asset_id, pipeline, params, asked_by=by)


def import_model(
    runs: RunStore,
    project: Project,
    path: str,
    name: str,
    category: str,
    asset_id: str = "",
    version: str = "",
    note_ids: list[str] | None = None,
    max_triangles: int | None = None,
) -> dict:
    """Make an asset from a model already in the project, or with `asset_id` a new version of that
    asset. The file is copied, never moved."""
    if path not in {m["path"] for m in project_models(project)}:
        raise ValueError(f"{path} is not a model in this project")
    if asset_id:
        record = {**show(project, check(ASSET_ID, asset_id, "asset id")), "id": asset_id}
    else:
        record = create(project, name, category, "godot", "")
    params = {"path": str(project.folder / path), "engine": record["engine"]}
    if version:
        if not asset_id:
            raise ValueError("a version needs its asset_id")
        params["base_version"] = check(VERSION, version, "version")
        show(project, asset_id, version)
    if note_ids:
        params["notes"] = ",".join(check(NOTE, n, "note id") for n in note_ids)
    if max_triangles:
        params["max_triangles"] = int(max_triangles)
    run = start_run(runs, project, record["id"], "copy-3d", params)
    return {"asset_id": record["id"], "run_id": run["id"]}


def from_market(
    runs: RunStore, project: Project, source: str, model_id: str, name: str, category: str
) -> dict:
    """An asset from a marketplace model. The run stops before the download, for a person."""
    if source not in market_keys.MARKETS:
        raise ValueError(f"source is one of {', '.join(market_keys.MARKETS)}")
    params = {"source": source, "model_id": check(MARKET_ID, model_id, "model id")}
    record = create(project, name, category, "godot", "")
    params["engine"] = record["engine"]
    run = start_run(runs, project, record["id"], "market-3d", params)
    return {"asset_id": record["id"], "run_id": run["id"]}


def search_market(data_dir: Path, project: Project, source: str, query: str) -> list:
    if source not in market_keys.MARKETS:
        raise ValueError(f"source is one of {', '.join(market_keys.MARKETS)}")
    args = ["market", "search", f"--source={source}", f"--query={query[:100]}"]
    return run_json(project, *args, env=market_keys.env(data_dir))["results"]


def duplicate(runs: RunStore, project: Project, asset_id: str, version: str, name: str) -> dict:
    """A new asset that starts as a copy of one version: the base of a variation."""
    source = show(project, asset_id)
    check(VERSION, version, "version")
    record = create(project, name, source["category"], source["engine"], source.get("brief", ""))
    params = {"from_asset": asset_id, "from_version": version, "engine": record["engine"]}
    run = start_run(runs, project, record["id"], "copy-3d", params)
    return {"asset_id": record["id"], "run_id": run["id"]}


def set_details(project: Project, asset_id: str, changes: dict) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id")]
    return run_json(project, "asset", "set", *ids, f"--changes={_json_arg(changes)}")


def defaults(project: Project, changes: dict | None = None) -> dict:
    """The target, tier and style of assets that say none of their own."""
    args = [] if changes is None else [f"--changes={_json_arg(changes)}"]
    return run_json(project, "asset", "defaults", *args)


def _json_arg(value: dict) -> str:
    text = json.dumps(value)
    if len(text) > 100_000:
        raise ValueError("too much")
    return text


VARIATION_LIMIT = 12


def make_variations(
    runs: RunStore,
    project: Project,
    asset_id: str,
    version: str,
    wanted: list[dict],
    copy_notes: bool = True,
) -> list[dict]:
    """New assets that start as copies of one version, each with what should be different about it
    pinned as its first note."""
    source = show(project, asset_id)
    check(VERSION, version, "version")
    if version not in source["versions"]:
        raise ValueError(f"No version {version}. {asset_id} has {', '.join(source['versions'])}")
    if not 1 <= len(wanted) <= VARIATION_LIMIT:
        raise ValueError(f"give 1 to {VARIATION_LIMIT} variations")
    if not all(isinstance(v, dict) and str(v.get("name") or "").strip() for v in wanted):
        raise ValueError("each variation needs a name, and may say what to change")
    made = []
    for variation in wanted:
        record = create(
            project,
            str(variation["name"]).strip(),
            source["category"],
            source["engine"],
            source.get("brief", ""),
        )
        # Before the copy starts: the run writes the same asset file.
        args = [record["id"], f"--from-asset={asset_id}", f"--from-version={version}"]
        args.append(f"--change={str(variation.get('change') or '')[:4000]}")
        if copy_notes:
            args.append("--copy-notes")
        run_json(project, "asset", "derive", *args)
        params = {"from_asset": asset_id, "from_version": version, "engine": record["engine"]}
        run = start_run(runs, project, record["id"], "copy-3d", params)
        made.append({"asset_id": record["id"], "name": record["name"], "run_id": run["id"]})
    return made


def new_batch(project: Project, spec: dict) -> dict:
    return run_json(project, "asset", "batch", "new", f"--spec={_json_arg(spec)}")


def batches(project: Project) -> list:
    return run_json(project, "asset", "batch", "list")


def batch(project: Project, batch_id: str) -> dict:
    return run_json(project, "asset", "batch", "show", check(ASSET_ID, batch_id, "batch id"))


def made(project: Project, asset_id: str, version: str) -> dict:
    """What has been made from a version and kept: converted files and the last reports."""
    check(ASSET_ID, asset_id, "asset id")
    check(VERSION, version, "version")
    root = project.library / asset_id
    outputs = root / "outputs" / version
    files = [
        {"name": p.name, "bytes": p.stat().st_size, "made": p.stat().st_mtime}
        for p in sorted(outputs.glob("*"))
        if p.is_file() and not p.name.startswith(("partial", "finish")) and p.name != "licence.json"
        and p.suffix not in (".log", ".json") and p.name != "rough.stl"
    ]
    reports = {}
    reviews = root / "reviews" / version
    kept = {"uv": "uv.json", "print": "print.json", "fidelity": "fidelity/fidelity.json"}
    for kind, name in kept.items():
        try:
            report = json.loads((reviews / name).read_text("utf-8"))
        except (OSError, ValueError):
            continue
        images = sorted(
            p.relative_to(reviews).as_posix() for p in (reviews / "fidelity").glob("*.png")
        )
        reports[kind] = {"report": report, "images": images if kind == "fidelity" else []}
    return {"files": files, "reports": reports}


def finishes(runs: RunStore, project: Project, asset_id: str, version: str, wanted: list) -> dict:
    params = {"change_version": check(VERSION, version, "version"), "finishes": json.dumps(wanted)}
    params["engine"] = show(project, asset_id)["engine"]
    return start_run(runs, project, asset_id, "finishes-3d", params)


def decide(
    project: Project, asset_id: str, version: str, stage: str, approve: bool, note: str
) -> dict:
    return run_json(
        project,
        "asset",
        "approve",
        check(ASSET_ID, asset_id, "asset id"),
        check(VERSION, version, "version"),
        check(STAGE, stage, "stage"),
        "--approve" if approve else "--reject",
        f"--note={note}",
    )


def past_minutes(project: Project, pipeline: str) -> dict | None:
    """How long this pipeline took in this library: the middle run, the shortest and the longest.
    Only the stages' own time counts, not the wait for a person at an approval. None until three
    versions have finished; nothing is guessed."""
    took = []
    for file in project.library.glob("*/*/version.json"):
        try:
            record = json.loads(file.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        if record.get("pipeline") != pipeline or record.get("status") != "completed":
            continue
        if any(s.get("from") for s in record["stages"].values()):
            continue  # run from a stage: only part of the work was done here
        if record.get("until"):
            continue  # stopped at a node on purpose
        seconds = [s["seconds"] for s in record["stages"].values() if s.get("seconds") is not None]
        if seconds:
            took.append(sum(seconds) / 60)
    took.sort()
    if len(took) < 3:
        return None
    return {
        "runs": len(took),
        "typical": round(median(took), 1),
        "shortest": round(took[0], 1),
        "longest": round(took[-1], 1),
    }


def plan(project: Project, pipeline: str, params: dict[str, Any]) -> dict:
    """A plan that can't run comes back as {ok: false, error}, not as an exception."""
    check(PIPELINE, pipeline, "pipeline")
    try:
        return run_json(project, "pipeline", "plan", pipeline, *param_args(params))
    except PipelineError as exc:
        return {"ok": False, "error": str(exc)}


def start_run(
    runs: RunStore,
    project: Project,
    asset_id: str,
    pipeline: str,
    params: dict[str, Any],
    from_version: str | None = None,
    allow_remote: bool = False,
    asked_by: str | None = None,
    from_stage: str | None = None,
    until: str | None = None,
    node: str | None = None,
) -> dict:
    args = [
        "asset",
        "run",
        check(ASSET_ID, asset_id, "asset id"),
        f"--pipeline={check(PIPELINE, pipeline, 'pipeline')}",
        *param_args(params),
    ]
    if from_version:
        args.append(f"--from-version={check(VERSION, from_version, 'version')}")
    if from_stage:
        args.append(f"--from-stage={check(STAGE, from_stage, 'stage')}")
    if until:
        args.append(f"--until={check(STAGE, until, 'node')}")
    if node:
        args.append(f"--node={check(STAGE, node, 'node')}")
    if pipeline.startswith("workflow-"):
        args += files_under(project)
    if allow_remote:
        args.append("--allow-remote")
    if asked_by:
        args.append(f"--asked-by={asked_by}")
    return runs.start(project, args, ["asset", "run"])


def resume(runs: RunStore, project: Project, asset_id: str, version: str) -> dict:
    args = [
        "asset",
        "resume",
        check(ASSET_ID, asset_id, "asset id"),
        check(VERSION, version, "version"),
        *files_under(project),  # read only when the version is a workflow's
    ]
    return runs.start(project, args, ["asset", "resume"])


def files_under(project: Project) -> list[str]:
    """Where a workflow run from the web may import files from: the project, nowhere else."""
    roots = [project.folder] if project.folder else [project.library, project.source_assets]
    return [f"--files-under={root}" for root in roots]


def version_workflow(project: Project, asset_id: str, version: str) -> dict:
    """The graph a version was made from, ready to change and run again."""
    asset_id, version = check(ASSET_ID, asset_id, "asset id"), check(VERSION, version, "version")
    return run_json(project, "asset", "workflow", asset_id, version)["workflow"]


def forget(project: Project, asset_id: str, stage: str) -> None:
    asset_id, stage = check(ASSET_ID, asset_id, "asset id"), check(STAGE, stage, "stage")
    run_text(project, "asset", "forget", asset_id, stage)


def continue_after_gates(
    runs: RunStore, project: Project, asset_id: str, version: str
) -> dict | None:
    """Resume a paused version once nothing on it waits for a person."""
    record = show(project, asset_id, version)
    waiting = any(a.get("state") == "pending" for a in record.get("approvals", []))
    if record.get("status") != "awaiting-approval" or waiting:
        return None
    return resume(runs, project, asset_id, version)


def version_file(project: Project, asset_id: str, version: str, relative: str) -> Path | None:
    """A file inside one version's folder, links followed, or None."""
    check(ASSET_ID, asset_id, "asset id")
    check(VERSION, version, "version")
    base = (project.library / asset_id / version).resolve()
    if "\0" in relative:
        return None
    target = (base / relative).resolve()
    return target if target.is_relative_to(base) and target.is_file() else None


def start_command(
    runs: RunStore, project: Project, path: list[str], values: dict[str, str | bool]
) -> dict:
    command = commands.find(commands.tree(project), path)
    return runs.start(project, commands.build_args(command, values), command["path"])
