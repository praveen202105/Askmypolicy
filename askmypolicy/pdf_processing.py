"""Secure PDF validation, text extraction, normalization, and deduplication."""

from __future__ import annotations

import hashlib
import io
import re
import unicodedata
from collections.abc import Callable, Iterable
from pathlib import PurePath
from typing import Any

from pypdf import PdfReader

from .config import Settings
from .errors import DocumentError
from .models import PageText, PolicyDocument, UploadedDocument


EMPTY_PDF_MESSAGE = "This PDF does not contain readable policy text."
CORRUPT_PDF_MESSAGE = (
    "This file could not be read as a valid PDF. It may be corrupted."
)
PROTECTED_PDF_MESSAGE = (
    "This PDF is password-protected. Upload an unlocked copy."
)
OCR_MESSAGE = (
    "This PDF appears to be scanned or image-only. OCR is not included in this MVP; "
    "upload a searchable PDF."
)
LARGE_PDF_MESSAGE = (
    "This PDF is too large for the MVP limits. Use a file up to 20 MiB and 500 pages."
)
TYPE_MESSAGE = (
    "Only genuine PDF files are supported. Check the file extension and content type."
)
TOO_MANY_FILES_MESSAGE = "Upload no more than 5 PDF files at a time."
TOTAL_SIZE_MESSAGE = "The selected PDFs exceed the 50 MiB total upload limit."
CORPUS_TEXT_MESSAGE = (
    "The extracted policy text exceeds the 1,000,000-character corpus limit."
)
TABLE_WARNING = (
    "Tables will be indexed as extracted text; complex formatting may not be preserved."
)
UNICODE_WARNING = (
    "The document was indexed; some unusual characters were normalized."
)
MULTILINGUAL_WARNING = (
    "Multilingual text was indexed. Answers depend on the selected model’s language support."
)

_ALLOWED_MIME_TYPES = {"application/pdf", "application/octet-stream", ""}
_CONTROL_CATEGORIES = {"Cc", "Cf", "Cs", "Co", "Cn"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sanitize_filename(filename: str) -> str:
    """Return a display-only basename without control characters or path components."""

    normalized = filename.replace("\\", "/")
    basename = PurePath(normalized).name
    cleaned = "".join(
        char
        for char in basename
        if unicodedata.category(char) not in _CONTROL_CATEGORIES
    ).strip()
    if not cleaned:
        return "policy.pdf"
    return cleaned[:120]


def normalize_text(text: str) -> tuple[str, bool]:
    """Normalize compatibility characters while retaining readable line structure."""

    original = text or ""
    normalized = unicodedata.normalize("NFKC", original)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\u00a0", " ")
    normalized = "".join(
        char
        for char in normalized
        if char in {"\n", "\t"}
        or unicodedata.category(char) not in _CONTROL_CATEGORIES
    )

    lines: list[str] = []
    blank_pending = False
    for raw_line in normalized.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line:
            if lines:
                blank_pending = True
            continue
        if blank_pending:
            lines.append("")
            blank_pending = False
        lines.append(line)

    cleaned = "\n".join(lines).strip()
    return cleaned, cleaned != original.strip()


def _looks_table_like(raw_text: str) -> bool:
    return bool(re.search(r"\t| {3,}|\|[^\n]+\|", raw_text))


def _contains_non_latin(text: str) -> bool:
    for char in text:
        if char.isalpha() and ord(char) > 0x024F:
            return True
    return False


def validate_upload(upload: UploadedDocument, settings: Settings) -> str:
    """Validate cheap file properties and return the sanitized filename."""

    filename = sanitize_filename(upload.filename)
    if not filename.lower().endswith(".pdf"):
        raise DocumentError("invalid_file_type", TYPE_MESSAGE)
    if (upload.mime_type or "").lower() not in _ALLOWED_MIME_TYPES:
        raise DocumentError("invalid_file_type", TYPE_MESSAGE)
    if not upload.data:
        raise DocumentError("empty_pdf", EMPTY_PDF_MESSAGE)
    if len(upload.data) > settings.max_file_bytes:
        raise DocumentError("pdf_too_large", LARGE_PDF_MESSAGE)

    candidate = upload.data.lstrip(b"\xef\xbb\xbf \t\r\n")
    if not candidate.startswith(b"%PDF-"):
        raise DocumentError("invalid_file_type", TYPE_MESSAGE)
    return filename


def extract_pdf(
    upload: UploadedDocument,
    settings: Settings,
    *,
    reader_factory: Callable[..., Any] = PdfReader,
) -> PolicyDocument:
    """Validate and extract a single searchable PDF into page records."""

    filename = validate_upload(upload, settings)
    content_hash = sha256_bytes(upload.data)
    document_id = f"D-{content_hash[:12]}"

    try:
        reader = reader_factory(io.BytesIO(upload.data), strict=False)
    except Exception as exc:
        raise DocumentError("corrupt_pdf", CORRUPT_PDF_MESSAGE) from exc

    try:
        if reader.is_encrypted:
            raise DocumentError("protected_pdf", PROTECTED_PDF_MESSAGE)
        page_count = len(reader.pages)
    except DocumentError:
        raise
    except Exception as exc:
        raise DocumentError("corrupt_pdf", CORRUPT_PDF_MESSAGE) from exc

    if page_count == 0:
        raise DocumentError("empty_pdf", EMPTY_PDF_MESSAGE)
    if page_count > settings.max_pages_per_file:
        raise DocumentError("pdf_too_large", LARGE_PDF_MESSAGE)

    pages: list[PageText] = []
    skipped_pages: list[int] = []
    warnings: list[str] = []
    normalized_any = False
    table_like = False
    multilingual = False

    for index, page in enumerate(reader.pages, start=1):
        try:
            raw_text = page.extract_text() or ""
        except Exception:
            raw_text = ""
        table_like = table_like or _looks_table_like(raw_text)
        text, changed = normalize_text(raw_text)
        normalized_any = normalized_any or changed
        multilingual = multilingual or _contains_non_latin(text)
        if not text:
            skipped_pages.append(index)
            continue
        pages.append(PageText(page_number=index, text=text))

    if not pages:
        # Existing pages with no text layer are treated as scanned/image-only.
        raise DocumentError("ocr_required", OCR_MESSAGE)

    if skipped_pages:
        page_list = ", ".join(str(page) for page in skipped_pages)
        warnings.append(f"Some pages had no readable text and were skipped: {page_list}.")
    if table_like:
        warnings.append(TABLE_WARNING)
    if normalized_any:
        warnings.append(UNICODE_WARNING)
    if multilingual:
        warnings.append(MULTILINGUAL_WARNING)

    return PolicyDocument(
        document_id=document_id,
        filename=filename,
        content_hash=content_hash,
        pages=tuple(pages),
        warnings=tuple(dict.fromkeys(warnings)),
    )


def process_uploads(
    uploads: Iterable[UploadedDocument],
    settings: Settings,
    *,
    reader_factory: Callable[..., Any] = PdfReader,
) -> tuple[tuple[PolicyDocument, ...], tuple[str, ...]]:
    """Validate a corpus, deduplicate it, and extract every unique document."""

    upload_list = list(uploads)
    if len(upload_list) > settings.max_files:
        raise DocumentError("too_many_files", TOO_MANY_FILES_MESSAGE)
    if sum(len(upload.data) for upload in upload_list) > settings.max_total_bytes:
        raise DocumentError("total_upload_too_large", TOTAL_SIZE_MESSAGE)

    documents: list[PolicyDocument] = []
    warnings: list[str] = []
    seen_hashes: set[str] = set()
    total_chars = 0

    for upload in upload_list:
        content_hash = sha256_bytes(upload.data)
        if content_hash in seen_hashes:
            warnings.append(f"Duplicate PDF skipped: {sanitize_filename(upload.filename)}.")
            continue
        seen_hashes.add(content_hash)

        document = extract_pdf(upload, settings, reader_factory=reader_factory)
        document_chars = sum(len(page.text) for page in document.pages)
        total_chars += document_chars
        if total_chars > settings.max_corpus_chars:
            raise DocumentError("corpus_text_too_large", CORPUS_TEXT_MESSAGE)
        documents.append(document)
        warnings.extend(document.warnings)

    if not documents:
        raise DocumentError("empty_pdf", EMPTY_PDF_MESSAGE)
    return tuple(documents), tuple(dict.fromkeys(warnings))
