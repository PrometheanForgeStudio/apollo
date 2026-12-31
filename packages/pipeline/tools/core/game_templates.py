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


def _inpaint() -> dict:
    """The sampling graph, drawing only where a mask is white."""
    graph = _sampling(
        [_picture("picture", "picture"),
         {"id": "mask", "type": "basic.load-image-mask", "params": {"path": {"input": "mask"}, "channel": "red"}},
         {"id": "latent", "type": "diffusion.vae-encode-for-inpaint"}],
        [_wire("picture", "latent", "pixels"), _wire("mask", "latent", "mask", "mask"),
         _wire("model", "latent", "vae", "vae")],
        1.0, picture={"title": "Picture"}, mask={"title": "Mask: white is redrawn"},
    )
    return graph


def _two_passes() -> dict:
    """Text to picture, then the latent made larger and drawn over once more."""
    graph = _sampling([{"id": "latent", "type": "diffusion.empty-latent-image",
                        "params": {"width": 512, "height": 512}}], [], 1.0)
    graph["nodes"] += [{"id": "larger", "type": "diffusion.latent-upscale-by", "params": {"upscale_method": "bilinear"}},
                       {"id": "again", "type": "diffusion.k-sampler", "params": {"denoise": 0.55}}]
    graph["edges"] = [e for e in graph["edges"] if e["target"] != "decode" or e["targetPort"] != "samples"]
    graph["edges"] += [
        _wire("sampler", "larger", "samples", "latent"), _wire("larger", "again", "latent_image", "latent"),
        _wire("model", "again", "model", "model"), _wire("positive", "again", "positive", "conditioning"),
        _wire("negative", "again", "negative", "conditioning"), _wire("again", "decode", "samples", "latent"),
    ]
    return graph


def _fast() -> dict:
    """Text to picture in four steps, with the speed LoRA."""
    graph = _sampling([{"id": "latent", "type": "diffusion.empty-latent-image",
                        "params": {"width": 512, "height": 512}}], [], 1.0,
                      lora={"title": "Speed LoRA", "default": "lcm-lora-sdv1-5.safetensors"})
    graph["nodes"].insert(1, {"id": "lora", "type": "diffusion.lora-loader", "params": {"lora_name": {"input": "lora"}}})
    for edge in graph["edges"]:  # what the checkpoint gave the others now comes through the LoRA
        if edge["source"] == "model" and edge["sourcePort"] in ("model", "clip"):
            edge["source"] = "lora"
    graph["edges"] += [_wire("model", "lora", "model", "model"), _wire("model", "lora", "clip", "clip")]
    next(n for n in graph["nodes"] if n["id"] == "sampler")["params"].update(sampler_name="lcm", steps=4, cfg=1.5)
    return graph


def _panorama() -> dict:
    """Text to an all-round picture (equirectangular, twice as wide as high), with the 360 LoRA."""
    graph = _sampling([{"id": "latent", "type": "diffusion.empty-latent-image",
                        "params": {"width": 1024, "height": 512}}], [], 1.0,
                      lora={"title": "Panorama LoRA", "default": "360-diffusion-v1-sd15.safetensors"})
    graph["inputs"]["prompt"]["default"] = "qxj, 360 degree equirectangular panorama of a mountain valley at dusk"
    graph["nodes"].insert(1, {"id": "lora", "type": "diffusion.lora-loader", "params": {"lora_name": {"input": "lora"}}})
    for edge in graph["edges"]:  # what the checkpoint gave the others now comes through the LoRA
        if edge["source"] == "model" and edge["sourcePort"] in ("model", "clip"):
            edge["source"] = "lora"
    graph["edges"] += [_wire("model", "lora", "model", "model"), _wire("model", "lora", "clip", "clip")]
    return graph


def _sketch() -> dict:
    """A black-on-white drawing steers the picture."""
    graph = _sampling([{"id": "latent", "type": "diffusion.empty-latent-image",
                        "params": {"width": 512, "height": 512}}], [], 1.0,
                      drawing={"title": "Drawing: dark lines on white"},
                      controlnet={"title": "Scribble ControlNet",
                                  "default": "control_v11p_sd15_scribble.fp16.safetensors"})
    graph["nodes"] += [
        _picture("drawing", "drawing"), {"id": "lines", "type": "basic.image-invert"},
        {"id": "control", "type": "diffusion.controlnet-loader",
         "params": {"control_net_name": {"input": "controlnet"}}},
        {"id": "steer", "type": "diffusion.controlnet-apply-advanced"},
    ]
    graph["edges"] = [e for e in graph["edges"] if not (e["target"] == "sampler" and e["targetPort"] in ("positive", "negative"))]
    graph["edges"] += [
        _wire("drawing", "lines"), _wire("lines", "steer"),
        _wire("control", "steer", "control_net", "control_net"),
        _wire("positive", "steer", "positive", "conditioning"), _wire("negative", "steer", "negative", "conditioning"),
        _wire("steer", "sampler", "positive", "positive"), _wire("steer", "sampler", "negative", "negative"),
    ]
    return graph


# id -> category, title, description, graph
def _direct3d() -> dict:
    """Direct3D-V3 as upstream runs it: its own coarse mesh, and a normal map to read the detail from."""
    return _graph(
        [_picture("picture", "picture"),
         {"id": "cut", "type": "image.remove-background"},
         {"id": "coarse", "type": "mesh.coarse"},
         {"id": "normals", "type": "image.draw-normal-map"},
         {"id": "normals-cut", "type": "image.remove-background"},
         {"id": "detail", "type": "mesh.refine", "params": {"target_faces": 2000000}}],
        [_wire("picture", "cut"), _wire("cut", "coarse"), _wire("cut", "normals"), _wire("normals", "normals-cut"),
         _wire("normals-cut", "detail"), _wire("coarse", "detail", "mesh", "mesh"),
         _wire("cut", "detail", "original")],
        picture="Picture",
    )


GAME_TEMPLATES: dict[str, tuple[str, str, str, dict]] = {
    "direct3d-model": (
        "prop", "Model from a picture (Direct3D-V3)",
        "Upstream's full pipeline. NVIDIA Linux; VecShape and Qwen need their licence approvals.", _direct3d(),
    ),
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
    "sprite-angles": (
        "sprite", "Four camera angles of an object",
        "Three-quarter, side and top views from one picture, then taken apart. FLUX.2 klein and a LoRA.",
        _graph([_picture("picture", "picture"), {"id": "angles", "type": "image.camera-views"},
                {"id": "apart", "type": "image.split-sheet"}],
               [_wire("picture", "angles"), _wire("angles", "apart")], picture="Picture of one object"),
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
    "inpaint": (
        "texture", "Redraw part of a picture, node by node",
        "A Stable Diffusion 1.5 checkpoint draws where your mask is white, on this machine.", _inpaint(),
    ),
    "text-to-picture-twice": (
        "texture", "Text to a larger picture, in two passes",
        "Draw at 512, enlarge to 768 and draw over it again, on this machine.", _two_passes(),
    ),
    "text-to-picture-fast": (
        "texture", "Text to picture in four steps",
        "A Stable Diffusion 1.5 checkpoint and the LCM speed LoRA, on this machine.", _fast(),
    ),
    "text-to-panorama": (
        "texture", "Text to panorama",
        "An all-round sky or room, twice as wide as high: Stable Diffusion 1.5 and the 360 LoRA.", _panorama(),
    ),
    "sketch-to-picture": (
        "texture", "Sketch to picture, node by node",
        "A scribble ControlNet makes a picture that follows your drawing, on this machine.", _sketch(),
    ),
}
