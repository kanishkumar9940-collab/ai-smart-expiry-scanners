import json
from uuid import UUID, uuid4

import cv2
import numpy as np

from app.core.config import settings
from app.core.security import create_access_token, decode_access_token
from app.schemas.scan import DetectedProduct, PhysicalDetection, ProductBoundingBox
from app.services import product_ai_extraction_service, product_detection_service


def _auth_headers(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        headers={"Origin": settings.cors_origin},
        json={"email": email, "password": "password123"},
    )
    user_id = UUID(response.json()["user"]["id"])
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def _image() -> bytes:
    success, encoded = cv2.imencode(
        ".png",
        np.full((300, 400, 3), 255, dtype=np.uint8),
    )
    assert success
    return encoded.tobytes()


def _product(product_index: int, name: str) -> dict:
    return {
        "product_index": product_index,
        "product_name": name,
        "brand": "Aavin",
        "category": "food",
        "mfg_date": "2026-01-01",
        "packing_date": "2026-01-02",
        "expiry_date": "2027-12-01",
        "best_before_date": None,
        "best_before_duration": None,
        "batch_number": f"LOT-{product_index}",
        "mrp": "55.50",
        "quantity": "500 ml",
        "ingredients": "Milk",
        "other_information": None,
        "detected_label": "physical milk packet",
        "detection_confidence": 0.9,
        "ocr_confidence": 0.85,
        "ocr_text": "Aavin Milk MFG 01/01/2026",
    }


def _confirm(client, headers, analysis_id, products):
    return client.post(
        "/api/v1/products/confirm",
        headers=headers,
        data={
            "payload": json.dumps(
                {"analysis_id": str(analysis_id), "products": products}
            )
        },
        files={"file": ("milk.png", _image(), "image/png")},
    )


def test_confirmed_products_are_saved_idempotently_and_remain_editable(
    client,
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(settings, "product_image_directory", str(tmp_path))
    headers = _auth_headers(client, "products@example.com")
    analysis_id = uuid4()

    saved = _confirm(
        client,
        headers,
        analysis_id,
        [_product(0, "Aavin Milk 1"), _product(1, "Aavin Milk 2")],
    )

    assert saved.status_code == 200
    result = saved.json()
    assert result["saved_count"] == 2
    assert result["idempotent"] is False
    assert result["items"][0]["expiry_status"] == "VALID"
    assert result["items"][0]["mrp"] == 55.5
    assert isinstance(result["items"][0]["mrp"], (int, float))
    image = client.get(result["items"][0]["image_url"], headers=headers)
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/jpeg"

    duplicate = _confirm(
        client,
        headers,
        analysis_id,
        [_product(0, "Aavin Milk 1"), _product(1, "Aavin Milk 2")],
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["idempotent"] is True
    assert client.get("/api/v1/products", headers=headers).json()["total"] == 2

    product_id = result["items"][0]["id"]
    updated = client.patch(
        f"/api/v1/products/{product_id}",
        headers=headers,
        json={"product_name": "Edited milk", "expiry_date": "2026-03-01"},
    )
    assert updated.status_code == 200
    assert updated.json()["product_name"] == "Edited milk"
    assert updated.json()["expiry_status"] == "EXPIRED"

    deleted = client.delete(
        f"/api/v1/products/{result['items'][1]['id']}",
        headers=headers,
    )
    assert deleted.status_code == 200
    assert client.get("/api/v1/products", headers=headers).json()["total"] == 1
    assert client.delete(
        f"/api/v1/products/{product_id}",
        headers=headers,
    ).status_code == 200
    assert list(tmp_path.iterdir()) == []


def test_analysis_does_not_save_products_before_confirmation(client, monkeypatch):
    headers = _auth_headers(client, "analysis-only@example.com")
    detection = PhysicalDetection(
        status="complete",
        product_count=1,
        products=[
            DetectedProduct(
                label="physical milk packet",
                confidence=0.9,
                bounding_box=ProductBoundingBox(
                    x_min=20,
                    y_min=20,
                    x_max=200,
                    y_max=280,
                ),
            )
        ],
        image_width=400,
        image_height=300,
        model="test-detector",
    )
    monkeypatch.setattr(
        product_detection_service,
        "detect_products",
        lambda _: detection,
    )
    monkeypatch.setattr(
        product_ai_extraction_service,
        "extract_product_info",
        lambda _: product_ai_extraction_service.ProductAIExtractionResult(
            product_ai_extraction_service.ProductAIInfo()
        ),
    )
    image = _image()
    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("milk.png", image, "image/png")},
        data={"ocr_text": "Aavin Milk MFG 01/01/2026 EXP 01/01/2027"},
    )

    assert response.status_code == 200
    analysis = response.json()["product_analysis"]
    assert analysis["status"] == "complete"
    assert analysis["product_count"] == 1
    assert analysis["products"][0]["product_name"] == "Aavin Milk"
    assert client.get("/api/v1/products", headers=headers).json()["total"] == 0


def test_product_records_are_isolated_by_user(client, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "product_image_directory", str(tmp_path))
    owner = _auth_headers(client, "product-owner@example.com")
    other = _auth_headers(client, "other-product-user@example.com")
    other_user_id = decode_access_token(other["Authorization"].split(" ", 1)[1])
    spoofed_product = _product(0, "Private product")
    spoofed_product["user_id"] = str(other_user_id)
    saved = _confirm(client, owner, uuid4(), [spoofed_product])
    product_id = saved.json()["items"][0]["id"]

    assert saved.status_code == 200
    assert client.get("/api/v1/products", headers=other).json()["total"] == 0
    assert client.patch(
        f"/api/v1/products/{product_id}",
        headers=other,
        json={"product_name": "Unauthorized"},
    ).status_code == 404
    assert client.delete(
        f"/api/v1/products/{product_id}",
        headers=other,
    ).status_code == 404
    assert client.get(
        saved.json()["items"][0]["image_url"],
        headers=other,
    ).status_code == 404
