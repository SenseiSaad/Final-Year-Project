"""Text extraction, chunking and permission-first retrieval."""

import io
import math
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from xml.etree import ElementTree
from collections import Counter

from docx import Document as DocxDocument
import numpy as np
from PIL import Image
from pypdf import PdfReader

from .models import DocumentChunk

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".txt", ".md"} | IMAGE_EXTENSIONS
MIME_BY_EXTENSION = {
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".tif": "image/tiff",
    ".tiff": "image/tiff", ".bmp": "image/bmp", ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150


VECTOR_WEIGHT = 0.7
KEYWORD_WEIGHT = 0.3
MIN_HYBRID_SCORE = 0.15


def min_cosine():
    """Cosine similarity below this counts as unrelated. Measured with nomic-embed-text: relevant passages score
    0.65 to 0.69, unrelated ones 0.29 to 0.44. Other models may need a different value (DOCUTRUST_EMBED_MIN_COSINE)."""
    try:
        return min(0.95, max(0.0, float(os.environ.get("DOCUTRUST_EMBED_MIN_COSINE", "0.5"))))
    except ValueError:
        return 0.5
EMBED_BATCH = 16


def index_signature(embedded=True):
    """What a document was indexed with. When this changes, older documents need re-indexing.
    `embedded=False` records a document whose vectors could not be built, so it is flagged until re-indexed."""
    from . import providers

    model = providers.embedding_model() if embedded else ""
    return f"chunks:{CHUNK_SIZE}/{CHUNK_OVERLAP}|embed:{model or 'keyword'}"


def embed_document_chunks(document):
    """Build and store vectors for a document's passages. True when every passage got one (or vectors are off)."""
    from . import providers

    if not providers.embedding_model():
        return True
    chunks = list(document.chunks.order_by("index"))
    for start in range(0, len(chunks), EMBED_BATCH):
        batch = chunks[start:start + EMBED_BATCH]
        vectors = providers.try_embed([c.text for c in batch])
        if vectors is None:
            return False
        for chunk, vector in zip(batch, vectors):
            chunk.embedding = np.asarray(vector, dtype=np.float32).tobytes()
        DocumentChunk.objects.bulk_update(batch, ["embedding"])
    return True


def signature_note(old):
    """A short reason why a stored signature no longer matches, or '' when it matches."""
    new = index_signature()
    if old == new:
        return ""
    old_parts = dict(part.split(":", 1) for part in old.split("|") if ":" in part)
    new_parts = dict(part.split(":", 1) for part in new.split("|"))
    if old_parts.get("embed") == "keyword" and new_parts["embed"] != "keyword" and old_parts.get("chunks") == new_parts["chunks"]:
        return "Keyword search only: the search model was not reachable when this was indexed. Re-index once it is running."
    reasons = []
    if old_parts.get("embed") != new_parts["embed"]:
        reasons.append("the search model changed")
    if old_parts.get("chunks") != new_parts["chunks"]:
        reasons.append("the passage size changed")
    return "Indexed before " + " and ".join(reasons or ["the index settings changed"]) + "."
MAX_PDF_PAGES = 400
DOCX_MAX_UNPACKED = 80 * 1024 * 1024
# Text kept from one file; past this a file is refused rather than filling the database with passages
MAX_TEXT_CHARACTERS = 3_000_000

UNSUPPORTED_MESSAGE = "Unsupported file type. Upload a PDF, DOCX, PPTX, Markdown, TXT or image file."


OCR_MAX_PAGES = 10
OCR_PAGE_SECONDS = 90
MIN_TEXT_PER_PDF = 40  # a PDF with fewer characters than this has no usable text layer
PPTX_MAX_SLIDES = 300
PPTX_MAX_UNPACKED = 200 * 1024 * 1024


def ocr_available():
    return shutil.which("tesseract") is not None


def _ocr_languages():
    """English, plus Urdu when its language data is installed."""
    try:
        listed = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=15).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return "eng"
    return "eng+urd" if "urd" in listed else "eng"


def _ocr_png(path):
    try:
        done = subprocess.run(["tesseract", path, "stdout", "-l", _ocr_languages()], capture_output=True, text=True, timeout=OCR_PAGE_SECONDS)
    except subprocess.TimeoutExpired:
        raise ValueError("Reading the scan took too long.") from None
    except OSError:
        raise ValueError(NO_OCR_MESSAGE) from None
    return done.stdout


NO_OCR_MESSAGE = "This file needs OCR (text recognition) and the server does not have Tesseract installed."


def ocr_image(content):
    """Text from an image file. Pillow normalises every format to PNG first."""
    if not ocr_available():
        raise ValueError(NO_OCR_MESSAGE)
    try:
        image = Image.open(io.BytesIO(content))
        image.load()
    except Exception:
        raise ValueError("The image could not be read.") from None
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "page.png")
        image.convert("RGB").save(path, "PNG")
        return _ocr_png(path)


def ocr_pdf(content):
    """OCR the first pages of a scanned PDF. pdftoppm renders each page to a PNG."""
    if not ocr_available() or shutil.which("pdftoppm") is None:
        raise ValueError(NO_OCR_MESSAGE)
    with tempfile.TemporaryDirectory() as folder:
        source = os.path.join(folder, "in.pdf")
        with open(source, "wb") as handle:
            handle.write(content)
        try:
            subprocess.run(["pdftoppm", "-r", "200", "-png", "-f", "1", "-l", str(OCR_MAX_PAGES), source, os.path.join(folder, "p")], capture_output=True, timeout=120, check=True)
        except (subprocess.SubprocessError, OSError):
            raise ValueError("The scanned PDF could not be read.") from None
        pages = sorted(name for name in os.listdir(folder) if name.startswith("p") and name.endswith(".png"))
        return [(i + 1, _ocr_png(os.path.join(folder, name))) for i, name in enumerate(pages)]


def pptx_text(content):
    """One entry per slide, read straight from the file's XML (no extra library)."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
        names = sorted(
            (n for n in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
            key=lambda n: int(re.findall(r"\d+", n)[-1]),
        )
        if sum(archive.getinfo(n).file_size for n in names) > PPTX_MAX_UNPACKED:
            raise ValueError("This presentation is too large to read.")
        if len(names) > PPTX_MAX_SLIDES:
            raise ValueError(f"Presentations are limited to {PPTX_MAX_SLIDES} slides.")
        slides = []
        for n, name in enumerate(names, start=1):
            root = ElementTree.fromstring(archive.read(name))
            paragraphs = []
            for para in root.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}p"):
                line = "".join(t.text or "" for t in para.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}t")).strip()
                if line:
                    paragraphs.append(line)
            slides.append((n, "\n".join(paragraphs)))
        return slides
    except ValueError:
        raise
    except Exception:
        raise ValueError("The PPTX file could not be read.") from None


def extract_text(filename, content):
    """Return [(page_number | None, text)] for a whitelisted file, rejecting malformed input."""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(UNSUPPORTED_MESSAGE)
    if ext in {".txt", ".md"}:
        try:
            return [(None, content.decode("utf-8-sig"))]
        except UnicodeDecodeError as exc:
            raise ValueError("Text files must be UTF-8 encoded.") from exc
    if ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                raise ValueError("Password-protected PDF files are not supported.")
            if len(reader.pages) > MAX_PDF_PAGES:
                raise ValueError(f"PDF files are limited to {MAX_PDF_PAGES} pages.")
            pages = [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
            if sum(len(text.strip()) for _n, text in pages) < MIN_TEXT_PER_PDF:
                return ocr_pdf(content)
            return pages
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("The PDF could not be read.") from exc
    if ext == ".pptx":
        return pptx_text(content)
    if ext in IMAGE_EXTENSIONS:
        return [(None, ocr_image(content))]
    try:
        # A small .docx can unpack to gigabytes (a zip bomb): refuse anything that would unpack past the limit
        archive = zipfile.ZipFile(io.BytesIO(content))
        if len(archive.infolist()) > 5000 or sum(i.file_size for i in archive.infolist()) > DOCX_MAX_UNPACKED:
            raise ValueError("This DOCX file unpacks to more than the allowed size.")
    except zipfile.BadZipFile:
        raise ValueError("The DOCX file could not be read.") from None
    try:
        document = DocxDocument(io.BytesIO(content))
        parts = [p.text for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells if cell.text.strip()))
        return [(None, "\n".join(parts))]
    except Exception as exc:
        raise ValueError("The DOCX file could not be read.") from exc


def split_chunks(page_texts, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Overlapping chunks that keep the PDF page number they came from."""
    chunks, index = [], 0
    for page, text in page_texts:
        clean = re.sub(r"\s+", " ", text or "").strip()
        start = 0
        while clean and start < len(clean):
            end = min(start + size, len(clean))
            if end < len(clean):
                boundary = clean.rfind(" ", start + size // 2, end)
                if boundary > start:
                    end = boundary
            segment = clean[start:end].strip()
            if segment:
                chunks.append((index, segment, page))
                index += 1
            if end >= len(clean):
                break
            start = max(start + 1, end - overlap)
    return chunks


STOP_WORDS = set("""
a about after again all also am an and any are as at be been being but by can could did do does doing done
for from get gets give given had has have having he her here hers him his how i if in into is it its just
many may me more most much my no not of off on one only or other our out over please she should so some such
tell than that the their them then there these they this those to too under up us very was we were what when
where which while who whom why will with would you your yours explain say said show
""".split())

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _stem(token):
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith("es") and token[-3] in "sxz":
        return token[:-2]
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def tokenize(text):
    return [_stem(t) for t in _TOKEN_RE.findall((text or "").lower()) if t not in STOP_WORDS and len(t) > 1]


def _keyword_scores(chunks, terms):
    """BM25 score per chunk (0 when the chunk does not match enough query terms)."""
    tokenised = [Counter(tokenize(chunk.text)) for chunk in chunks]
    doc_count = len(chunks)
    average = (sum(sum(c.values()) for c in tokenised) / doc_count) or 1
    frequency = {t: sum(1 for c in tokenised if t in c) for t in terms}
    needed = min(2, len(terms))
    scores = []
    for counts in tokenised:
        matched = [t for t in terms if t in counts]
        if len(matched) < needed:
            scores.append(0.0)
            continue
        length = sum(counts.values()) or 1
        score = 0.0
        for term in matched:
            idf = math.log(1 + (doc_count - frequency[term] + 0.5) / (frequency[term] + 0.5))
            tf = counts[term]
            score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * length / average))
        scores.append(score)
    return scores


def _query_vector(question, chunks):
    """The question's embedding, but only when some passages were embedded with a matching vector size."""
    if not any(c.embedding for c in chunks):
        return None
    from . import providers

    vectors = providers.try_embed([question], "RETRIEVAL_QUERY")
    if not vectors:
        return None
    vector = np.asarray(vectors[0], dtype=np.float32)
    norm = np.linalg.norm(vector)
    return vector / norm if norm else None


def rank_chunks(chunks, question, limit=5):
    """Hybrid ranking over already-permitted chunks. Returns [(score, chunk)] best first.

    With embeddings the score is 70% vector similarity and 30% BM25 (scaled to 0..1). Without them, or when the
    stored vectors do not fit the current model, BM25 alone is used. In keyword mode a chunk must match at least
    two distinct query terms (or the only one) so a lone generic word cannot pull in an unrelated passage.
    """
    terms = set(tokenize(question))
    if not chunks:
        return []
    keyword = _keyword_scores(chunks, terms) if terms else [0.0] * len(chunks)
    top_keyword = max(keyword) if keyword else 0.0
    query = _query_vector(question, chunks)

    if query is not None:
        floor_cos = min_cosine()
        scored = []
        for chunk, raw in zip(chunks, keyword):
            k = raw / top_keyword if top_keyword else 0.0
            vec = 0.0
            if chunk.embedding:
                stored = np.frombuffer(chunk.embedding, dtype=np.float32)
                if stored.shape == query.shape:
                    norm = np.linalg.norm(stored)
                    cosine = float(stored @ query / norm) if norm else 0.0
                    vec = max(0.0, (cosine - floor_cos) / (1 - floor_cos))
                    scored.append((VECTOR_WEIGHT * vec + KEYWORD_WEIGHT * k, chunk))
                    continue
            scored.append((KEYWORD_WEIGHT * k, chunk))
        scored.sort(key=lambda item: (-item[0], item[1].document_id, item[1].index))
        if scored and scored[0][0] >= MIN_HYBRID_SCORE:
            floor = max(MIN_HYBRID_SCORE, scored[0][0] * 0.5)
            return [item for item in scored[:limit] if item[0] >= floor]
        return []

    scored = [(score, chunk) for score, chunk in zip(keyword, chunks) if score > 0]
    scored.sort(key=lambda item: (-item[0], item[1].document_id, item[1].index))
    if not scored:
        return []
    floor = scored[0][0] * 0.35
    return [item for item in scored[:limit] if item[0] >= floor]


def permitted_chunks(document_ids):
    return list(DocumentChunk.objects.filter(document_id__in=document_ids).select_related("document"))


def snippet(text, width=240):
    return text[:width].strip() + ("…" if len(text) > width else "")
