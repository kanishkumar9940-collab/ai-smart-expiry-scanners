import logging
from datetime import date
from uuid import UUID

from app.core.config import settings
from app.schemas.scan import (
    PhysicalDetection,
    ProductAnalysis,
)
from app.services import (
    image_service,
    ocr_service,
    product_ai_extraction_service,
    product_extraction_service,
)

logger = logging.getLogger(__name__)


def extract_products(
    data: bytes,
    analysis_id: UUID,
    detection: PhysicalDetection,
    fallback_ocr_text: str,
) -> ProductAnalysis:
    image = image_service.preprocess(data)
    height, width = image.shape[:2]
    products = []
    as_of_date = date.today()
    ai_extraction_warning = False

    for index, detected in enumerate(detection.products):
        bounds = detected.bounding_box
        x_padding = max(4, round((bounds.x_max - bounds.x_min) * 0.06))
        y_padding = max(4, round((bounds.y_max - bounds.y_min) * 0.06))
        x_min = max(0, int(bounds.x_min) - x_padding)
        y_min = max(0, int(bounds.y_min) - y_padding)
        x_max = min(width, int(bounds.x_max) + x_padding)
        y_max = min(height, int(bounds.y_max) + y_padding)
        crop = image[y_min:y_max, x_min:x_max]

        try:
            if crop.size:
                text, confidence = ocr_service.read_best_text(
                    crop,
                    try_rotations=True,
                )
            else:
                text, confidence = "", None
        except (OSError, RuntimeError, ValueError) as exc:
            logger.warning("product_crop_ocr_failed: %s", exc)
            text, confidence = "", None
        if not text.strip() and len(detection.products) == 1:
            text = fallback_ocr_text

        product = product_extraction_service.extract_product(
            detected,
            text,
            confidence,
            index,
            as_of_date,
        )
        if text.strip():
            try:
                extraction = product_ai_extraction_service.extract_product_info(text)
            except product_ai_extraction_service.ProductAIExtractionError as exc:
                logger.warning("product_ai_extraction_failed: %s", exc)
                ai_extraction_warning = True
            else:
                if extraction.ignored_fields:
                    logger.warning(
                        "product_ai_extraction_ignored_fields: %s",
                        ", ".join(extraction.ignored_fields),
                    )
                    ai_extraction_warning = True
                product = product_ai_extraction_service.merge_grounded_info(
                    product,
                    extraction.info,
                    text,
                )
        detected_label = (
            f"a physical {product.category} product"
            if product.category
            else "a physical product"
        )
        products.append(product.model_copy(update={"detected_label": detected_label}))

    return ProductAnalysis(
        analysis_id=analysis_id,
        status="complete",
        product_count=len(products),
        as_of_date=as_of_date,
        expiring_soon_days=settings.expiring_soon_days,
        products=products,
        image_width=detection.image_width,
        image_height=detection.image_height,
        message=(
            "Some local AI fields could not be validated; OCR-grounded values are shown for review."
            if ai_extraction_warning
            else None
        ),
    )


def unavailable_analysis(analysis_id: UUID, message: str) -> ProductAnalysis:
    return ProductAnalysis(
        analysis_id=analysis_id,
        status="unavailable",
        product_count=None,
        as_of_date=date.today(),
        products=[],
        message=message,
    )


def ocr_preview_analysis(analysis_id: UUID, text: str) -> ProductAnalysis:
    message = (
        "OCR-derived details are shown for confirmation. Physical product detection "
        "is disabled, so no physical product count is available."
    )
    product = product_extraction_service.extract_product(None, text, None, 0)
    if not product.product_name and not product.brand:
        return unavailable_analysis(analysis_id, message)
    return ProductAnalysis(
        analysis_id=analysis_id,
        status="unavailable",
        product_count=None,
        as_of_date=date.today(),
        expiring_soon_days=settings.expiring_soon_days,
        products=[product],
        message=message,
    )
