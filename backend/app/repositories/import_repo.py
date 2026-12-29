from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.invoice_import import InvoiceImport


class ImportRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_fingerprint(
        self, user_id: UUID, fingerprint: str
    ) -> InvoiceImport | None:
        stmt = select(InvoiceImport).where(
            InvoiceImport.user_id == user_id,
            InvoiceImport.fingerprint == fingerprint,
        )
        return self.db.scalar(stmt)

    def create(
        self,
        user_id: UUID,
        fingerprint: str,
        inserted: int,
        updated: int,
        unchanged: int,
        rejected: int,
    ) -> InvoiceImport:
        record = InvoiceImport(
            user_id=user_id,
            fingerprint=fingerprint,
            inserted_count=inserted,
            updated_count=updated,
            unchanged_count=unchanged,
            rejected_count=rejected,
        )
        self.db.add(record)
        self.db.flush()
        return record
