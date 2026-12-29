from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import UUID as SQLUUID
from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Scan(Base):
    __tablename__ = "scans"
    __table_args__ = (
        CheckConstraint(
            "category IN ('food','medicine','cosmetic','other')",
            name="ck_scans_category",
        ),
        CheckConstraint(
            "date_source IN ('printed','calculated','manual')",
            name="ck_scans_date_source",
        ),
        CheckConstraint(
            "mfg_date IS NULL OR expiry_date >= mfg_date",
            name="ck_scans_dates",
        ),
        Index("idx_scans_user_expiry", "user_id", "expiry_date"),
        Index("idx_scans_user_normalized_name", "user_id", "normalized_name"),
        Index(
            "idx_scans_user_name_batch_expiry",
            "user_id",
            "normalized_name",
            "batch_number",
            "expiry_date",
        ),
    )

    id: Mapped[UUID] = mapped_column(SQLUUID(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        SQLUUID(),
        ForeignKey("users.id", ondelete="CASCADE"),
    )
    product_name: Mapped[str] = mapped_column(String(200))
    normalized_name: Mapped[str] = mapped_column(String(200))
    batch_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    category: Mapped[str] = mapped_column(String(20))
    mfg_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date] = mapped_column(Date)
    date_source: Mapped[str] = mapped_column(String(20))
    ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    invoice_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_row_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

