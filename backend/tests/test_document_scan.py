import cv2
import numpy as np

from app.core.config import settings
from app.core.security import create_access_token
from app.services.image_service import process_document_scan


def _encoded_image(image: np.ndarray) -> bytes:
    success, data = cv2.imencode(".png", image)
    assert success
    return data.tobytes()


def test_document_scan_detects_and_corrects_page_boundary():
    image = np.full((600, 800, 3), 45, dtype=np.uint8)
    page = np.array([[120, 60], [690, 100], [650, 520], [90, 480]], dtype=np.int32)
    cv2.fillConvexPoly(image, page, (245, 245, 245))
    for y in range(150, 400, 40):
        cv2.line(image, (180, y), (560, y + 25), (30, 30, 30), 3)

    processed, detected = process_document_scan(_encoded_image(image))
    result = cv2.imdecode(np.frombuffer(processed, np.uint8), cv2.IMREAD_GRAYSCALE)

    assert detected
    assert result is not None
    assert result.shape[1] < image.shape[1]
    assert result.shape[0] < image.shape[0]


def test_document_scan_enhances_image_when_no_page_boundary_is_found():
    image = np.full((400, 600, 3), 180, dtype=np.uint8)

    processed, detected = process_document_scan(_encoded_image(image))
    result = cv2.imdecode(np.frombuffer(processed, np.uint8), cv2.IMREAD_GRAYSCALE)

    assert not detected
    assert result is not None
    assert result.shape == (400, 600)


def test_document_process_endpoint_requires_auth_and_returns_processed_image(client):
    registration = client.post(
        "/api/v1/auth/register",
        headers={"Origin": settings.cors_origin},
        json={"email": "document@example.com", "password": "password123"},
    )
    headers = {
        "Authorization": f"Bearer {create_access_token(registration.json()['user']['id'])}"
    }
    image = _encoded_image(np.full((400, 600, 3), 180, dtype=np.uint8))

    client.cookies.clear()
    unauthorized = client.post(
        "/api/v1/scans/document/process",
        files={"file": ("capture.png", image, "image/png")},
    )
    response = client.post(
        "/api/v1/scans/document/process",
        headers=headers,
        files={"file": ("capture.png", image, "image/png")},
    )

    assert unauthorized.status_code == 401
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["x-document-detected"] == "false"
    assert response.content.startswith(b"\xff\xd8")


def test_document_detection_header_is_exposed_to_frontend_origin(client):
    registration = client.post(
        "/api/v1/auth/register",
        headers={"Origin": settings.cors_origin},
        json={"email": "cors@example.com", "password": "password123"},
    )
    response = client.post(
        "/api/v1/scans/document/process",
        headers={
            "Authorization": f"Bearer {create_access_token(registration.json()['user']['id'])}",
            "Origin": "http://localhost:5173",
        },
        files={
            "file": (
                "capture.png",
                _encoded_image(np.full((400, 600, 3), 180, dtype=np.uint8)),
                "image/png",
            )
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["access-control-expose-headers"] == "X-Document-Detected"
