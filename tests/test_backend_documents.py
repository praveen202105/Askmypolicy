from fastapi.testclient import TestClient

from askmypolicy.models import (
    Chunk,
    IndexedCorpus,
    IndexingResult,
    PageText,
    PolicyDocument,
    SourceLocation,
)
from backend.main import create_app


def test_multipart_upload_reads_files_and_activates_corpus(monkeypatch):
    captured = {}

    def fake_index_documents(uploads, signature, settings):
        captured["uploads"] = uploads
        captured["settings"] = settings
        document = PolicyDocument(
            document_id="D-1",
            filename=uploads[0].filename,
            content_hash="hash-1",
            pages=(PageText(page_number=1, text="Annual leave is 20 days."),),
        )
        chunk = Chunk(
            source_id="S-1",
            text="Annual leave is 20 days.",
            text_hash="text-hash-1",
            locations=(SourceLocation("D-1", uploads[0].filename, 1),),
        )
        return IndexingResult(
            corpus=IndexedCorpus(signature, (document,), (chunk,)),
        )

    monkeypatch.setattr(
        "backend.routers.documents.index_documents", fake_index_documents
    )

    with TestClient(create_app()) as client:
        response = client.post(
            "/api/documents",
            files=[
                ("files", ("leave.pdf", b"%PDF-1.7 searchable", "application/pdf")),
                ("files", ("expenses.pdf", b"%PDF-1.7 expenses", "application/pdf")),
            ],
        )

        assert response.status_code == 200
        assert response.json()["document_count"] == 1
        assert response.json()["chunk_count"] == 1
        assert response.json()["suggested_questions"][0] == (
            "What are the leave entitlements and request rules?"
        )
        assert len(captured["uploads"]) == 2
        assert captured["uploads"][0].filename == "leave.pdf"
        assert captured["uploads"][0].mime_type == "application/pdf"
        assert captured["uploads"][0].data == b"%PDF-1.7 searchable"
        assert captured["uploads"][1].data == b"%PDF-1.7 expenses"

        status = client.get("/api/documents/status")
        assert status.status_code == 200
        status_body = status.json()
        assert status_body["has_corpus"] is True
        assert status_body["signature"] == response.json()["signature"]
        assert status_body["document_count"] == 1
        assert status_body["chunk_count"] == 1
        assert status_body["suggested_questions"] == response.json()[
            "suggested_questions"
        ]
        assert client.cookies.get("session_id")
