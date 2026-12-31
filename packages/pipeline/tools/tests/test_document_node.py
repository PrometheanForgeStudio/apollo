"""Reading a document: text as it is, a PDF through the reader when it is installed."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse.models.pdf import install as pdf_setup
from hephaestus.providers.contract import StageContext
from muse.models.pdf.provider import DocumentReader
from muse.providers.importer import FileImport
from hephaestus.workflow.compiler import compile_workflow
from tools.tests.test_basic_nodes import graph, node


def read(source: Path, work: Path):
    ctx = StageContext("read", "document.read", work, {"document": source}, {}, work / "log.txt", lambda: False, 120)
    return DocumentReader().run(ctx)


class DocumentTest(unittest.TestCase):
    def test_a_document_is_taken_in_and_read(self):
        data = graph([node("guide", "file.document", path="guide.md"), node("read", "document.read")],
                     "guide:document>read:document")
        found = {s.id: s for s in compile_workflow(data).build({})}
        self.assertEqual(found["read"].inputs, {"document": "guide:source"})

    def test_text_needs_no_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            work.mkdir()
            source = Path(tmp) / "guide.md"
            source.write_text("Moss green only.", encoding="utf-8")
            taken = FileImport().run(StageContext("guide", "source.import", work, {}, {"path": str(source)},
                                                  work / "log.txt", lambda: False, 20))
            self.assertEqual(taken.kinds["source"], "text.markdown")
            out = read(source, work)
            self.assertEqual(out.artifacts["text"].read_text(encoding="utf-8"), "Moss green only.")
            self.assertEqual(list(out.artifacts), ["text"])

    def test_a_pdf_says_what_to_install(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(pdf_setup, "installed", lambda: False):
            source = Path(tmp) / "guide.pdf"
            source.write_bytes(b"%PDF-1.4")
            with self.assertRaisesRegex(RuntimeError, "install the PDF reader"):
                read(source, Path(tmp))


if __name__ == "__main__":
    unittest.main()
