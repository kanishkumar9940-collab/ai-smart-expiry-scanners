import json
from datetime import date, timedelta
from uuid import UUID, uuid4

import cv2
import numpy as np

from app.core.config import settings
from app.core.security import create_access_token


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
        np.full((20, 20, 3), 255, dtype=np.uint8),
    )
    assert success
    return encoded.tobytes()


def _product(
    index: int,
    name: str,
    expiry_date: str | None = None,
    best_before_date: str | None = None,
    category: str = "food",
    quantity: str = "500 g",
) -> dict:
    return {
        "product_index": index,
        "product_name": name,
        "category": category,
        "quantity": quantity,
        "expiry_date": expiry_date,
        "best_before_date": best_before_date,
    }


def _confirm(client, headers, products, image: bytes):
    return client.post(
        "/api/v1/products/confirm",
        headers=headers,
        data={"payload": json.dumps({"analysis_id": str(uuid4()), "products": products})},
        files={"file": ("products.png", image, "image/png")},
    )


def test_dashboard_summarizes_confirmed_products_and_updates_after_save(
    client,
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(settings, "product_image_directory", str(tmp_path))
    headers = _auth_headers(client, "dashboard-products@example.com")
    today = date.today()
    soon_date = today + timedelta(days=settings.expiring_soon_days)
    image = _image()

    saved = _confirm(
        client,
        headers,
        [
            _product(0, "Expired Oats", (today - timedelta(days=1)).isoformat()),
            _product(1, "Soon Milk", best_before_date=soon_date.isoformat()),
            _product(2, "Undated Soap"),
        ],
        image,
    )
    assert saved.status_code == 200

    history = client.get("/api/v1/products", headers=headers)
    dashboard = client.get("/api/v1/dashboard/summary", headers=headers)

    assert history.status_code == dashboard.status_code == 200
    assert history.json()["total"] == 3
    summary = dashboard.json()
    assert summary["total_products"] == history.json()["total"]
    assert summary["expired"] == 1
    assert summary["expiring_soon"] == 1
    assert summary["not_expired"] == 0
    assert summary["unknown"] == 1
    assert summary["expiring_soon_days"] == settings.expiring_soon_days
    assert summary["expiring_soon_items"][0]["product_name"] == "Soon Milk"
    assert summary["expiring_soon_items"][0]["expiry_date"] == soon_date.isoformat()

    added = _confirm(
        client,
        headers,
        [
            _product(
                0,
                "Shelf-Stable Rice",
                (today + timedelta(days=settings.expiring_soon_days + 1)).isoformat(),
            )
        ],
        image,
    )
    assert added.status_code == 200

    updated_history = client.get("/api/v1/products", headers=headers)
    updated_dashboard = client.get("/api/v1/dashboard/summary", headers=headers)
    assert updated_history.json()["total"] == 4
    assert updated_dashboard.json()["total_products"] == updated_history.json()["total"]
    assert updated_dashboard.json()["not_expired"] == 1
    assert (
        sum(
            updated_dashboard.json()[key]
            for key in ("expired", "expiring_soon", "not_expired", "unknown")
        )
        == 4
    )


def test_dashboard_includes_confirmed_products_and_imported_scans(
    client,
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(settings, "product_image_directory", str(tmp_path))
    headers = _auth_headers(client, "dashboard-all-records@example.com")
    today = date.today()
    image = _image()

    product = _confirm(
        client,
        headers,
        [
            _product(
                0,
                "Medicine Bottle",
                (today + timedelta(days=31)).isoformat(),
                category="medicine",
                quantity="10 tablets",
            )
        ],
        image,
    )
    scan = client.post(
        "/api/v1/scans/import",
        headers=headers,
        json={
            "invoice_fingerprint": "c" * 64,
            "items": [
                {
                    "product_name": "Imported Cereal",
                    "quantity": 2,
                    "category": "food",
                    "expiry_date": (today + timedelta(days=7)).isoformat(),
                    "date_source": "printed",
                    "source_row_index": 0,
                }
            ],
        },
    )

    assert product.status_code == scan.status_code == 200
    assert product.json()["items"][0]["id"]
    assert product.json()["items"][0]["product_name"] == "Medicine Bottle"
    assert client.get("/api/v1/products", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/scans", headers=headers).json()["total"] == 1

    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    notifications = {item["product_name"]: item for item in summary["notifications"]}

    assert summary["total_products"] == 2
    assert summary["expiring_soon"] == 1
    assert summary["not_expired"] == 1
    assert notifications["Medicine Bottle"]["record_type"] == "product"
    assert notifications["Medicine Bottle"]["category"] == "medicine"
    assert notifications["Medicine Bottle"]["quantity"] == "10 tablets"
    assert notifications["Imported Cereal"]["record_type"] == "scan"
    assert notifications["Imported Cereal"]["category"] == "food"
    assert notifications["Imported Cereal"]["quantity"] == "2"
    assert notifications["Imported Cereal"]["status"] == "EXPIRING_WITHIN_7_DAYS"


def test_dashboard_notifications_use_expiry_and_best_before_boundaries(
    client,
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(settings, "product_image_directory", str(tmp_path))
    headers = _auth_headers(client, "dashboard-notifications@example.com")
    today = date.today()
    image = _image()
    products = [
        _product(0, "Expired Oats", (today - timedelta(days=1)).isoformat()),
        _product(1, "Expires Today", today.isoformat()),
        _product(2, "Week Milk", (today + timedelta(days=7)).isoformat()),
        _product(3, "Eight Day Soap", best_before_date=(today + timedelta(days=8)).isoformat()),
        _product(4, "Thirty Day Rice", (today + timedelta(days=30)).isoformat()),
        _product(5, "Shelf Stable Flour", (today + timedelta(days=31)).isoformat()),
        _product(6, "Undated Cereal"),
    ]

    saved = _confirm(client, headers, products, image)
    assert saved.status_code == 200
    response = client.get("/api/v1/dashboard/summary", headers=headers)

    assert response.status_code == 200
    notifications = {item["product_name"]: item for item in response.json()["notifications"]}
    assert notifications["Expired Oats"]["status"] == "EXPIRED"
    assert notifications["Expired Oats"]["days_remaining"] == -1
    assert notifications["Expires Today"]["status"] == "EXPIRING_WITHIN_7_DAYS"
    assert notifications["Expires Today"]["days_remaining"] == 0
    assert notifications["Week Milk"]["status"] == "EXPIRING_WITHIN_7_DAYS"
    assert notifications["Week Milk"]["days_remaining"] == 7
    assert notifications["Eight Day Soap"]["status"] == "EXPIRING_WITHIN_30_DAYS"
    assert notifications["Eight Day Soap"]["expiry_date"] == (today + timedelta(days=8)).isoformat()
    assert notifications["Thirty Day Rice"]["status"] == "EXPIRING_WITHIN_30_DAYS"
    assert notifications["Shelf Stable Flour"]["status"] == "VALID"
    assert notifications["Undated Cereal"]["status"] == "UNKNOWN"
    assert notifications["Undated Cereal"]["expiry_date"] is None
    assert notifications["Undated Cereal"]["days_remaining"] is None


def test_dashboard_notifications_are_scoped_to_the_authenticated_user(
    client,
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(settings, "product_image_directory", str(tmp_path))
    owner = _auth_headers(client, "dashboard-notification-owner@example.com")
    other_user = _auth_headers(client, "dashboard-notification-other@example.com")
    saved = _confirm(
        client,
        owner,
        [_product(0, "Private Milk", (date.today() + timedelta(days=3)).isoformat())],
        _image(),
    )
    assert saved.status_code == 200

    owner_summary = client.get("/api/v1/dashboard/summary", headers=owner)
    other_summary = client.get("/api/v1/dashboard/summary", headers=other_user)

    assert owner_summary.status_code == other_summary.status_code == 200
    assert [item["product_name"] for item in owner_summary.json()["notifications"]] == [
        "Private Milk"
    ]
    assert other_summary.json()["total_products"] == 0
    assert other_summary.json()["notifications"] == []
