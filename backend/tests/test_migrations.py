from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from alembic import command
from app.core.config import settings


def test_complete_migration_chain_creates_expected_schema(tmp_path, monkeypatch):
    database_path = tmp_path / "complete-migration-test.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    engine = create_engine(database_url)
    monkeypatch.setattr(settings, "database_url", database_url)
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))

    command.upgrade(config, "0001_init")
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, email, password_hash) "
                "VALUES ('00000000000000000000000000000001', "
                "'migration@example.com', 'hash')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO scans "
                "(id, user_id, product_name, category, expiry_date, date_source) "
                "VALUES ('00000000000000000000000000000002', "
                "'00000000000000000000000000000001', 'Old Medicine', 'medicine', "
                "'2027-01-01', 'printed')"
            )
        )
    command.upgrade(config, "head")

    inspector = inspect(engine)
    assert {
        "users",
        "scans",
        "invoice_imports",
        "product_records",
        "revoked_access_tokens",
    }.issubset(inspector.get_table_names())
    normalized_name = next(
        column
        for column in inspector.get_columns("scans")
        if column["name"] == "normalized_name"
    )
    assert normalized_name["nullable"] is False
    assert "uq_invoice_import_user_fingerprint" in {
        constraint["name"]
        for constraint in inspector.get_unique_constraints("invoice_imports")
    }
    assert "uq_product_records_submission_index" in {
        constraint["name"]
        for constraint in inspector.get_unique_constraints("product_records")
    }
    assert "ck_scans_category" in {
        constraint["name"] for constraint in inspector.get_check_constraints("scans")
    }
    assert any(
        foreign_key["referred_table"] == "users"
        and foreign_key["options"].get("ondelete") == "CASCADE"
        for foreign_key in inspector.get_foreign_keys("invoice_imports")
    )
    assert {
        "idx_scans_user_expiry",
        "idx_scans_user_normalized_name",
        "idx_scans_user_name_batch_expiry",
    }.issubset({index["name"] for index in inspector.get_indexes("scans")})
    assert "ix_revoked_access_tokens_expires_at" in {
        index["name"] for index in inspector.get_indexes("revoked_access_tokens")
    }
    with engine.connect() as connection:
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
        normalized_name = connection.execute(
            text(
                "SELECT normalized_name FROM scans "
                "WHERE product_name = 'Old Medicine'"
            )
        ).scalar_one()
    assert revision == "0005_scan_normalized_name_not_null"
    revision_column = next(
        column
        for column in inspector.get_columns("alembic_version")
        if column["name"] == "version_num"
    )
    assert revision_column["type"].length == 64
    assert normalized_name == "old medicine"
    engine.dispose()


@pytest.mark.parametrize("table_exists", [False, True])
def test_revoked_access_tokens_migration_handles_existing_table(
    tmp_path,
    monkeypatch,
    table_exists,
):
    database_path = tmp_path / "migration-test.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    engine = create_engine(database_url)

    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE alembic_version "
                "(version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO alembic_version (version_num) "
                "VALUES ('0003_product_records')"
            )
        )
        connection.execute(
            text(
                "CREATE TABLE scans ("
                "product_name VARCHAR(200) NOT NULL, "
                "normalized_name VARCHAR(200))"
            )
        )
        if table_exists:
            connection.execute(
                text(
                    "CREATE TABLE revoked_access_tokens ("
                    "token_id VARCHAR(36) NOT NULL PRIMARY KEY, "
                    "expires_at BIGINT NOT NULL)"
                )
            )
            connection.execute(
                text(
                    "CREATE INDEX ix_revoked_access_tokens_expires_at "
                    "ON revoked_access_tokens (expires_at)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO revoked_access_tokens (token_id, expires_at) "
                    "VALUES ('preserved-token-id', 2000000000)"
                )
            )

    monkeypatch.setattr(settings, "database_url", database_url)
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    command.upgrade(config, "head")

    with engine.connect() as connection:
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
        token = connection.execute(
            text(
                "SELECT token_id, expires_at FROM revoked_access_tokens"
            )
        ).fetchall()

    assert revision == "0005_scan_normalized_name_not_null"
    assert token == (
        [("preserved-token-id", 2000000000)] if table_exists else []
    )
    assert "ix_revoked_access_tokens_expires_at" in {
        index["name"] for index in inspect(engine).get_indexes("revoked_access_tokens")
    }
    engine.dispose()
