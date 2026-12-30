"""Templates that lead through a job in framed, numbered steps, with a "Start here" note.

An agent writes the words from what the person types, or from their picture, and wires them into
the drawing nodes. From the finished picture on, the nodes are those of the built-in pipelines.
The agent step needs a model or agent from Settings, AI, so these run from the app. A pipeline plans
some steps only when its tool is installed (cutting out, painting from the picture), so each graph is
made when it is asked for.
"""

from __future__ import annotations

from typing import Callable

from tools.core import workflow
from tools.core.pipelines import get
from tools.core.workflow.schema import input_of


# A node card is 256 wide. Its height goes by what it shows; these are the tall ones, as measured
# in the editor before a run.
_X, _WIDTH = 300, 256
_HEIGHT = 460
_TALL = {"agent.run": 1060, "image.generate": 920, "image.edit": 700, "mesh.process": 720,
         "mesh.rig": 660, "rig.animate": 720, "utility.note": 320}
# Where a second row starts: below the first one's cards, with room for what a run shows on them.
_SIDES, _LOOKS = 720, 960
# What a frame keeps around its nodes, and above them for its title.
_EDGE, _TOP = 20, 80


def _at(node: dict, column: float, y: int = 0) -> dict:
    return {**node, "position": {"x": round(column * _X), "y": y}}


def _node(nid: str, kind: str, title: str = "", **params) -> dict:
    return {"id": nid, "type": kind, **({"title": title} if title else {}),
            **({"params": params} if params else {})}


def _wire(source: str, target: str, port: str = "image", out: str = "image") -> dict:
    return {"source": source, "sourcePort": out, "target": target, "targetPort": port}


def _agent(nid: str, title: str, instructions: str, asked: str) -> dict:
    return _node(nid, "agent.run", title, prompt={"input": asked}, instructions=instructions)


def _frames(nodes: list[dict], steps: list[tuple[str, list[str]]]) -> list[dict]:
    """A numbered frame around each step's nodes, all as tall as the tallest."""
    at = {n["id"]: n["position"] for n in nodes}
    bottom = max(n["position"]["y"] + _TALL.get(n["type"], _HEIGHT) for n in nodes)
    frames = []
    for number, (title, ids) in enumerate(steps, 1):
        xs = [at[i]["x"] for i in ids]
        frames.append({"id": f"step-{number}", "title": f"{number}. {title}", "x": min(xs) - _EDGE,
                       "y": -_TOP, "width": max(xs) - min(xs) + _WIDTH + 2 * _EDGE,
                       "height": bottom + _TOP})
    return frames


def _row(nodes: list[dict], column: int) -> list[dict]:
    """The nodes side by side from `column` on."""
    return [_at(node, column + i) for i, node in enumerate(nodes)]


def _guided(inputs: dict, nodes: list[dict], edges: list[dict], steps: list, note: str) -> dict:
    start = _at(_node("start-here", "utility.note", "Start here", text=note), 0, -400)
    return {"inputs": inputs, "nodes": [start, *nodes], "edges": edges, "groups": _frames(nodes, steps)}


def _from_picture(pipeline: str, **params) -> tuple[list[dict], list[dict], str]:
    """A built-in pipeline's nodes from its picture on, without the node that reads the picture; its
    wires; and the node that took the picture."""
    data = workflow.export(get(pipeline), {"source": "image", "image": "picture.png", **params})
    taker = next(e["target"] for e in data["edges"] if e["source"] == "reference")
    nodes = [n for n in data["nodes"] if n["id"] != "reference"]
    for node in nodes:
        for name, value in list(node.get("params", {}).items()):
            if input_of(value):  # asked for by the pipeline, decided here
                value = node["params"][name] = data["inputs"][value["input"]].get("default")
            if value is None:
                del node["params"][name]
    return nodes, [e for e in data["edges"] if e["source"] != "reference"], taker


_OBJECT = ("{}\n\nOne object, all of it in view, centred, seen from a three-quarter angle, soft even "
           "light, plain white background, no text, no ground shadow.")
_ASK = "Reply with the description only: one paragraph, no heading, no quotes, no questions."


def _game_asset() -> dict:
    rest, wires, taker = _from_picture("prop-3d")
    rest = _row(rest, 2)
    nodes = [
        _at(_agent("writer", "Describe the object",
                   "Describe one game prop for a picture model, from the idea below: its shape, parts, "
                   f"materials and colours. {_ASK}", "idea"), 0),
        _at({**_node("concept", "image.generate", "Draw it", prompt=_OBJECT, width=768, height=768,
                     steps=4), "approval": "after"}, 1),
        *rest,
    ]
    return _guided(
        {"idea": {"title": "What to make"}}, nodes,
        [_wire("writer", "concept", "prompt", "text"), _wire("concept", taker), *wires],
        [("Describe it", ["writer"]), ("Draw it", ["concept"]),
         ("Make the model", [n["id"] for n in rest[:-3]]),
         ("Check and package", [n["id"] for n in rest[-3:]])],
        "Type what you want in the run form, such as “a mossy stone well”. An agent from Settings, AI "
        "writes the description and the picture waits for your approval before the model is made.",
    )


def _sketch_asset() -> dict:
    rest, wires, taker = _from_picture("prop-3d")
    rest = _row(rest, 3)
    nodes = [
        _at(_node("sketch", "file.picture", "Your sketch", path={"input": "sketch"}), 0),
        _at(_agent("writer", "Say what the sketch shows",
                   "The picture is a sketch of one game prop. Say what it is, its parts, and the "
                   f"materials and colours it should have. Follow the wishes below. {_ASK}", "wishes"), 1),
        _at({**_node("render", "image.edit", "Turn the sketch into an object", instruction=(
            "Turn this sketch into a finished, solid object with real materials and shading, keeping "
            "its shape and proportions. " + _OBJECT)), "approval": "after"}, 2),
        *rest,
    ]
    return _guided(
        {"sketch": {"title": "Sketch"},
         "wishes": {"title": "What it is, and how it should look", "default": "Choose what suits the sketch."}},
        nodes,
        [_wire("sketch", "writer", "context_1"), _wire("sketch", "render"),
         _wire("writer", "render", "instruction", "text"), _wire("render", taker), *wires],
        [("Your sketch", ["sketch"]), ("Read it", ["writer"]), ("Render it", ["render"]),
         ("Make the model", [n["id"] for n in rest[:-3]]),
         ("Check and package", [n["id"] for n in rest[-3:]])],
        "Choose a sketch of one object. The agent needs a model that can see pictures (Settings, AI). "
        "Approve the rendered picture before the model is made.",
    )


# Ten looks, in Apollo's own words.
_DIRECTIONS = (
    ("Flat vector", "flat vector art with clean shapes, few colours and no gradients"),
    ("Pixel art", "pixel art with a small palette and crisp square pixels"),
    ("Painted", "a hand-painted fantasy look with visible brush strokes and warm light"),
    ("Cel shaded", "cel shading with dark outlines and two tones per colour"),
    ("Low poly", "a low-poly 3D render with flat faces and soft studio light"),
    ("Clay", "a model made of soft modelling clay, with fingerprints and matte surfaces"),
    ("Watercolour", "a light watercolour with soft edges on textured paper"),
    ("Ink", "black ink linework with cross-hatching and a single accent colour"),
    ("Realistic", "a realistic render with physically based materials and natural light"),
    ("Paper cut", "layered cut paper with small shadows between the layers"),
)


def _art_directions() -> dict:
    nodes = [
        _at(_node("picture", "file.picture", "Your picture", path={"input": "picture"}), 0),
        _at(_agent("writer", "Say what must stay",
                   "Say what the picture shows and what must stay the same if it were redrawn in "
                   f"another style: the subject, its pose, layout and main colours. {_ASK}", "keep"), 1),
    ]
    edges = [_wire("picture", "writer", "context_1")]
    rows = ("top", "bottom")
    for index, (title, look) in enumerate(_DIRECTIONS):
        nid = f"look-{index + 1}"
        row, column = divmod(index, 5)
        nodes.append(_at(_node(nid, "image.edit", title,
                               instruction=f"Redraw this picture as {look}. Keep this: {{}}"),
                         2 + column, row * _LOOKS))
        edges += [_wire("picture", nid), _wire("writer", nid, "instruction", "text"),
                  _wire(nid, rows[row], f"image_{column + 1}")]
    nodes += [
        _at(_node("top", "image.concat", "First five", gap=16), 7),
        _at(_node("bottom", "image.concat", "Last five", gap=16), 7, _LOOKS),
        _at(_node("sheet", "image.concat", "All ten", direction="vertical", gap=16), 8),
    ]
    edges += [_wire("top", "sheet", "image_1"), _wire("bottom", "sheet", "image_2")]
    return _guided(
        {"picture": {"title": "Picture"},
         "keep": {"title": "What must not change", "default": "The subject and the layout."}},
        nodes, edges,
        [("Your picture", ["picture", "writer"]), ("Ten looks", [f"look-{i + 1}" for i in range(10)]),
         ("Compare", ["top", "bottom", "sheet"])],
        "Choose a picture to see it in ten looks, side by side. The agent needs a model that can see "
        "pictures (Settings, AI). The first five are the top row of the sheet, in the order of the "
        "nodes. Ten edits take a while on one machine.",
    )


def _animated_character() -> dict:
    rest, wires, _ = _from_picture("character-3d", motions="walk,idle", target_height_m=1.8,
                                   **{"provider.rig": "skintokens"})
    # The pipeline's own cut-out, when it plans one, is not needed here. The mesh is made from four
    # sides instead of one: the back and a side are drawn first.
    mesh = next(n["id"] for n in rest if n["type"] == "mesh.from-image")
    cut = {n["id"] for n in rest if n["type"] == "image.remove-background"}
    rest = _row([n for n in rest if n["id"] not in cut], 6)
    for node in rest:
        if node["id"] == mesh:
            node["type"] = "mesh.from-views"
    wires = [w for w in wires if not cut & {w["source"], w["target"]}]
    painted = any(n["id"] == "pixel-match" for n in rest)
    back = [_wire(mesh, "pixel-match", "picture_back", "picture_back")] if painted else []
    nodes = [
        _at(_agent("writer", "Describe the character",
                   "Describe one game character for a picture model, from the idea below: build, face, "
                   f"clothes, materials and colours. Nothing held in the hands. {_ASK}", "idea"), 0),
        _at({**_node("concept", "image.generate", "Draw the character", prompt=(
            "{}\n\nOne character, the whole body from head to feet, facing the viewer, plain white "
            "background."), width=768, height=768, steps=4), "approval": "after"}, 1),
        _at({**_node("pose", "image.edit", "Put it in a T-pose", instruction=(
            "Redraw this character standing straight in a T-pose, facing the viewer, both arms "
            "stretched out level to the sides, legs a little apart, hands empty, whole body in view, "
            "plain white background. Keep the design and colours.")), "approval": "after"}, 2),
        _at(_node("front-cutout", "image.remove-background", "Cut out the front"), 3),
        _at(_node("back", "image.draw-back"), 4),
        _at(_node("back-cutout", "image.remove-background", "Cut out the back"), 5),
        _at(_node("right", "image.draw-side"), 4, _SIDES),
        _at(_node("right-cutout", "image.remove-background", "Cut out the right side"), 5, _SIDES),
        *rest,
    ]
    edges = [
        _wire("writer", "concept", "prompt", "text"), _wire("concept", "pose"), _wire("pose", "front-cutout"),
        _wire("front-cutout", "back"), _wire("back", "back-cutout"), _wire("front-cutout", "right"),
        _wire("right", "right-cutout"), _wire("front-cutout", mesh), _wire("back-cutout", mesh, "back"),
        _wire("right-cutout", mesh, "right"), *wires, *back,
    ]
    return _guided(
        {"idea": {"title": "Who to make"}}, nodes, edges,
        [("Describe", ["writer"]), ("Draw and pose", ["concept", "pose"]),
         ("Other sides", ["front-cutout", "back", "back-cutout", "right", "right-cutout"]),
         ("Make the model, rig and animate", [n["id"] for n in rest[:-3]]),
         ("Check and package", [n["id"] for n in rest[-3:]])],
        "Type who you want, such as “a young blacksmith”. Check the drawing and the T-pose before "
        "approving: arms away from the body rig best. Walk and idle need the SkinTokens rig.",
    )


# id -> category, title, description, what makes the graph
GUIDED_TEMPLATES: dict[str, tuple[str, str, str, Callable[[], dict]]] = {
    "guided-game-asset": ("prop", "Prompt to game asset",
                          "Type an idea: an agent describes it, a picture is drawn and made into a model.",
                          _game_asset),
    "guided-sketch-asset": ("prop", "Sketch to 3D asset",
                            "Your sketch of one object, rendered and made into a model.", _sketch_asset),
    "guided-art-directions": ("texture", "Test art directions",
                              "Your picture redrawn in ten looks, on one sheet.", _art_directions),
    "guided-animated-character": ("character", "Prompt to animated character",
                                  "Type who: drawn, posed, made into a model, rigged, walking and idle.",
                                  _animated_character),
}
