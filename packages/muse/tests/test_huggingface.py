import io
import json
import os
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from hephaestus import gradio
from muse import pipelines
from muse.providers.huggingface import has_transparency


def png(path: Path, colour: int, pixels: list[tuple], filtered: int = 0) -> Path:
    """A one-row PNG. `filtered` 1 stores it with the "sub" row filter."""
    raw = [v for p in pixels for v in p]
    step = len(pixels[0])
    if filtered:
        raw = [(v - (raw[i - step] if i >= step else 0)) & 255 for i, v in enumerate(raw)]

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", len(pixels), 1, 8, colour, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(bytes([filtered, *raw]))) + chunk(b"IEND", b""))
    return path


class Stream(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class HuggingFaceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_only_a_cut_out_counts_as_transparent(self):
        clear, solid = (9, 9, 9, 0), (9, 9, 9, 255)
        for filtered in (0, 1):
            self.assertTrue(has_transparency(png(self.dir / "a.png", 6, [solid, clear], filtered)))
            self.assertFalse(has_transparency(png(self.dir / "b.png", 6, [solid, solid], filtered)))
        self.assertFalse(has_transparency(png(self.dir / "c.png", 2, [(1, 2, 3)])))
        (self.dir / "d.png").write_bytes(b"not a picture")
        self.assertFalse(has_transparency(self.dir / "d.png"))

    def test_a_call_goes_through_the_queue_of_one_session(self):
        sent = []

        def open_url(url, data=None, headers=None, timeout=60):
            sent.append((url, json.loads(data) if data else None))
            if url.endswith("/config"):
                return Stream(json.dumps({"dependencies": [{"id": 0, "api_name": "start"},
                                                           {"id": 7, "api_name": "go"}]}).encode())
            if url.endswith("/queue/join"):
                return Stream(b'{"event_id": "e1"}')
            done = {"msg": "process_completed", "event_id": "e1", "success": True, "output": {"data": [1]}}
            return Stream(b'data: {"msg": "estimation"}\n\ndata: ' + json.dumps(done).encode() + b"\n")

        space = gradio.Space("x", open_url)
        self.assertEqual([1], space.call("go", ["a", None]))
        self.assertEqual(7, sent[1][1]["fn_index"])
        self.assertIn(space.session, sent[2][0])
        with self.assertRaisesRegex(gradio.GradioError, "no gone"):
            space.call("gone", [])

    def test_only_spaces_are_spoken_to_and_only_a_saved_token_is_sent(self):
        for url in ("http://x.hf.space/a", "https://evil.example/a", "https://x.hf.space.evil.example/a"):
            with self.subTest(url=url), self.assertRaises(gradio.GradioError):
                gradio.http(url)
        with self.assertRaises(gradio.GradioError):
            gradio.Space("x").download({"url": "https://other.hf.space/f"}, self.dir / "f")
        seen = []
        with mock.patch.dict(os.environ, {"HF_TOKEN": "theirs", "APOLLO_HF_TOKEN": ""}), \
                mock.patch("urllib.request.OpenerDirector.open", lambda self, request, **kw: seen.append(request)):
            gradio.http("https://x.hf.space/a")
            os.environ["APOLLO_HF_TOKEN"] = "test-token"
            gradio.http("https://x.hf.space/a")
        self.assertEqual([None, "Bearer test-token"], [r.get_header("Authorization") for r in seen])

    def test_nothing_is_sent_without_the_runs_opt_in(self):
        stages = pipelines.PIPELINES["prop-3d-from-brief"].build(
            {"name": "barrel", "picture_model": "hf", "provider.source": "hf-trellis"})
        self.assertEqual("hf-flux", stages[0].provider)
        self.assertNotIn("pixel-match", [s.id for s in stages])


if __name__ == "__main__":
    unittest.main()
