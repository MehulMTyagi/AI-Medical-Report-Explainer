import io

import fitz
from PIL import Image

from lablens_api.core.config import settings


SUPPORTED_CONTENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
}


class OcrUnavailableError(RuntimeError):
    pass


def extract_text_from_upload(content: bytes, content_type: str) -> str:
    if content_type == "application/pdf":
        return _extract_pdf_text(content)
    if content_type.startswith("image/"):
        return _extract_image_text(content)
    raise ValueError("Unsupported report file type")


def _extract_pdf_text(content: bytes) -> str:
    with fitz.open(stream=content, filetype="pdf") as document:
        pages = [page.get_text("text").strip() for page in document]
        extracted = "\n".join(page for page in pages if page)
        if extracted.strip():
            return extracted
        return _ocr_pdf_pages(document)


def _extract_image_text(content: bytes) -> str:
    image = Image.open(io.BytesIO(content))
    return _run_tesseract(image)


def _ocr_pdf_pages(document: fitz.Document) -> str:
    text_pages: list[str] = []
    for page in document:
        pixmap = page.get_pixmap(dpi=220)
        image = Image.open(io.BytesIO(pixmap.tobytes("png")))
        page_text = _run_tesseract(image).strip()
        if page_text:
            text_pages.append(page_text)
    return "\n".join(text_pages)


def _run_tesseract(image: Image.Image) -> str:
    try:
        import pytesseract
    except ImportError as exc:
        raise OcrUnavailableError("pytesseract is not installed") from exc

    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd

    try:
        return pytesseract.image_to_string(image)
    except pytesseract.TesseractNotFoundError as exc:
        raise OcrUnavailableError(
            "Tesseract OCR is not installed or LABLENS_TESSERACT_CMD is not configured"
        ) from exc
