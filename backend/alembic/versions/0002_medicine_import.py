from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_medicine_import"
down_revision: str | None = "0001_init"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("scans")}

    if "normalized_name" not in columns:
        op.add_column(
            "scans",
            sa.Column("normalized_name", sa.String(length=200), nullable=True),
        )
    if "batch_number" not in columns:
        op.add_column(
            "scans",
            sa.Column("batch_number", sa.String(length=100), nullable=True),
        )
    if "quantity" not in columns:
        op.add_column("scans", sa.Column("quantity", sa.Integer(), nullable=True))
    if "invoice_fingerprint" not in columns:
        op.add_column(
            "scans",
            sa.Column("invoice_fingerprint", sa.String(length=64), nullable=True),
        )
    if "source_row_index" not in columns:
        op.add_column(
            "scans",
            sa.Column("source_row_index", sa.Integer(), nullable=True),
        )
    if "updated_at" not in columns:
        op.add_column(
            "scans",
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )

    op.execute(
        sa.text(
            "UPDATE scans SET normalized_name = LOWER(TRIM(product_name)), "
            "updated_at = created_at"
        )
    )
    indexes = {index["name"] for index in inspector.get_indexes("scans")}
    if "idx_scans_user_normalized_name" not in indexes:
        op.create_index(
            "idx_scans_user_normalized_name",
            "scans",
            ["user_id", "normalized_name"],
            unique=False,
        )
    if "idx_scans_user_name_batch_expiry" not in indexes:
        op.create_index(
            "idx_scans_user_name_batch_expiry",
            "scans",
            ["user_id", "normalized_name", "batch_number", "expiry_date"],
            unique=False,
        )

    if "invoice_imports" not in inspector.get_table_names():
        op.create_table(
            "invoice_imports",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("fingerprint", sa.String(length=64), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("inserted_count", sa.Integer(), nullable=False),
            sa.Column("updated_count", sa.Integer(), nullable=False),
            sa.Column("unchanged_count", sa.Integer(), nullable=False),
            sa.Column("rejected_count", sa.Integer(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "user_id",
                "fingerprint",
                name="uq_invoice_import_user_fingerprint",
            ),
        )


def downgrade() -> None:
    op.drop_table("invoice_imports")
    op.drop_index("idx_scans_user_name_batch_expiry", table_name="scans")
    op.drop_index("idx_scans_user_normalized_name", table_name="scans")
    op.drop_column("scans", "updated_at")
    op.drop_column("scans", "source_row_index")
    op.drop_column("scans", "invoice_fingerprint")
    op.drop_column("scans", "quantity")
    op.drop_column("scans", "batch_number")
    op.drop_column("scans", "normalized_name")
