import fitz

from lablens_api.services.extraction import extract_text_from_upload


def test_extract_text_from_pdf() -> None:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "HbA1c 6.2 % Reference Range 4.0-5.6 High")
    pdf_bytes = document.tobytes()
    document.close()

    text = extract_text_from_upload(pdf_bytes, "application/pdf")

    assert "HbA1c" in text
    assert "6.2" in text

