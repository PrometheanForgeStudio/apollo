"""Speech and stems, run in the speech environment (`muse.models.speech.install`)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from hephaestus import procs
from muse.models.speech import install as speech_setup
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

SCRIPT = Path(__file__).resolve().parent / "run.py"
STEMS = ("vocals", "drums", "bass", "other", "instrumental")


class _Speech(Provider):
    kind = "python-worker"
    generative_ai = True
    action = ""
    model = ""

    def detect(self) -> ProviderStatus:
        left = speech_setup.missing()
        return ProviderStatus(not left, location=str(speech_setup.folder()), missing=left,
                              message="ready" if not left else "download Speech on Models & tools")

    def _run(self, ctx: StageContext, names: tuple[str, ...], **args) -> StageOutput:
        left = speech_setup.missing()
        if left:
            raise RuntimeError("download Speech on Models & tools, or run `apollo component install speech` ("
                               + ", ".join(left) + ")")
        out = ctx.work_dir.resolve() / "out"
        out.mkdir()
        asked = ctx.work_dir.resolve() / "speech.json"
        asked.write_text(json.dumps({"action": self.action, "out": str(out), **args}), encoding="utf-8")
        procs.run([str(speech_setup.python()), "-I", str(SCRIPT), str(asked)], ctx.log, cwd=ctx.work_dir,
                  env={**os.environ, "HF_HUB_OFFLINE": "1"}, timeout_s=ctx.timeout_s or 3600, cancelled=ctx.cancelled)
        files = {name: out / f"{name}.{'txt' if name == 'text' else 'wav'}" for name in names}
        if self.action in ("speak", "clone"):
            files = {"audio": out / "speech.wav"}
        return StageOutput(files, kinds={n: "text.plain" if n == "text" else "audio.wav" for n in files},
                           model=self.model)


def _needs(accelerator: str, memory: float) -> Requirements:
    return Requirements(os=("macos",), accelerators=(accelerator,), min_memory_gb=memory, disk_gb=5,
                        evidence="run on an Apple M1 Pro with 16 GB")


class KokoroSpeech(_Speech):
    order = 290
    id = "kokoro"
    name = "Kokoro speech"
    homepage = "https://github.com/thewh1teagle/kokoro-onnx"
    action = "speak"
    model = "Kokoro-82M"
    capabilities = [Capability("audio.speak", "Say a text, or a dialogue, in preset voices",
                               inputs={"text": "text"}, outputs={"audio": "audio.wav"})]
    requirements = _needs("cpu", 4)
    licences = [LicenceRecord("Kokoro-82M weights", "commercial-clear", code_licence="MIT (kokoro-onnx)",
                              weights_licence="Apache-2.0", source_url="https://huggingface.co/hexgrad/Kokoro-82M",
                              verified_on="2026-12-30",
                              notes="Runs with espeak-ng (GPL-3.0) as its pronunciation library")]

    def run(self, ctx: StageContext) -> StageOutput:
        return self._run(ctx, (), text=str(ctx.params.get("text") or ""), voice=ctx.params.get("voice") or "af_heart",
                         speed=float(ctx.params.get("speed") or 1.0),
                         model=str(speech_setup.model_file("kokoro-v1.0.onnx")),
                         voices=str(speech_setup.model_file("voices-v1.0.bin")))


class ChatterboxClone(_Speech):
    order = 300
    id = "chatterbox"
    name = "Chatterbox voice copy"
    homepage = "https://github.com/resemble-ai/chatterbox"
    action = "clone"
    model = "Chatterbox Turbo"
    capabilities = [Capability("audio.clone", "Say a text in the voice of a recording",
                               inputs={"audio": "audio.wav", "text": "text"}, outputs={"audio": "audio.wav"})]
    requirements = _needs("metal", 16)
    licences = [LicenceRecord("Chatterbox Turbo weights (MLX conversion)", "conditional", weights_licence="Apache-2.0",
                              source_url="https://huggingface.co/mlx-community/chatterbox-turbo-fp16",
                              verified_on="2026-12-30",
                              conditions=["Copy only a voice whose owner agreed to it"])]

    def run(self, ctx: StageContext) -> StageOutput:
        return self._run(ctx, (), text=str(ctx.params.get("text") or ""),
                         reference=str(ctx.inputs["audio"].resolve()), model=str(speech_setup.snapshot("chatterbox")))


class WhisperTranscribe(_Speech):
    order = 310
    id = "whisper"
    name = "Whisper transcription"
    homepage = "https://github.com/openai/whisper"
    generative_ai = False
    action = "transcribe"
    model = "Whisper large v3 turbo"
    capabilities = [Capability("audio.transcribe", "Write down what a recording says",
                               inputs={"audio": "audio.wav"}, outputs={"text": "text.plain"})]
    requirements = _needs("metal", 8)
    licences = [LicenceRecord("Whisper large v3 turbo (MLX conversion)", "commercial-clear", weights_licence="MIT",
                              source_url="https://huggingface.co/openai/whisper-large-v3-turbo",
                              verified_on="2026-12-30")]

    def run(self, ctx: StageContext) -> StageOutput:
        return self._run(ctx, ("text",), audio=str(ctx.inputs["audio"].resolve()),
                         model=str(speech_setup.snapshot("whisper")))


class DemucsStems(_Speech):
    order = 320
    id = "demucs"
    name = "Demucs stem separation"
    homepage = "https://github.com/ssmall256/demucs-mlx"
    action = "separate"
    model = "htdemucs"
    capabilities = [Capability("audio.separate", "Take a song apart into voice and instruments",
                               inputs={"audio": "audio.wav"}, outputs={name: "audio.wav" for name in STEMS})]
    requirements = _needs("metal", 8)
    licences = [LicenceRecord("Demucs htdemucs weights", "conditional", code_licence="MIT",
                              source_url="https://github.com/facebookresearch/demucs", verified_on="2026-12-30",
                              conditions=["The licence of the training data's recordings was not verified"])]

    def run(self, ctx: StageContext) -> StageOutput:
        return self._run(ctx, STEMS, audio=str(ctx.inputs["audio"].resolve()))


PROVIDERS = (KokoroSpeech, ChatterboxClone, WhisperTranscribe, DemucsStems)
