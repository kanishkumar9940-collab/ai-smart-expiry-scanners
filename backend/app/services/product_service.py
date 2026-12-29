import logging
from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.models.product import ProductRecord
from app.models.scan import Scan
from app.repositories.product_repo import ProductRepository
from app.repositories.scan_repo import ScanRepository
from app.schemas.scan import (
    DashboardProductSummary,
    DashboardSummary,
    ExpiryNotificationSummary,
    ProductConfirmRequest,
    ProductRecordListResponse,
    ProductRecordResponse,
    ProductRecordUpdate,
    ProductSaveResponse,
)
from app.services import date_parser, product_image_storage

logger = logging.getLogger(__name__)


def _expiry_status(expiry_date: date | None, best_before_date: date | None) -> str:
    status = date_parser.status(
        expiry_date or best_before_date,
        date.today(),
        settings.expiring_soon_days,
    )
    return "VALID" if status == "NOT_EXPIRED" else status


def _to_response(record: ProductRecord) -> ProductRecordResponse:
    return ProductRecordResponse(
        id=str(record.id),
        submission_id=record.submission_id,
        product_index=record.product_index,
        product_name=record.product_name,
        brand=record.brand,
        category=record.category,
        mfg_date=record.mfg_date,
        packing_date=record.packing_date,
        expiry_date=record.expiry_date,
        best_before_date=record.best_before_date,
        best_before_duration=record.best_before_duration,
        batch_number=record.batch_number,
        mrp=record.mrp,
        quantity=record.quantity,
        ingredients=record.ingredients,
        other_information=record.other_information,
        detected_label=record.detected_label,
        detection_confidence=record.detection_confidence,
        ocr_confidence=record.ocr_confidence,
        ocr_text=record.ocr_text,
        expiry_status=record.expiry_status,
        image_url=f"/api/v1/products/{record.id}/image" if record.image_reference else None,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _expiry_notification(
    record: ProductRecord | Scan,
    today: date,
    record_type: Literal["product", "scan"],
) -> ExpiryNotificationSummary:
    expiry_date = record.expiry_date or getattr(record, "best_before_date", None)
    quantity = record.quantity
    if expiry_date is None:
        return ExpiryNotificationSummary(
            id=str(record.id),
            record_type=record_type,
            product_name=record.product_name,
            category=record.category,
            quantity=str(quantity) if quantity is not None else None,
            expiry_date=None,
            days_remaining=None,
            status="UNKNOWN",
        )

    days_remaining = (expiry_date - today).days
    if days_remaining < 0:
        status = "EXPIRED"
    elif days_remaining <= 7:
        status = "EXPIRING_WITHIN_7_DAYS"
    elif days_remaining <= 30:
        status = "EXPIRING_WITHIN_30_DAYS"
    else:
        status = "VALID"

    return ExpiryNotificationSummary(
        id=str(record.id),
        record_type=record_type,
        product_name=record.product_name,
        category=record.category,
        quantity=str(quantity) if quantity is not None else None,
        expiry_date=expiry_date,
        days_remaining=days_remaining,
        status=status,
    )


class ProductService:
    def __init__(self, db: Session) -> None:
        self.repo = ProductRepository(db)
        self.scan_repo = ScanRepository(db)

    def dashboard_summary(self, user_id: UUID) -> DashboardSummary:
        records: list[tuple[ProductRecord | Scan, Literal["product", "scan"]]] = [
            *((record, "product") for record in self.repo.list_for_user(user_id)),
            *((record, "scan") for record in self.scan_repo.all_for_user(user_id)),
        ]
        today = date.today()
        counts = {
            "EXPIRED": 0,
            "EXPIRING_SOON": 0,
            "VALID": 0,
            "UNKNOWN": 0,
        }
        expiring_soon_items = []
        notifications = []

        for record, record_type in records:
            effective_expiry = record.expiry_date or getattr(
                record, "best_before_date", None
            )
            date_status = date_parser.status(
                effective_expiry,
                today,
                settings.expiring_soon_days,
            )
            status = "VALID" if date_status == "NOT_EXPIRED" else date_status
            counts[status] += 1
            if status == "EXPIRING_SOON" and effective_expiry is not None:
                expiring_soon_items.append(
                    DashboardProductSummary(
                        id=str(record.id),
                        record_type=record_type,
                        product_name=record.product_name,
                        brand=getattr(record, "brand", None),
                        category=record.category,
                        quantity=(
                            str(record.quantity) if record.quantity is not None else None
                        ),
                        expiry_date=effective_expiry,
                    )
                )
            notifications.append(_expiry_notification(record, today, record_type))

        expiring_soon_items.sort(
            key=lambda product: (product.expiry_date, product.product_name.casefold())
        )
        notification_order = {
            "EXPIRED": 0,
            "EXPIRING_WITHIN_7_DAYS": 1,
            "EXPIRING_WITHIN_30_DAYS": 2,
            "VALID": 3,
            "UNKNOWN": 4,
        }
        notifications.sort(
            key=lambda notification: (
                notification_order[notification.status],
                notification.days_remaining if notification.days_remaining is not None else 0,
                notification.product_name.casefold(),
            )
        )
        return DashboardSummary(
            total_products=len(records),
            expiring_soon_days=settings.expiring_soon_days,
            expired=counts["EXPIRED"],
            expiring_soon=counts["EXPIRING_SOON"],
            not_expired=counts["VALID"],
            unknown=counts["UNKNOWN"],
            expiring_soon_items=expiring_soon_items,
            notifications=notifications,
        )

    def confirm(
        self,
        user_id: UUID,
        request: ProductConfirmRequest,
        image_data: bytes,
    ) -> ProductSaveResponse:
        existing = self.repo.by_submission(user_id, request.analysis_id)
        if existing:
            _validate_duplicate_submission(existing, request)
            return _save_response(existing, idempotent=True)

        image_reference = product_image_storage.save(image_data)
        records = [
            ProductRecord(
                user_id=user_id,
                submission_id=request.analysis_id,
                image_reference=image_reference,
                expiry_status=_expiry_status(
                    item.expiry_date,
                    item.best_before_date,
                ),
                **item.model_dump(),
            )
            for item in request.products
        ]
        committed = False
        try:
            try:
                saved = self.repo.create_many(records)
                committed = True
            except IntegrityError as exc:
                existing = self.repo.by_submission(user_id, request.analysis_id)
                if existing:
                    _validate_duplicate_submission(existing, request)
                    return _save_response(existing, idempotent=True)
                raise AppError(
                    "PRODUCT_SAVE_CONFLICT",
                    "This product submission could not be saved; retry the confirmation.",
                    409,
                ) from exc
            return _save_response(saved)
        finally:
            if not committed:
                product_image_storage.delete(image_reference)

    def list_for_user(self, user_id: UUID) -> ProductRecordListResponse:
        items = [_to_response(record) for record in self.repo.list_for_user(user_id)]
        return ProductRecordListResponse(items=items, total=len(items))

    def update(
        self,
        user_id: UUID,
        product_id: UUID,
        changes: ProductRecordUpdate,
    ) -> ProductRecordResponse:
        record = self.repo.get_for_user(product_id, user_id)
        if record is None:
            raise AppError("PRODUCT_NOT_FOUND", "Product not found", 404)

        data = changes.model_dump(exclude_unset=True)
        if "product_name" in data and (
            data["product_name"] is None or not data["product_name"].strip()
        ):
            raise AppError("INVALID_PRODUCT_NAME", "Product name is required", 422)
        expiry_date = data.get("expiry_date", record.expiry_date)
        best_before_date = data.get("best_before_date", record.best_before_date)
        effective_end_date = expiry_date or best_before_date
        mfg_date = data.get("mfg_date", record.mfg_date)
        packing_date = data.get("packing_date", record.packing_date)
        if effective_end_date and mfg_date and effective_end_date < mfg_date:
            raise AppError(
                "INVALID_PRODUCT_DATES",
                "Expiry date cannot be before manufacturing date",
                422,
            )
        if effective_end_date and packing_date and effective_end_date < packing_date:
            raise AppError(
                "INVALID_PRODUCT_DATES",
                "Expiry date cannot be before packing date",
                422,
            )

        for field, value in data.items():
            setattr(record, field, value)
        record.expiry_status = _expiry_status(
            record.expiry_date,
            record.best_before_date,
        )
        record.updated_at = datetime.now(UTC)
        self.repo.db.commit()
        self.repo.db.refresh(record)
        return _to_response(record)

    def delete(self, user_id: UUID, product_id: UUID) -> None:
        record = self.repo.get_for_user(product_id, user_id)
        if record is None:
            raise AppError("PRODUCT_NOT_FOUND", "Product not found", 404)
        image_reference = record.image_reference
        self.repo.delete(record)
        if image_reference and not self.repo.image_reference_in_use(image_reference):
            product_image_storage.delete(image_reference)

    def image_path(self, user_id: UUID, product_id: UUID):
        record = self.repo.get_for_user(product_id, user_id)
        if record is None or not record.image_reference:
            raise AppError("PRODUCT_IMAGE_NOT_FOUND", "Product image not found", 404)
        path = product_image_storage.read(record.image_reference)
        if path is None:
            raise AppError("PRODUCT_IMAGE_NOT_FOUND", "Product image not found", 404)
        return path


def _validate_duplicate_submission(
    existing: list[ProductRecord],
    request: ProductConfirmRequest,
) -> None:
    saved_indexes = {record.product_index for record in existing}
    request_indexes = {product.product_index for product in request.products}
    if saved_indexes != request_indexes:
        raise AppError(
            "PRODUCT_SUBMISSION_CONFLICT",
            "This analysis was already saved with a different product list.",
            409,
        )


def _save_response(
    records: list[ProductRecord],
    idempotent: bool = False,
) -> ProductSaveResponse:
    return ProductSaveResponse(
        items=[_to_response(record) for record in records],
        saved_count=len(records),
        idempotent=idempotent,
    )
