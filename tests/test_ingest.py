"""Text extraction for the formats the workspace accepts, and the chunk size the proposal specifies."""
import io
import zipfile

import pytest
from pypdf import PdfWriter
from PIL import Image

from workspace import retrieval

A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def deck(slides):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for n, lines in slides:
            paras = "".join(f"<a:p><a:r><a:t>{line}</a:t></a:r></a:p>" for line in lines)
            z.writestr(f"ppt/slides/slide{n}.xml", f'<p:sld xmlns:p="p" xmlns:a="{A}"><p:cSld><p:spTree>{paras}</p:spTree></p:cSld></p:sld>')
    return buffer.getvalue()


def test_pptx_text_is_read_per_slide_in_slide_order():
    pages = retrieval.extract_text("deck.pptx", deck([(10, ["Ten"]), (2, ["Two", "Second line"]), (1, ["One"])]))
    assert [n for n, _ in pages] == [1, 2, 3]
    assert [text for _n, text in pages] == ["One", "Two\nSecond line", "Ten"]


def test_broken_pptx_is_refused_with_a_message():
    with pytest.raises(ValueError, match="PPTX"):
        retrieval.extract_text("deck.pptx", b"not a zip")


def test_chunks_follow_the_proposal_size():
    chunks = retrieval.split_chunks([(None, "word " * 2000)])
    assert retrieval.CHUNK_SIZE == 900 and retrieval.CHUNK_OVERLAP == 150
    assert len(chunks) > 5 and all(len(text) <= 900 for _i, text, _p in chunks)


def test_new_formats_are_accepted():
    assert {".pptx", ".png", ".jpg", ".webp"} <= retrieval.ALLOWED_EXTENSIONS
    assert retrieval.MIME_BY_EXTENSION[".pptx"].endswith("presentationml.presentation")


def png_bytes():
    buffer = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(buffer, "PNG")
    return buffer.getvalue()


@pytest.mark.skipif(retrieval.ocr_available(), reason="Tesseract is installed, so OCR runs instead of being refused")
def test_images_and_scans_say_clearly_when_ocr_is_missing():
    with pytest.raises(ValueError, match="Tesseract"):
        retrieval.extract_text("scan.png", png_bytes())
    blank = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(blank)
    with pytest.raises(ValueError, match="Tesseract"):
        retrieval.extract_text("scan.pdf", blank.getvalue())


def test_a_corrupt_image_is_refused():
    if not retrieval.ocr_available():
        pytest.skip("OCR not installed")
    with pytest.raises(ValueError, match="image"):
        retrieval.extract_text("bad.png", b"nope")
