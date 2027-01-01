"""An agent node: the app runs the agent, this asks it to and collects what it made.

The models, sign-ins and tools belong to the app, so the stage writes a request into the run's job
folder (`STUDIO_JOB_DIR`) and waits for the app's answer beside it.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from hephaestus import agent_answer, procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

# An output port, the files that count for it, and what such a file is.
MADE = {
    "image": {".png": "image.png", ".jpg": "image.jpeg", ".jpeg": "image.jpeg", ".webp": "image.webp"},
    "mesh": {".glb": "mesh.glb"},
    "audio": {".wav": "audio.wav", ".ogg": "audio.ogg", ".mp3": "audio.mp3"},
    "script": {".py": "text.python"},
    "json": {".json": "data.json"},
}
CONTEXT = "context_"


def _made(folder: Path) -> dict[str, tuple[Path, str]]:
    """The first file of each kind the agent left in `folder`, by name."""
    found: dict[str, tuple[Path, str]] = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        for port, kinds in MADE.items():
            if path.suffix.lower() in kinds:
                found.setdefault(port, (path, kinds[path.suffix.lower()]))
    return found


class Agent(Provider):
    order = 120
    id = "apollo-agent"
    name = "Apollo agent"
    kind = "python-worker"
    homepage = "https://github.com/promethean-works/apollo"
    generative_ai = True
    capabilities = [Capability("agent.run", "Give an agent a task and take what it makes")]
    requirements = Requirements(accelerators=("cpu",), network=True, uploads_user_data=True,
                                cost="what the chosen model costs",
                                evidence="the model runs where its provider in Settings, AI says")
    licences = [LicenceRecord("Agent output", "not-applicable",
                              notes="The chosen model's own terms cover what it writes.")]

    def detect(self) -> ProviderStatus:
        return ProviderStatus(True, None, "the Apollo app")

    def _ask(self, ctx: StageContext, job: Path, out: Path, instructions: str, ends: float) -> dict:
        """Put one request to the app and wait for its answer. Raises when there is none."""
        request = job / f"agent-{ctx.stage_id}.request.json"
        answer = request.with_name(f"agent-{ctx.stage_id}.response.json")
        request.unlink(missing_ok=True)  # first: a request without an answer starts a chat
        answer.unlink(missing_ok=True)
        part = request.with_suffix(".part")
        part.write_text(json.dumps({
            "stage": ctx.stage_id,
            **{name: ctx.params.get(name) or "" for name in ("prompt", "agent", "model", "role", "skills")},
            "instructions": instructions,
            "files": [str(path.resolve()) for name, path in sorted(ctx.inputs.items()) if name.startswith(CONTEXT)],
            "out": str(out),
        }), encoding="utf-8")
        os.replace(part, request)
        with open(ctx.log, "a", encoding="utf-8") as log:
            log.write("Waiting for the agent. It works in a chat of its own, where it asks before changing things.\n")

        while not answer.is_file():
            if ctx.cancelled():
                request.unlink(missing_ok=True)
                raise procs.Cancelled("cancelled")
            if time.monotonic() > ends:
                asked = request.with_name(f"agent-{ctx.stage_id}.waiting.json").is_file()  # the app's
                request.unlink(missing_ok=True)  # the app stops an agent whose request is gone
                why = ": it was waiting for your approval or answer in its chat" if asked else ""
                raise RuntimeError(f"the agent did not finish in time{why}")
            time.sleep(0.5)
        reply = json.loads(answer.read_text(encoding="utf-8"))
        if not reply.get("ok"):
            raise RuntimeError(reply.get("error") or "the agent failed")
        return reply

    def run(self, ctx: StageContext) -> StageOutput:
        job = os.environ.get("STUDIO_JOB_DIR")
        if not job:
            raise RuntimeError("an agent node runs from the Apollo app, which holds the agents and models")
        out = ctx.work_dir.resolve() / "out"
        out.mkdir()
        shape = [str(ctx.params.get(name) or "") for name in ("answer", "choices", "schema")]
        shape[0] = shape[0] or "text"
        if found := agent_answer.problem(*shape):
            raise RuntimeError(found)
        ends = time.monotonic() + (ctx.timeout_s or 3600)
        refused = ""
        while True:
            told = [str(ctx.params.get("instructions") or ""), agent_answer.asked(*shape), refused]
            reply = self._ask(ctx, Path(job), out, "\n\n".join(filter(None, told)), ends)
            try:
                said = agent_answer.read(reply.get("text") or "", *shape)
                break
            except ValueError as exc:
                if refused:  # asked twice
                    raise RuntimeError(f"the agent's answer does not fit: {exc}") from exc
                refused = f"Your earlier answer was not accepted: {exc}. Answer again."
                with open(ctx.log, "a", encoding="utf-8") as log:
                    log.write(f"Asking again: {exc}\n")

        text = ctx.work_dir / "reply.md"
        text.write_text(said, encoding="utf-8")
        made = _made(out)
        if shape[0] == "json":  # the reply, over a file the agent may also have left
            data = ctx.work_dir / "data.json"
            data.write_text(said, encoding="utf-8")
            made["json"] = (data, "data.json")
        return StageOutput(
            {"text": text, **{port: path for port, (path, _) in made.items()}},
            kinds={"text": "text.markdown", **{port: kind for port, (_, kind) in made.items()}},
            metadata={"chat": reply.get("chat"), "model": reply.get("model")},
            model=reply.get("model"),
        )


PROVIDERS = (Agent,)
