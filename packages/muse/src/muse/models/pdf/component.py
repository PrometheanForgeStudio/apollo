"""pdf-reader on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.pdf import install as pdf_setup


def pdf_reader() -> Component:
    here = pdf_setup.installed()
    return Component("pdf-reader", "PDF reader (pypdfium2)", "tool", "reads a PDF's text and pictures its pages",
                     "BSD-3-Clause or Apache-2.0, with PDFium's bundled licences",
                     "https://pypi.org/project/pypdfium2/", pdf_setup.SIZE_GB, here, str(pdf_setup.folder()),
                     used(pdf_setup.folder()) if here else None, ["uv"], "" if here else "not downloaded",
                     installable=not here, removable=here)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1230, pdf_reader),)
RECIPES = {"pdf-reader": Recipe(setup_module("pdf_setup"), lambda c, folder: pdf_setup.remove())}
