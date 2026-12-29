from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.schemas.scan import (
    ProductConfirmRequest,
    ProductRecordListResponse,
    ProductRecordResponse,
    ProductRecordUpdate,
    ProductSaveResponse,
)
from app.services import image_service
from app.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["products"])


@router.post("/confirm", response_model=ProductSaveResponse)
@limiter.limit("5/minute")
def confirm_products(
    request: Request,
    payload: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> ProductSaveResponse:
    try:
        product_request = ProductConfirmRequest.model_validate_json(payload)
    except ValidationError as exc:
        raise AppError("INVALID_PRODUCT_DATA", "Product details are invalid", 422) from exc

    image_data = file.file.read(image_service.MAX_BYTES + 1)
    if len(image_data) > image_service.MAX_BYTES:
        raise AppError("IMAGE_TOO_LARGE", "Maximum size is 5 MB", 400)
    try:
        return ProductService(db).confirm(user.id, product_request, image_data)
    except ValueError as exc:
        code = str(exc)
        if code not in {"IMAGE_TOO_LARGE", "INVALID_IMAGE"}:
            raise
        message = "Maximum size is 5 MB" if code == "IMAGE_TOO_LARGE" else "Upload a valid image"
        raise AppError(code, message, 400) from exc


@router.get("", response_model=ProductRecordListResponse)
def list_products(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> ProductRecordListResponse:
    return ProductService(db).list_for_user(user.id)


@router.patch("/{product_id}", response_model=ProductRecordResponse)
def update_product(
    product_id: UUID,
    changes: ProductRecordUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> ProductRecordResponse:
    return ProductService(db).update(user.id, product_id, changes)


@router.delete("/{product_id}")
def delete_product(
    product_id: UUID,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> dict[str, bool]:
    ProductService(db).delete(user.id, product_id)
    return {"deleted": True}


@router.get("/{product_id}/image")
def get_product_image(
    product_id: UUID,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> FileResponse:
    return FileResponse(
        ProductService(db).image_path(user.id, product_id),
        media_type="image/jpeg",
    )
