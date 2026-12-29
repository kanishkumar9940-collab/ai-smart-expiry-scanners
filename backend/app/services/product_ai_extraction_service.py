import json
import re
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.schemas.scan import Category, ProductPreview


class ProductAIInfo(BaseModel):
    product_name: str | None = None
    brand: str | None = None
    category: Category | None = None
    ingredients: str | None = None
    other_information: str | None = None


class ProductAIExtractionError(Exception):
    pass


@dataclass(frozen=True)
class ProductAIExtractionResult:
    info: ProductAIInfo
    ignored_fields: tuple[str, ...] = ()


def extract_product_info(text: str) -> ProductAIExtractionResult:
    if not text.strip():
        return ProductAIExtractionResult(ProductAIInfo())

    try:
        response = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/chat",
            json={
                "model": settings.ollama_model,
                "stream": False,
                "format": ProductAIInfo.model_json_schema(),
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Extract product information only from the supplied OCR text. "
                            "Return one JSON object with product_name, brand, category, "
                            "ingredients, and other_information. Use null when a value is "
                            "not explicitly supported by the text. Do not infer or invent "
                            "brands, ingredients, or product details. Ignore recipe titles, "
                            "recipes, cooking instructions, and recipe ingredients; only "
                            "extract package ingredients when an Ingredients label is present. "
                            "The product name must identify the photographed package, not a "
                            "recipe, slogan, or promotional heading. Do not extract or "
                            "calculate any dates; date parsing is handled separately. "
                            "category must be food, medicine, cosmetic, other, or null."
                        ),
                    },
                    {"role": "user", "content": text},
                ],
            },
            timeout=20.0,
        )
        response.raise_for_status()
        payload = response.json()
        content = payload["message"]["content"]
        decoded = json.loads(content)
        if not isinstance(decoded, dict):
            raise ValueError("Ollama product response must be a JSON object")
        allowed_fields = ProductAIInfo.model_fields
        ignored_fields = tuple(
            field for field in decoded if field not in allowed_fields
        )
        values = {}
        for field in allowed_fields:
            value = decoded.get(field)
            if field == "category":
                if value is not None and (
                    not isinstance(value, str)
                    or value not in {"food", "medicine", "cosmetic", "other"}
                ):
                    ignored_fields += (field,)
                    value = None
            elif value is not None and not isinstance(value, str):
                ignored_fields += (field,)
                value = None
            values[field] = value
        return ProductAIExtractionResult(
            info=ProductAIInfo.model_validate(values),
            ignored_fields=ignored_fields,
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError, ValidationError) as exc:
        raise ProductAIExtractionError(
            "Local Ollama product extraction failed"
        ) from exc


def merge_grounded_info(
    current: ProductPreview,
    extracted: ProductAIInfo,
    source_text: str,
) -> ProductPreview:
    normalized_source = _normalize(source_text)
    changes: dict[str, str | Category] = {}
    for field in ("product_name", "brand", "ingredients", "other_information"):
        if getattr(current, field) is None:
            value = getattr(extracted, field)
            normalized_value = _normalize(value or "")
            if field == "brand" and _is_manufacturer_mention(value or "", source_text):
                continue
            if field in {"product_name", "brand"} and _PHONE_NUMBER_RE.search(
                value or ""
            ):
                continue
            if field in {"product_name", "brand"} and _PACKAGE_TEXT_NOISE_RE.search(
                value or ""
            ):
                continue
            if field == "ingredients" and not re.search(
                r"\bINGREDIENTS?\s*[:=-]",
                source_text,
                re.IGNORECASE | re.MULTILINE,
            ):
                continue
            if field in {"product_name", "ingredients"} and _RECIPE_CONTENT_RE.search(
                value or ""
            ):
                continue
            if normalized_value and normalized_value in normalized_source:
                changes[field] = " ".join(value.split())

    if current.category is None and extracted.category:
        evidence = {
            "food": r"\b(?:milk|dairy|food|snack|ingredient|beverage|drink)\b",
            "medicine": r"\b(?:tablet|capsule|medicine|medicinal|drug|pharma)\b",
            "cosmetic": r"\b(?:cosmetic|cream|lotion|shampoo|conditioner|makeup)\b",
            "other": r"\b(?:package|product|bottle|container|grocery)\b",
        }[extracted.category]
        if re.search(evidence, source_text, re.IGNORECASE):
            changes["category"] = extracted.category
    return current.model_copy(update=changes)


def _normalize(value: str) -> str:
    return re.sub(r"[\W_]+", "", value.casefold())


def _is_manufacturer_mention(value: str, source_text: str) -> bool:
    normalized_value = _normalize(value)
    return any(
        normalized_value in _normalize(line)
        and re.search(
            r"\b(?:A\s+UNIT\s+OF|MANUFACTURED\s+BY|MANUFACTURER)\b",
            line,
            re.IGNORECASE,
        )
        for line in source_text.splitlines()
    )


_RECIPE_CONTENT_RE = re.compile(
    r"\b(?:RECIPE|CAKE|PREHEAT|BAKING|BAKE|GREASE|GARNISH|SERVE|"
    r"MIX|STIR|CUPS?|TSP|TBSP|TABLESPOONS?)\b",
    re.IGNORECASE,
)
_PHONE_NUMBER_RE = re.compile(r"\+?\d[\d().\s-]{6,}\d")
_PACKAGE_TEXT_NOISE_RE = re.compile(
    r"\b(?:COLOU?R|SNF|FSSAI|WEBSITE|TOLL\s*FREE|CUSTOMER\s*CARE|"
    r"SUPPORT|ADDRESS|SUGGESTIONS?|FEEDBACK|CITY\s+CLEAN|"
    r"TWO\s+LETTERS?\s+OF|STAMP|PLASTICS|PACKAGING|COMPANY|LIMITED|PVT)\b|"
    r"^\s*(?:https?://|www\.)",
    re.IGNORECASE,
)
