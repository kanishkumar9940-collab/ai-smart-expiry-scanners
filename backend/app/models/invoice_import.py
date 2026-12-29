from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import UUID as SQLUUID
from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class InvoiceImport(Base):
    __tablename__ = "invoice_imports"
    __table_args__ = (
        UniqueConstraint("user_id", "fingerprint", name="uq_invoice_import_user_fingerprint"),
    )

    id: Mapped[UUID] = mapped_column(SQLUUID(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        SQLUUID(),
        ForeignKey("users.id", ondelete="CASCADE"),
    )
    fingerprint: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="completed")
    inserted_count: Mapped[int] = mapped_column(Integer, default=0)
    updated_count: Mapped[int] = mapped_column(Integer, default=0)
    unchanged_count: Mapped[int] = mapped_column(Integer, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
