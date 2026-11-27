import logging
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

import pytest

from langchain_core.documents import Document

from rag_document_assistant.rag_service import DocumentNotFoundError, RAGService
from rag_document_assistant.schemas import Source


ALICE_ID = UUID("805a0620-5d66-4477-8501-d235745d806c")
DOCUMENT_ID = UUID("7d220cd8-f684-4bb4-8ab7-bd2417231276")


class FakeVectorStore:
    def __init__(self, documents=None):
        self.calls = []
        self.documents = documents or []

    def similarity_search(
        self,
        question,
        k,
        filter,
    ):
        self.calls.append(
            {
                "question": question,
                "k": k,
                "filter": filter,
            }
        )
        return self.documents[:k]


def registered_chunk(document_id, chunk_index, content=None, **metadata):
    return Document(
        page_content=content or f"chunk {chunk_index}",
        metadata={
            "document_id": str(document_id),
            "chunk_index": chunk_index,
            "source": metadata.pop("source", "document.pdf"),
            **metadata,
        },
    )


def test_focused_question_uses_similarity_search_with_k_10_and_user_filter():
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore()

    with patch(
        "rag_document_assistant.rag_service.list_completed_document_ids",
        return_value=[DOCUMENT_ID],
    ):
        documents = service.retrieve(
            question="What was the Cockroach Janta Party protesting about?",
            user_id=ALICE_ID,
        )

    assert documents == []
    assert service.vectorstore.calls == [
        {
            "question": "What was the Cockroach Janta Party protesting about?",
            "k": 10,
            "filter": {
                "$and": [
                    {"user_id": str(ALICE_ID)},
                    {
                        "$or": [
                            {"document_id": {"$exists": False}},
                            {"document_id": {"$in": [str(DOCUMENT_ID)]}},
                        ]
                    },
                ]
            },
        }
    ]


@pytest.mark.parametrize(
    "question",
    [
        "List all the stories discussed in this document.",
        "Identify all the news stories discussed in the document and briefly describe each",
        "Identify all examples in the document.",
        "What are all the news stories covered?",
        "Which stories discussed the election protests?",
        "Briefly describe each item covered.",
        "Summarize the main topics covered.",
        "What are the different examples discussed?",
        "Give me an overview of the entire document.",
        "What are all the major points?",
    ],
)
def test_broad_question_uses_similarity_search_with_k_19_and_user_filter(question):
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore()

    with patch(
        "rag_document_assistant.rag_service.list_completed_document_ids",
        return_value=[DOCUMENT_ID],
    ):
        documents = service.retrieve(question=question, user_id=ALICE_ID)

    assert documents == []
    assert service.vectorstore.calls == [
        {
            "question": question,
            "k": 19,
            "filter": {
                "$and": [
                    {"user_id": str(ALICE_ID)},
                    {
                        "$or": [
                            {"document_id": {"$exists": False}},
                            {"document_id": {"$in": [str(DOCUMENT_ID)]}},
                        ]
                    },
                ]
            },
        }
    ]


def test_all_documents_with_no_completed_documents_keeps_legacy_eligibility():
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore()

    with patch(
        "rag_document_assistant.rag_service.list_completed_document_ids",
        return_value=[],
    ):
        service.retrieve("Focused question?", ALICE_ID)

    assert service.vectorstore.calls[0]["filter"] == {
        "$and": [
            {"user_id": str(ALICE_ID)},
            {"document_id": {"$exists": False}},
        ]
    }


def test_selected_document_focused_retrieval_uses_both_physical_filters():
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore()

    service.retrieve("Focused question?", ALICE_ID, document_id=DOCUMENT_ID)

    assert service.vectorstore.calls == [
        {
            "question": "Focused question?",
            "k": 10,
            "filter": {
                "user_id": str(ALICE_ID),
                "document_id": str(DOCUMENT_ID),
            },
        }
    ]


def test_selected_document_broad_retrieval_uses_k_19_without_other_documents():
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore()

    service.retrieve(
        "Summarize the main topics.",
        ALICE_ID,
        document_id=DOCUMENT_ID,
    )

    assert service.vectorstore.calls[0] == {
        "question": "Summarize the main topics.",
        "k": 19,
        "filter": {
            "user_id": str(ALICE_ID),
            "document_id": str(DOCUMENT_ID),
        },
    }


def test_focused_expansion_recovers_missed_continuation_and_orders_chunks():
    initial_indices = [0, 8, 7, 15, 18, 14, 4, 16, 13, 9]
    initial = [registered_chunk(DOCUMENT_ID, index) for index in initial_indices]
    neighbours = [
        registered_chunk(DOCUMENT_ID, index, page=0 if index < 8 else 1)
        for index in [1, 2, 5, 6, 10]
    ]
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore(initial)

    with patch(
        "rag_document_assistant.rag_service.fetch_document_chunks",
        return_value=neighbours,
    ) as fetch:
        documents = service.retrieve("What are the seven news values?", ALICE_ID)

    assert [document.metadata["chunk_index"] for document in documents] == [
        0, 1, 2, 5, 6, 7, 8, 9, 10, 15, 18, 14, 4, 16, 13
    ]
    assert {1, 2}.issubset(
        {document.metadata["chunk_index"] for document in documents}
    )
    assert len(documents) == 15
    requested = fetch.call_args.args[1]
    assert requested[DOCUMENT_ID] == {
        0, 1, 2, 5, 6, 7, 8, 9, 10
    }


def test_expansion_handles_document_edges_and_page_boundary():
    initial = [
        registered_chunk(DOCUMENT_ID, 0, page=0),
        registered_chunk(DOCUMENT_ID, 5, page=0),
        registered_chunk(DOCUMENT_ID, 9, page=1),
    ]
    fetched = [
        registered_chunk(DOCUMENT_ID, 1, page=0),
        registered_chunk(DOCUMENT_ID, 2, page=1),
        registered_chunk(DOCUMENT_ID, 3, page=1),
        registered_chunk(DOCUMENT_ID, 4, page=1),
        registered_chunk(DOCUMENT_ID, 6, page=1),
        registered_chunk(DOCUMENT_ID, 7, page=1),
        registered_chunk(DOCUMENT_ID, 8, page=1),
        registered_chunk(DOCUMENT_ID, 10, page=1),
    ]
    service = object.__new__(RAGService)

    with patch(
        "rag_document_assistant.rag_service.fetch_document_chunks",
        return_value=fetched,
    ):
        documents, added = service._expand_adjacent_chunks(
            initial, initial, ALICE_ID
        )

    indices = [document.metadata["chunk_index"] for document in documents]
    assert indices == list(range(0, 11))
    assert added == 8
    assert len(indices) == len(set(indices))
    assert documents[2].metadata["page"] == 1


def test_expansion_preserves_initial_hits_and_enforces_maximum():
    initial = [registered_chunk(DOCUMENT_ID, index * 10) for index in range(10)]
    fetched = [
        registered_chunk(DOCUMENT_ID, index)
        for index in [1, 2, 8, 9, 11, 12, 18, 19, 21, 22]
    ]
    service = object.__new__(RAGService)

    with patch(
        "rag_document_assistant.rag_service.fetch_document_chunks",
        return_value=fetched,
    ):
        documents, _ = service._expand_adjacent_chunks(
            initial, initial[:3], ALICE_ID
        )

    positions = {
        document.metadata["chunk_index"] for document in documents
    }
    assert {index * 10 for index in range(10)}.issubset(positions)
    assert len(documents) <= 22


def test_legacy_chunks_are_preserved_but_not_expanded():
    legacy_one = Document(page_content="legacy one", metadata={"source": "old.txt"})
    legacy_two = Document(page_content="legacy two", metadata={"source": "old.txt"})
    registered = registered_chunk(DOCUMENT_ID, 4)
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore([legacy_one, registered, legacy_two])

    with patch(
        "rag_document_assistant.rag_service.fetch_document_chunks",
        return_value=[registered_chunk(DOCUMENT_ID, 3)],
    ) as fetch:
        documents = service.retrieve("Focused question?", ALICE_ID)

    assert legacy_one in documents and legacy_two in documents
    assert fetch.call_args.args[1] == {DOCUMENT_ID: {2, 3, 4, 5, 6}}


def test_expansion_never_requests_positions_from_non_candidate_document():
    other_id = UUID("7d220cd8-f684-4bb4-8ab7-bd2417231277")
    initial = [
        registered_chunk(DOCUMENT_ID, 5),
        registered_chunk(DOCUMENT_ID, 8),
        registered_chunk(DOCUMENT_ID, 11),
        registered_chunk(other_id, 4),
    ]
    service = object.__new__(RAGService)

    with patch(
        "rag_document_assistant.rag_service.fetch_document_chunks",
        return_value=[],
    ) as fetch:
        service._expand_adjacent_chunks(initial, initial[:3], ALICE_ID)

    assert set(fetch.call_args.args[1]) == {DOCUMENT_ID}


def test_broad_retrieval_does_not_expand_or_fetch_neighbours():
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore([registered_chunk(DOCUMENT_ID, 4)])

    with patch(
        "rag_document_assistant.rag_service.fetch_document_chunks"
    ) as fetch:
        documents = service.retrieve(
            "Summarize the main topics.", ALICE_ID, document_id=DOCUMENT_ID
        )

    assert [document.metadata["chunk_index"] for document in documents] == [4]
    fetch.assert_not_called()


def test_empty_focused_retrieval_does_not_fetch_neighbours():
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore()

    with patch(
        "rag_document_assistant.rag_service.fetch_document_chunks"
    ) as fetch:
        assert service.retrieve(
            "Focused question?", ALICE_ID, document_id=DOCUMENT_ID
        ) == []

    fetch.assert_not_called()


def test_context_and_returned_source_numbering_follow_expanded_order():
    documents = [
        registered_chunk(DOCUMENT_ID, 1, content="first continuation"),
        registered_chunk(DOCUMENT_ID, 2, content="second continuation"),
    ]
    service = make_service_with_documents(documents)

    with patch(
        "rag_document_assistant.rag_service.completed_document_exists",
        return_value=True,
    ):
        result = service.answer_question(
            "Question?", ALICE_ID, document_id=DOCUMENT_ID
        )

    context = service.build_context(documents)
    assert context.index("[Source 1]") < context.index("first continuation")
    assert context.index("[Source 2]") < context.index("second continuation")
    assert [source["content"] for source in result["sources"]] == [
        "first continuation", "second continuation"
    ]


class FakeLLM:
    def __init__(self, response):
        self.response = response
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return self.response


def make_service_with_response(response):
    service = object.__new__(RAGService)
    service.llm = FakeLLM(response)
    return service


def test_generate_answer_returns_stripped_non_empty_content(caplog):
    response = SimpleNamespace(
        content="  A grounded answer.  ",
        response_metadata={
            "finish_reason": "stop",
            "token_usage": {"completion_tokens": 4},
        },
        usage_metadata=None,
        additional_kwargs={"reasoning_content": "private reasoning"},
    )
    service = make_service_with_response(response)

    with caplog.at_level(logging.INFO):
        answer = service.generate_answer("Question?", "Context")

    assert answer == "A grounded answer."
    assert "finish_reason=stop" in caplog.text
    assert "has_separate_reasoning=True" in caplog.text
    assert "private reasoning" not in caplog.text
    assert "answer_origin=model" in caplog.text


def test_generate_answer_falls_back_for_empty_content(caplog):
    service = make_service_with_response(SimpleNamespace(content=""))

    with caplog.at_level(logging.INFO):
        assert service.generate_answer("Question?", "Context") == (
            "I don't have enough information in the provided documents."
        )
    assert "answer_origin=application_fallback" in caplog.text
    assert "reason=empty_or_non_string_content" in caplog.text


def test_generate_answer_falls_back_for_whitespace_only_content():
    service = make_service_with_response(SimpleNamespace(content=" \n\t "))

    assert service.generate_answer("Question?", "Context") == (
        "I don't have enough information in the provided documents."
    )


@pytest.mark.parametrize(
    "response",
    [
        SimpleNamespace(),
        SimpleNamespace(content=[{"type": "text", "text": "answer"}]),
    ],
    ids=["missing-content", "non-string-content"],
)
def test_generate_answer_falls_back_for_missing_or_non_string_content(response):
    service = make_service_with_response(response)

    assert service.generate_answer("Question?", "Context") == (
        "I don't have enough information in the provided documents."
    )


def test_model_generated_refusal_is_logged_as_model_content(caplog):
    refusal = "I don't have enough information in the provided documents."
    service = make_service_with_response(SimpleNamespace(content=refusal))

    with caplog.at_level(logging.INFO):
        answer = service.generate_answer("Question?", "Context")

    assert answer == refusal
    assert "answer_origin=model" in caplog.text
    assert "answer_origin=application_fallback" not in caplog.text


def test_empty_context_uses_fallback_without_invoking_model(caplog):
    service = make_service_with_response(SimpleNamespace(content="unused"))

    with caplog.at_level(logging.INFO):
        answer = service.generate_answer("Question?", "")

    assert answer == "I don't have enough information in the provided documents."
    assert service.llm.prompts == []
    assert "reason=no_retrieved_context" in caplog.text


def test_build_context_uses_filename_page_label_and_source_boundaries():
    service = object.__new__(RAGService)
    documents = [
        Document(
            page_content="First passage",
            metadata={
                "source": r"data\documents\user\first.pdf",
                "page": 0,
                "page_label": "i",
            },
        ),
        Document(
            page_content="Second passage",
            metadata={
                "source": "/data/documents/user/second.pdf",
                "page": 1,
            },
        ),
    ]

    assert service.build_context(documents) == (
        "[Source 1]\n"
        "Document: first.pdf\n"
        "Page: i\n"
        "Content:\n"
        "First passage\n\n"
        "[Source 2]\n"
        "Document: second.pdf\n"
        "Page: 2\n"
        "Content:\n"
        "Second passage"
    )


def test_build_context_handles_txt_and_missing_metadata():
    service = object.__new__(RAGService)
    documents = [
        Document(
            page_content="TXT passage",
            metadata={"source": r"data\notes.txt", "file_type": "txt"},
        ),
        Document(page_content="Unknown passage", metadata={}),
    ]

    context = service.build_context(documents)

    assert context == (
        "[Source 1]\n"
        "Document: notes.txt\n"
        "Content:\n"
        "TXT passage\n\n"
        "[Source 2]\n"
        "Document: Not provided\n"
        "Content:\n"
        "Unknown passage"
    )
    assert "Page:" not in context


def test_build_context_returns_empty_string_for_empty_retrieval():
    service = object.__new__(RAGService)

    assert service.build_context([]) == ""

def make_service_with_documents(documents):
    service = object.__new__(RAGService)
    service.retrieve = lambda question, user_id, document_id=None: documents
    service.generate_answer = lambda question, context: "Grounded answer."
    return service


def test_answer_sources_include_existing_pdf_page_metadata():
    document = Document(
        page_content="PDF source content",
        metadata={
            "source": "document.pdf",
            "file_type": "pdf",
            "page": 1,
            "page_label": "2",
        },
    )
    service = make_service_with_documents([document])

    result = service.answer_question("Question?", ALICE_ID)

    assert result["sources"] == [
        {
            "source": "document.pdf",
            "file_type": "pdf",
            "page": 1,
            "page_label": "2",
            "content": "PDF source content",
        }
    ]
    assert Source(**result["sources"][0]).model_dump() == result["sources"][0]


def test_answer_sources_use_null_pages_when_metadata_is_missing():
    document = Document(
        page_content="TXT source content",
        metadata={
            "source": "document.txt",
            "file_type": "txt",
        },
    )
    service = make_service_with_documents([document])

    result = service.answer_question("Question?", ALICE_ID)

    assert result["sources"] == [
        {
            "source": "document.txt",
            "file_type": "txt",
            "page": None,
            "page_label": None,
            "content": "TXT source content",
        }
    ]
    assert Source(**result["sources"][0]).model_dump() == result["sources"][0]


def test_selected_document_is_validated_before_retrieval_or_model_invocation():
    service = object.__new__(RAGService)
    service.retrieve = SimpleNamespace()
    service.llm = FakeLLM(SimpleNamespace(content="unused"))

    with patch(
        "rag_document_assistant.rag_service.completed_document_exists",
        return_value=False,
    ) as exists:
        with pytest.raises(DocumentNotFoundError):
            service.answer_question(
                "Question?",
                ALICE_ID,
                document_id=DOCUMENT_ID,
            )

    exists.assert_called_once_with(
        document_id=DOCUMENT_ID,
        user_id=ALICE_ID,
    )
    assert service.llm.prompts == []


def test_valid_selected_document_with_fewer_than_k_chunks_does_not_fallback():
    documents = [
        Document(
            page_content="Only selected evidence",
            metadata={"document_id": str(DOCUMENT_ID)},
        )
    ]
    service = make_service_with_documents(documents)

    with patch(
        "rag_document_assistant.rag_service.completed_document_exists",
        return_value=True,
    ):
        result = service.answer_question(
            "Question?",
            ALICE_ID,
            document_id=DOCUMENT_ID,
        )

    assert result["answer"] == "Grounded answer."
    assert len(result["sources"]) == 1
    assert result["sources"][0]["content"] == "Only selected evidence"


def test_ingest_assigns_document_identity_and_sequential_chunk_indices():
    document_id = UUID("7d220cd8-f684-4bb4-8ab7-bd2417231276")
    chunks = [
        Document(page_content="first", metadata={"source": "notes.txt"}),
        Document(page_content="second", metadata={"source": "notes.txt"}),
        Document(page_content="third", metadata={"source": "notes.txt"}),
    ]
    service = object.__new__(RAGService)
    service.embeddings = object()
    service.vectorstore = object()
    replacement_vectorstore = object()

    with patch(
        "rag_document_assistant.rag_service.load_document",
        return_value=[Document(page_content="loaded")],
    ), patch(
        "rag_document_assistant.rag_service.split_documents",
        return_value=chunks,
    ), patch(
        "rag_document_assistant.rag_service.create_document_record"
    ) as create_record, patch(
        "rag_document_assistant.rag_service.add_documents_to_vectorstore"
    ) as add_documents, patch(
        "rag_document_assistant.rag_service.load_vectorstore",
        return_value=replacement_vectorstore,
    ), patch(
        "rag_document_assistant.rag_service.mark_document_completed"
    ) as mark_completed, patch(
        "rag_document_assistant.rag_service.cleanup_failed_document"
    ) as cleanup:
        count = service.ingest_document(
            "notes.txt",
            user_id=ALICE_ID,
            document_id=document_id,
            filename="notes.txt",
        )

    assert count == 3
    assert [chunk.metadata["chunk_index"] for chunk in chunks] == [0, 1, 2]
    assert all(
        chunk.metadata["document_id"] == str(document_id) for chunk in chunks
    )
    assert all(chunk.metadata["user_id"] == str(ALICE_ID) for chunk in chunks)
    create_record.assert_called_once_with(
        document_id=document_id,
        user_id=ALICE_ID,
        filename="notes.txt",
        file_type="txt",
    )
    assert add_documents.call_args.kwargs["documents"] == chunks
    mark_completed.assert_called_once_with(
        document_id=document_id,
        user_id=ALICE_ID,
    )
    cleanup.assert_not_called()
    assert service.vectorstore is replacement_vectorstore


def test_ingest_failure_cleans_up_only_the_failed_document():
    document_id = UUID("7d220cd8-f684-4bb4-8ab7-bd2417231276")
    service = object.__new__(RAGService)
    service.embeddings = object()

    with patch(
        "rag_document_assistant.rag_service.load_document",
        return_value=[Document(page_content="loaded")],
    ), patch(
        "rag_document_assistant.rag_service.split_documents",
        return_value=[Document(page_content="chunk")],
    ), patch(
        "rag_document_assistant.rag_service.create_document_record"
    ), patch(
        "rag_document_assistant.rag_service.add_documents_to_vectorstore",
        side_effect=RuntimeError("insert failed"),
    ), patch(
        "rag_document_assistant.rag_service.mark_document_completed"
    ) as mark_completed, patch(
        "rag_document_assistant.rag_service.cleanup_failed_document"
    ) as cleanup:
        with pytest.raises(RuntimeError, match="insert failed"):
            service.ingest_document(
                "notes.txt",
                user_id=ALICE_ID,
                document_id=document_id,
                filename="notes.txt",
            )

    cleanup.assert_called_once_with(
        document_id=document_id,
        user_id=ALICE_ID,
    )
    mark_completed.assert_not_called()
