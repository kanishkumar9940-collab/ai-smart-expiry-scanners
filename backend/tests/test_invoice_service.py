import pytest

from app.services.invoice_service import extract_items


def test_packaging_instructions_are_not_extracted_as_separate_products():
    text = (
        "Aavin Milk\n"
        "Two letters of Batch Number in the Stamp\n"
        "Manufactured by Dairy Company Private Limited"
    )

    items = extract_items(text)

    assert len(items) == 1
    assert items[0].batch_number is None


@pytest.mark.parametrize(
    ("text", "expected_items"),
    [
        (
            "Milk packet A MFG 01/01/2026 EXP 01/01/2027\n"
            "Milk packet B MFG 02/01/2026 EXP 02/01/2027",
            2,
        ),
        (
            "Milk MFG 01/01/2026 EXP 01/01/2027\n"
            "Cocoa MFG 02/01/2026 EXP 02/01/2027\n"
            "Yogurt MFG 03/01/2026 EXP 03/01/2027",
            3,
        ),
    ],
)
def test_distinct_dated_product_rows_remain_separate(text, expected_items):
    assert len(extract_items(text)) == expected_items
