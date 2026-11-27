"""Versioned PostgreSQL schema migrations and validation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from importlib import resources
from typing import Callable, Protocol


MIGRATIONS_PACKAGE = "rag_document_assistant.migrations"
MIGRATION_LOCK_ID = 724_190_384

EXPECTED_TABLE_COLUMNS = {
    "users": {
        "id": ("uuid", True),
        "email": ("text", True),
        "password_hash": ("text", True),
        "created_at": ("timestamp with time zone", True),
    },
    "documents": {
        "id": ("uuid", True),
        "user_id": ("uuid", True),
        "user_id_text": ("text", None),
        "filename": ("text", True),
        "file_type": ("text", True),
        "ingestion_status": ("text", True),
        "created_at": ("timestamp with time zone", True),
    },
    "document_embeddings": {
        "langchain_id": ("uuid", True),
        "content": ("text", True),
        "embedding": ("vector(384)", True),
        "user_id": ("text", None),
        "document_id": ("uuid", False),
        "chunk_index": ("integer", False),
        "langchain_metadata": (("json", "jsonb"), None),
    },
}

EXPECTED_PRIMARY_KEYS = {
    "users": "id",
    "documents": "id",
    "document_embeddings": "langchain_id",
}

EXPECTED_INDEXES = {
    "users_email_normalized_uidx",
    "documents_user_created_idx",
    "document_embeddings_user_id_idx",
    "document_embeddings_user_source_idx",
    "document_embeddings_document_chunk_uidx",
    "document_embeddings_user_document_idx",
    "document_embeddings_embedding_hnsw_idx",
}
USER_ID_REQUIRED_CONSTRAINT = "document_embeddings_user_id_required"



class Cursor(Protocol):
    def execute(self, query: str, params=None, *, prepare: bool | None = None): ...

    def fetchall(self) -> list[tuple]: ...


@dataclass(frozen=True)
class Migration:
    version: str
    sql: str
    checksum: str


def normalize_email(email: str) -> str:
    """Return the canonical email representation enforced by the database."""
    return email.strip().lower()


def connection_string(database_url: str) -> str:
    """Convert the application's SQLAlchemy URL to a psycopg URL."""
    return database_url.replace(
        "postgresql+psycopg://",
        "postgresql://",
        1,
    )


def load_migrations() -> list[Migration]:
    """Load ordered, immutable SQL migrations bundled with the package."""
    migration_root = resources.files(MIGRATIONS_PACKAGE)
    migrations = []

    for migration_file in sorted(migration_root.iterdir(), key=lambda path: path.name):
        if not migration_file.name.endswith(".sql"):
            continue

        sql = migration_file.read_text(encoding="utf-8")
        migrations.append(
            Migration(
                version=migration_file.name,
                sql=sql,
                checksum=hashlib.sha256(sql.encode("utf-8")).hexdigest(),
            )
        )

    if not migrations:
        raise RuntimeError("No database migrations were found.")

    return migrations


def _ensure_migration_table(cursor: Cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            checksum TEXT NOT NULL,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def _applied_migrations(cursor: Cursor) -> dict[str, str]:
    cursor.execute("SELECT version, checksum FROM schema_migrations")
    return dict(cursor.fetchall())


def _execute_migration_sql(cursor: Cursor, sql: str) -> None:
    """Execute a complete SQL migration using Psycopg's simple-query protocol."""
    cursor.execute(sql.removeprefix("\ufeff"), prepare=False)


def apply_migrations(cursor: Cursor, migrations: list[Migration]) -> list[str]:
    """Apply pending migrations through an existing transaction cursor."""
    cursor.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_ID,))
    _ensure_migration_table(cursor)
    applied = _applied_migrations(cursor)
    newly_applied = []

    for migration in migrations:
        recorded_checksum = applied.get(migration.version)
        if recorded_checksum is not None:
            if recorded_checksum != migration.checksum:
                raise RuntimeError(
                    f"Migration {migration.version} was modified after it was applied."
                )
            continue

        _execute_migration_sql(cursor, migration.sql)
        cursor.execute(
            "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s)",
            (migration.version, migration.checksum),
        )
        newly_applied.append(migration.version)

    return newly_applied


def migrate_database(
    database_url: str | None = None,
    connect: Callable | None = None,
) -> list[str]:
    """Apply all pending migrations atomically and return their versions."""
    if database_url is None:
        from rag_document_assistant.config import DATABASE_URL

        database_url = DATABASE_URL

    if connect is None:
        import psycopg

        connect = psycopg.connect

    with connect(connection_string(database_url)) as connection:
        with connection.cursor() as cursor:
            applied = apply_migrations(cursor, load_migrations())
            problems = _collect_schema_problems(cursor)
            if problems:
                raise RuntimeError(
                    "Database schema is incompatible: " + "; ".join(problems)
                )
            return applied


def _validate_columns(cursor: Cursor, table_name: str, expected: dict) -> list[str]:
    cursor.execute(
        """
        SELECT attribute.attname,
               format_type(attribute.atttypid, attribute.atttypmod),
               attribute.attnotnull
        FROM pg_attribute AS attribute
        JOIN pg_class AS relation
          ON relation.oid = attribute.attrelid
        JOIN pg_namespace AS namespace
          ON namespace.oid = relation.relnamespace
        WHERE namespace.nspname = 'public'
          AND relation.relname = %s
          AND attribute.attnum > 0
          AND NOT attribute.attisdropped
        """,
        (table_name,),
    )
    actual = {name: (data_type, not_null) for name, data_type, not_null in cursor.fetchall()}
    problems = []

    for column, (expected_type, expected_not_null) in expected.items():
        actual_definition = actual.get(column)
        accepted_types = (
            expected_type if isinstance(expected_type, tuple) else (expected_type,)
        )
        if actual_definition is None:
            problems.append(f"{table_name}.{column}: column is missing")
            continue

        actual_type, actual_not_null = actual_definition
        if actual_type not in accepted_types:
            problems.append(
                f"{table_name}.{column}: expected {' or '.join(accepted_types)}, "
                f"found {actual_type}"
            )
        if expected_not_null is not None and actual_not_null != expected_not_null:
            problems.append(
                f"{table_name}.{column}: expected not_null={expected_not_null}, "
                f"found {actual_not_null}"
            )

    return problems


def _validate_user_id_enforcement(cursor: Cursor) -> list[str]:
    """Accept fresh NOT NULL or the legacy-safe constraint for new rows."""
    cursor.execute(
        """
        SELECT attribute.attnotnull,
               EXISTS (
                   SELECT 1
                   FROM pg_constraint AS constraint_definition
                   WHERE constraint_definition.conrelid = relation.oid
                     AND constraint_definition.conname = %s
                     AND constraint_definition.contype = 'c'
               )
        FROM pg_attribute AS attribute
        JOIN pg_class AS relation
          ON relation.oid = attribute.attrelid
        JOIN pg_namespace AS namespace
          ON namespace.oid = relation.relnamespace
        WHERE namespace.nspname = 'public'
          AND relation.relname = 'document_embeddings'
          AND attribute.attname = 'user_id'
          AND attribute.attnum > 0
          AND NOT attribute.attisdropped
        """,
        (USER_ID_REQUIRED_CONSTRAINT,),
    )
    ownership_rows = cursor.fetchall()
    if ownership_rows and (ownership_rows[0][0] or ownership_rows[0][1]):
        return []
    return [
        "document_embeddings.user_id: new rows are not protected by "
        "NOT NULL or the legacy-safe ownership constraint"
    ]

def _collect_schema_problems(cursor: Cursor) -> list[str]:
    """Return schema problems, including legacy-safe ownership enforcement."""
    problems = []
    for table_name, expected in EXPECTED_TABLE_COLUMNS.items():
        problems.extend(_validate_columns(cursor, table_name, expected))

    for table_name, expected_column in EXPECTED_PRIMARY_KEYS.items():
        cursor.execute(
            """
            SELECT attribute.attname
            FROM pg_index AS index_definition
            JOIN pg_class AS relation
              ON relation.oid = index_definition.indrelid
            JOIN pg_namespace AS namespace
              ON namespace.oid = relation.relnamespace
            JOIN pg_attribute AS attribute
              ON attribute.attrelid = relation.oid
             AND attribute.attnum = ANY(index_definition.indkey)
            WHERE namespace.nspname = 'public'
              AND relation.relname = %s
              AND index_definition.indisprimary
            """,
            (table_name,),
        )
        primary_key_columns = {row[0] for row in cursor.fetchall()}
        if primary_key_columns != {expected_column}:
            problems.append(
                f"{table_name}: expected primary key ({expected_column}), "
                f"found {sorted(primary_key_columns)}"
            )

    cursor.execute(
        """
        SELECT indexname
        FROM pg_indexes
        WHERE schemaname = 'public'
        """
    )
    actual_indexes = {row[0] for row in cursor.fetchall()}
    for index_name in sorted(EXPECTED_INDEXES - actual_indexes):
        problems.append(f"required index is missing: {index_name}")

    problems.extend(_validate_user_id_enforcement(cursor))

    return problems


def validate_database_schema(database_url: str | None = None) -> None:
    """Fail clearly if a pre-existing database is incompatible with the app."""
    if database_url is None:
        from rag_document_assistant.config import DATABASE_URL

        database_url = DATABASE_URL

    import psycopg

    with psycopg.connect(connection_string(database_url)) as connection:
        with connection.cursor() as cursor:
            problems = _collect_schema_problems(cursor)

    if problems:
        raise RuntimeError("Database schema is incompatible: " + "; ".join(problems))

def main() -> None:
    """Apply migrations and validate the resulting database schema."""
    applied = migrate_database()
    validate_database_schema()
    if applied:
        print("Applied migrations: " + ", ".join(applied))
    else:
        print("Database schema is already up to date.")


if __name__ == "__main__":
    main()
