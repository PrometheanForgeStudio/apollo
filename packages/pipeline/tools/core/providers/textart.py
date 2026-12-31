"""Text-to-asset compilers: KILN (3D models), PAGAN (sprites) and SEGAN (audio).

All three are local Apache-2.0 Python CLIs by the same author, with one shape: an agent (or a
person) writes a YAML source file, and the tool compiles it, deterministically and offline,
into game files. They generate nothing with a model, so there are no weights to licence.

    KILN   https://kiln3d.dev/   pip: kiln-gen    models/<name>.kiln.yaml   -> .glb
    PAGAN  https://pagan.top/    pip: pagan-gen   sprites/<name>.sprite.yaml -> .png sheets
    SEGAN  https://segan.top/    pip: segan-gen   sfx/<name>.sfx.yaml        -> .wav / .ogg

One stage = a fresh project in `ctx.work_dir/project`: `init`, write the source, `build --json`.
Apollo never runs the network commands (`kiln pack mirror`, `segan sounds add`, `segan samples
fetch`); a source that needs downloaded material fails to build here, and that is on purpose.

Verified 2026-12-18: KILN 0.35.0 on macOS arm64 (M1 Pro, 16 GB); PAGAN 0.23.0 sprite build → PNG;
SEGAN 0.17.2 sfx build → WAV, both on macOS arm64 (M1 Pro, 16 GB).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from tools.core import locate, procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
SOURCE_NAME = re.compile(r"^name:[ \t]*(\S+)[ \t]*$", re.MULTILINE)

KIND_BY_SUFFIX = {".glb": "mesh.glb", ".png": "image.png", ".wav": "audio.wav", ".ogg": "audio.ogg",
                  ".gif": "image.gif", ".tscn": "godot.scene", ".tres": "godot.resource", ".fnt": "font.fnt"}


def parse_json_output(text: str) -> dict:
    """The last JSON object a `--json` command printed (the tools print one line; skip anything else)."""
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
    raise ValueError("the tool printed no JSON result")


class TextArtCompiler(Provider):
    """Shared code. A subclass sets the program, the source layout and its capability."""

    kind = "local-process"
    program: str                       # executable name, e.g. "kiln-gen"
    aliases: tuple[str, ...] = ()      # other names to look for on PATH
    env_var: str                       # explicit path override, e.g. APOLLO_KILN3D
    install_hint: str
    # source type -> (folder, suffix) inside the tool's project
    layouts: dict[str, tuple[str, str]]
    default_type: str
    output_name: str                   # name of the main artifact: "mesh", "image", "audio"
    output_kinds: tuple[str, ...]      # artifact kinds that count as the main output
    init_options: tuple[str, ...] = ()  # params passed to `init` as --option value
    scrub_env: tuple[str, ...] = ()     # variables removed so the tool cannot reach the network

    # --- detection -------------------------------------------------------------------------------

    def executable(self) -> str | None:
        return locate.find(self.program, env_var=self.env_var, aliases=self.aliases)

    def detect(self) -> ProviderStatus:
        exe = self.executable()
        if not exe:
            return ProviderStatus(False, missing=[f"{self.program} not found on PATH (or set {self.env_var})"],
                                  message=self.install_hint)
        return ProviderStatus(True, location=exe)

    installable = True

    def install(self, log: Path) -> ProviderStatus:
        """Install this compiler with pipx (pure-Python CLI). Writes progress to `log`."""
        if locate.find(self.program, env_var=self.env_var, aliases=self.aliases):
            return self.detect()
        import shutil
        pipx = shutil.which("pipx")
        if not pipx:
            raise RuntimeError(f"pipx is not on PATH; install {self.program} yourself: {self.install_hint}")
        procs.run([pipx, "install", self.program], log, timeout_s=600)
        return self.detect()

    # --- running ---------------------------------------------------------------------------------

    def _run(self, ctx: StageContext, exe: str, args: list[str], cwd: Path) -> dict:
        """Run `exe --json <args>`; output goes to the stage log; returns the JSON it printed."""
        start = ctx.log.stat().st_size if ctx.log.exists() else 0
        env = {k: v for k, v in os.environ.items() if k not in self.scrub_env}
        failure: procs.ProcessFailed | None = None
        try:
            procs.run([exe, "--json", *args], ctx.log, cwd=cwd, env=env, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            failure = e
        with open(ctx.log, "rb") as f:
            f.seek(start)
            printed = f.read().decode(errors="replace")
        try:
            result = parse_json_output(printed)
        except ValueError:
            if failure:
                raise failure
            raise
        if failure or result.get("ok") is False:
            errors = [f"{f.get('rule', '')} {f.get('message', '')}".strip()
                      for f in result.get("findings") or [] if f.get("severity") == "error"]
            why = "; ".join(errors) or str(result.get("error") or "see the log")
            raise RuntimeError(f"{self.name} {args[0]} failed: {why}")
        return result

    def _source(self, ctx: StageContext) -> str | None:
        if "source" in ctx.inputs:
            return Path(ctx.inputs["source"]).read_text(encoding="utf-8")
        text = ctx.params.get("source")
        return str(text) if text else None

    def _name(self, ctx: StageContext, source: str | None = None) -> str:
        """The asset's name. The tools require the source's own `name:` to match its file name, so
        that one wins; a different `name` param is an error rather than a silent rewrite of the source."""
        declared = SOURCE_NAME.search(source).group(1).strip("'\"") if source and SOURCE_NAME.search(source) else None
        name = ctx.params.get("name") or declared
        if not name and "source" in ctx.inputs:
            name = Path(ctx.inputs["source"]).name.split(".")[0]
        name = str(name or "asset")
        if not NAME.match(name):
            raise ValueError(f"name {name!r}: use lower-case letters, digits, '-' and '_' (up to 64)")
        if declared and declared != name:
            raise ValueError(f"the source says name: {declared}, but the stage asked for {name!r}; they must match")
        return name

    def extra_licences(self, source: str) -> list[LicenceRecord]:
        """Records for material the source pulls in beyond the tool itself."""
        return []

    def scaffold(self, ctx: StageContext, exe: str, project: Path, name: str, source_type: str) -> list[str] | None:
        """`new` arguments when no source is given, or None if this provider cannot scaffold."""
        return None

    def _after_init(self, ctx: StageContext, exe: str, project: Path) -> None:
        """Tool-specific setup after `init` (e.g. a default palette). Default: nothing."""

    def run(self, ctx: StageContext) -> StageOutput:
        exe = self.executable()
        if not exe:
            raise RuntimeError(f"{self.name} is not installed: {self.install_hint}")
        version = procs.run([exe, "--version"], ctx.log, timeout_s=30).strip().splitlines()[-1:] or [None]

        source = self._source(ctx)
        name = self._name(ctx, source)
        source_type = str(ctx.params.get("type") or self.default_type)
        if source_type not in self.layouts:
            raise ValueError(f"type {source_type!r}: {self.name} takes {', '.join(self.layouts)}")
        folder, suffix = self.layouts[source_type]

        project = ctx.work_dir / "project"
        init = ["init", str(project)]
        for opt in self.init_options:
            if ctx.params.get(opt):
                init += [f"--{opt}", str(ctx.params[opt])]
        self._run(ctx, exe, init, ctx.work_dir)
        self._after_init(ctx, exe, project)

        if source is not None:
            path = project / folder / f"{name}{suffix}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
        else:
            new = self.scaffold(ctx, exe, project, name, source_type)
            if new is None:
                raise ValueError(f"{self.name} needs a source: a {suffix} file as input 'source' or the text as param 'source'")
            self._run(ctx, exe, new, project)
            source = (project / folder / f"{name}{suffix}").read_text(encoding="utf-8")

        result = self._run(ctx, exe, ["build"], project)
        artifacts, kinds = self._collect(project, result, name)
        findings = result.get("findings") or []
        return StageOutput(
            artifacts, kinds=kinds, model=None, seed=None,
            metadata={"tool": self.id, "version": version[0], "source_type": source_type,
                      "seconds": result.get("seconds"), "peak_memory_gb": result.get("peak_memory_gb"),
                      "warnings": sum(1 for f in findings if f.get("severity") == "warning"),
                      "findings": findings},
            licences=self.extra_licences(source))

    def _collect(self, project: Path, result: dict, name: str) -> tuple[dict[str, Path], dict[str, str]]:
        written = [project / p for p in result.get("written") or []]
        if not written:  # tools that do not list their files: take everything in the output folder
            out_dir = project / str(result.get("output_dir") or "build")
            written = sorted(p for p in out_dir.rglob("*") if p.is_file())
        artifacts: dict[str, Path] = {}
        kinds: dict[str, str] = {}
        main = [p for p in written if KIND_BY_SUFFIX.get(p.suffix.lower()) in self.output_kinds]
        main.sort(key=lambda p: (p.name.split(".")[0] != name, str(p)))
        for p in written:
            if not p.is_file():
                continue
            if main and p == main[0]:
                key = self.output_name
            elif p.name == "manifest.json":
                key = "manifest"
            else:
                key = re.sub(r"[^a-z0-9_]+", "_", str(p.relative_to(project)).lower()).strip("_")
            artifacts[key] = p
            kinds[key] = "report.json" if p.suffix.lower() == ".json" else KIND_BY_SUFFIX.get(p.suffix.lower(), "file")
        if self.output_name not in artifacts:
            raise RuntimeError(f"{self.name} built nothing Apollo can use ({', '.join(self.output_kinds)}); see the log")
        return artifacts, kinds


def _tool_record(component: str, url: str, owner_quote: str, verified: str) -> LicenceRecord:
    return LicenceRecord(component, "not-applicable", code_licence="Apache-2.0",
                         output_terms=owner_quote, source_url=url, verified_on="2026-12-18",
                         notes=f"deterministic compiler of the user's own source; no model weights. {verified}")


class Kiln3D(TextArtCompiler):
    order = 170
    id = "kiln3d"
    name = "KILN (kiln3d.dev)"
    homepage = "https://kiln3d.dev/"
    # `kiln-gen` only: other tools also install a `kiln` command (instruktlabs/kiln, a Node app).
    program = "kiln-gen"
    env_var = "APOLLO_KILN3D"
    install_hint = "pipx install kiln-gen (Python 3.11+); ask before installing"
    layouts = {"model": ("models", ".kiln.yaml")}
    default_type = "model"
    output_name = "mesh"
    output_kinds = ("mesh.glb",)
    init_options = ("style",)
    capabilities = [Capability(
        "mesh.compile.from-text", "Compile a KILN model source (.kiln.yaml) into a stylised GLB",
        inputs={"source": "text.kiln-yaml", "name": "text", "style": "text", "template": "text"},
        outputs={"mesh": "mesh.glb", "manifest": "report.json"})]
    requirements = Requirements(
        accelerators=("cpu",), min_memory_gb=1,
        evidence="measured 2026-12-18 on macOS arm64 (M1 Pro, 16 GB), kiln-gen 0.35.0, 'bean' template: "
                 "2.3 s, 0.28 GB peak. Windows and Linux not run (the site states no OS; pure-Python deps). "
                 "Blender only for FBX/BLEND/OBJ import, which Apollo does not use here")
    licences = [_tool_record("KILN compiler (kiln-gen)", "https://kiln3d.dev/",
                             "'Who owns the models? You do. KILN runs locally; nothing is uploaded and nothing is claimed.'",
                             "Code licence read from the installed package's LICENSE/NOTICE (Apache-2.0, Lukas Golino).")]

    def scaffold(self, ctx, exe, project, name, source_type):
        return ["new", "model", name, "--template", str(ctx.params.get("template") or "bean")]


class Pagan(TextArtCompiler):
    order = 180
    def _after_init(self, ctx: StageContext, exe: str, project: Path) -> None:
        """PAGAN needs a default palette before `build`; create one and wire it into pagan.toml."""
        self._run(ctx, exe, ["new", "palette", "default"], project)
        self._run(ctx, exe, ["config", "set", "default_palette", "default"], project)
    id = "pagan"
    name = "PAGAN (pagan.top)"
    homepage = "https://pagan.top/"
    program = "pagan-gen"
    aliases = ("pagan",)
    env_var = "APOLLO_PAGAN"
    install_hint = "pipx install pagan-gen (Python 3.11+); ask before installing"
    layouts = {"sprite": ("sprites", ".sprite.yaml"), "model": ("models", ".model.yaml")}
    default_type = "sprite"
    output_name = "image"
    output_kinds = ("image.png",)
    init_options = ("perspective",)
    capabilities = [Capability(
        "image.compile.from-text", "Compile a PAGAN source (.sprite.yaml / .model.yaml) into a pixel-art sprite sheet",
        inputs={"source": "text.pagan-yaml", "name": "text", "type": "sprite|model", "perspective": "text"},
        outputs={"image": "image.png", "manifest": "report.json"})]
    requirements = Requirements(
        accelerators=("cpu",),
        evidence="measured 2026-12-19 on macOS arm64 (M1 Pro, 16 GB), pagan-gen 0.23.0, default "
                 "palette sprite: build → PNG, <1 s. Windows and Linux not run")
    licences = [_tool_record("PAGAN compiler (pagan-gen)", "https://pagan.top/",
                             "'Who owns the art? You do... nothing is claimed.'",
                             "Code licence read from the installed package's LICENSE (Apache-2.0).")]


class Segan(TextArtCompiler):
    order = 190
    id = "segan"
    name = "SEGAN (segan.top)"
    homepage = "https://segan.top/"
    program = "segan-gen"
    aliases = ("segan",)
    env_var = "APOLLO_SEGAN"
    install_hint = "pipx install segan-gen (Python 3.11+); ask before installing"
    layouts = {"sfx": ("sfx", ".sfx.yaml"), "song": ("music", ".song.yaml")}
    default_type = "sfx"
    output_name = "audio"
    output_kinds = ("audio.wav", "audio.ogg")
    init_options = ("style",)
    scrub_env = ("FREESOUND_API_KEY",)
    capabilities = [Capability(
        "audio.compile.from-text", "Synthesise a SEGAN source (.sfx.yaml / .song.yaml) into WAV/OGG",
        inputs={"source": "text.segan-yaml", "name": "text", "type": "sfx|song", "style": "text"},
        outputs={"audio": "audio.wav", "manifest": "report.json"})]
    requirements = Requirements(
        accelerators=("cpu",),
        evidence="measured 2026-12-19 on macOS arm64 (M1 Pro, 16 GB), segan-gen 0.17.2, chiptune "
                 "sfx: build → WAV, ~1 s. Windows and Linux not run")
    licences = [_tool_record("SEGAN synthesiser (segan-gen)", "https://segan.top/",
                             "'The sound is yours.'",
                             "Code licence read from the installed package's LICENSE (Apache-2.0). Synth only.")]

    SAMPLE_HINTS = ("freesound:", "samples:", "sample:", "vsco2", "vcsl", "karoryfer", "neosound")

    def extra_licences(self, source: str) -> list[LicenceRecord]:
        low = source.lower()
        used = sorted({h.rstrip(":") for h in self.SAMPLE_HINTS if h in low})
        if not used:
            return []
        return [LicenceRecord("SEGAN samples or Freesound sounds referenced by the source", "unknown",
                              notes=f"source mentions {', '.join(used)}; each sample keeps its own licence "
                                    "(CC0 or CC BY per segan.top). Check with `segan sounds credits` and record it")]


__all__ = ["Kiln3D", "Pagan", "Segan", "TextArtCompiler", "parse_json_output"]


PROVIDERS = (Kiln3D, Pagan, Segan)
