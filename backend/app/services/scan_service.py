import logging
from datetime import date
from uuid import UUID, uuid4
from zipfile import BadZipFile

import pymupdf
from docx.opc.exceptions import PackageNotFoundError
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.repositories.scan_repo import ScanRepository
from app.schemas.scan import (
    PhysicalDetection,
    ScanAnalyzeResponse,
    ScanCreate,
    ScanListResponse,
    ScanResponse,
)
from app.services import (
    date_parser,
    document_service,
    invoice_service,
    product_analysis_service,
    product_detection_service,
)

logger = logging.getLogger(__name__)


def _status(expiry: date | None) -> str:
    return date_parser.status(expiry, date.today())


def _to_response(scan) -> ScanResponse:
    return ScanResponse(
        id=str(scan.id),
        product_name=scan.product_name,
        batch_number=scan.batch_number,
        quantity=scan.quantity,
        category=scan.category,
        mfg_date=scan.mfg_date,
        expiry_date=scan.expiry_date,
        date_source=scan.date_source,
        ocr_text=scan.ocr_text,
        status=_status(scan.expiry_date),
        created_at=scan.created_at,
    )


class ScanService:
    def __init__(self, db: Session) -> None:
        self.repo = ScanRepository(db)

    @staticmethod
    def analyze(
        data: bytes,
        filename: str = "scan.jpg",
        ocr_text: str | None = None,
    ) -> ScanAnalyzeResponse:
        try:
            raw_text = document_service.read_text(data, filename) if ocr_text is None else ocr_text
        except (
            BadZipFile,
            InvalidFileException,
            OSError,
            PackageNotFoundError,
            pymupdf.FileDataError,
            ValueError,
        ) as exc:
            raw_code = str(exc)
            code = (
                "IMAGE_TOO_LARGE"
                if raw_code == "IMAGE_TOO_LARGE"
                else "UNSUPPORTED_FILE"
                if raw_code == "UNSUPPORTED_FILE"
                else "INVALID_FILE"
            )
            message = (
                "Maximum size is 5 MB"
                if code == "IMAGE_TOO_LARGE"
                else "This file is invalid or unsupported"
            )
            raise AppError(code, message, 400) from exc
        items = invoice_service.extract_items(raw_text)
        first = items[0]
        physical_detection = None
        product_analysis = None
        if document_service.is_image(filename) and not data.startswith(b"%PDF"):
            analysis_id = uuid4()
            if settings.product_detector_mode == "ocr_first":
                message = (
                    "Physical product detection is disabled in OCR-first mode; "
                    "OCR invoice scanning remains available."
                )
                physical_detection = PhysicalDetection(
                    status="unavailable",
                    product_count=None,
                    model=settings.product_detector_model,
                    message=message,
                )
                meaningful_invoice_items = sum(
                    item.product_name != "UNNAMED MEDICINE" for item in items
                )
                if document_service.is_image(filename) and meaningful_invoice_items <= 1:
                    product_analysis = product_analysis_service.ocr_preview_analysis(
                        analysis_id,
                        raw_text,
                    )
                else:
                    product_analysis = product_analysis_service.unavailable_analysis(
                        analysis_id,
                        message,
                    )
            else:
                try:
                    physical_detection = product_detection_service.detect_products(data)
                    product_analysis = product_analysis_service.extract_products(
                        data,
                        analysis_id,
                        physical_detection,
                        raw_text,
                    )
                except product_detection_service.ProductDetectorUnavailable as exc:
                    logger.warning("physical_product_detection_unavailable: %s", exc)
                    physical_detection = PhysicalDetection(
                        status="unavailable",
                        product_count=None,
                        model=settings.product_detector_model,
                        message=str(exc),
                    )
                    product_analysis = product_analysis_service.unavailable_analysis(
                        analysis_id,
                        str(exc),
                    )
                except ValueError as exc:
                    code = str(exc)
                    message = (
                        "Maximum size is 5 MB"
                        if code == "IMAGE_TOO_LARGE"
                        else "This file is invalid or unsupported"
                    )
                    raise AppError(code, message, 400) from exc
        return ScanAnalyzeResponse(
            product_name=first.product_name,
            mfg_date=first.mfg_date,
            expiry_date=first.expiry_date,
            source=first.source,
            status=first.status,
            raw_text=first.raw_text,
            needs_confirmation=True,
            items=items,
            invoice_fingerprint=invoice_service.fingerprint(raw_text),
            physical_detection=physical_detection,
            product_analysis=product_analysis,
        )

    def save(self, user_id: UUID, data: ScanCreate) -> ScanResponse:
        scan = self.repo.create(user_id, data.model_dump())
        return _to_response(scan)

    def list(
        self, user_id: UUID, status: str | None, query: str | None, page: int
    ) -> ScanListResponse:
        scans = self.repo.all_for_user(user_id)
        items = [_to_response(scan) for scan in scans]
        if query:
            query_lower = query.lower()
            items = [item for item in items if query_lower in item.product_name.lower()]
        if status:
            items = [item for item in items if item.status == status]
        start = (page - 1) * 20
        return ScanListResponse(items=items[start : start + 20], total=len(items), page=page)

    def delete(self, user_id: UUID, scan_id: UUID) -> None:
        if not self.repo.delete_for_user(scan_id, user_id):
            raise AppError("SCAN_NOT_FOUND", "Scan not found", 404)
