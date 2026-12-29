from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_scan_normalized_name_not_null"
down_revision: str | None = "0004_revoked_access_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE scans SET normalized_name = LOWER(TRIM(product_name)) "
            "WHERE normalized_name IS NULL"
        )
    )
    with op.batch_alter_table("scans") as batch_op:
        batch_op.alter_column(
            "normalized_name",
            existing_type=sa.String(length=200),
            nullable=False,
        )
    with op.batch_alter_table("alembic_version") as batch_op:
        batch_op.alter_column(
            "version_num",
            existing_type=sa.String(length=32),
            type_=sa.String(length=64),
            existing_nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("scans") as batch_op:
        batch_op.alter_column(
            "normalized_name",
            existing_type=sa.String(length=200),
            nullable=True,
        )
    with op.batch_alter_table("alembic_version") as batch_op:
        batch_op.alter_column(
            "version_num",
            existing_type=sa.String(length=64),
            type_=sa.String(length=32),
            existing_nullable=False,
        )
