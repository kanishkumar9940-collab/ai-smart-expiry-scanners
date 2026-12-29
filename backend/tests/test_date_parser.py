from datetime import date

import pytest

from app.services.date_parser import parse, status


@pytest.mark.parametrize(
    "text,expected",
    [
        ("MFG 12/03/2026 EXP 11/03/2027", date(2027, 3, 11)),
        ("EXP: 02/28", date(2028, 2, 29)),
        ("USE BY 05 JAN 27", date(2027, 1, 5)),
        ("Expiry Date MAR 2027", date(2027, 3, 31)),
        ("PKD 31/08/26 BEST BEFORE 6 MONTHS", None),
        ("BEST BEFORE 9 MONTHS FROM MFD: 10.2026", date(2027, 7, 1)),
        ("EXP 2027-01-15", date(2027, 1, 15)),
        ("LOT 12/45 NET WT 100 G", None),
        ("MFG EXP 01/2025 01/2026", None),
        ("EXP 31/02/2027", None),
    ],
)
def test_expiry(text, expected):
    assert parse(text)["expiry_date"] == expected


def test_status():
    t = date(2026, 12, 22)
    assert status(date(2026, 12, 21), t) == "EXPIRED"
    assert status(t, t) == "EXPIRING_SOON"
    assert status(date(2027, 6, 1), t) == "NOT_EXPIRED"
    assert status(None, t) == "UNKNOWN"


def test_manufacturing_packing_and_expiry_dates_keep_distinct_labels():
    parsed = parse("MFG 03FEB2025 PKD 04 FEB 2025 EXP 03-02-2026")

    assert parsed["mfg_date"] == date(2025, 2, 3)
    assert parsed["packing_date"] == date(2025, 2, 4)
    assert parsed["printed_expiry_date"] == date(2026, 2, 3)


def test_month_year_expiry_uses_last_day_and_manufacturing_uses_first_day():
    parsed = parse("MFD 02/2025 EXP 02/2026")

    assert parsed["mfg_date"] == date(2025, 2, 1)
    assert parsed["expiry_date"] == date(2026, 2, 28)


def test_best_before_duration_is_not_calculated_from_packing_date_alone():
    parsed = parse("PKD 31/08/26 BEST BEFORE 6 MONTHS")

    assert parsed["mfg_date"] is None
    assert parsed["packing_date"] == date(2026, 8, 31)
    assert parsed["best_before_date"] is None


def test_best_before_duration_is_not_calculated_from_explicit_packing_reference():
    parsed = parse(
        "MFG 01/01/2026 PKD 01/02/2026 BEST BEFORE 6 MONTHS FROM PACKING"
    )

    assert parsed["best_before_date"] is None


def test_best_before_duration_calculates_only_from_manufacturing_date():
    parsed = parse("MFG 31/08/2026 BEST BEFORE 6 MONTHS")

    assert parsed["best_before_date"] == date(2027, 2, 28)
    assert parsed["source"] == "calculated"


def test_best_before_duration_stays_unknown_when_start_date_is_ambiguous():
    parsed = parse("MFG 01/01/2026 PKD 01/02/2026 BEST BEFORE 6 MONTHS")

    assert parsed["mfg_date"] == date(2026, 1, 1)
    assert parsed["packing_date"] == date(2026, 2, 1)
    assert parsed["best_before_date"] is None
    assert parsed["source"] is None


def test_best_before_after_opening_is_not_calculated_from_manufacturing_date():
    parsed = parse("MFG 01/01/2026 BEST BEFORE 12 MONTHS AFTER OPENING")

    assert parsed["best_before_date"] is None
    assert parsed["source"] is None


def test_paired_packing_and_use_by_labels_associate_two_consecutive_dates():
    parsed = parse("Lot No.: PKD/Use By: 04DEC2024/03DEC2025")

    assert parsed["packing_date"] == date(2024, 12, 4)
    assert parsed["printed_expiry_date"] == date(2025, 12, 3)


def test_status_does_not_expire_on_the_printed_expiry_day():
    today = date(2026, 12, 24)

    assert status(today, today) == "EXPIRING_SOON"
