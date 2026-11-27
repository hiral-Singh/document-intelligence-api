"""Persistent document records and upload cleanup utilities."""

from collections.abc import Mapping, Set
from uuid import UUID

import psycopg
from langchain_core.documents import Document

from rag_document_assistant.config import DATABASE_URL
from rag_document_assistant.database import connection_string


def create_document_record(
    document_id: UUID,
    user_id: UUID,
    filename: str,
    file_type: str,
) -> None:
    """Create a pending document record owned by the authenticated user."""
    with psycopg.connect(connection_string(DATABASE_URL)) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO documents (id, user_id, filename, file_type)
                VALUES (%s, %s, %s, %s)
                """,
                (document_id, user_id, filename, file_type),
            )


def mark_document_completed(document_id: UUID, user_id: UUID) -> None:
    """Expose a fully ingested document through the listing endpoint."""
    with psycopg.connect(connection_string(DATABASE_URL)) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE documents
                SET ingestion_status = 'completed'
                WHERE id = %s AND user_id = %s AND ingestion_status = 'pending'
                """,
                (document_id, user_id),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Pending document record was not found.")


def cleanup_failed_document(document_id: UUID, user_id: UUID) -> None:
    """Remove only rows created for a specific failed upload."""
    with psycopg.connect(connection_string(DATABASE_URL)) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM document_embeddings
                WHERE document_id = %s AND user_id = %s
                """,
                (document_id, str(user_id)),
            )
            cursor.execute(
                "DELETE FROM documents WHERE id = %s AND user_id = %s",
                (document_id, user_id),
            )


def list_completed_documents(user_id: UUID) -> list[dict]:
    """List successfully ingested documents belonging to one user."""
    with psycopg.connect(connection_string(DATABASE_URL)) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, filename, file_type, created_at
                FROM documents
                WHERE user_id = %s AND ingestion_status = 'completed'
                ORDER BY created_at DESC, id DESC
                """,
                (user_id,),
            )
            return [
                {
                    "document_id": document_id,
                    "filename": filename,
                    "file_type": file_type,
                    "created_at": created_at,
                }
                for document_id, filename, file_type, created_at in cursor.fetchall()
            ]


def completed_document_exists(document_id: UUID, user_id: UUID) -> bool:
    """Return whether a completed document belongs to the authenticated user."""
    with psycopg.connect(connection_string(DATABASE_URL)) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 1
                FROM documents
                WHERE id = %s
                  AND user_id = %s
                  AND ingestion_status = 'completed'
                """,
                (document_id, user_id),
            )
            return cursor.fetchone() is not None


def list_completed_document_ids(user_id: UUID) -> list[UUID]:
    """Return IDs eligible for all-documents retrieval for one user."""
    with psycopg.connect(connection_string(DATABASE_URL)) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id
                FROM documents
                WHERE user_id = %s AND ingestion_status = 'completed'
                """,
                (user_id,),
            )
            return [row[0] for row in cursor.fetchall()]


def fetch_document_chunks(
    user_id: UUID,
    requested_positions: Mapping[UUID, Set[int]],
) -> list[Document]:
    """Fetch completed, owned chunks at exact document positions in one query."""
    positions = sorted(
        (document_id, chunk_index)
        for document_id, chunk_indices in requested_positions.items()
        for chunk_index in chunk_indices
        if chunk_index >= 0
    )
    if not positions:
        return []

    document_ids = [position[0] for position in positions]
    chunk_indices = [position[1] for position in positions]

    with psycopg.connect(connection_string(DATABASE_URL)) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT embedding.content,
                       embedding.langchain_metadata,
                       embedding.user_id,
                       embedding.document_id,
                       embedding.chunk_index
                FROM document_embeddings AS embedding
                JOIN documents AS document
                  ON document.id = embedding.document_id
                 AND document.user_id_text = embedding.user_id
                JOIN UNNEST(%s::uuid[], %s::integer[])
                     AS requested(document_id, chunk_index)
                  ON requested.document_id = embedding.document_id
                 AND requested.chunk_index = embedding.chunk_index
                WHERE embedding.user_id = %s
                  AND document.user_id = %s
                  AND document.ingestion_status = 'completed'
                ORDER BY embedding.document_id, embedding.chunk_index
                """,
                (document_ids, chunk_indices, str(user_id), user_id),
            )
            rows = cursor.fetchall()

    chunks = []
    for content, stored_metadata, owner_id, document_id, chunk_index in rows:
        metadata = dict(stored_metadata or {})
        metadata.update(
            {
                "user_id": owner_id,
                "document_id": str(document_id),
                "chunk_index": chunk_index,
            }
        )
        chunks.append(Document(page_content=content, metadata=metadata))
    return chunks
