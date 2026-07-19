from __future__ import annotations

import io
from dataclasses import replace

import pytest
from pypdf import PdfWriter

from askmypolicy.errors import DocumentError
from askmypolicy.models import UploadedDocument
from askmypolicy.pdf_processing import (
    CORPUS_TEXT_MESSAGE,
    EMPTY_PDF_MESSAGE,
    LARGE_PDF_MESSAGE,
    OCR_MESSAGE,
    PROTECTED_PDF_MESSAGE,
    TABLE_WARNING,
    TOTAL_SIZE_MESSAGE,
    TYPE_MESSAGE,
    UNICODE_WARNING,
    extract_pdf,
    normalize_text,
    process_uploads,
    sanitize_filename,
    sha256_bytes,
    validate_upload,
)

from conftest import FakePage, reader_factory


def test_sanitize_filename_and_hash():
    assert sanitize_filename("../../secret/po\x00licy.pdf") == "policy.pdf"
    assert sanitize_filename("\x00") == "policy.pdf"
    assert len(sha256_bytes(b"data")) == 64


@pytest.mark.parametrize(
    ("candidate", "code", "message"),
    [
        (UploadedDocument("policy.txt", "application/pdf", b"%PDF-x"), "invalid_file_type", TYPE_MESSAGE),
        (UploadedDocument("policy.pdf", "text/plain", b"%PDF-x"), "invalid_file_type", TYPE_MESSAGE),
        (UploadedDocument("policy.pdf", "application/pdf", b"not pdf"), "invalid_file_type", TYPE_MESSAGE),
        (UploadedDocument("policy.pdf", "application/pdf", b""), "empty_pdf", EMPTY_PDF_MESSAGE),
    ],
)
def test_validate_upload_rejects_bad_input(candidate, code, message, settings):
    with pytest.raises(DocumentError) as caught:
        validate_upload(candidate, settings)
    assert caught.value.code == code
    assert caught.value.user_message == message


def test_validate_upload_allows_octet_stream_and_bom(settings):
    candidate = UploadedDocument(
        "policy.PDF", "application/octet-stream", b"\xef\xbb\xbf \n%PDF-1.7"
    )
    assert validate_upload(candidate, settings) == "policy.PDF"


def test_validate_upload_rejects_file_size(upload, settings):
    small_limit = replace(settings, max_file_bytes=4)
    with pytest.raises(DocumentError, match="too large") as caught:
        validate_upload(upload, small_limit)
    assert caught.value.user_message == LARGE_PDF_MESSAGE


def test_normalize_unusual_characters_and_controls():
    text, changed = normalize_text("  Oﬃce\u00a0policy\x00\r\n\r\n  applies.  ")
    assert text == "Office policy\n\napplies."
    assert changed is True


def test_normalize_empty_text():
    assert normalize_text("\x00\n \t") == ("", True)


def test_extract_searchable_pdf_with_warnings(upload, settings):
    pages = [
        FakePage("Name   Allowance\nMeal | 20\nOﬃce"),
        FakePage(""),
        FakePage("छुट्टी नीति"),
    ]
    document = extract_pdf(upload, settings, reader_factory=reader_factory(pages))
    assert [page.page_number for page in document.pages] == [1, 3]
    assert any("skipped: 2" in warning for warning in document.warnings)
    assert TABLE_WARNING in document.warnings
    assert UNICODE_WARNING in document.warnings
    assert any("Multilingual" in warning for warning in document.warnings)
    assert document.filename == "policy.pdf"
    assert document.document_id.startswith("D-")


def test_extract_page_exception_is_skipped(upload, settings):
    document = extract_pdf(
        upload,
        settings,
        reader_factory=reader_factory([FakePage(error=True), FakePage("usable")]),
    )
    assert document.pages[0].page_number == 2
    assert "skipped: 1" in document.warnings[0]


def test_extract_corrupt_pdf(upload, settings):
    with pytest.raises(DocumentError, match="corrupted") as caught:
        extract_pdf(
            upload,
            settings,
            reader_factory=reader_factory(error=RuntimeError("bad reader")),
        )
    assert caught.value.code == "corrupt_pdf"


def test_extract_zero_page_pdf_is_empty(upload, settings):
    with pytest.raises(DocumentError) as caught:
        extract_pdf(upload, settings, reader_factory=reader_factory([]))
    assert caught.value.user_message == EMPTY_PDF_MESSAGE


@pytest.mark.parametrize("raw", ["", None, "   \n"])
def test_scanned_or_image_only_pdf_requires_ocr(raw, upload, settings):
    with pytest.raises(DocumentError) as caught:
        extract_pdf(upload, settings, reader_factory=reader_factory([FakePage(raw)]))
    assert caught.value.user_message == OCR_MESSAGE


def test_extract_rejects_page_limit(upload, settings):
    limited = replace(settings, max_pages_per_file=1)
    with pytest.raises(DocumentError) as caught:
        extract_pdf(
            upload,
            limited,
            reader_factory=reader_factory([FakePage("one"), FakePage("two")]),
        )
    assert caught.value.user_message == LARGE_PDF_MESSAGE


def test_extract_rejects_encrypted_reader(upload, settings):
    with pytest.raises(DocumentError) as caught:
        extract_pdf(
            upload, settings, reader_factory=reader_factory([], encrypted=True)
        )
    assert caught.value.user_message == PROTECTED_PDF_MESSAGE


def test_actual_encrypted_pdf_is_rejected(settings):
    output = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.encrypt("password")
    writer.write(output)
    upload = UploadedDocument("locked.pdf", "application/pdf", output.getvalue())
    with pytest.raises(DocumentError) as caught:
        extract_pdf(upload, settings)
    assert caught.value.user_message == PROTECTED_PDF_MESSAGE


def test_process_uploads_deduplicates_by_content(upload, settings):
    duplicate = UploadedDocument("renamed.pdf", "application/pdf", upload.data)
    documents, warnings = process_uploads(
        (upload, duplicate),
        settings,
        reader_factory=reader_factory([FakePage("Policy text")]),
    )
    assert len(documents) == 1
    assert warnings == ("Duplicate PDF skipped: renamed.pdf.",)


def test_process_upload_limits(upload, settings):
    many = tuple(
        UploadedDocument(f"{index}.pdf", "application/pdf", f"%PDF-{index}".encode())
        for index in range(6)
    )
    with pytest.raises(DocumentError) as caught:
        process_uploads(many, settings)
    assert caught.value.code == "too_many_files"

    tiny_total = replace(settings, max_total_bytes=2)
    with pytest.raises(DocumentError) as caught:
        process_uploads((upload,), tiny_total)
    assert caught.value.user_message == TOTAL_SIZE_MESSAGE


def test_process_uploads_corpus_character_limit(upload, settings):
    limited = replace(settings, max_corpus_chars=3)
    with pytest.raises(DocumentError) as caught:
        process_uploads(
            (upload,), limited, reader_factory=reader_factory([FakePage("long text")])
        )
    assert caught.value.user_message == CORPUS_TEXT_MESSAGE


def test_process_uploads_requires_at_least_one_document(settings):
    with pytest.raises(DocumentError) as caught:
        process_uploads((), settings)
    assert caught.value.user_message == EMPTY_PDF_MESSAGE
