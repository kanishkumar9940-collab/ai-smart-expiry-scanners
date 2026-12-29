import httpx

from app.schemas.scan import DetectedProduct, ProductBoundingBox
from app.services import product_ai_extraction_service, product_extraction_service


def _detection() -> DetectedProduct:
    return DetectedProduct(
        label="physical package",
        confidence=0.9,
        bounding_box=ProductBoundingBox(
            x_min=10,
            y_min=20,
            x_max=200,
            y_max=280,
        ),
    )


def test_ollama_extracts_product_attributes_from_local_ocr_text(monkeypatch):
    seen = {}

    def fake_post(url, **kwargs):
        seen["url"] = url
        seen["body"] = kwargs["json"]
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": (
                        '{"product_name":"Aavin Milk","brand":"Aavin",'
                        '"category":"food","ingredients":"Milk",'
                        '"other_information":null}'
                    )
                }
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(product_ai_extraction_service.httpx, "post", fake_post)
    result = product_ai_extraction_service.extract_product_info(
        "Aavin Milk\nBRAND: Aavin\nINGREDIENTS: Milk"
    )

    assert result.info.product_name == "Aavin Milk"
    assert result.info.brand == "Aavin"
    assert result.info.category == "food"
    assert seen["url"].endswith("/api/chat")
    assert seen["body"]["format"]["type"] == "object"
    assert "do not extract or" in seen["body"]["messages"][0]["content"].lower()


def test_invalid_ollama_fields_are_ignored_without_losing_valid_attributes(monkeypatch):
    def fake_post(url, **_kwargs):
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": (
                        '{"product_name":"Hersheys Cocoa","brand":"Hersheys",'
                        '"category":"food","ingredients":null,'
                        '"other_information":{"expiry_date":"2025-12-03"}}'
                    )
                }
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(product_ai_extraction_service.httpx, "post", fake_post)

    result = product_ai_extraction_service.extract_product_info("Hersheys Cocoa")

    assert result.info.product_name == "Hersheys Cocoa"
    assert result.info.brand == "Hersheys"
    assert result.info.other_information is None
    assert result.ignored_fields == ("other_information",)


def test_unsubstantiated_ollama_values_are_not_added_or_used_as_dates():
    source = "Aavin Milk\nMFG 01/01/2026\nBRAND: Aavin"
    current = product_extraction_service.extract_product(
        _detection(),
        source,
        0.9,
        0,
    ).model_copy(update={"product_name": None, "brand": None})
    extracted = product_ai_extraction_service.ProductAIInfo(
        product_name="Organic Premium Milk",
        brand="Aavin",
        category="food",
        ingredients="Imported vitamins",
        other_information="Best before 5 years",
    )

    result = product_ai_extraction_service.merge_grounded_info(
        current,
        extracted,
        source,
    )

    assert result.product_name is None
    assert result.brand == "Aavin"
    assert result.ingredients is None
    assert result.other_information is None
    assert result.mfg_date.isoformat() == "2026-01-01"
    assert result.expiry_date is None


def test_recipe_titles_and_recipe_ingredients_are_not_product_details():
    source = (
        "HERSHEY'S CHOCOLATE CAKE\n"
        "1 cup milk, 2 tbsp sugar\n"
        "HERSHEY'S Cocoa (Natural Unsweetened)"
    )
    current = product_extraction_service.extract_product(
        _detection(),
        source,
        0.9,
        0,
    )
    extracted = product_ai_extraction_service.ProductAIInfo(
        product_name="HERSHEY'S CHOCOLATE CAKE",
        brand="HERSHEY'S",
        category="food",
        ingredients="milk, sugar",
    )

    result = product_ai_extraction_service.merge_grounded_info(
        current,
        extracted,
        source,
    )

    assert result.product_name == "HERSHEY'S Cocoa (Natural Unsweetened)"
    assert result.ingredients is None


def test_manufacturer_name_is_not_misreported_as_product_brand():
    source = "A Unit of TCMPF Ltd.\nAavin Milk"
    current = product_extraction_service.extract_product(
        _detection(),
        source,
        0.9,
        0,
    )
    extracted = product_ai_extraction_service.ProductAIInfo(brand="TCMPF Ltd.")

    result = product_ai_extraction_service.merge_grounded_info(
        current,
        extracted,
        source,
    )

    assert result.brand is None


def test_phone_numbers_are_not_accepted_as_product_names_or_brands():
    value = "1800-425-3300 Chennai - 600 051 Madhovoram"
    source = f"TOLL FREE NO.\n{value}"
    current = product_extraction_service.extract_product(
        _detection(),
        source,
        0.9,
        0,
    )
    extracted = product_ai_extraction_service.ProductAIInfo(
        product_name=value,
        brand=value,
    )

    result = product_ai_extraction_service.merge_grounded_info(
        current,
        extracted,
        source,
    )

    assert result.product_name is None
    assert result.brand is None


def test_website_and_packaging_color_text_are_not_product_name_or_brand():
    value = "www.o gov.in Old Mahobolipuram Road"
    source = "O%Colour Sachet\n" + value
    current = product_extraction_service.extract_product(
        _detection(),
        source,
        0.9,
        0,
    )
    extracted = product_ai_extraction_service.ProductAIInfo(
        product_name=value,
        brand="O%Colour",
    )

    result = product_ai_extraction_service.merge_grounded_info(
        current,
        extracted,
        source,
    )

    assert result.product_name is None
    assert result.brand is None


def test_batch_number_instructions_are_not_accepted_as_product_name():
    value = "two letters of"
    source = f'{value} Batch Number in the Stamp For "Manufacturing Unit address"'
    current = product_extraction_service.extract_product(
        _detection(),
        source,
        0.9,
        0,
    )
    extracted = product_ai_extraction_service.ProductAIInfo(product_name=value)

    result = product_ai_extraction_service.merge_grounded_info(
        current,
        extracted,
        source,
    )

    assert result.product_name is None


def test_package_slogan_is_not_accepted_as_product_name():
    value = "Koep Your City Clean"
    current = product_extraction_service.extract_product(
        _detection(),
        value,
        0.9,
        0,
    )
    extracted = product_ai_extraction_service.ProductAIInfo(product_name=value)

    result = product_ai_extraction_service.merge_grounded_info(
        current,
        extracted,
        value,
    )

    assert result.product_name is None
