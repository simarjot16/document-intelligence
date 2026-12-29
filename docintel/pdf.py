"""Read text from PDFs and draw highlights on their pages."""

import io

import pdfplumber

from .verify import quote_pattern

MAX_PAGES = 40
MAX_CHARS = 150_000


class PdfError(ValueError):
    """The PDF cannot be used. The message is safe to show to the user."""


def read_pages(data: bytes) -> list[str]:
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if len(pdf.pages) > MAX_PAGES:
                raise PdfError(f"This PDF has {len(pdf.pages)} pages. The limit is {MAX_PAGES}.")
            pages = [page.extract_text() or "" for page in pdf.pages]
    except PdfError:
        raise
    except Exception as exc:
        raise PdfError("This file could not be opened. It may be damaged or password-protected.") from exc

    if not any(text.strip() for text in pages):
        raise PdfError("No text was found. This looks like a scanned PDF, which needs OCR first.")
    if sum(map(len, pages)) > MAX_CHARS:
        raise PdfError("This PDF contains too much text for one request. Try splitting it.")
    return pages


def highlight(data: bytes, page_number: int, quote: str, resolution: int = 110):
    """Return an image of the page with the quote highlighted."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        page = pdf.pages[page_number - 1]
        image = page.to_image(resolution=resolution)
        for match in page.search(quote_pattern(quote), regex=True, case=False):
            # Group characters by line, so a quote over two lines gets two boxes.
            lines: dict[int, list[dict]] = {}
            for char in match["chars"]:
                lines.setdefault(round(char["top"]), []).append(char)
            for chars in lines.values():
                box = (
                    min(c["x0"] for c in chars) - 2,
                    min(c["top"] for c in chars) - 2,
                    max(c["x1"] for c in chars) + 2,
                    max(c["bottom"] for c in chars) + 2,
                )
                image.draw_rect(box, fill=(255, 214, 0, 80), stroke=(200, 140, 0), stroke_width=1)
        return image.annotated
