from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.invoice_import import InvoiceImport
from app.repositories.import_repo import ImportRepository
from app.repositories.scan_repo import ScanRepository, normalize_name
from app.schemas.scan import BulkImportRequest, ImportResult, RejectedImportItem


class ImportService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.import_repo = ImportRepository(db)
        self.scan_repo = ScanRepository(db)

    def import_items(self, user_id: UUID, request: BulkImportRequest) -> ImportResult:
        if self.db.in_transaction():
            self.db.rollback()

        inserted = updated = unchanged = rejected = 0
        rejected_items = []

        try:
            with self.db.begin():
                existing = self.import_repo.get_by_fingerprint(
                    user_id, request.invoice_fingerprint
                )
                if existing:
                    return _previous_result(existing)

                import_record = self.import_repo.create(
                    user_id,
                    request.invoice_fingerprint,
                    0,
                    0,
                    0,
                    0,
                )

                for index, item in enumerate(request.items):
                    error = _validate(item)
                    if error:
                        rejected += 1
                        rejected_items.append(
                            RejectedImportItem(index=index, reason=error)
                        )
                        continue

                    normalized_name = normalize_name(item.product_name or "")
                    batch_number = _normalize_batch(item.batch_number)
                    matching = self.scan_repo.find_matching(
                        user_id,
                        normalized_name,
                        batch_number,
                        item.expiry_date,
                    )
                    data = _scan_data(
                        item,
                        normalized_name,
                        batch_number,
                        request.invoice_fingerprint,
                    )
                    if matching is None:
                        self.scan_repo.add(user_id, data)
                        inserted += 1
                    elif _apply_changes(matching, data):
                        updated += 1
                    else:
                        unchanged += 1

                import_record.inserted_count = inserted
                import_record.updated_count = updated
                import_record.unchanged_count = unchanged
                import_record.rejected_count = rejected
        except IntegrityError:
            self.db.rollback()
            existing = self.import_repo.get_by_fingerprint(
                user_id, request.invoice_fingerprint
            )
            if existing is None:
                raise
            return _previous_result(existing)

        return ImportResult(
            inserted=inserted,
            updated=updated,
            unchanged=unchanged,
            rejected=rejected,
            rejected_items=rejected_items,
        )


def _previous_result(import_record: InvoiceImport) -> ImportResult:
    return ImportResult(
        inserted=import_record.inserted_count,
        updated=import_record.updated_count,
        unchanged=import_record.unchanged_count,
        rejected=import_record.rejected_count,
        idempotent=True,
    )


def _validate(item) -> str | None:
    if not item.product_name or not item.product_name.strip():
        return "Medicine name is required"
    if item.expiry_date is None:
        return "Expiry date is required"
    if item.mfg_date and item.expiry_date < item.mfg_date:
        return "Expiry date cannot be before manufacturing date"
    if item.quantity is not None and item.quantity < 1:
        return "Quantity must be at least 1"
    return None


def _normalize_batch(value: str | None) -> str | None:
    return value.strip().upper() if value and value.strip() else None


def _scan_data(
    item,
    normalized_name: str,
    batch_number: str | None,
    invoice_fingerprint: str,
) -> dict:
    return {
        "product_name": item.product_name.strip(),
        "normalized_name": normalized_name,
        "batch_number": batch_number,
        "quantity": item.quantity,
        "category": item.category,
        "mfg_date": item.mfg_date,
        "expiry_date": item.expiry_date,
        "date_source": item.date_source,
        "ocr_text": item.ocr_text,
        "invoice_fingerprint": invoice_fingerprint,
        "source_row_index": item.source_row_index,
    }


def _apply_changes(scan, data: dict) -> bool:
    changed = False
    for field in (
        "product_name",
        "quantity",
        "category",
        "mfg_date",
        "date_source",
        "ocr_text",
    ):
        value = data[field]
        if field == "quantity" and value is None:
            continue
        if getattr(scan, field) != value:
            setattr(scan, field, value)
            changed = True
    if changed:
        scan.updated_at = datetime.now(UTC)
    return changed
