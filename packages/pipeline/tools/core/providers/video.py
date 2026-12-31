"""Video: cutting, joining and taking frames with ffmpeg, and drawing one from words with Wan 2.1."""

from __future__ import annotations

import io
import json
import math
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
    order = 420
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
        Capability("video.pick-frame", "Take the picture at one moment of a video",
                   inputs={"video": "video.mp4"}, outputs={"image": "image.png"}),
        Capability("video.resize", "Make a video larger or smaller (no model: no new detail)",
                   inputs={"video": "video.mp4"}, outputs={"video": "video.mp4"}),
        Capability("video.match-colour", "Give a video the colours of a picture (the sound is dropped)",
                   inputs={"video": "video.mp4", "image": "image.png"}, outputs={"video": "video.mp4"}),
        Capability("video.sprites", "Turn a video into sprite frames and a sheet",
                   inputs={"video": "video.mp4"}, outputs={"sheet": "image.png", "list": "image.list"}),
        Capability("video.remove-background", "Cut the background out of a video (the sound is dropped)",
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

    def _sprites(self, ctx: StageContext, ffmpeg, span, read) -> StageOutput:
        """Frames of a video at sprite size, their background cut away, laid out as a sheet."""
        from PIL import Image

        work, p = ctx.work_dir.resolve(), ctx.params
        frames = work / "frames"
        frames.mkdir()
        size = int(p.get("size") or 256)
        ffmpeg(*span(), *read(ctx.inputs["video"]), "-vf",
               f"fps={float(p.get('fps') or 8)},scale={size}:{size}:force_original_aspect_ratio=decrease",
               "-frames:v", "64", str(frames / "%04d.png"))
        found = sorted(frames.glob("*.png"))
        if not found:
            raise ValueError("the video gave no frames")
        _cut_out(ctx, found, p.get("background") or "flat")
        columns = int(p.get("columns") or 0) or math.ceil(math.sqrt(len(found)))
        pictures = [Image.open(f).convert("RGBA") for f in found]
        w, h = pictures[0].size
        sheet = Image.new("RGBA", (w * columns, h * math.ceil(len(pictures) / columns)))
        for n, picture in enumerate(pictures):
            sheet.paste(picture, (n % columns * w, n // columns * h))
        path = work / "sheet.png"
        sheet.save(path)
        made = lists._write([f.read_bytes() for f in found], work / "out")
        return StageOutput({"sheet": path, **made}, kinds={"sheet": "image.png", "list": "image.list"})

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
        elif ctx.capability == "video.pick-frame":
            still = work / "frame.png"
            ffmpeg("-ss", str(float(p.get("time") or 0)), *read(ctx.inputs["video"]), "-frames:v", "1", str(still))
            if not still.is_file():
                raise ValueError("the video has no picture at that time")
            return StageOutput({"image": still}, kinds={"image": "image.png"})
        elif ctx.capability == "video.resize":
            times = float(p.get("scale") or 2)
            if not 0.1 <= times <= 4:
                raise ValueError("scale is from 0.1 to 4")
            ffmpeg(*read(ctx.inputs["video"]), "-vf",
                   f"scale=trunc(iw*{times}/2)*2:trunc(ih*{times}/2)*2:flags=lanczos", *encode)
        elif ctx.capability == "video.match-colour":
            frames = work / "frames"
            frames.mkdir()
            fps = float(p.get("fps") or 24)
            ffmpeg(*read(ctx.inputs["video"]), "-vf", f"fps={fps}", str(frames / "%05d.png"))
            match_colour(sorted(frames.glob("*.png")), ctx.inputs["image"])
            ffmpeg("-framerate", str(fps), "-i", str(frames / "%05d.png"),
                   "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", *encode)
        elif ctx.capability == "video.remove-background":
            frames = work / "frames"
            frames.mkdir()
            fps = float(p.get("fps") or 24)
            ffmpeg(*span(), *read(ctx.inputs["video"]), "-vf", f"fps={fps}", "-frames:v", "600",
                   str(frames / "%05d.png"))
            found = sorted(frames.glob("*.png"))
            if not found:
                raise ValueError("the video gave no frames")
            _cut_out(ctx, found, p.get("background") or "flat")
            colour = str(p.get("colour") or "").strip()
            even = "pad=ceil(iw/2)*2:ceil(ih/2)*2:color=black@0"
            if colour:  # the subject on a plain colour, as an ordinary video
                from PIL import Image, ImageColor

                behind = ImageColor.getrgb(colour)[:3]
                for frame in found:
                    with Image.open(frame) as picture:
                        cut = picture.convert("RGBA")
                    Image.alpha_composite(Image.new("RGBA", cut.size, behind), cut).save(frame)
                ffmpeg("-framerate", str(fps), "-i", str(frames / "%05d.png"), "-vf", even, *encode)
            else:  # see-through video is WebM: MP4 cannot hold it
                out = work / "video.webm"
                ffmpeg("-framerate", str(fps), "-i", str(frames / "%05d.png"), "-vf", even, "-an",
                       "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30", str(out))
        elif ctx.capability == "video.sprites":
            return self._sprites(ctx, ffmpeg, span, read)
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


def _cut_out(ctx: StageContext, frames: list[Path], background: str) -> None:
    """Make each frame's background see-through, in place. `flat`: the colour of its corner, reached
    from the edge; `model`: what BiRefNet takes for background; `keep`: left as it is."""
    if background == "keep":
        return
    for n, frame in enumerate(frames):
        if ctx.cancelled():
            raise RuntimeError("cancelled")
        folder = ctx.work_dir.resolve() / f"cut-{n:05d}"
        folder.mkdir()
        if background == "flat":
            from tools.core.imageops import cleanup

            made = cleanup.key({"image": frame}, {"colour": "", "tolerance": int(ctx.params.get("tolerance") or 32),
                                                  "edges_only": True}, folder)["image"]
        else:
            from tools.core.providers.birefnet import BirefNet

            made = BirefNet().run(StageContext(ctx.stage_id, "image.remove-background", folder, {"image": frame}, {},
                                               ctx.log, ctx.cancelled, ctx.timeout_s)).artifacts["image"]
        frame.write_bytes(Path(made).read_bytes())


def match_colour(frames: list[Path], reference: Path) -> None:
    """Shift and stretch each channel of the frames to the reference picture's mean and spread,
    measured once over the first frame so that the video does not flicker."""
    from PIL import Image, ImageStat

    def measured(path: Path):
        with Image.open(path) as picture:
            found = ImageStat.Stat(picture.convert("RGB"))
        return found.mean, found.stddev

    (mean, spread), (wanted, wide) = measured(frames[0]), measured(reference)
    table = [min(255, max(0, round((value - mean[c]) * wide[c] / max(spread[c], 1.0) + wanted[c])))
             for c in range(3) for value in range(256)]
    for path in frames:
        with Image.open(path) as picture:
            picture.convert("RGB").point(table).save(path)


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


def _shaped(source: tuple[int, int], width: int, height: int) -> tuple[int, int]:
    """About as many pixels as asked for, in the source's shape, in steps of 16."""
    across = math.sqrt(width * height * source[0] / source[1])
    return max(16, round(across / 16) * 16), max(16, round(across * source[1] / source[0] / 16) * 16)


class WanVideo(Provider):
    order = 430
    id = "wan-video"
    name = "Wan 2.1 VACE video"
    homepage = f"https://huggingface.co/{video_setup.REPO}"
    kind = "python-worker"
    generative_ai = True
    capabilities = [Capability("video.generate", "Draw a short video from a description",
                               inputs={}, outputs={"video": "video.mp4"}),
                    Capability("video.restyle", "Draw a video again from a description",
                               inputs={"video": "video.mp4"}, outputs={"video": "video.mp4"}),
                    Capability("video.extend", "Draw more of a video",
                               inputs={"video": "video.mp4"}, outputs={"video": "video.mp4"}),
                    Capability("video.between", "Draw the movement between pictures",
                               inputs={"list": "image.list"}, outputs={"video": "video.mp4"}),
                    Capability("video.swap", "Put something else where the mask is, through a video",
                               inputs={"video": "video.mp4", "mask": "video.mp4"},
                               outputs={"video": "video.mp4"})]
    requirements = Requirements(accelerators=("metal", "cuda"), min_memory_gb=16, disk_gb=19,
                                evidence="run on an Apple M1 Pro with 16 GB")
    licences = [LicenceRecord("Wan 2.1 VACE 1.3B", "commercial-clear", weights_licence="Apache-2.0",
                              source_url=homepage, verified_on="2026-12-31")]

    def detect(self) -> ProviderStatus:
        left = video_setup.missing() + ([] if _ffmpeg() else ["ffmpeg not found on PATH (set APOLLO_FFMPEG)"])
        return ProviderStatus(not left, location=str(video_setup.snapshot()), missing=left,
                              message="ready" if not left else "download Video on Models & tools")

    def run(self, ctx: StageContext) -> StageOutput:
        if video_setup.missing():
            raise RuntimeError("download Video on Models & tools, or run `apollo component install wan-video`")
        work, p = ctx.work_dir.resolve(), ctx.params
        seed = int(p.get("seed") or 0)
        size = (int(p.get("width") or 832), int(p.get("height") or 480))
        count = (int(p.get("frames") or 49) - 1) // 4 * 4 + 1
        drawn = work / "drawn"
        drawn.mkdir()
        asked = {"model": str(video_setup.snapshot()), "out": str(drawn), "prompt": str(p["prompt"]),
                 "width": size[0], "height": size[1], "frames": count, "steps": int(p.get("steps") or 30),
                 "seed": seed}
        kept = self._control(ctx, asked)
        file = work / "asked.json"
        file.write_text(json.dumps(asked), encoding="utf-8")
        procs.run([ai_python(), "-I", str(SCRIPT), str(file)], ctx.log, cwd=work,
                  env={**os.environ, "HF_HUB_OFFLINE": "1"}, timeout_s=ctx.timeout_s or 14400,
                  cancelled=ctx.cancelled)
        out = work / "video.mp4"
        frames = sorted(drawn.glob("*.png"))
        if kept:  # extending: the source as it was, then what is new
            whole = work / "whole"
            whole.mkdir()
            for n, path in enumerate([*kept[0], *frames[kept[1]:]], 1):
                (whole / f"{n:05d}.png").write_bytes(path.read_bytes())
            drawn = whole
        self._ffmpeg(ctx, "-framerate", "16", "-i", str(drawn / "%05d.png"), "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                     "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out))
        return StageOutput({"video": out}, kinds={"video": "video.mp4"}, model="Wan 2.1 VACE 1.3B", seed=seed)

    def _ffmpeg(self, ctx: StageContext, *args: str) -> None:
        procs.run([_ffmpeg(), "-v", "error", "-y", *args], ctx.log, cwd=ctx.work_dir.resolve(), timeout_s=1800,
                  cancelled=ctx.cancelled)

    def _read(self, ctx: StageContext, video: Path, name: str) -> list[Path]:
        """A video's frames at the model's rate, 16 a second."""
        folder = ctx.work_dir.resolve() / name
        folder.mkdir()
        self._ffmpeg(ctx, "-protocol_whitelist", "file", "-i", str(video.resolve()), "-vf",
                     "fps=16", "-frames:v", "320", str(folder / "%05d.png"))
        found = sorted(folder.glob("*.png"))
        if not found:
            raise RuntimeError("the video gave no frames")
        return found

    def _control(self, ctx: StageContext, asked: dict):
        """What VACE is given to follow: pictures, and a mask that is white where it draws anew.
        For `video.extend`, returns the source's frames and how many drawn frames repeat its end."""
        if ctx.capability == "video.generate":
            return None
        from PIL import Image

        work, p = ctx.work_dir.resolve(), ctx.params
        count = asked["frames"]
        if ctx.capability == "video.between":
            keys = lists._entries(ctx.inputs["list"])
            if not 2 <= len(keys) <= count:
                raise RuntimeError(f"give from 2 to {count} pictures")
            first = io.BytesIO(keys[0])
        else:
            frames = self._read(ctx, ctx.inputs["video"], "source")
            first = frames[0]
        with Image.open(first) as picture:
            size = _shaped(picture.size, asked["width"], asked["height"])
        asked.update(width=size[0], height=size[1])
        control, mask = work / "control", work / "mask"
        control.mkdir()
        mask.mkdir()
        asked.update(control=str(control), mask=str(mask))
        grey = Image.new("RGB", size, (127, 127, 127))
        white, black = Image.new("L", size, 255), Image.new("L", size, 0)

        def give(n: int, picture: Image.Image, matte: Image.Image) -> None:
            picture.save(control / f"{n + 1:05d}.png")
            matte.save(mask / f"{n + 1:05d}.png")

        def opened(path: Path) -> Image.Image:
            with Image.open(path) as picture:
                return picture.convert("RGB").resize(size)

        if ctx.capability == "video.restyle":
            frames = frames[:count]
            asked["frames"] = (len(frames) - 1) // 4 * 4 + 1
            for n, path in enumerate(frames[:asked["frames"]]):
                give(n, opened(path), white)
            # the less it may change, the closer the source is followed
            asked["hold"] = round(max(0.1, 1.6 - float(p.get("strength") or 0.7)), 2)
        elif ctx.capability == "video.extend":
            seen = min(16, len(frames), count - 4)
            for n in range(count):
                give(n, opened(frames[len(frames) - seen + n]) if n < seen else grey, black if n < seen else white)
            # the new frames are drawn at the model's size: the source goes to the same one
            kept = work / "kept"
            kept.mkdir()
            for n, path in enumerate(frames):
                opened(path).save(kept / f"{n + 1:05d}.png")
            return sorted(kept.glob("*.png")), seen
        elif ctx.capability == "video.between":
            at = {round(k * (count - 1) / (len(keys) - 1)): data for k, data in enumerate(keys)}
            for n in range(count):
                if n in at:
                    with Image.open(io.BytesIO(at[n])) as picture:
                        flat = Image.alpha_composite(Image.new("RGBA", picture.size, "white"),
                                                     picture.convert("RGBA"))
                    give(n, flat.convert("RGB").resize(size), black)
                else:
                    give(n, grey, white)
        else:  # video.swap
            mattes = self._read(ctx, ctx.inputs["mask"], "matte")
            asked["frames"] = (min(count, len(frames), len(mattes)) - 1) // 4 * 4 + 1
            for n in range(asked["frames"]):
                with Image.open(mattes[n]) as matte:
                    white_where = matte.convert("L").resize(size).point(lambda v: 255 if v > 127 else 0)
                give(n, Image.composite(grey, opened(frames[n]), white_where), white_where)
            if reference := ctx.inputs.get("image"):
                asked["reference"] = str(reference.resolve())
        return None


PROVIDERS = (FfmpegVideo, WanVideo)
