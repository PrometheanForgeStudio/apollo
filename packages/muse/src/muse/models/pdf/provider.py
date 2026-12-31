"""Read a document: plain text and Markdown as they are, PDF with pypdfium2 in its own process."""

from __future__ import annotations

from pathlib import Path

from muse.models.pdf import install as pdf_setup
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

SCRIPT = Path(__file__).resolve().parent / "read_pdf.py"


class DocumentReader(Provider):
    order = 780
    id = "document-reader"
    name = "Document reader"
    kind = "local-process"
    homepage = "https://github.com/pypdfium2-team/pypdfium2"
    generative_ai = False
    capabilities = [Capability("document.read", "Take a document's text, and pictures of its pages")]
    requirements = Requirements(accelerators=("cpu",), evidence="PDFium, on the processor")
    licences = [LicenceRecord("pypdfium2 and PDFium", "not-applicable", code_licence="BSD-3-Clause or Apache-2.0",
                              source_url="https://github.com/pypdfium2-team/pypdfium2", verified_on="2026-12-30")]

    def detect(self) -> ProviderStatus:
        # Text and Markdown need nothing, so the reader is always here; a PDF says what it lacks.
        return ProviderStatus(True, pdf_setup.VERSION if pdf_setup.installed() else None,
                              message="PDF, text and Markdown" if pdf_setup.installed() else
                              "text and Markdown; install the PDF reader for PDFs")

    def run(self, ctx: StageContext) -> StageOutput:
        source = ctx.inputs["document"].resolve()
        out = ctx.work_dir.resolve() / "out"
        out.mkdir()
        if source.suffix.lower() != ".pdf":
            text = out / "text.md"
            text.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            return StageOutput({"text": text}, kinds={"text": "text.markdown"})
        if not pdf_setup.installed():
            raise RuntimeError("install the PDF reader on Models & tools, or run `apollo component install pdf-reader`")
        procs.run([str(pdf_setup.python()), "-I", str(SCRIPT), str(source), str(out),
                   str(int(ctx.params.get("page") or 1)), str(int(ctx.params.get("max_pages") or 20))],
                  ctx.log, timeout_s=ctx.timeout_s or 600, cancelled=ctx.cancelled)
        figures = {f.stem: f for f in sorted(out.glob("figure_*.png"))}
        return StageOutput({"text": out / "text.md", "image": out / "page.png", "sheet": out / "sheet.png", **figures},
                           kinds={"text": "text.markdown", "image": "image.png", "sheet": "image.png",
                                  **{name: "image.png" for name in figures}})


PROVIDERS = (DocumentReader,)
