"""A PDF's text and pages: `read_pdf.py <document> <out folder> <page> <most pages>`.

Writes text.md, page.png (the page asked for), sheet.png (the first pages side by side) and
figure_1.png onwards, the pictures embedded in those pages.
Runs with the PDF reader's own Python (`muse.models.pdf.install`).
"""

import math
import sys
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image

PAGE_PX = 1600      # longest side of the page asked for
CELL_PX = 512       # and of a page on the sheet
TEXT_LIMIT = 200_000
FIGURES = 8
SMALLEST_PX = 64    # smaller ones are bullets and rules


def picture(page, longest: int) -> Image.Image:
    width, height = page.get_size()
    return page.render(scale=longest / max(width, height, 1)).to_pil().convert("RGB")


def figures(document, shown: int):
    """The pictures embedded in the first pages, each once, in page order."""
    seen = set()
    for n in range(shown):
        for found in document[n].get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
            image = found.get_bitmap(render=False).to_pil()
            mark = (image.size, image.tobytes())
            if min(image.size) >= SMALLEST_PX and mark not in seen:
                seen.add(mark)
                yield image
                if len(seen) == FIGURES:
                    return


def main() -> None:
    source, out, wanted, most = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    document = pdfium.PdfDocument(source)
    count = len(document)
    if not 1 <= wanted <= count:
        sys.exit(f"there is no page {wanted}: the document has {count}")
    shown = min(count, most)
    text = "\n\n".join(f"## Page {n + 1}\n\n{document[n].get_textpage().get_text_bounded().strip()}"
                       for n in range(shown))
    if shown < count:
        text += f"\n\n(Only the first {shown} of {count} pages were read.)"
    (out / "text.md").write_text(text[:TEXT_LIMIT], encoding="utf-8")
    picture(document[wanted - 1], PAGE_PX).save(out / "page.png")
    pages = [picture(document[n], CELL_PX) for n in range(shown)]
    columns = math.ceil(math.sqrt(shown))
    width, height = max(p.width for p in pages), max(p.height for p in pages)
    sheet = Image.new("RGB", (columns * width, math.ceil(shown / columns) * height), "gray")
    for n, page in enumerate(pages):
        sheet.paste(page, ((n % columns) * width, (n // columns) * height))
    sheet.save(out / "sheet.png")
    for n, image in enumerate(figures(document, shown), 1):
        image.convert("RGBA" if "A" in image.mode else "RGB").save(out / f"figure_{n}.png")


if __name__ == "__main__":
    main()
