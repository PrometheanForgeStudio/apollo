"""Video: cutting, joining and taking frames with ffmpeg, and drawing one from words with Wan 2.1."""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

from tools.core import locate, procs, video_setup
from tools.core.components.python_env import ai_python
from tools.core.imageops import lists
from tools.core.licensing import LicenceRecord
from tools.core.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "video" / "generate.py"
_JOINED = ("video_1", "video_2", "video_3", "video_4")


class FfmpegVideo(Provider):
    id = "ffmpeg-video"
    name = "FFmpeg video"
    homepage = "https://ffmpeg.org/"
    kind = "local-process"
    generative_ai = False
    capabilities = [
        Capability("video.frames", "Take frames out of a video as a list of pictures",
                   inputs={"video": "video.mp4"}, outputs={"list": "image.list"}),
        Capability("video.cut", "Trim a video, change its speed or play it backwards (the sound is dropped)",
                   inputs={"video": "video.mp4"}, outputs={"video": "video.mp4"}),
        Capability("video.join", "Put videos one after another (the sound is dropped)",
                   inputs={name: "video.mp4" for name in _JOINED}, outputs={"video": "video.mp4"}),
        Capability("video.crop", "Keep one region of a video (the sound is dropped)",
                   inputs={"video": "video.mp4"}, outputs={"video": "video.mp4"}),
        Capability("video.from-frames", "Make a video of a list of pictures",
                   inputs={"list": "image.list"}, outputs={"video": "video.mp4"}),
    ]
    requirements = Requirements(os=("macos", "linux", "windows"), accelerators=("cpu",), min_memory_gb=2, disk_gb=1,
                                network=False, evidence="ffmpeg CLI with libx264")
    licences = [LicenceRecord("FFmpeg", "not-applicable", code_licence="GPL/LGPL v3+",
                              source_url="https://ffmpeg.org/", verified_on="2026-12-31")]

    def detect(self) -> ProviderStatus:
        left = [] if _ffmpeg() else ["ffmpeg not found on PATH (set APOLLO_FFMPEG)"]
        return ProviderStatus(not left, missing=left, message="FFmpeg ready" if not left else "FFmpeg not installed")

    def run(self, ctx: StageContext) -> StageOutput:
        exe = _ffmpeg()
        if not exe:
            raise RuntimeError("install FFmpeg (brew install ffmpeg on macOS)")
        work, p = ctx.work_dir.resolve(), ctx.params
        head = [exe, "-v", "error", "-y"]
        # a video file must not make ffmpeg open anything but files
        read = lambda path: ["-protocol_whitelist", "file", "-i", str(path.resolve())]

        def ffmpeg(*args: str) -> None:
            procs.run([*head, *args], ctx.log, cwd=work, timeout_s=ctx.timeout_s or 1800, cancelled=ctx.cancelled)

        def span() -> list[str]:
            start, end = float(p.get("start") or 0), float(p.get("end") or -1)
            if end >= 0 and end <= start:
                raise ValueError("end comes after start")
            return ["-ss", str(start), *(["-to", str(end)] if end >= 0 else [])]

        out = work / "video.mp4"
        encode = ["-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)]
        if ctx.capability == "video.frames":
            frames = work / "frames"
            frames.mkdir()
            width = int(p.get("width") or 0)
            filters = f"fps={float(p.get('fps') or 8)}" + (f",scale={width}:-2" if width else "")
            ffmpeg(*span(), *read(ctx.inputs["video"]), "-vf", filters, "-frames:v", str(lists.MOST),
                   str(frames / "%04d.png"))
            found = [f.read_bytes() for f in sorted(frames.glob("*.png"))]
            return StageOutput(lists._write(found, work / "out"), kinds={"list": "image.list"})
        if ctx.capability == "video.cut":
            speed = float(p.get("speed") or 1)
            if not 0.1 <= speed <= 10:
                raise ValueError("speed is from 0.1 to 10")
            filters = (["reverse"] if p.get("reverse") else []) + [f"setpts=PTS/{speed}",
                                                                  "scale=trunc(iw/2)*2:trunc(ih/2)*2"]
            ffmpeg(*span(), *read(ctx.inputs["video"]), "-vf", ",".join(filters), *encode)
        elif ctx.capability == "video.crop":
            left, top, right, bottom = region(str(p.get("box") or ""))
            ffmpeg(*read(ctx.inputs["video"]), "-vf",
                   f"crop=trunc(iw*{right - left}/2)*2:trunc(ih*{bottom - top}/2)*2:iw*{left}:ih*{top}", *encode)
        elif ctx.capability == "video.join":
            given = [ctx.inputs[name] for name in _JOINED if name in ctx.inputs]
            w, h, fps = int(p.get("width") or 1280), int(p.get("height") or 720), float(p.get("fps") or 24)
            clips = timeline(str(p.get("cuts") or ""), len(given))
            fitted = "".join(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
                             f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}[v{i}];" for i in range(len(clips)))
            joined = "".join(f"[v{i}]" for i in range(len(clips)))
            sources = [part for number, start, end in clips
                       for part in (*(["-ss", str(start), "-to", str(end)] if end is not None else []),
                                    *read(given[number - 1]))]
            ffmpeg(*sources, "-filter_complex", f"{fitted}{joined}concat=n={len(clips)}:v=1:a=0[out]",
                   "-map", "[out]", *encode)
        else:
            frames = work / "frames"
            frames.mkdir()
            with zipfile.ZipFile(ctx.inputs["list"]) as z:
                for n, name in enumerate(sorted(x for x in z.namelist() if x.endswith(".png"))[:lists.MOST], 1):
                    (frames / f"{n:04d}.png").write_bytes(z.read(name))
            ffmpeg("-framerate", str(float(p.get("fps") or 8)), "-i", str(frames / "%04d.png"),
                   "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", *encode)
        return StageOutput({"video": out}, kinds={"video": "video.mp4"})


def region(said: str) -> tuple[float, float, float, float]:
    """"left top right bottom" as fractions of the picture."""
    try:
        left, top, right, bottom = (float(v) for v in said.split())
    except ValueError:
        raise ValueError("the box is left top right bottom, such as 0.25 0.25 0.75 0.75") from None
    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
        raise ValueError("the box goes from 0 to 1, left before right and top before bottom")
    return left, top, right, bottom


def timeline(said: str, videos: int) -> list[tuple[int, float, float | None]]:
    """The clips in order, one a line: "video start end" in seconds. Empty: every video, whole."""
    clips = []
    for line in filter(str.strip, said.splitlines()):
        try:
            number, start, end = line.split()
            clip = (int(number), float(start), float(end))
        except ValueError:
            raise ValueError(f"a cut is a video's number, its start and its end: {line!r}") from None
        if not (1 <= clip[0] <= videos and 0 <= clip[1] < clip[2]):
            raise ValueError(f"there is no such cut: {line!r}")
        clips.append(clip)
    if len(clips) > 64:
        raise ValueError("a timeline holds at most 64 cuts")
    return clips or [(n, 0.0, None) for n in range(1, videos + 1)]


def _ffmpeg() -> str | None:
    return locate.find("ffmpeg", env_var="APOLLO_FFMPEG", aliases=("ffmpeg.exe",))


class WanVideo(Provider):
    id = "wan-video"
    name = "Wan 2.1 text to video"
    homepage = f"https://huggingface.co/{video_setup.REPO}"
    kind = "python-worker"
    generative_ai = True
    capabilities = [Capability("video.generate", "Draw a short video from a description",
                               inputs={}, outputs={"video": "video.mp4"}),
                    Capability("video.restyle", "Draw a video again from a description",
                               inputs={"video": "video.mp4"}, outputs={"video": "video.mp4"})]
    requirements = Requirements(accelerators=("metal", "cuda"), min_memory_gb=16, disk_gb=29,
                                evidence="not yet run")
    licences = [LicenceRecord("Wan 2.1 T2V 1.3B", "commercial-clear", weights_licence="Apache-2.0",
                              source_url=homepage, verified_on="2026-12-31")]

    def detect(self) -> ProviderStatus:
        left = video_setup.missing()
        return ProviderStatus(not left, location=str(video_setup.snapshot()), missing=left,
                              message="ready" if not left else "download Video on Models & tools")

    def run(self, ctx: StageContext) -> StageOutput:
        if video_setup.missing():
            raise RuntimeError("download Video on Models & tools, or run `apollo component install wan-video`")
        out, p = ctx.work_dir.resolve() / "video.mp4", ctx.params
        seed = int(p.get("seed") or 0)
        again = ([str(ctx.inputs["video"].resolve()), str(float(p.get("strength") or 0.7))]
                 if ctx.capability == "video.restyle" else [])
        procs.run([ai_python(), "-I", str(SCRIPT), str(video_setup.snapshot()), str(out), str(p["prompt"]),
                   str(int(p.get("width") or 832)), str(int(p.get("height") or 480)), str(int(p.get("frames") or 49)),
                   str(int(p.get("steps") or 30)), str(seed), *again],
                  ctx.log, cwd=ctx.work_dir, env={**os.environ, "HF_HUB_OFFLINE": "1"},
                  timeout_s=ctx.timeout_s or 14400, cancelled=ctx.cancelled)
        return StageOutput({"video": out}, kinds={"video": "video.mp4"}, model="Wan 2.1 T2V 1.3B", seed=seed)
