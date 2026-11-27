import unittest
from unittest.mock import patch

from rag_document_assistant.database import (
    EXPECTED_INDEXES,
    EXPECTED_PRIMARY_KEYS,
    EXPECTED_TABLE_COLUMNS,
    Migration,
    _validate_columns,
    _validate_user_id_enforcement,
    apply_migrations,
    connection_string,
    load_migrations,
    migrate_database,
    normalize_email,
)


class FakeCursor:
    def __init__(self, applied=None):
        self.applied = dict(applied or {})
        self.executed = []
        self._last_query = ""

    def execute(self, query, params=None, *, prepare=None):
        normalized_query = " ".join(query.split())
        self.executed.append((normalized_query, params, prepare))
        self._last_query = normalized_query
        if normalized_query.startswith("INSERT INTO schema_migrations"):
            self.applied[params[0]] = params[1]

    def fetchall(self):
        if self._last_query == "SELECT version, checksum FROM schema_migrations":
            return list(self.applied.items())
        return []


class SchemaCursor:
    def __init__(self, rows):
        self.rows = rows
        self.executed = []

    def execute(self, query, params=None, *, prepare=None):
        self.executed.append((query, params))

    def fetchall(self):
        return self.rows


class MigrationDefinitionTests(unittest.TestCase):
    def test_initial_migration_defines_required_schema(self):
        migration = load_migrations()[0]
        sql = migration.sql.lower()

        self.assertEqual(migration.version, "001_initial_schema.sql")
        self.assertIn("create extension if not exists vector", sql)
        self.assertIn("create table if not exists users", sql)
        self.assertIn("created_at timestamptz", sql)
        self.assertIn("users_email_normalized_uidx", sql)
        self.assertIn("create table if not exists document_embeddings", sql)
        self.assertIn("embedding vector(384) not null", sql)
        self.assertIn("user_id text not null", sql)
        self.assertIn("langchain_id uuid primary key", sql)
        self.assertIn("vector_cosine_ops", sql)
        self.assertNotIn("drop table", sql)
        self.assertNotIn("truncate", sql)

    def test_schema_contract_matches_langchain_postgres(self):
        vector_columns = EXPECTED_TABLE_COLUMNS["document_embeddings"]

        self.assertEqual(vector_columns["langchain_id"], ("uuid", True))
        self.assertEqual(vector_columns["content"], ("text", True))
        self.assertEqual(vector_columns["embedding"], ("vector(384)", True))
        self.assertEqual(vector_columns["user_id"][0], "text")
        self.assertEqual(vector_columns["document_id"], ("uuid", False))
        self.assertEqual(vector_columns["chunk_index"], ("integer", False))
        self.assertEqual(EXPECTED_PRIMARY_KEYS["document_embeddings"], "langchain_id")
        self.assertIn("document_embeddings_embedding_hnsw_idx", EXPECTED_INDEXES)

    def test_document_management_migration_is_additive_and_owner_scoped(self):
        migration = load_migrations()[1]
        sql = migration.sql.lower()

        self.assertEqual(migration.version, "002_document_management.sql")
        self.assertIn("create table documents", sql)
        self.assertIn("user_id uuid not null references users", sql)
        self.assertIn("document_id uuid", sql)
        self.assertIn("chunk_index integer", sql)
        self.assertIn("foreign key (document_id, user_id)", sql)
        self.assertIn("unique (id, user_id_text)", sql)
        self.assertIn("unique index document_embeddings_document_chunk_uidx", sql)
        self.assertIn("where document_id is not null", sql)
        self.assertNotIn("drop table", sql)
        self.assertNotIn("truncate", sql)
        self.assertNotIn("update document_embeddings", sql)

    def test_migration_files_are_version_ordered_and_have_checksums(self):
        migrations = load_migrations()

        self.assertEqual(
            [migration.version for migration in migrations],
            sorted(migration.version for migration in migrations),
        )
        self.assertTrue(all(len(migration.checksum) == 64 for migration in migrations))


class SchemaValidationTests(unittest.TestCase):
    def test_column_validation_reports_incompatible_vector_dimension(self):
        cursor = SchemaCursor(
            [
                ("langchain_id", "uuid", True),
                ("content", "text", True),
                ("embedding", "vector(768)", True),
                ("user_id", "text", False),
                ("document_id", "uuid", False),
                ("chunk_index", "integer", False),
                ("langchain_metadata", "json", False),
            ]
        )

        problems = _validate_columns(
            cursor,
            "document_embeddings",
            EXPECTED_TABLE_COLUMNS["document_embeddings"],
        )

        self.assertEqual(
            problems,
            [
                "document_embeddings.embedding: expected vector(384), "
                "found vector(768)"
            ],
        )


    def test_fresh_schema_requires_physical_user_id_not_null(self):
        cursor = SchemaCursor([(True, False)])
        self.assertEqual(_validate_user_id_enforcement(cursor), [])

    def test_upgraded_schema_accepts_legacy_safe_user_id_constraint(self):
        cursor = SchemaCursor([(False, True)])
        self.assertEqual(_validate_user_id_enforcement(cursor), [])

    def test_unprotected_nullable_user_id_is_rejected(self):
        cursor = SchemaCursor([(False, False)])
        self.assertIn(
            "new rows are not protected",
            _validate_user_id_enforcement(cursor)[0],
        )

class MigrationRunnerTests(unittest.TestCase):
    def test_migrations_are_idempotent_when_checksum_matches(self):
        migration = Migration("001.sql", "SELECT 1", "checksum")
        cursor = FakeCursor(applied={migration.version: migration.checksum})

        self.assertEqual(apply_migrations(cursor, [migration]), [])
        self.assertFalse(any(query == migration.sql for query, _, _ in cursor.executed))

    def test_changed_applied_migration_is_rejected(self):
        migration = Migration("001.sql", "SELECT 1", "checksum")
        cursor = FakeCursor(applied={migration.version: "different"})

        with self.assertRaisesRegex(RuntimeError, "modified after it was applied"):
            apply_migrations(cursor, [migration])

    def test_pending_migration_is_executed_and_recorded(self):
        migration = Migration("001.sql", "SELECT 1", "checksum")
        cursor = FakeCursor()

        self.assertEqual(apply_migrations(cursor, [migration]), [migration.version])
        self.assertIn((migration.sql, None, False), cursor.executed)
        self.assertEqual(cursor.applied[migration.version], migration.checksum)

    def test_multistatement_migration_uses_simple_query_protocol(self):
        sql = """\ufeffCREATE TABLE example (id integer);
DO $$
BEGIN
    PERFORM 1;
    PERFORM 2;
END
$$;
CREATE INDEX example_id_idx ON example (id);
"""
        migration = Migration("001.sql", sql, "checksum")
        cursor = FakeCursor()

        self.assertEqual(apply_migrations(cursor, [migration]), ["001.sql"])

        executed_sql = sql.removeprefix("\ufeff")
        self.assertIn((" ".join(executed_sql.split()), None, False), cursor.executed)
        self.assertEqual(
            sum(1 for query, _, prepare in cursor.executed if query == " ".join(executed_sql.split()) and prepare is False),
            1,
        )
    def test_runner_takes_a_transaction_advisory_lock(self):
        migration = Migration("001.sql", "SELECT 1", "checksum")
        cursor = FakeCursor()

        apply_migrations(cursor, [migration])

        self.assertTrue(
            any(
                query == "SELECT pg_advisory_xact_lock(%s)"
                for query, _, _ in cursor.executed
            )
        )


class DatabaseUtilityTests(unittest.TestCase):
    def test_connection_string_conversion(self):
        result = connection_string(
            "postgresql+psycopg://user:password@postgres:5432/database"
        )

        self.assertEqual(
            result,
            "postgresql://user:password@postgres:5432/database",
        )

    def test_email_normalization(self):
        self.assertEqual(
            normalize_email("  User.Name@Example.COM "),
            "user.name@example.com",
        )

class LegacyDataMigrationTests(unittest.TestCase):
    def setUp(self):
        self.sql = load_migrations()[0].sql.lower()

    def test_legacy_rows_with_null_user_id_are_preserved(self):
        self.assertIn("check (user_id is not null) not valid", self.sql)
        self.assertIn("where user_id is null", self.sql)
        self.assertNotIn("set user_id = 'legacy'", self.sql)
        self.assertNotIn("coalesce(langchain_metadata->>'user_id'", self.sql)

    def test_new_vector_inserts_require_user_id(self):
        self.assertIn("user_id text not null", self.sql)
        self.assertIn("document_embeddings_user_id_required", self.sql)
        self.assertIn("check (user_id is not null) not valid", self.sql)

    def test_mixed_case_legacy_emails_are_normalized_in_place(self):
        self.assertIn("update users", self.sql)
        self.assertIn("set email = lower(btrim(email))", self.sql)
        self.assertIn("validate constraint users_email_normalized_check", self.sql)

    def test_duplicate_normalized_legacy_emails_fail_actionably(self):
        self.assertIn("having count(*) > 1", self.sql)
        self.assertIn("cannot normalize legacy user emails", self.sql)
        self.assertIn("no users were deleted or merged", self.sql)
        self.assertNotIn("delete from users", self.sql)

    def test_user_scoped_retrieval_excludes_unowned_rows(self):
        vectorstore_source = (
            __import__("pathlib").Path(__file__).parents[1]
            / "src"
            / "rag_document_assistant"
            / "vectorstore.py"
        ).read_text(encoding="utf-8")
        self.assertIn("AND user_id = %s", vectorstore_source)
        self.assertNotIn("user_id IS NULL OR", vectorstore_source)


class TransactionBehaviorTests(unittest.TestCase):
    class FakeConnection:
        def __init__(self):
            self.cursor_instance = FakeCursor()
            self.committed = False
            self.rolled_back = False

        def __enter__(self):
            self._applied_before_transaction = dict(self.cursor_instance.applied)
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            self.committed = exc_type is None
            self.rolled_back = exc_type is not None
            if self.rolled_back:
                self.cursor_instance.applied = self._applied_before_transaction
            return False

        def cursor(self):
            connection = self

            class CursorContext:
                def __enter__(self):
                    return connection.cursor_instance

                def __exit__(self, exc_type, exc_value, traceback):
                    return False

            return CursorContext()

    def test_schema_validation_failure_rolls_back_migration_record(self):
        connection = self.FakeConnection()
        migration = Migration("001.sql", "SELECT 1", "checksum")

        with patch(
            "rag_document_assistant.database.load_migrations",
            return_value=[migration],
        ), patch(
            "rag_document_assistant.database._collect_schema_problems",
            return_value=["invalid schema"],
        ):
            with self.assertRaisesRegex(RuntimeError, "invalid schema"):
                migrate_database(
                    "postgresql://example",
                    connect=lambda _: connection,
                )

        self.assertTrue(connection.rolled_back)
        self.assertFalse(connection.committed)
        self.assertNotIn(migration.version, connection.cursor_instance.applied)

    def test_repeat_migration_execution_does_not_reapply_sql(self):
        migration = Migration("001.sql", "SELECT 1", "checksum")
        cursor = FakeCursor()

        self.assertEqual(apply_migrations(cursor, [migration]), ["001.sql"])
        first_execution_count = cursor.executed.count((migration.sql, None, False))
        self.assertEqual(apply_migrations(cursor, [migration]), [])
        self.assertEqual(
            cursor.executed.count((migration.sql, None, False)),
            first_execution_count,
        )

    def test_advisory_lock_precedes_migration_table_initialization(self):
        cursor = FakeCursor()
        apply_migrations(cursor, [])

        self.assertEqual(
            cursor.executed[0][0],
            "SELECT pg_advisory_xact_lock(%s)",
        )

if __name__ == "__main__":
    unittest.main()
