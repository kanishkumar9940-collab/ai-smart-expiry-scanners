from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_product_records"
down_revision: str | None = "0002_medicine_import"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if "product_records" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "product_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("submission_id", sa.Uuid(), nullable=False),
        sa.Column("product_index", sa.Integer(), nullable=False),
        sa.Column("product_name", sa.String(length=200), nullable=False),
        sa.Column("brand", sa.String(length=120), nullable=True),
        sa.Column("category", sa.String(length=20), nullable=True),
        sa.Column("mfg_date", sa.Date(), nullable=True),
        sa.Column("packing_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("best_before_date", sa.Date(), nullable=True),
        sa.Column("best_before_duration", sa.String(length=120), nullable=True),
        sa.Column("batch_number", sa.String(length=100), nullable=True),
        sa.Column("mrp", sa.Numeric(10, 2), nullable=True),
        sa.Column("quantity", sa.String(length=100), nullable=True),
        sa.Column("ingredients", sa.Text(), nullable=True),
        sa.Column("other_information", sa.Text(), nullable=True),
        sa.Column("detected_label", sa.String(length=200), nullable=True),
        sa.Column("detection_confidence", sa.Float(), nullable=True),
        sa.Column("ocr_confidence", sa.Float(), nullable=True),
        sa.Column("ocr_text", sa.Text(), nullable=True),
        sa.Column("expiry_status", sa.String(length=20), nullable=False),
        sa.Column("image_reference", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IS NULL OR category IN ('food','medicine','cosmetic','other')",
            name="ck_product_records_category",
        ),
        sa.CheckConstraint(
            "expiry_status IN ('EXPIRED','EXPIRING_SOON','VALID','UNKNOWN')",
            name="ck_product_records_expiry_status",
        ),
        sa.CheckConstraint(
            "mfg_date IS NULL OR expiry_date IS NULL OR expiry_date >= mfg_date",
            name="ck_product_records_mfg_dates",
        ),
        sa.CheckConstraint(
            "packing_date IS NULL OR expiry_date IS NULL OR expiry_date >= packing_date",
            name="ck_product_records_packing_dates",
        ),
        sa.CheckConstraint(
            "mfg_date IS NULL OR best_before_date IS NULL OR best_before_date >= mfg_date",
            name="ck_product_records_mfg_best_before",
        ),
        sa.CheckConstraint(
            "packing_date IS NULL OR best_before_date IS NULL OR best_before_date >= packing_date",
            name="ck_product_records_packing_best_before",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "submission_id",
            "product_index",
            name="uq_product_records_submission_index",
        ),
    )
    op.create_index(
        "idx_product_records_user_created",
        "product_records",
        ["user_id", "created_at"],
    )
    op.create_index(
        "idx_product_records_user_expiry",
        "product_records",
        ["user_id", "expiry_date"],
    )
    op.create_index("ix_product_records_user_id", "product_records", ["user_id"])


def downgrade() -> None:
    if "product_records" not in sa.inspect(op.get_bind()).get_table_names():
        return
    op.drop_index("ix_product_records_user_id", table_name="product_records")
    op.drop_index("idx_product_records_user_expiry", table_name="product_records")
    op.drop_index("idx_product_records_user_created", table_name="product_records")
    op.drop_table("product_records")
