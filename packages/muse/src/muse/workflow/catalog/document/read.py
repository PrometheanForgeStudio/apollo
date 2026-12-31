"""Read a document: the `document.read` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "document.read"


NODE = NodeType(
    "document.read",
    "document-reader",
    inputs={"document": "document"},
    # A text or Markdown file has no pages to picture: only `text` comes out of one. A PDF with
    # fewer embedded pictures leaves the later figures empty.
    outputs={"image": ("image", "image"), "sheet": ("image", "sheet"), "text": ("text", "text"),
             **{f"figure_{n}": ("image", f"figure_{n}") for n in range(1, 9)}},
    params={"page": int, "max_pages": int},
    defaults={"page": 1, "max_pages": 20},
    limits={"page": (1, 10000), "max_pages": (1, 100)},
    title="Read a document",
    marks="processed",
    preview=True,
)
