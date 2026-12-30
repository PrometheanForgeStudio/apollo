"""Template workflows for game pictures, written as graphs: no built-in pipeline builds them."""

from __future__ import annotations


def _picture(nid: str, asked: str) -> dict:
    return {"id": nid, "type": "file.picture", "params": {"path": {"input": asked}}}


def _wire(source: str, target: str, port: str = "image", out: str = "image") -> dict:
    return {"source": source, "sourcePort": out, "target": target, "targetPort": port}


def _graph(nodes: list[dict], edges: list[dict], **asked: str) -> dict:
    """A graph that asks for these pictures at every run."""
    return {"inputs": {name: {"title": title} for name, title in asked.items()}, "nodes": nodes, "edges": edges}


_CUT = [_picture("picture", "picture"), {"id": "key", "type": "image.key"}, {"id": "trim", "type": "image.trim"}]
_CUT_WIRES = [_wire("picture", "key"), _wire("key", "trim")]

def _sampling(start: list[dict], wires: list[dict], denoise: float, **asked) -> dict:
    """A checkpoint, two prompts and a sampler; `start` makes the node `latent`."""
    return {
        "inputs": {"checkpoint": {"title": "Checkpoint"}, "prompt": {"title": "Prompt"},
                   "negative": {"title": "What to leave out", "default": ""}, **asked},
        "nodes": [
            {"id": "model", "type": "diffusion.checkpoint-loader-simple",
             "params": {"ckpt_name": {"input": "checkpoint"}}},
            {"id": "positive", "type": "diffusion.clip-text-encode", "params": {"text": {"input": "prompt"}}},
            {"id": "negative", "type": "diffusion.clip-text-encode", "params": {"text": {"input": "negative"}}},
            *start,
            {"id": "sampler", "type": "diffusion.k-sampler", "params": {"denoise": denoise}},
            {"id": "decode", "type": "diffusion.vae-decode"},
        ],
        "edges": [
            _wire("model", "positive", "clip", "clip"), _wire("model", "negative", "clip", "clip"),
            _wire("model", "sampler", "model", "model"),
            _wire("positive", "sampler", "positive", "conditioning"),
            _wire("negative", "sampler", "negative", "conditioning"),
            *wires,
            _wire("latent", "sampler", "latent_image", "latent"),
            _wire("sampler", "decode", "samples", "latent"), _wire("model", "decode", "vae", "vae"),
        ],
    }


# id -> category, title, description, graph
GAME_TEMPLATES: dict[str, tuple[str, str, str, dict]] = {
    "sprite-clean": (
        "sprite", "Clean up a sprite", "Key out a flat background, trim and outline. No model.",
        _graph([*_CUT, {"id": "outline", "type": "image.outline"}], [*_CUT_WIRES, _wire("trim", "outline")],
               picture="Picture"),
    ),
    "sprite-turns": (
        "sprite", "Turn a top-down sprite", "One sprite seen from above, turned eight ways as a sheet. No model.",
        _graph([*_CUT, {"id": "rotations", "type": "sprite.rotations"}], [*_CUT_WIRES, _wire("trim", "rotations")],
               picture="Picture"),
    ),
    "sprite-palette": (
        "sprite", "Redraw with a palette", "Draw a picture with the colours of another. No model.",
        _graph(
            [_picture("picture", "picture"), _picture("colours", "palette"),
             {"id": "take", "type": "image.palette"}, {"id": "apply", "type": "image.apply-palette"}],
            [_wire("colours", "take"), _wire("picture", "apply"), _wire("take", "apply", "palette", "palette")],
            picture="Picture", palette="Picture with the colours",
        ),
    ),
    "sprite-svg": (
        "sprite", "Sprite drawn as SVG", "A flat vector sprite from SVG text, rendered and checked in Godot. No model.",
        {
            "inputs": {"svg": {"title": "SVG drawing"}, "scale": {"title": "Scale of the picture", "default": 3.0}},
            "nodes": [
                {"id": "drawing", "type": "image.from-svg",
                 "params": {"svg": {"input": "svg"}, "scale": {"input": "scale"}}},
                {"id": "check", "type": "check.drawing"},
                {"id": "package", "type": "export.drawing"},
            ],
            "edges": [
                _wire("drawing", "check", "report", "report"),
                _wire("check", "package", "report", "report"),
                _wire("drawing", "package"),
            ],
        },
    ),
    "canvas-widen": (
        "sprite", "Widen a picture's canvas",
        "One number pads both sides of a picture, with a mask of what is new. No model.",
        _graph(
            [_picture("picture", "picture"), {"id": "margin", "type": "basic.primitive-int", "params": {"value": 64}},
             {"id": "pad", "type": "basic.image-pad-for-outpaint"}, {"id": "save", "type": "basic.save-image"}],
            [_wire("picture", "pad"), _wire("margin", "pad", "left", "int"), _wire("margin", "pad", "right", "int"),
             _wire("pad", "save", "images")],
            picture="Picture",
        ),
    ),
    "tile-edges": (
        "sprite", "Edge tiles of a terrain", "The 16 tiles of one terrain against another. No model.",
        _graph(
            [_picture("terrain", "terrain"), _picture("other", "other"), {"id": "edges", "type": "tile.edges"}],
            [_wire("terrain", "edges"), _wire("other", "edges", "outer")],
            terrain="Terrain", other="Terrain around it",
        ),
    ),
    "texture-repeat": (
        "texture", "Make a picture repeat", "Join a picture's edges and see it repeated. No model.",
        _graph(
            [_picture("picture", "picture"), {"id": "seamless", "type": "tile.seamless"},
             {"id": "preview", "type": "tile.preview"}],
            [_wire("picture", "seamless"), _wire("seamless", "preview")],
            picture="Picture",
        ),
    ),
    "text-to-picture": (
        "texture", "Text to picture, node by node", "A Stable Diffusion 1.5 checkpoint, sampled on this machine.",
        _sampling([{"id": "latent", "type": "diffusion.empty-latent-image",
                    "params": {"width": 512, "height": 512}}], [], 1.0),
    ),
    "picture-to-picture": (
        "texture", "Redraw a picture, node by node",
        "A Stable Diffusion 1.5 checkpoint draws over your picture, sampled on this machine.",
        {**_sampling([_picture("picture", "picture"), {"id": "latent", "type": "diffusion.vae-encode"}],
                     [_wire("picture", "latent", "pixels"), _wire("model", "latent", "vae", "vae")], 0.6,
                     picture={"title": "Picture"})},
    ),
}
