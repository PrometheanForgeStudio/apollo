"""The music and sound-effect pipelines: make or bring the audio, level and export it, check, package."""

from __future__ import annotations

import json
import random
import shutil

from tools.core import validation
from tools.core.pipeline import ParamSpec, Pipeline, RunState, Stage, StageFailed
from tools.core.providers import StageContext, StageOutput
from tools.core.providers.sfx_synth import PRESETS
from tools.core.storage import now, read_json, slug

_LICENCES = ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"]


def _number(p: dict, name: str, default: float | None, low: float, high: float, whole: bool = False):
    value = p.get(name)
    if value is None or value == "":
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, not {value!r}") from None
    if not low <= number <= high or (whole and not number.is_integer()):
        raise ValueError(f"{name} must be {'a whole number ' if whole else ''}between {low:g} and {high:g}")
    return int(number) if whole else number


def _choice(p: dict, name: str, choices: tuple[str, ...], default: str) -> str:
    value = p.get(name) or default
    if value not in choices:
        raise ValueError(f"{name} must be one of {', '.join(choices)}, not {value!r}")
    return value


def _seed(p: dict) -> int:
    if p.get("seed") in (None, ""):
        p["seed"] = random.randrange(2 ** 31)     # kept, so the version can be made again
    return _number(p, "seed", None, 0, 2 ** 31 - 1, whole=True)


def _import_stage(p: dict) -> Stage:
    path = str(p.get("audio") or "").strip()
    if not path:
        raise ValueError("choose an audio file")
    return Stage("reference", capability="source.import", provider="file-import", title="Import the audio",
                 params={"path": path, "licence": p.get("audio_licence") or "unknown",
                         "licence_note": p.get("licence_note") or ""}, marks="generated")


def _takes(record: dict) -> list[str]:
    """The processing stages of a version checked before its check recorded them."""
    return sorted(k.split(":")[0] for k in record["artifacts"] if k.startswith("process") and k.endswith(":audio"))


def validate_audio(state: RunState, ctx: StageContext) -> StageOutput:
    merged = validation.Report("audio", state.record["asset_id"])
    from tools.core.pipelines.steps.versions import stage_of

    takes = [stage_of(state, ctx.inputs[port])
             for port in sorted(ctx.inputs, key=lambda port: int(port.rsplit("_", 1)[1]))]
    for n, stage in enumerate(takes, 1):
        audio = state.artifact_path(f"{stage}:audio")
        report = validation.validate_audio(audio, ctx.params, read_json(state.artifact_path(f"{stage}:report")))
        for check in report.checks:
            if len(takes) > 1:
                check.id, check.label = f"{stage}.{check.id}", f"Sound {n}: {check.label}"
            merged.checks.append(check)
    out = ctx.work_dir / "validation.json"
    data = validation.write(merged, out)
    state.record["validation"] = {"profile": "audio", "passed": data["passed"], "counts": data["counts"],
                                  "report": out.relative_to(state.version_dir).as_posix(), "takes": takes}
    if not merged.passed:
        raise StageFailed("validation failed: see the report")
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])


def package_audio(state: RunState, ctx: StageContext) -> StageOutput:
    from tools.core.pipelines.steps.package import licences_md

    record = state.record
    asset = state.library.get(record["asset_id"])
    engine = record["params"].get("engine") or asset.get("engine", "godot")
    name = slug(asset["name"])
    pkg = ctx.work_dir / name
    pkg.mkdir(parents=True)
    files, kinds, sounds = {}, {}, []
    takes = record["validation"].get("takes") or _takes(record)
    for n, stage in enumerate(takes, 1):
        stem = name if len(takes) == 1 else f"{name}_{n:02d}"
        report = read_json(state.artifact_path(f"{stage}:report"))
        for key, suffix in (("audio", "wav"), ("ogg", "ogg")):
            file = pkg / f"{stem}.{suffix}"
            shutil.copy2(state.artifact_path(f"{stage}:{key}"), file)
            files[f"{suffix}{n}"], kinds[f"{suffix}{n}"] = file, f"audio.{suffix}"
        sounds.append({"name": stem, "duration_s": report["duration_s"], "channels": report["channels"],
                       "loop": bool(report.get("loop")), "bpm": (report.get("loop") or {}).get("bpm"),
                       "loudness": report["loudness"]})
    files["validation"] = pkg / "validation.json"
    shutil.copy2(state.version_dir / record["validation"]["report"], files["validation"])
    main = record["artifacts"][f"{takes[0]}:audio"]
    files["licences"] = pkg / "LICENSES.md"
    files["licences"].write_text(licences_md(record, main), encoding="utf-8")
    manifest = {"schema": "apollo.asset-manifest/1", "exported_at": now(), "engine": engine,
                "asset": {k: asset[k] for k in ("id", "name", "category", "brief", "tags")},
                "version": record["version"], "parent": record.get("parent"), "pipeline": record["pipeline"],
                "params": record["params"], "plan": record["plan"], "artifacts": record["artifacts"],
                "validation": record.get("validation"), "licence": main.get("licence"), "sounds": sounds,
                "files": {k: p.name for k, p in files.items()}}
    files["manifest"] = pkg / f"{name}.asset-manifest.json"
    files["manifest"].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    dest = state.library.asset_dir(record["asset_id"]) / "exports" / engine / record["version"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(pkg, dest / name)
    return StageOutput(files, kinds={**kinds, "manifest": "report.json", "licences": "text.markdown",
                                     "validation": "report.json"}, metadata={"export_dir": str(dest / name)})


def _tail(target: float, one_shot: bool, sounds: list[str]) -> list[Stage]:
    return [
        Stage("validate", builtin=validate_audio, title="Check the audio", marks="validated",
              inputs={f"audio_{n}": f"{stage}:audio" for n, stage in enumerate(sounds, 1)},
              params={"target_lufs": target, "one_shot": one_shot}, approval="after"),
        Stage("package", builtin=package_audio, title="Package the audio", inputs={"report": "validate:report"},
              marks="exported", approval="before"),
    ]


def _process(stage_id: str, source: str, params: dict, title: str) -> Stage:
    return Stage(stage_id, capability="audio.process", provider="ffmpeg-audio", title=title,
                 inputs={"audio": source}, params=params, marks="processed", timeout_s=900)


def _music_stages(p: dict) -> list[Stage]:
    source = _choice(p, "source", ("prompt", "import"), "prompt")
    loop = _choice(p, "loop", ("yes", "no"), "yes") == "yes"
    planning = _choice(p, "planning", ("no", "yes"), "no") == "yes"
    duration = _number(p, "duration", 60.0, 10, 240)
    bpm = _number(p, "bpm", None, 40, 240, whole=True)
    target = _number(p, "target_lufs", -24.0, -40, -8)
    stages: list[Stage] = []
    if source == "prompt":
        prompt = str(p.get("prompt") or p.get("brief") or "").strip()
        if not prompt:
            raise ValueError("describe the music (prompt)")
        # A loop needs audio past its end to blend into its start, and the model's intro and
        # ending are cut off first: ask for that much more.
        asked = duration + max(10.0, (480 / bpm if bpm else 0) + 6) if loop else duration
        stages.append(Stage("generate", capability="audio.generate.music", provider="ace-step",
                            title="Make the music", marks="generated", timeout_s=3600,
                            params={"prompt": prompt, "lyrics": str(p.get("lyrics") or "").strip(),
                                    "duration": asked, "seed": _seed(p), "bpm": bpm,
                                    "key": str(p.get("key") or "").strip(), "planning": planning}))
        audio = "generate:audio"
    else:
        stages.append(_import_stage(p))
        audio = "reference:source"
    stages.append(_process("process", audio, {
        "trim": True, "loop": loop, "bpm": bpm if loop else None, "target_lufs": target,
        "loop_seconds": duration if loop and source == "prompt" else None,
        "composed": loop and source == "prompt"},
        "Trim, loop and set the loudness" if loop else "Trim and set the loudness"))
    return stages + _tail(target, False, ["process"])


def _sfx_stages(p: dict) -> list[Stage]:
    source = _choice(p, "source", ("procedural", "prompt", "import"), "procedural")
    stages: list[Stage] = []
    params = {"trim": True, "one_shot": True}
    if source != "import":
        if source == "procedural":
            provider, made = "sfx-synth", {"preset": _choice(p, "preset", PRESETS, "click")}
        else:
            prompt = str(p.get("prompt") or p.get("brief") or "").strip()
            if not prompt:
                raise ValueError("describe the sound (prompt)")
            provider, made = "moss-sfx", {"prompt": prompt, "seconds": _number(p, "seconds", 5.0, 1, 30),
                                          "steps": _number(p, "steps", 100, 10, 200, whole=True)}
        count = _number(p, "variations", 1, 1, 8, whole=True)
        seed = _seed(p)
        for n in range(1, count + 1):
            stages.append(Stage(f"generate-{n}", capability="audio.generate.sfx", provider=provider,
                                title=f"Make sound {n}", marks="generated", timeout_s=3600,
                                params={**made, "seed": seed + n - 1}))
        stages += [_process(f"process-{n}", f"generate-{n}:audio", params, f"Trim and level sound {n}")
                   for n in range(1, count + 1)]
    else:
        stages += [_import_stage(p), _process("process-1", "reference:source", params, "Trim and level")]
    return stages + _tail(-24.0, True, [s.id for s in stages if s.id.startswith("process")])


_IMPORT = [
    ParamSpec("audio", "Audio file", "file", None, show_when={"source": ["import"]}, help="WAV, OGG, MP3 or FLAC"),
    ParamSpec("audio_licence", "Audio's licence", "choice", "unknown", _LICENCES, show_when={"source": ["import"]}),
    ParamSpec("licence_note", "Licence note", "text", None, show_when={"source": ["import"]}),
]

MUSIC = Pipeline(
    id="music", title="Music", category="music",
    description="A piece of music: made from a description or brought as a file, looped on whole bars, "
                "set to a loudness and exported as WAV and OGG. No engine import check.",
    params=[
        ParamSpec("source", "Where the music comes from", "choice", "prompt", ["prompt", "import"],
                  "prompt: made from your description (ACE-Step) · import: a file you have"),
        ParamSpec("prompt", "Describe the music", "textarea", None, show_when={"source": ["prompt"]},
                  help="style, mood and instruments, e.g. tense boss fight, taiko drums and low brass"),
        ParamSpec("lyrics", "Lyrics", "textarea", None, show_when={"source": ["prompt"]},
                  help="empty makes it instrumental"),
        ParamSpec("duration", "Length (seconds)", "number", 60, show_when={"source": ["prompt"]},
                  help="10 to 240; a loop with a tempo is rounded to whole bars"),
        ParamSpec("bpm", "Tempo (BPM)", "number", None, help="for an imported file, its real tempo"),
        ParamSpec("key", "Key", "text", None, show_when={"source": ["prompt"]}, help="e.g. A minor"),
        ParamSpec("seed", "Seed", "number", None, show_when={"source": ["prompt"]},
                  help="empty picks one; the same seed and settings give the same music"),
        ParamSpec("planning", "Plan the song first", "choice", "no", ["no", "yes"], show_when={"source": ["prompt"]},
                  help="a language model sketches the structure first: needs more memory and time"),
        ParamSpec("loop", "Loop", "choice", "yes", ["yes", "no"],
                  help="yes: the end blends into the start, so it repeats without a break"),
        ParamSpec("target_lufs", "Loudness (LUFS)", "number", -24),
        *_IMPORT,
    ],
    build=_music_stages, main_artifact="process:audio")

SFX = Pipeline(
    id="sfx", title="Sound effect", category="audio",
    description="Short sounds: made from a description (MOSS-SoundEffect), by the built-in synthesiser "
                "(retro and interface sounds) or brought as a file, trimmed, levelled and exported as WAV and OGG. No engine import check.",
    params=[
        ParamSpec("source", "Where the sound comes from", "choice", "procedural", ["procedural", "prompt", "import"],
                  "procedural: made by Apollo, no download · prompt: from your description (MOSS-SoundEffect, "
                  "Apple Silicon) · import: a file you have"),
        ParamSpec("prompt", "Describe the sound", "textarea", None, show_when={"source": ["prompt"]},
                  help="what is heard, e.g. a heavy wooden door creaks open slowly"),
        ParamSpec("seconds", "Length (seconds)", "number", 5, show_when={"source": ["prompt"]},
                  help="1 to 30; silence around the sound is trimmed. Each sound takes minutes"),
        ParamSpec("steps", "Steps", "number", 100, show_when={"source": ["prompt"]},
                  help="fewer is faster and rougher"),
        ParamSpec("preset", "Kind of sound", "choice", "click", list(PRESETS), show_when={"source": ["procedural"]}),
        ParamSpec("variations", "Variations", "number", 1, show_when={"source": ["procedural", "prompt"]},
                  help="1 to 8 sounds of the same kind"),
        ParamSpec("seed", "Seed", "number", None, show_when={"source": ["procedural", "prompt"]},
                  help="empty picks one; another seed gives another sound"),
        *_IMPORT,
    ],
    build=_sfx_stages, main_artifact="process-1:audio")
