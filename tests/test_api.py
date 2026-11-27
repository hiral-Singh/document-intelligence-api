from datetime import datetime, timezone
from uuid import UUID

from fastapi.testclient import TestClient
import pytest

from rag_document_assistant.auth import get_current_user_id
from rag_document_assistant import main as main_module
from rag_document_assistant.main import app
from rag_document_assistant.rag_service import DocumentNotFoundError


ALICE_ID = UUID("805a0620-5d66-4477-8501-d235745d806c")


class FakeRAGService:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def answer_question(
        self,
        question: str,
        user_id: UUID,
        document_id: UUID | None = None,
    ) -> dict:
        self.calls.append((question, user_id, document_id))
        if self.error is not None:
            raise self.error
        return {
            "question": question,
            "answer": "Alice",
            "sources": [
                {
                    "source": "data\\documents\\alice_test.txt",
                    "file_type": "txt",
                    "content": "Alice owns this private document.",
                }
            ],
        }


class FakeDocumentRAGService:
    def __init__(self, documents=None):
        self.documents = documents or []
        self.ingestions = []

    def ingest_document(self, file_path, user_id, document_id, filename):
        self.ingestions.append(
            {
                "file_path": file_path,
                "user_id": user_id,
                "document_id": document_id,
                "filename": filename,
            }
        )
        return 2

    def list_documents(self, user_id):
        self.listed_user_id = user_id
        return self.documents


def test_ask_requires_authentication():
    client = TestClient(app)

    response = client.post(
        "/ask",
        json={"question": "Who owns the private document?"},
    )

    assert response.status_code == 401


def test_ask_rejects_invalid_token():
    client = TestClient(app)

    response = client.post(
        "/ask",
        json={"question": "Who owns the private document?"},
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_authenticated_user_id_is_passed_to_rag_service():
    client = TestClient(app)

    service = FakeRAGService()
    app.state.rag_service = service

    app.dependency_overrides[get_current_user_id] = lambda: ALICE_ID

    try:
        response = client.post(
            "/ask",
            json={"question": "Who owns the private document?"},
        )

        assert response.status_code == 200

        data = response.json()
        assert data["answer"] == "Alice"
        assert data["sources"][0]["source"].endswith("alice_test.txt")
        assert service.calls == [
            ("Who owns the private document?", ALICE_ID, None)
        ]
    finally:
        app.dependency_overrides.clear()


def test_explicit_null_document_id_preserves_all_documents_mode():
    service = FakeRAGService()
    app.state.rag_service = service
    app.dependency_overrides[get_current_user_id] = lambda: ALICE_ID

    try:
        response = TestClient(app).post(
            "/ask",
            json={"question": "Question?", "document_id": None},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert service.calls == [("Question?", ALICE_ID, None)]


def test_valid_selected_document_id_is_passed_to_service():
    document_id = UUID("7d220cd8-f684-4bb4-8ab7-bd2417231276")
    service = FakeRAGService()
    app.state.rag_service = service
    app.dependency_overrides[get_current_user_id] = lambda: ALICE_ID

    try:
        response = TestClient(app).post(
            "/ask",
            json={"question": "Question?", "document_id": str(document_id)},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert service.calls == [("Question?", ALICE_ID, document_id)]


def test_malformed_document_id_is_rejected_by_request_validation():
    service = FakeRAGService()
    app.state.rag_service = service
    app.dependency_overrides[get_current_user_id] = lambda: ALICE_ID

    try:
        response = TestClient(app).post(
            "/ask",
            json={"question": "Question?", "document_id": "not-a-uuid"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    assert service.calls == []


@pytest.mark.parametrize("case", ["nonexistent", "cross-user", "pending"])
def test_inaccessible_selected_document_returns_generic_404(case):
    _ = case
    service = FakeRAGService(error=DocumentNotFoundError())
    app.state.rag_service = service
    app.dependency_overrides[get_current_user_id] = lambda: ALICE_ID

    try:
        response = TestClient(app).post(
            "/ask",
            json={
                "question": "Question?",
                "document_id": "7d220cd8-f684-4bb4-8ab7-bd2417231276",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json() == {"detail": "Document not found."}


def test_documents_requires_authentication():
    client = TestClient(app)

    response = client.get("/documents")

    assert response.status_code == 401


def test_documents_lists_only_for_authenticated_user():
    created_at = datetime(2026, 11, 28, tzinfo=timezone.utc)
    document_id = UUID("7d220cd8-f684-4bb4-8ab7-bd2417231276")
    service = FakeDocumentRAGService(
        documents=[
            {
                "document_id": document_id,
                "filename": "notes.txt",
                "file_type": "txt",
                "created_at": created_at,
            }
        ]
    )
    app.state.rag_service = service
    app.dependency_overrides[get_current_user_id] = lambda: ALICE_ID

    try:
        response = TestClient(app).get("/documents")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == [
        {
            "document_id": str(document_id),
            "filename": "notes.txt",
            "file_type": "txt",
            "created_at": "2026-11-28T00:00:00Z",
        }
    ]
    assert service.listed_user_id == ALICE_ID


def test_documents_returns_empty_list():
    service = FakeDocumentRAGService()
    app.state.rag_service = service
    app.dependency_overrides[get_current_user_id] = lambda: ALICE_ID

    try:
        response = TestClient(app).get("/documents")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == []


def test_repeated_filename_uploads_receive_distinct_document_ids(
    tmp_path,
    monkeypatch,
):
    service = FakeDocumentRAGService()
    app.state.rag_service = service
    app.dependency_overrides[get_current_user_id] = lambda: ALICE_ID
    monkeypatch.setattr(main_module, "DOCUMENT_DIRECTORY", tmp_path)
    client = TestClient(app)

    try:
        first = client.post(
            "/documents/upload",
            files={"file": ("notes.txt", b"first content", "text/plain")},
        )
        second = client.post(
            "/documents/upload",
            files={"file": ("notes.txt", b"second content", "text/plain")},
        )
    finally:
        app.dependency_overrides.clear()

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["filename"] == "notes.txt"
    assert first.json()["file_type"] == "txt"
    assert "Created 2 chunks" in first.json()["message"]
    assert first.json()["document_id"] != second.json()["document_id"]
    assert len(service.ingestions) == 2
    assert all(item["user_id"] == ALICE_ID for item in service.ingestions)
    assert service.ingestions[0]["document_id"] != service.ingestions[1]["document_id"]
    assert all(item["filename"] == "notes.txt" for item in service.ingestions)
