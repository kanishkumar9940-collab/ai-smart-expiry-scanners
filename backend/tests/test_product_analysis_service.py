from uuid import uuid4

import cv2
import numpy as np
import pytest

from app.schemas.scan import (
    DetectedProduct,
    PhysicalDetection,
    ProductBoundingBox,
)
from app.services import (
    ocr_service,
    product_ai_extraction_service,
    product_analysis_service,
)


def _image() -> bytes:
    success, encoded = cv2.imencode(
        ".png",
        np.full((300, 400, 3), 255, dtype=np.uint8),
    )
    assert success
    return encoded.tobytes()


def _detection(index: int, label: str) -> DetectedProduct:
    left = 10 + index * 120
    return DetectedProduct(
        label=label,
        confidence=0.9 - index * 0.05,
        bounding_box=ProductBoundingBox(
            x_min=left,
            y_min=20,
            x_max=left + 100,
            y_max=280,
        ),
    )


@pytest.mark.parametrize(
    ("labels", "texts"),
    [
        (
            ["milk packet", "milk packet"],
            [
                "Aavin Milk\nMFG 01/01/2026",
                "Aavin Toned Milk\nEXP 01/01/2027",
            ],
        ),
        (
            ["milk packet", "juice bottle", "soap box"],
            [
                "Aavin Milk\nMFG 01/01/2026",
                "Orange Juice\nEXP 01/01/2027",
                "Herbal Soap\nMRP 50",
            ],
        ),
    ],
)
def test_analysis_keeps_each_physical_detection_as_a_separate_product(
    monkeypatch,
    labels,
    texts,
):
    detections = [_detection(index, label) for index, label in enumerate(labels)]
    detection = PhysicalDetection(
        status="complete",
        product_count=len(detections),
        products=detections,
        image_width=400,
        image_height=300,
        model="test-detector",
    )
    recognized_text = iter(texts)
    monkeypatch.setattr(
        ocr_service,
        "read_best_text",
        lambda *_args, **_kwargs: (next(recognized_text), 0.9),
    )
    monkeypatch.setattr(
        product_ai_extraction_service,
        "extract_product_info",
        lambda _: product_ai_extraction_service.ProductAIExtractionResult(
            product_ai_extraction_service.ProductAIInfo()
        ),
    )

    result = product_analysis_service.extract_products(
        _image(),
        analysis_id=uuid4(),
        detection=detection,
        fallback_ocr_text="",
    )

    assert result.status == "complete"
    assert result.product_count == len(labels)
    assert len(result.products) == len(labels)
    assert [product.product_name for product in result.products] == [
        text.splitlines()[0] for text in texts
    ]


def test_ollama_failure_keeps_ocr_analysis_and_returns_a_warning(monkeypatch):
    detection = PhysicalDetection(
        status="complete",
        product_count=1,
        products=[_detection(0, "milk packet")],
        image_width=400,
        image_height=300,
        model="test-detector",
    )
    monkeypatch.setattr(
        ocr_service,
        "read_best_text",
        lambda *_args, **_kwargs: ("Aavin Milk", 0.9),
    )

    def fail_extraction(_):
        raise product_ai_extraction_service.ProductAIExtractionError("offline")

    monkeypatch.setattr(
        product_ai_extraction_service,
        "extract_product_info",
        fail_extraction,
    )
    result = product_analysis_service.extract_products(
        _image(),
        uuid4(),
        detection,
        "",
    )

    assert result.product_count == 1
    assert result.products[0].product_name == "Aavin Milk"
    assert result.message and "could not be validated" in result.message


def test_preview_label_uses_ocr_category_instead_of_detector_category(monkeypatch):
    detection = PhysicalDetection(
        status="complete",
        product_count=1,
        products=[_detection(0, "a physical medicine bottle")],
        image_width=400,
        image_height=300,
        model="test-detector",
    )
    monkeypatch.setattr(
        ocr_service,
        "read_best_text",
        lambda *_args, **_kwargs: ("HERSHEY'S Cocoa", 0.9),
    )
    monkeypatch.setattr(
        product_ai_extraction_service,
        "extract_product_info",
        lambda _: product_ai_extraction_service.ProductAIExtractionResult(
            product_ai_extraction_service.ProductAIInfo()
        ),
    )

    result = product_analysis_service.extract_products(
        _image(),
        uuid4(),
        detection,
        "",
    )

    assert result.products[0].category == "food"
    assert result.products[0].detected_label == "a physical food product"
