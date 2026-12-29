import builtins

import cv2
import numpy as np
import pymupdf
import pytest

from app.core.config import settings
from app.core.security import create_access_token, decode_access_token
from app.schemas.scan import (
    DetectedProduct,
    PhysicalDetection,
    ProductBoundingBox,
    ScanAnalyzeResponse,
)
from app.services import document_service, product_detection_service
from app.services.image_service import MAX_BYTES
from app.services.scan_service import ScanService
from app.services.upload_service import MAX_REQUEST_BYTES


def auth_headers(client, email):
    response = client.post(
        "/api/v1/auth/register",
        headers={"Origin": settings.cors_origin},
        json={"email": email, "password": "password123"},
    )
    token = create_access_token(response.json()["user"]["id"])
    return {"Authorization": f"Bearer {token}"}


def create_scan(client, headers, product_name):
    return client.post(
        "/api/v1/scans",
        headers=headers,
        json={
            "product_name": product_name,
            "category": "food",
            "mfg_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "date_source": "manual",
        },
    )


def test_user_a_cannot_delete_user_b_scan(client):
    headers_a = auth_headers(client, "a@example.com")
    headers_b = auth_headers(client, "b@example.com")
    scan_b = create_scan(client, headers_b, "User B item")
    assert scan_b.status_code == 200

    deleted = client.delete(
        f"/api/v1/scans/{scan_b.json()['id']}",
        headers=headers_a,
    )
    assert deleted.status_code == 404

    history = client.get("/api/v1/scans", headers=headers_b)
    assert history.status_code == 200
    assert history.json()["total"] == 1


def test_history_is_filtered_by_user(client):
    headers_a = auth_headers(client, "a@example.com")
    headers_b = auth_headers(client, "b@example.com")
    assert create_scan(client, headers_a, "A item").status_code == 200
    assert create_scan(client, headers_b, "B item").status_code == 200

    history_a = client.get("/api/v1/scans", headers=headers_a)
    assert history_a.status_code == 200
    assert history_a.json()["total"] == 1
    assert history_a.json()["items"][0]["product_name"] == "A item"


def test_scan_create_ignores_client_supplied_owner_id(client):
    headers_a = auth_headers(client, "scan-owner@example.com")
    headers_b = auth_headers(client, "spoofed-scan-owner@example.com")
    user_b_id = decode_access_token(headers_b["Authorization"].split(" ", 1)[1])

    created = client.post(
        "/api/v1/scans",
        headers=headers_a,
        json={
            "product_name": "Owned by caller",
            "category": "food",
            "mfg_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "date_source": "manual",
            "user_id": str(user_b_id),
        },
    )

    assert created.status_code == 200
    assert client.get("/api/v1/scans", headers=headers_a).json()["total"] == 1
    assert client.get("/api/v1/scans", headers=headers_b).json()["total"] == 0


def test_pdf_analyze_returns_expiry_date(client):
    headers = auth_headers(client, "pdf@example.com")
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "EXP 15/03/2027")
    pdf = document.tobytes()
    document.close()

    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("invoice.pdf", pdf, "application/pdf")},
    )

    assert response.status_code == 200
    assert response.json()["expiry_date"] == "2027-03-15"


@pytest.mark.parametrize("file_size", [MAX_BYTES - 1, MAX_BYTES])
def test_analyze_accepts_files_at_or_below_limit(client, monkeypatch, file_size):
    headers = auth_headers(client, f"upload-boundary-{file_size}@example.com")
    response_model = ScanAnalyzeResponse(
        product_name="Boundary item",
        mfg_date=None,
        expiry_date=None,
        source=None,
        status="UNKNOWN",
        raw_text="",
        needs_confirmation=True,
        items=[],
        invoice_fingerprint="a" * 64,
    )
    seen = []

    def analyze(data, filename, ocr_text):
        seen.append((len(data), filename, ocr_text))
        return response_model

    monkeypatch.setattr(ScanService, "analyze", staticmethod(analyze))
    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("boundary.txt", b"A" * file_size, "text/plain")},
    )

    assert response.status_code == 200
    assert seen == [(file_size, "boundary.txt", None)]


def test_analyze_rejects_file_over_limit_with_413(client, monkeypatch):
    headers = auth_headers(client, "upload-over-limit@example.com")
    analyze_called = False

    def analyze(*_args):
        nonlocal analyze_called
        analyze_called = True
        raise AssertionError("oversized file must not reach analysis")

    monkeypatch.setattr(ScanService, "analyze", staticmethod(analyze))
    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("oversized.txt", b"A" * (MAX_BYTES + 1), "text/plain")},
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "UPLOAD_TOO_LARGE"
    assert not analyze_called


@pytest.mark.parametrize(
    "path",
    ["/api/v1/scans/analyze", "/api/v1/scans/document/process"],
)
def test_upload_endpoints_reject_very_large_request_bodies(client, path):
    response = client.post(
        path,
        content=b"x" * (MAX_REQUEST_BYTES + 1),
        headers={"Content-Type": "multipart/form-data; boundary=not-parsed"},
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "UPLOAD_TOO_LARGE"


def test_analysis_rejects_unsupported_extension_and_disguised_binary(client):
    headers = auth_headers(client, "upload-invalid-format@example.com")
    unsupported = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("invoice.exe", b"EXP 15/03/2027", "text/plain")},
    )
    disguised = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("invoice.txt", b"%PDF-1.7\x00binary", "text/plain")},
    )

    assert unsupported.status_code == 400
    assert unsupported.json()["error"]["code"] == "UNSUPPORTED_FILE"
    assert disguised.status_code == 400
    assert disguised.json()["error"]["code"] == "INVALID_FILE"


def test_analysis_does_not_persist_uploaded_file_or_records(client):
    headers = auth_headers(client, "analysis-no-persistence@example.com")
    before_scans = client.get("/api/v1/scans", headers=headers).json()["total"]
    before_products = client.get("/api/v1/products", headers=headers).json()["total"]
    document = b"Milk MFG 01/01/2026 EXP 01/01/2027"

    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("items.txt", document, "text/plain")},
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert client.get("/api/v1/scans", headers=headers).json()["total"] == before_scans
    assert client.get("/api/v1/products", headers=headers).json()["total"] == before_products


def test_document_analyze_returns_every_listed_item(client):
    headers = auth_headers(client, "items@example.com")
    document = (
        b"Milk MFG 01/01/2026 EXP 01/01/2027\n"
        b"Medicine MFG 15/02/2026 EXP 15/02/2027"
    )

    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("items.txt", document, "text/plain")},
    )

    assert response.status_code == 200
    result = response.json()
    assert len(result["items"]) == 2
    assert result["items"][0]["product_name"] == "MILK"
    assert result["items"][0]["mfg_date"] == "2026-01-01"
    assert result["items"][0]["expiry_date"] == "2027-01-01"
    assert result["items"][1]["product_name"] == "MEDICINE"
    assert result["items"][1]["mfg_date"] == "2026-02-15"
    assert result["items"][1]["expiry_date"] == "2027-02-15"


def test_five_medicine_rows_include_batch_quantity_and_correction(client):
    headers = auth_headers(client, "five@example.com")
    document = (
        b"Med1 BATCH1 QTY 10 MFG 01/01/2026 EXP 01/01/2027\n"
        b"Med2 BATCH2 QTY 20 MFG 01/02/2026 EXP 01/02/2027\n"
        b"Med3 BATCH3 QTY 30 MFG 01/03/2026 EXP 01/03/2027\n"
        b"Med4 BATCH4 QTY 40 MFG 01/04/2026 EXP 01/04/2027\n"
        b"Med5 BATCH5 QTY 50 MFG 01/05/2026"
    )

    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("invoice.txt", document, "text/plain")},
    )

    assert response.status_code == 200
    result = response.json()
    assert len(result["items"]) == 5
    assert result["items"][0]["batch_number"] == "1"
    assert result["items"][0]["quantity"] == 10
    assert result["items"][0]["category"] == "medicine"
    assert result["items"][4]["expiry_date"] is None
    assert result["items"][4]["needs_correction"] is True


def test_unlabeled_dates_are_preserved_for_correction(client):
    headers = auth_headers(client, "ambiguous@example.com")
    document = b"Med1 BATCH1 QTY 10 01/01/2026 01/01/2027"

    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("invoice.txt", document, "text/plain")},
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["product_name"] == "MED1"
    assert item["mfg_date"] is None
    assert item["expiry_date"] is None
    assert item["needs_correction"] is True


def test_image_analysis_keeps_physical_detection_separate_from_ocr_items(client, monkeypatch):
    headers = auth_headers(client, "detection@example.com")
    image = np.full((300, 400, 3), 255, np.uint8)
    _, encoded = cv2.imencode(".png", image)
    detection = PhysicalDetection(
        status="complete",
        product_count=2,
        products=[
            DetectedProduct(
                label="a milk packet",
                confidence=0.91,
                bounding_box=ProductBoundingBox(x_min=10, y_min=10, x_max=150, y_max=250),
            ),
            DetectedProduct(
                label="a milk packet",
                confidence=0.88,
                bounding_box=ProductBoundingBox(x_min=220, y_min=10, x_max=360, y_max=250),
            ),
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

    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("milk.png", encoded.tobytes(), "image/png")},
        data={"ocr_text": "Milk MFG 01/01/2026 EXP 01/01/2027"},
    )

    assert response.status_code == 200
    result = response.json()
    assert len(result["items"]) == 1
    assert result["physical_detection"]["product_count"] == 2
    assert result["physical_detection"]["products"][0]["confidence"] == 0.91
    assert result["physical_detection"]["products"][1]["bounding_box"]["x_min"] == 220


def test_missing_detector_does_not_break_ocr_upload(client, monkeypatch):
    headers = auth_headers(client, "detector-unavailable@example.com")
    image = np.full((300, 400, 3), 255, np.uint8)
    _, encoded = cv2.imencode(".png", image)
    def unavailable(_):
        raise product_detection_service.ProductDetectorUnavailable("Model is not cached")

    monkeypatch.setattr(product_detection_service, "detect_products", unavailable)
    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("milk.png", encoded.tobytes(), "image/png")},
        data={"ocr_text": "Milk MFG 01/01/2026 EXP 01/01/2027"},
    )

    assert response.status_code == 200
    result = response.json()
    assert len(result["items"]) == 1
    assert result["physical_detection"]["status"] == "unavailable"
    assert result["physical_detection"]["product_count"] is None


def test_ocr_first_mode_skips_detector_imports_and_preserves_invoice_analysis(
    client,
    monkeypatch,
):
    headers = auth_headers(client, "ocr-first@example.com")
    image = np.full((300, 400, 3), 255, np.uint8)
    _, encoded = cv2.imencode(".png", image)
    monkeypatch.setattr(settings, "product_detector_mode", "ocr_first")

    def forbidden_detector_call(_):
        pytest.fail("OCR-first mode must not invoke the physical detector")

    original_import = builtins.__import__

    def forbid_detector_dependencies(name, *args, **kwargs):
        if name.split(".", maxsplit=1)[0] in {"torch", "transformers"}:
            pytest.fail(f"OCR-first mode attempted to import {name}")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(product_detection_service, "detect_products", forbidden_detector_call)
    monkeypatch.setattr(builtins, "__import__", forbid_detector_dependencies)
    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("milk.png", encoded.tobytes(), "image/png")},
        data={
            "ocr_text": (
                "Medicine Alpha BATCH A100 MFG 01/01/2026 EXP 01/01/2027\n"
                "Medicine Beta BATCH B200 MFG 02/01/2026 EXP 02/01/2027"
            )
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert len(result["items"]) == 2
    assert result["physical_detection"]["status"] == "unavailable"
    assert result["physical_detection"]["product_count"] is None
    assert result["physical_detection"]["message"].startswith(
        "Physical product detection is disabled in OCR-first mode"
    )
    assert result["product_analysis"]["status"] == "unavailable"
    assert result["product_analysis"]["products"] == []
    assert client.get("/api/v1/products", headers=headers).json()["total"] == 0


def test_ocr_first_single_package_returns_one_ocr_candidate_without_physical_count(
    client,
    monkeypatch,
):
    headers = auth_headers(client, "three-roses@example.com")
    image = np.full((300, 400, 3), 255, np.uint8)
    _, encoded = cv2.imencode(".png", image)
    monkeypatch.setattr(settings, "product_detector_mode", "ocr_first")
    monkeypatch.setattr(
        document_service,
        "read_text",
        lambda _data, _filename: (
            "3 R0SES\n"
            "TEA POWDER\n"
            "MFG 01/01/2026\n"
            "EXP 01/01/2027"
        ),
    )

    def forbidden_detector_call(_):
        pytest.fail("OCR-first mode must not invoke the physical detector")

    monkeypatch.setattr(
        product_detection_service,
        "detect_products",
        forbidden_detector_call,
    )
    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("tea.png", encoded.tobytes(), "image/png")},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["physical_detection"]["status"] == "unavailable"
    assert result["physical_detection"]["product_count"] is None
    analysis = result["product_analysis"]
    assert analysis["status"] == "unavailable"
    assert analysis["product_count"] is None
    assert len(analysis["products"]) == 1
    product = analysis["products"][0]
    assert product["product_name"] == "3 ROSES TEA POWDER"
    assert product["brand"] == "3 ROSES"
    assert product["category"] == "food"
    assert product["mfg_date"] == "2026-01-01"
    assert product["expiry_date"] == "2027-01-01"
    assert product["detection_confidence"] is None
    assert product["bounding_box"] is None
    assert client.get("/api/v1/products", headers=headers).json()["total"] == 0


def test_ocr_first_keeps_missing_package_expiry_empty(
    client,
    monkeypatch,
):
    headers = auth_headers(client, "tea-without-expiry@example.com")
    image = np.full((300, 400, 3), 255, np.uint8)
    _, encoded = cv2.imencode(".png", image)
    monkeypatch.setattr(settings, "product_detector_mode", "ocr_first")
    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("tea.png", encoded.tobytes(), "image/png")},
        data={"ocr_text": "3 ROSES\nTEA POWDER\nMFG 01/01/2026"},
    )

    assert response.status_code == 200
    product = response.json()["product_analysis"]["products"][0]
    assert product["mfg_date"] == "2026-01-01"
    assert product["expiry_date"] is None
    assert product["best_before_date"] is None
    assert product["expiry_status"] == "UNKNOWN"


def test_ocr_image_returns_five_medicine_rows(client, monkeypatch):
    headers = auth_headers(client, "ocr@example.com")
    image = np.full((900, 1400, 3), 255, np.uint8)
    for index in range(1, 6):
        cv2.putText(
            image,
            f"Med{index} BATCH{index} QTY {index * 10} "
            f"MFG 01/0{index}/2026 EXP 01/0{index}/2027",
            (20, 100 + index * 140),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.1,
            (0, 0, 0),
            2,
            cv2.LINE_AA,
        )
    _, encoded = cv2.imencode(".png", image)
    monkeypatch.setattr(
        product_detection_service,
        "detect_products",
        lambda _: PhysicalDetection(
            status="complete",
            product_count=0,
            products=[],
            image_width=1400,
            image_height=900,
            model="test-detector",
        ),
    )

    response = client.post(
        "/api/v1/scans/analyze",
        headers=headers,
        files={"file": ("invoice.png", encoded.tobytes(), "image/png")},
    )

    assert response.status_code == 200
    result = response.json()
    assert len(result["items"]) == 5
    assert result["physical_detection"]["product_count"] == 0


def test_bulk_import_endpoint_saves_and_is_idempotent(client):
    headers = auth_headers(client, "bulk@example.com")
    items = [
        {
            "product_name": f"Medicine {index}",
            "batch_number": f"B{index}",
            "quantity": index,
            "category": "medicine",
            "mfg_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "date_source": "printed",
            "source_row_index": index,
        }
        for index in range(1, 6)
    ]
    payload = {"invoice_fingerprint": "a" * 64, "items": items}

    first = client.post("/api/v1/scans/import", headers=headers, json=payload)
    second = client.post("/api/v1/scans/import", headers=headers, json=payload)

    assert first.status_code == 200
    assert first.json()["inserted"] == 5
    assert second.status_code == 200
    assert second.json()["idempotent"] is True

    history = client.get("/api/v1/scans", headers=headers)
    assert history.json()["total"] == 5


