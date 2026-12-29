from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.schemas.scan import (
    BulkImportRequest,
    ImportResult,
    ScanAnalyzeResponse,
    ScanCreate,
    ScanListResponse,
    ScanResponse,
)
from app.services import document_service, image_service
from app.services.import_service import ImportService
from app.services.scan_service import ScanService
from app.services.upload_service import read_upload

router = APIRouter(prefix="/scans", tags=["scans"])
MAX_OCR_TEXT_LENGTH = 100_000


@router.post("/analyze", response_model=ScanAnalyzeResponse)
@limiter.limit("5/minute")
async def analyze(
    request: Request,
    file: UploadFile = File(...),
    ocr_text: str | None = Form(default=None),
    _: object = Depends(get_current_user),
) -> ScanAnalyzeResponse:
    if not document_service.supported(file.filename or ""):
        raise AppError(
            "UNSUPPORTED_FILE",
            "Upload a PDF, image, DOCX, XLSX, PPTX, RTF, or text file",
            400,
        )
    if ocr_text is not None and len(ocr_text) > MAX_OCR_TEXT_LENGTH:
        raise AppError("OCR_TEXT_TOO_LARGE", "OCR text exceeds the allowed size", 400)
    try:
        data = await read_upload(file)
        if ocr_text is not None:
            document_service.validate_upload(data, file.filename or "")
    except ValueError as exc:
        _raise_upload_error(exc)
    return ScanService.analyze(data, file.filename or "scan", ocr_text)


@router.post("/document/process")
@limiter.limit("5/minute")
async def process_document(
    request: Request,
    file: UploadFile = File(...),
    _: object = Depends(get_current_user),
) -> Response:
    try:
        filename = file.filename or ""
        if not document_service.is_image(filename):
            raise ValueError("UNSUPPORTED_IMAGE")
        image_data = await read_upload(file)
        document_service.validate_upload(image_data, filename)
        image, detected = image_service.process_document_scan(image_data)
    except ValueError as exc:
        _raise_upload_error(exc)
    return Response(
        content=image,
        media_type="image/jpeg",
        headers={"X-Document-Detected": str(detected).lower()},
    )


def _raise_upload_error(exc: ValueError) -> None:
    code = str(exc)
    if code == "UPLOAD_TOO_LARGE":
        raise AppError("UPLOAD_TOO_LARGE", "Maximum upload size is 5 MiB", 413) from exc
    if code == "IMAGE_TOO_LARGE":
        raise AppError(
            "IMAGE_TOO_LARGE",
            "Image dimensions exceed the supported limit",
            413,
        ) from exc
    if code == "UNSUPPORTED_IMAGE":
        raise AppError(
            "UNSUPPORTED_FILE",
            "Upload a supported image: JPEG, PNG, WEBP, BMP, or TIFF",
            400,
        ) from exc
    if code == "UNSUPPORTED_FILE":
        raise AppError(
            "UNSUPPORTED_FILE",
            "Upload an image, PDF, DOCX, XLSX, PPTX, RTF, or supported text file",
            400,
        ) from exc
    if code in {"INVALID_FILE", "INVALID_IMAGE"}:
        raise AppError(
            "INVALID_FILE",
            "File contents do not match a valid supported file",
            400,
        ) from exc
    raise exc


@router.post("", response_model=ScanResponse)
def save(
    data: ScanCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> ScanResponse:
    return ScanService(db).save(user.id, data)


@router.post("/import", response_model=ImportResult)
def import_items(
    request: BulkImportRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> ImportResult:
    return ImportService(db).import_items(user.id, request)


@router.get("", response_model=ScanListResponse)
def history(
    status: str | None = None,
    q: str | None = None,
    page: int = 1,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> ScanListResponse:
    if page < 1:
        raise AppError("INVALID_PAGE", "Page must be at least 1", 400)
    return ScanService(db).list(user.id, status, q, page)


@router.delete("/{scan_id}")
def delete(
    scan_id: UUID,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    ScanService(db).delete(user.id, scan_id)
    return {"deleted": True}

