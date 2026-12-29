import json
from calendar import monthrange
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
    category: str | None = "food",
    mfg_date: str | None = None,
    packing_date: str | None = None,
    expiry_date: str | None = None,
    best_before_date: str | None = None,
) -> dict:
    return {
        "product_index": index,
        "product_name": name,
        "category": category,
        "mfg_date": mfg_date,
        "packing_date": packing_date,
        "expiry_date": expiry_date,
        "best_before_date": best_before_date,
    }


def _save_products(client, headers, products, monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(settings, "product_image_directory", str(tmp_path))
    response = client.post(
        "/api/v1/products/confirm",
        headers=headers,
        data={"payload": json.dumps({"analysis_id": str(uuid4()), "products": products})},
        files={"file": ("products.png", _image(), "image/png")},
    )
    assert response.status_code == 200, response.text


def _import_legacy_scan(client, headers) -> None:
    response = client.post(
        "/api/v1/scans/import",
        headers=headers,
        json={
            "invoice_fingerprint": "a" * 64,
            "items": [
                {
                    "product_name": "Legacy medicine record",
                    "batch_number": "B1",
                    "quantity": 1,
                    "category": "medicine",
                    "mfg_date": "2026-01-01",
                    "expiry_date": "2027-01-01",
                    "date_source": "printed",
                    "source_row_index": 1,
                }
            ],
        },
    )
    assert response.status_code == 200


def test_chat_count_uses_confirmed_product_records_only(client, monkeypatch, tmp_path):
    headers = _auth_headers(client, "chat-count@example.com")
    _save_products(
        client,
        headers,
        [
            _product(0, "Aavin Milk", "food"),
            _product(1, "Dish Soap", "other"),
            _product(2, "Old medicine category", "medicine"),
        ],
        monkeypatch,
        tmp_path,
    )
    _import_legacy_scan(client, headers)

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"question": "How many products are in my inventory?"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["query_type"] == "product_count"
    assert result["facts"]["count"] == 2
    assert [product["name"] for product in result["facts"]["products"]] == [
        "Aavin Milk",
        "Dish Soap",
    ]
    assert "2 saved" in result["answer"]


def test_chat_returns_saved_category_counts(client, monkeypatch, tmp_path):
    headers = _auth_headers(client, "chat-category@example.com")
    _save_products(
        client,
        headers,
        [
            _product(0, "Milk", "food"),
            _product(1, "Rice", "food"),
            _product(2, "Cleaning Spray", "other"),
        ],
        monkeypatch,
        tmp_path,
    )

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"question": "Show my saved products by category."},
    )

    assert response.status_code == 200
    facts = response.json()["facts"]
    assert response.json()["query_type"] == "category_counts"
    assert facts["category_counts"] == {"food": 2, "other": 1}
    assert facts["total_products"] == 3
    assert {product["name"] for product in facts["products"]} == {
        "Milk",
        "Rice",
        "Cleaning Spray",
    }
    assert "food: 2" in response.json()["answer"]


def test_chat_expiry_queries_use_saved_dates(client, monkeypatch, tmp_path):
    headers = _auth_headers(client, "chat-expiry@example.com")
    today = date.today()
    month_end = date(
        today.year,
        today.month,
        monthrange(today.year, today.month)[1],
    )
    _save_products(
        client,
        headers,
        [
            _product(0, "Milk", expiry_date=month_end.isoformat()),
            _product(1, "Expired Rice", expiry_date=(today - timedelta(days=1)).isoformat()),
        ],
        monkeypatch,
        tmp_path,
    )

    expiring = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"question": "Which products expire this month?"},
    )
    expired = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"question": "Which products have expired?"},
    )

    assert expiring.status_code == expired.status_code == 200
    assert expiring.json()["facts"]["count"] == 1
    assert expiring.json()["facts"]["products"][0]["name"] == "Milk"
    assert expired.json()["facts"]["count"] == 1
    assert expired.json()["facts"]["products"][0]["name"] == "Expired Rice"


def test_chat_reports_missing_dates_from_saved_products(client, monkeypatch, tmp_path):
    headers = _auth_headers(client, "chat-missing@example.com")
    _save_products(
        client,
        headers,
        [
            _product(0, "Unlabeled Cereal"),
            _product(
                1,
                "Complete Product",
                mfg_date="2026-01-01",
                packing_date="2026-01-02",
                expiry_date="2027-01-01",
            ),
        ],
        monkeypatch,
        tmp_path,
    )

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"question": "Which saved products are missing dates?"},
    )
    packing_dates = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"question": "How many products have no packing date?"},
    )

    assert response.status_code == packing_dates.status_code == 200
    facts = response.json()["facts"]
    assert response.json()["query_type"] == "missing_dates"
    assert facts["missing_counts"] == {
        "expiry_or_best_before": 1,
        "manufacturing": 1,
        "packing": 1,
    }
    assert [product["name"] for product in facts["products_with_any_missing_date"]] == [
        "Unlabeled Cereal"
    ]
    assert packing_dates.json()["facts"]["missing_counts"]["packing"] == 1


def test_chat_reports_earliest_expiry_and_supporting_dates(client, monkeypatch, tmp_path):
    headers = _auth_headers(client, "chat-earliest@example.com")
    _save_products(
        client,
        headers,
        [
            _product(0, "Later Juice", expiry_date="2027-05-01"),
            _product(1, "Earlier Juice", best_before_date="2027-03-01"),
        ],
        monkeypatch,
        tmp_path,
    )

    earliest = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"question": "Which product expires first?"},
    )
    dates = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"question": "Show the expiry dates for my products."},
    )

    assert earliest.status_code == dates.status_code == 200
    assert earliest.json()["facts"]["product"]["name"] == "Earlier Juice"
    assert earliest.json()["facts"]["product"]["effective_expiry_date"] == "2027-03-01"
    assert dates.json()["query_type"] == "expiry_dates"
    assert len(dates.json()["facts"]["products"]) == 2


def test_chat_inventory_is_isolated_by_user(client, monkeypatch, tmp_path):
    owner = _auth_headers(client, "chat-owner@example.com")
    other = _auth_headers(client, "chat-other@example.com")
    _save_products(
        client,
        owner,
        [_product(0, "Private Milk")],
        monkeypatch,
        tmp_path,
    )

    response = client.post(
        "/api/v1/chat",
        headers=other,
        json={"question": "How many products do I have?"},
    )

    assert response.status_code == 200
    assert response.json()["facts"]["count"] == 0
    assert response.json()["facts"]["products"] == []


def test_chat_does_not_answer_outside_food_and_household_inventory(client):
    headers = _auth_headers(client, "chat-scope@example.com")

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"question": "How many medicines are in my inventory?"},
    )

    assert response.status_code == 200
    assert response.json()["query_type"] == "unsupported"
    assert "medicine" not in response.json()["answer"].casefold()
    assert response.json()["facts"] == {}


def test_empty_inventory_questions_use_the_required_no_match_response(client):
    headers = _auth_headers(client, "chat-empty@example.com")
    questions = [
        "How many products are in my inventory?",
        "Which products expire this month?",
        "Which products have expired?",
        "Show my saved products by category.",
        "Which saved products are missing dates?",
        "Which product expires first?",
    ]
    expected = "No matching food or household products were found in your saved inventory."

    for question in questions:
        response = client.post(
            "/api/v1/chat",
            headers=headers,
            json={"question": question},
        )
        assert response.status_code == 200
        assert response.json()["answer"] == expected


def test_supported_inventory_answers_never_mention_medicine_terms(client, monkeypatch, tmp_path):
    headers = _auth_headers(client, "chat-food-only@example.com")
    today = date.today()
    month_end = date(
        today.year,
        today.month,
        monthrange(today.year, today.month)[1],
    )
    _save_products(
        client,
        headers,
        [
            _product(0, "Expired Oats", expiry_date=(today - timedelta(days=1)).isoformat()),
            _product(1, "Fresh Milk", expiry_date=month_end.isoformat()),
            _product(2, "Unlabeled Soap", "other"),
        ],
        monkeypatch,
        tmp_path,
    )
    questions = [
        "How many products are in my inventory?",
        "Which products expire this month?",
        "Which products have expired?",
        "Show my saved products by category.",
        "Which saved products are missing dates?",
        "Which product expires first?",
    ]

    for question in questions:
        response = client.post(
            "/api/v1/chat",
            headers=headers,
            json={"question": question},
        )
        assert response.status_code == 200
        answer = response.json()["answer"].casefold()
        assert not any(term in answer for term in ("medicine", "medication", "pharmacy", "drug"))
