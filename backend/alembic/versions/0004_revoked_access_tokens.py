from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_revoked_access_tokens"
down_revision: str | None = "0003_product_records"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    table_name = "revoked_access_tokens"
    index_name = "ix_revoked_access_tokens_expires_at"
    inspector = sa.inspect(op.get_bind())

    if table_name not in inspector.get_table_names():
        op.create_table(
            table_name,
            sa.Column("token_id", sa.String(length=36), nullable=False),
            sa.Column("expires_at", sa.BigInteger(), nullable=False),
            sa.PrimaryKeyConstraint("token_id"),
        )
    else:
        columns = {
            column["name"]: column
            for column in inspector.get_columns(table_name)
        }
        primary_key = inspector.get_pk_constraint(table_name)
        if (
            set(columns) != {"token_id", "expires_at"}
            or any(columns[name]["nullable"] for name in columns)
            or primary_key["constrained_columns"] != ["token_id"]
        ):
            raise RuntimeError(
                "Existing revoked_access_tokens table does not match migration 0004"
            )

    indexes = {
        index["name"]: index
        for index in sa.inspect(op.get_bind()).get_indexes(table_name)
    }
    if index_name in indexes:
        if indexes[index_name]["column_names"] != ["expires_at"]:
            raise RuntimeError(
                "Existing revoked_access_tokens expiry index does not match migration 0004"
            )
    else:
        op.create_index(index_name, table_name, ["expires_at"])


def downgrade() -> None:
    op.drop_index(
        "ix_revoked_access_tokens_expires_at",
        table_name="revoked_access_tokens",
    )
    op.drop_table("revoked_access_tokens")
