from datetime import date
from decimal import Decimal

from app.schemas.scan import DetectedProduct, ProductBoundingBox
from app.services.product_extraction_service import extract_product


def _detection(label: str = "a physical packaged food product") -> DetectedProduct:
    return DetectedProduct(
        label=label,
        confidence=0.92,
        bounding_box=ProductBoundingBox(
            x_min=10,
            y_min=20,
            x_max=200,
            y_max=300,
        ),
    )


def test_extracts_product_fields_without_merging_packing_and_manufacturing_dates():
    product = extract_product(
        _detection(),
        (
            "Aavin Milk\n"
            "BRAND: Aavin\n"
            "MFG 01/01/2026\n"
            "PKD 05/01/2026\n"
            "EXP 01/01/2027\n"
            "BATCH: ABC123\n"
            "MRP Rs. 55.50\n"
            "NET WT 500 ml\n"
            "INGREDIENTS: Milk, vitamins"
        ),
        0.88,
        0,
    )

    assert product.product_name == "Aavin Milk"
    assert product.brand == "Aavin"
    assert product.category == "food"
    assert product.mfg_date == date(2026, 1, 1)
    assert product.packing_date == date(2026, 1, 5)
    assert product.expiry_date == date(2027, 1, 1)
    assert product.batch_number == "ABC123"
    assert product.mrp == Decimal("55.50")
    assert product.quantity == "500 ml"
    assert product.ingredients == "Milk, vitamins"
    assert product.ocr_confidence == 0.88


def test_missing_dates_stay_null_and_expiry_status_is_unknown():
    product = extract_product(
        _detection(),
        "Aavin Milk\nBRAND: Aavin",
        0.8,
        0,
    )

    assert product.mfg_date is None
    assert product.packing_date is None
    assert product.expiry_date is None
    assert product.expiry_status == "UNKNOWN"


def test_extracts_numeric_3_roses_brand_and_tea_type_from_noisy_ocr():
    product = extract_product(
        None,
        (
            "3 R0SES\n"
            "TEA POWDER\n"
            "MFG 01/01/2026\n"
            "EXP 01/01/2027"
        ),
        None,
        0,
    )

    assert product.product_name == "3 ROSES TEA POWDER"
    assert product.brand == "3 ROSES"
    assert product.category == "food"
    assert product.mfg_date == date(2026, 1, 1)
    assert product.expiry_date == date(2027, 1, 1)
    assert product.detection_confidence is None
    assert product.bounding_box is None


def test_missing_expiry_is_not_invented_for_ocr_only_product():
    product = extract_product(
        None,
        "3 ROSES\nTEA POWDER\nMFG 01/01/2026",
        None,
        0,
    )

    assert product.mfg_date == date(2026, 1, 1)
    assert product.expiry_date is None
    assert product.best_before_date is None
    assert product.expiry_status == "UNKNOWN"


def test_best_before_duration_is_calculated_from_a_labeled_start_date():
    product = extract_product(
        _detection(),
        "Aavin Milk\nMFG 31/08/2026\nBEST BEFORE 6 MONTHS",
        0.8,
        0,
    )

    assert product.mfg_date == date(2026, 8, 31)
    assert product.packing_date is None
    assert product.best_before_date == date(2027, 2, 28)


def test_extracts_batch_value_when_ocr_interleaves_packing_and_use_by_labels():
    product = extract_product(
        _detection(),
        "Lot No.: PKD/Use By: H33924K 04DEC2024/03DEC2025 MRP 360.00",
        0.9,
        0,
    )

    assert product.batch_number == "H33924K"


def test_ignores_recipe_title_and_returns_the_branded_cocoa_product_name():
    product = extract_product(
        _detection("a physical medicine bottle"),
        (
            "HOT MILK HERSHEY'S Cocoa (Natural Unsweetened) *Suggested recipe\n"
            "HERSHEY'S CHOCOLATE CAKE\n"
            "Preheat oven to 175 degrees. (incluive of MRP: 360.00)"
        ),
        0.9,
        0,
    )

    assert product.product_name == "HERSHEY'S Cocoa (Natural Unsweetened)"
    assert product.brand == "HERSHEY'S"
    assert product.category == "food"


def test_extracts_ingredients_after_inline_label_without_nutritional_text():
    product = extract_product(
        _detection(),
        (
            "Serving Size: 200 ml Ingredients: Milk & Milk Solids "
            "Nutritional Information (Approx.)"
        ),
        0.9,
        0,
    )

    assert product.ingredients == "Milk & Milk Solids"


def test_does_not_use_phone_numbers_as_product_names():
    product = extract_product(
        _detection(),
        "TOLL FREE NO.\n1800-425-3300 Chennai - 600 051 Madhovoram Milk Colony",
        0.9,
        0,
    )

    assert product.product_name is None


def test_does_not_use_website_or_branding_nutrition_text_as_product_name():
    product = extract_product(
        _detection(),
        (
            "O%Colour Sachet S.N.F. 9.0%\n"
            "Website: aavincomplaints@gmail.com\n"
            "www.o gov.in Old Mahobolipuram Road, Chennai"
        ),
        0.9,
        0,
    )

    assert product.product_name is None


def test_does_not_use_batch_number_instructions_as_product_name():
    product = extract_product(
        _detection(),
        'two letters of Batch Number in the Stamp For "Manufacturing Unit address"',
        0.9,
        0,
    )

    assert product.product_name is None


def test_does_not_use_package_slogans_or_packaging_manufacturer_as_product_name():
    product = extract_product(
        _detection(),
        "Koep Your City Clean\njhe Mld. by: RLOSSOM PLASTICS AND PACKAGING COMPASYPVI L",
        0.9,
        0,
    )

    assert product.product_name is None


def test_ignores_aavin_help_text_and_non_batch_word():
    product = extract_product(
        _detection(),
        (
            "O%Colour Sachet S.N.F. 9.0%\n"
            "soe\n"
            "Batch No. For Card Holder\n"
            "Use By Date\n"
            "For Feedback a suggestions, Write to the Manufactured\n"
            "by address or please Manufactured by\n"
            "Nutrients Energy Serving Size 200 ml Ingredients: Milk & Milk Solids\n"
            "Also Available\n"
            "0.0 00 Toned Milk"
        ),
        0.9,
        0,
    )

    assert product.product_name is None
    assert product.batch_number is None
    assert product.expiry_date is None
