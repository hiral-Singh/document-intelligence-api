import logging
from pathlib import Path
from uuid import UUID

from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_groq import ChatGroq

from rag_document_assistant.chunking import split_documents
from rag_document_assistant.loaders import load_document
from rag_document_assistant.config import GROQ_API_KEY
from rag_document_assistant.embeddings import create_embeddings
from rag_document_assistant.vectorstore import (
    add_documents_to_vectorstore,
    document_already_indexed,
    load_vectorstore,
)


MODEL_NAME = "openai/gpt-oss-20b"
BROAD_QUESTION_PHRASES = (
    "list all",
    "identify all",
    "all the news stories",
    "stories discussed",
    "briefly describe each",
    "summarize the main",
    "main topics",
    "different examples",
    "overview",
    "entire document",
    "major points",
)

logger = logging.getLogger(__name__)


def _is_broad_question(question: str) -> bool:
    """Return whether a question asks for broad document coverage."""
    normalized_question = " ".join(question.lower().split())
    return any(
        phrase in normalized_question
        for phrase in BROAD_QUESTION_PHRASES
    )


class RAGService:
    """Application-level RAG service."""

    def __init__(self):
        print("Initializing RAG service...")

        print("Loading embedding model...")
        self.embeddings: HuggingFaceEmbeddings = create_embeddings()

        self._ensure_vectorstore()

        print("Loading PostgreSQL vector store...")
        self.vectorstore = load_vectorstore(
            embeddings=self.embeddings,
        )

        print("Loading Groq LLM...")
        self.llm = ChatGroq(
            api_key=GROQ_API_KEY,
            model=MODEL_NAME,
            temperature=0,
        )

        print("RAG service initialized.")

    def _ensure_vectorstore(self) -> None:
        """Ensure the PostgreSQL vector store table exists."""
        from rag_document_assistant.vectorstore import (
            create_engine,
            initialize_vectorstore_table,
        )

        print("Initializing PostgreSQL vector store...")
        engine = create_engine()
        initialize_vectorstore_table(engine)
        print("PostgreSQL vector store ready.")

    def retrieve(self, question: str, user_id: UUID) -> list[Document]:
        """Retrieve relevant documents."""
        k, fetch_k = (19, 19) if _is_broad_question(question) else (8, 19)

        return self.vectorstore.max_marginal_relevance_search(
            question,
            k=k,
            fetch_k=fetch_k,
            lambda_mult=0.5,
            filter={"user_id": str(user_id)},
        )

    def build_context(self, documents: list[Document]) -> str:
        """Build the context passed to the language model."""

        return "\n\n".join(
            document.page_content
            for document in documents
        )

    def build_prompt(
        self,
        question: str,
        context: str,
    ) -> str:
        """Build the prompt used for answer generation."""

        return f"""
    You are a helpful document question-answering assistant.

    Answer the user's question using ONLY the information
    provided in the context below.

    If the answer cannot be found in the context, say:
    "I don't have enough information in the provided documents."

    Context:
    ----------------
    {context}
    ----------------

    Question:
    {question}

    Answer:
    """

    def generate_answer(
        self,
        question: str,
        context: str,
    ) -> str:
        """Generate an answer using the LLM."""

        prompt = self.build_prompt(
            question=question,
            context=context,
        )

        response = self.llm.invoke(prompt)
        content = getattr(response, "content", None)
        response_metadata = getattr(response, "response_metadata", None) or {}
        additional_kwargs = getattr(response, "additional_kwargs", None) or {}
        token_usage = (
            getattr(response, "usage_metadata", None)
            or response_metadata.get("token_usage")
        )

        logger.info(
            "Groq response metadata: finish_reason=%s, token_usage=%s, "
            "has_separate_reasoning=%s",
            response_metadata.get("finish_reason"),
            token_usage,
            bool(additional_kwargs.get("reasoning_content")),
        )

        if not isinstance(content, str) or not content.strip():
            return "I don't have enough information in the provided documents."

        return content.strip()

    def ingest_document(
        self,
        file_path: str | Path,
        user_id: UUID,
    ) -> int:
        """Ingest a document and update the PostgreSQL vector store."""

        print(f"Ingesting document: {file_path}")

        source = str(file_path)

        if document_already_indexed(
            source=source,
            user_id=str(user_id),
        ):
            raise ValueError(
                f"Document is already indexed: {source}"
            )

        documents = load_document(file_path)

        print(f"Loaded {len(documents)} document page(s).")

        chunks = split_documents(documents)

        for chunk in chunks:
            chunk.metadata["user_id"] = str(user_id)

        if not chunks:
            raise ValueError(
                f"No chunks were created from document: {source}"
            )

        print(f"Created {len(chunks)} chunks.")

        add_documents_to_vectorstore(
            documents=chunks,
            embeddings=self.embeddings,
        )

        self.vectorstore = load_vectorstore(
            embeddings=self.embeddings,
        )

        print("Document added to vector store.")

        return len(chunks)

    def answer_question(self, question: str, user_id: UUID) -> dict:
        """Generate an answer using retrieved document context."""

        documents = self.retrieve(question=question, user_id=user_id)

        context = self.build_context(documents)

        answer = self.generate_answer(
            question=question,
            context=context,
        )

        sources = [
            {
                "source": document.metadata.get("source"),
                "file_type": document.metadata.get("file_type"),
                "page": document.metadata.get("page"),
                "page_label": document.metadata.get("page_label"),
                "content": document.page_content,
            }
            for document in documents
        ]

        return {
            "question": question,
            "answer": answer,
            "sources": sources,
        }