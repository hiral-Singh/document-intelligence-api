from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_postgres import PGEngine, PGVectorStore
from langchain_postgres.v2.indexes import DistanceStrategy

from rag_document_assistant.config import DATABASE_URL
from rag_document_assistant.database import migrate_database, validate_database_schema

TABLE_NAME = "document_embeddings"
VECTOR_SIZE = 384


def create_engine() -> PGEngine:
    """Create a PostgreSQL engine for the vector store."""
    return PGEngine.from_connection_string(DATABASE_URL)


def initialize_vectorstore_table(
    engine: PGEngine,
) -> None:
    """Apply migrations and verify the table expected by PGVectorStore."""
    # Keep the engine argument for compatibility with existing callers.
    _ = engine
    migrate_database(DATABASE_URL)
    validate_database_schema(DATABASE_URL)


def load_vectorstore(
    embeddings: Embeddings,
) -> PGVectorStore:
    """Load the PostgreSQL-backed vector store."""
    engine = create_engine()

    initialize_vectorstore_table(engine)

    return PGVectorStore.create_sync(
        engine=engine,
        embedding_service=embeddings,
        table_name=TABLE_NAME,
        distance_strategy=DistanceStrategy.COSINE_DISTANCE,
        metadata_columns=["user_id", "document_id", "chunk_index"],
        k=8,
    )


def add_documents_to_vectorstore(
    documents: list[Document],
    embeddings: Embeddings,
) -> PGVectorStore:
    """Add document chunks to the PostgreSQL vector store."""
    vectorstore = load_vectorstore(embeddings)

    vectorstore.add_documents(documents)

    return vectorstore


def document_already_indexed(source: str, user_id: str) -> bool:
    import psycopg

    conninfo = DATABASE_URL.replace("postgresql+psycopg://", "postgresql://", 1)

    with psycopg.connect(conninfo) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT 1
                FROM {TABLE_NAME}
                WHERE langchain_metadata->>'source' = %s
                  AND user_id = %s
                LIMIT 1
                """,
                (source, user_id),
            )
            return cursor.fetchone() is not None
