from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.models.invoice_import import InvoiceImport
from app.models.scan import Scan
from app.models.user import User
from app.schemas.scan import BulkImportRequest, ImportItem
from app.services.import_service import ImportService


def _create_test_user(db):
    user = User(email=f"{uuid4()}@example.test", password_hash="test-hash")
    db.add(user)
    db.commit()
    return user.id


def _request(fingerprint: str, items: list[dict]) -> BulkImportRequest:
    return BulkImportRequest(
        invoice_fingerprint=fingerprint,
        items=[ImportItem(**item) for item in items],
    )


def _item(index: int, *, batch: str, quantity: int = 10, expiry: str = "2027-01-01"):
    return {
        "product_name": f"Medicine {index}",
        "batch_number": batch,
        "quantity": quantity,
        "category": "medicine",
        "mfg_date": "2026-01-01",
        "expiry_date": expiry,
        "date_source": "printed",
        "ocr_text": f"Medicine {index} batch {batch}",
        "source_row_index": index,
    }


def test_bulk_import_saves_all_five_items():
    db = SessionLocal()
    user_id = _create_test_user(db)
    request = _request(
        "a" * 64,
        [_item(index, batch=f"B{index}") for index in range(1, 6)],
    )

    result = ImportService(db).import_items(user_id, request)

    assert result.inserted == 5
    assert result.rejected == 0
    assert db.query(Scan).filter(Scan.user_id == user_id).count() == 5
    db.close()


def test_reupload_is_idempotent_and_does_not_double_quantity():
    db = SessionLocal()
    user_id = _create_test_user(db)
    request = _request("b" * 64, [_item(1, batch="B1", quantity=10)])
    service = ImportService(db)

    first = service.import_items(user_id, request)
    second = service.import_items(user_id, request)

    assert first.inserted == 1
    assert second.idempotent is True
    scan = db.query(Scan).filter(Scan.user_id == user_id).one()
    assert scan.quantity == 10
    assert db.query(Scan).filter(Scan.user_id == user_id).count() == 1
    db.close()


def test_concurrent_fingerprint_conflict_returns_committed_import(monkeypatch):
    db = SessionLocal()
    user_id = _create_test_user(db)
    request = _request("k" * 64, [_item(1, batch="B1")])
    service = ImportService(db)
    first = service.import_items(user_id, request)
    existing = service.import_repo.get_by_fingerprint(user_id, request.invoice_fingerprint)
    lookups = 0

    def get_existing_after_conflict(*args):
        nonlocal lookups
        lookups += 1
        return None if lookups == 1 else existing

    def fail_duplicate_insert(*args):
        raise IntegrityError("insert invoice import", {}, RuntimeError("duplicate"))

    monkeypatch.setattr(service.import_repo, "get_by_fingerprint", get_existing_after_conflict)
    monkeypatch.setattr(service.import_repo, "create", fail_duplicate_insert)

    replay = service.import_items(user_id, request)

    assert replay.idempotent is True
    assert replay.inserted == first.inserted == 1
    assert db.query(Scan).filter(Scan.user_id == user_id).count() == 1
    db.close()


def test_bulk_import_rolls_back_all_changes_on_database_error(monkeypatch):
    db = SessionLocal()
    user_id = _create_test_user(db)
    request = _request(
        "r" * 64,
        [_item(1, batch="B1"), _item(2, batch="B2")],
    )
    service = ImportService(db)
    original_add = service.scan_repo.add
    add_calls = 0

    def fail_on_second_row(user_id, data):
        nonlocal add_calls
        add_calls += 1
        if add_calls == 2:
            raise IntegrityError("insert scan", {}, RuntimeError("test failure"))
        return original_add(user_id, data)

    monkeypatch.setattr(service.scan_repo, "add", fail_on_second_row)

    with pytest.raises(IntegrityError):
        service.import_items(user_id, request)

    assert db.query(InvoiceImport).filter_by(user_id=user_id).count() == 0
    assert db.query(Scan).filter_by(user_id=user_id).count() == 0
    db.close()


def test_different_batches_remain_separate():
    db = SessionLocal()
    user_id = _create_test_user(db)
    request = _request(
        "c" * 64,
        [
            _item(1, batch="B1"),
            _item(1, batch="B2"),
        ],
    )

    result = ImportService(db).import_items(user_id, request)

    assert result.inserted == 2
    assert db.query(Scan).filter(Scan.user_id == user_id).count() == 2
    db.close()


def test_matching_record_updates_quantity_without_adding():
    db = SessionLocal()
    user_id = _create_test_user(db)
    first = _request("f" * 64, [_item(1, batch="B1", quantity=10)])
    second = _request("g" * 64, [_item(1, batch="B1", quantity=25)])

    ImportService(db).import_items(user_id, first)
    result = ImportService(db).import_items(user_id, second)

    assert result.updated == 1
    scan = db.query(Scan).filter(Scan.user_id == user_id).one()
    assert scan.quantity == 25
    assert db.query(Scan).filter(Scan.user_id == user_id).count() == 1
    db.close()


def test_matching_record_without_changes_is_unchanged():
    db = SessionLocal()
    user_id = _create_test_user(db)
    first = _request("h" * 64, [_item(1, batch="B1", quantity=10)])
    second = _request("i" * 64, [_item(1, batch="B1", quantity=10)])

    ImportService(db).import_items(user_id, first)
    result = ImportService(db).import_items(user_id, second)

    assert result.unchanged == 1
    assert db.query(Scan).filter(Scan.user_id == user_id).count() == 1
    db.close()


def test_missing_expiry_is_rejected_but_valid_items_are_saved():
    db = SessionLocal()
    user_id = _create_test_user(db)
    invalid = _item(1, batch="B1")
    invalid["expiry_date"] = None
    request = _request(
        "d" * 64,
        [invalid, _item(2, batch="B2")],
    )

    result = ImportService(db).import_items(user_id, request)

    assert result.inserted == 1
    assert result.rejected == 1
    assert result.rejected_items[0].reason == "Expiry date is required"
    assert db.query(Scan).filter(Scan.user_id == user_id).count() == 1
    db.close()


def test_same_fingerprint_is_isolated_by_user():
    db = SessionLocal()
    request = _request("e" * 64, [_item(1, batch="B1")])

    first_user = _create_test_user(db)
    second_user = _create_test_user(db)
    first = ImportService(db).import_items(first_user, request)
    second = ImportService(db).import_items(second_user, request)

    assert first.inserted == 1
    assert second.inserted == 1
    assert db.query(InvoiceImport).count() == 2
    db.close()


@pytest.mark.parametrize(
    "item,reason",
    [
        ({}, "Medicine name is required"),
        (
            {
                "product_name": "Medicine",
                "expiry_date": "2026-01-01",
                "mfg_date": "2027-01-01",
            },
            "Expiry date cannot be before manufacturing date",
        ),
    ],
)
def test_invalid_import_item_is_explicitly_rejected(item, reason):
    db = SessionLocal()
    user_id = _create_test_user(db)
    request = _request("j" * 64, [item])

    result = ImportService(db).import_items(user_id, request)

    assert result.rejected == 1
    assert result.rejected_items[0].reason == reason
    assert db.query(Scan).filter(Scan.user_id == user_id).count() == 0
    db.close()
