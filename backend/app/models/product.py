from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    UUID as SQLUUID,
)
from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ProductRecord(Base):
    __tablename__ = "product_records"
    __table_args__ = (
        CheckConstraint(
            "category IS NULL OR category IN ('food','medicine','cosmetic','other')",
            name="ck_product_records_category",
        ),
        CheckConstraint(
            "expiry_status IN ('EXPIRED','EXPIRING_SOON','VALID','UNKNOWN')",
            name="ck_product_records_expiry_status",
        ),
        CheckConstraint(
            "mfg_date IS NULL OR expiry_date IS NULL OR expiry_date >= mfg_date",
            name="ck_product_records_mfg_dates",
        ),
        CheckConstraint(
            "packing_date IS NULL OR expiry_date IS NULL OR expiry_date >= packing_date",
            name="ck_product_records_packing_dates",
        ),
        CheckConstraint(
            "mfg_date IS NULL OR best_before_date IS NULL OR best_before_date >= mfg_date",
            name="ck_product_records_mfg_best_before",
        ),
        CheckConstraint(
            "packing_date IS NULL OR best_before_date IS NULL OR best_before_date >= packing_date",
            name="ck_product_records_packing_best_before",
        ),
        UniqueConstraint(
            "user_id",
            "submission_id",
            "product_index",
            name="uq_product_records_submission_index",
        ),
        Index("idx_product_records_user_created", "user_id", "created_at"),
        Index("idx_product_records_user_expiry", "user_id", "expiry_date"),
    )

    id: Mapped[UUID] = mapped_column(SQLUUID(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        SQLUUID(),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    submission_id: Mapped[UUID] = mapped_column(SQLUUID())
    product_index: Mapped[int] = mapped_column(Integer)
    product_name: Mapped[str] = mapped_column(String(200))
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True)
    category: Mapped[str | None] = mapped_column(String(20), nullable=True)
    mfg_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    packing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    best_before_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    best_before_duration: Mapped[str | None] = mapped_column(String(120), nullable=True)
    batch_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    mrp: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    quantity: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ingredients: Mapped[str | None] = mapped_column(Text, nullable=True)
    other_information: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    detection_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    expiry_status: Mapped[str] = mapped_column(String(20))
    image_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )
