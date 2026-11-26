import logging
from types import SimpleNamespace
from uuid import UUID

import pytest

from langchain_core.documents import Document

from rag_document_assistant.rag_service import RAGService
from rag_document_assistant.schemas import Source


ALICE_ID = UUID("805a0620-5d66-4477-8501-d235745d806c")


class FakeVectorStore:
    def __init__(self):
        self.calls = []

    def max_marginal_relevance_search(
        self,
        question,
        k,
        fetch_k,
        lambda_mult,
        filter,
    ):
        self.calls.append(
            {
                "question": question,
                "k": k,
                "fetch_k": fetch_k,
                "lambda_mult": lambda_mult,
                "filter": filter,
            }
        )
        return []


def test_focused_question_uses_default_mmr_parameters_and_user_filter():
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore()

    documents = service.retrieve(
        question="What was the Cockroach Janta Party protesting about?",
        user_id=ALICE_ID,
    )

    assert documents == []
    assert service.vectorstore.calls == [
        {
            "question": "What was the Cockroach Janta Party protesting about?",
            "k": 8,
            "fetch_k": 19,
            "lambda_mult": 0.5,
            "filter": {"user_id": str(ALICE_ID)},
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
def test_broad_question_uses_expanded_mmr_parameters_and_user_filter(question):
    service = object.__new__(RAGService)
    service.vectorstore = FakeVectorStore()

    documents = service.retrieve(question=question, user_id=ALICE_ID)

    assert documents == []
    assert service.vectorstore.calls == [
        {
            "question": question,
            "k": 19,
            "fetch_k": 19,
            "lambda_mult": 0.5,
            "filter": {"user_id": str(ALICE_ID)},
        }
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


def test_generate_answer_falls_back_for_empty_content():
    service = make_service_with_response(SimpleNamespace(content=""))

    assert service.generate_answer("Question?", "Context") == (
        "I don't have enough information in the provided documents."
    )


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

def make_service_with_documents(documents):
    service = object.__new__(RAGService)
    service.retrieve = lambda question, user_id: documents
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