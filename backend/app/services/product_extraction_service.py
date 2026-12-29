import re
from datetime import date
from decimal import Decimal, InvalidOperation

from app.core.config import settings
from app.schemas.scan import DetectedProduct, ProductPreview
from app.services import date_parser

PRODUCT_NAME_RE = re.compile(
    r"^\s*(?:PRODUCT\s*NAME|PRODUCT)\s*[:=-]\s*(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
BRAND_RE = re.compile(r"^\s*BRAND\s*[:=-]\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)
BATCH_RE = re.compile(
    r"\b(?:BATCH|LOT)(?:\s*(?:NO|NUMBER|#)\.?)?\s*[:=#-]?\s*"
    r"(?:(?:PKD|PACKED(?:\s+ON)?)\s*/\s*(?:USE\s*BY|EXP(?:IRY)?)"
    r"\s*[:=#-]?\s*)?"
    r"([A-Z0-9][A-Z0-9._/-]*)",
    re.IGNORECASE,
)
MRP_RE = re.compile(
    r"\b(?:M\.?\s*R\.?\s*P\.?|MAX(?:IMUM)?\s+RETAIL\s+PRICE)\s*"
    r"[:=-]?\s*(?:(?:RS\.?|INR)\s*)?(?:₹\s*)?([\d,]+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)
QUANTITY_RE = re.compile(
    r"\b(?:NET\s*(?:WT|WEIGHT|CONTENT|QTY)|QUANTITY)\s*[:=-]?\s*"
    r"(\d+(?:[.,]\d+)?\s*(?:KG|G|MG|ML|L|LT|PCS?|TABLETS?|CAPSULES?)?)",
    re.IGNORECASE,
)
INGREDIENTS_RE = re.compile(
    r"\bINGREDIENTS?\s*[:=-]\s*(.+?)"
    r"(?=\s+\b(?:NUTRITIONAL\s+INFORMATION|NUTRITION|MRP|BATCH|LOT)\b|$)",
    re.IGNORECASE | re.MULTILINE,
)
METADATA_LINE_RE = re.compile(
    r"\b(?:MFG|MFD|MANUFACTUR(?:E|ED|ING)?|PKD|PACKED|EXP|EXPIRY|"
    r"USE\s*BY|BEST\s*BEFORE|BATCH|LOT|MRP|NET\s*(?:WT|WEIGHT)|"
    r"INGREDIENTS?|NUTRITION|BARCODE|QR|WEBSITE|E-?MAIL|FSSAI|"
    r"TOLL\s*FREE|CUSTOMER\s*CARE|SUPPORT|ADDRESS)\b",
    re.IGNORECASE,
)
NAME_CUTOFF_RE = re.compile(
    r"\b(?:BRAND|MFG|MFD|MANUFACTUR(?:E|ED|ING)?|PKD|PACKED|EXP|EXPIRY|"
    r"USE\s*BY|BEST\s*BEFORE|BATCH|LOT|MRP|NET\s*(?:WT|WEIGHT)|"
    r"INGREDIENTS?|NUTRITION|BARCODE|QR|SUGGESTED\s+RECIPE)\b",
    re.IGNORECASE,
)
PRODUCT_NAME_NOISE_RE = re.compile(
    r"\b(?:HOT\s+MILK|PERFECTLY\s+CHOCOLATE|SUGGESTED\s+RECIPE|"
    r"CHOCOLATE\s+CAKE|COLOUR\s+SACHET|ALSO\s+AVAILABLE|S\.?N\.?F\.?|"
    r"CALORIES?|NUTRIENTS?|PREHEAT|BAKING|BAKE|GREASE|GARNISH|"
    r"SERVE|MIX|STIR|CUPS?|TSP|TBSP|INCL(?:US|U)IVE\s+OF|TAXES|"
    r"IMAGES?\s+ARE\s+INDICATIVE|FOR\s+FEEDBACK|SUGGESTIONS?|"
    r"WRITE\s+TO|BY\s+ADDRESS|CUSTOMER\s+CARE|SUPPORT\s+CELL|"
    r"TOLL\s*FREE|WEBSITE|E-?MAIL|FSSAI|NUTRITIONAL|SERVING\s+SIZE|"
    r"TOTAL\s+FAT|PROTEIN|%RDA|COLOU?R|CITY\s+CLEAN|"
    r"TWO\s+LETTERS?\s+OF|STAMP|PLASTICS|PACKAGING|COMPANY|LIMITED|PVT|"
    r"UNIT\s+ADDRESS)\b",
    re.IGNORECASE,
)
PHONE_NUMBER_RE = re.compile(r"^\+?\d[\d().\s-]{6,}")
URL_PREFIX_RE = re.compile(r"^(?:https?://|www\.)", re.IGNORECASE)
BRANDED_PRODUCT_RE = re.compile(
    r"\b(?=([A-Z][A-Z0-9&.-]{1,}(?:['’][A-Z0-9&.-]+)?"
    r"(?:\s+[A-Z][A-Z0-9&.-]{1,}(?:['’][A-Z0-9&.-]+)?){0,2}\s+"
    r"(?i:COCOA|MILK|JUICE|COFFEE|TEA|BISCUITS?|SOAP|CREAM|SHAMPOO|"
    r"YOGH?URT|CHEESE|BUTTER|FLOUR|SUGAR|OIL|DETERGENT)"
    r"(?:\s*\([^)\n]{1,60}\))?))"
)
NUMBERED_BRANDED_PRODUCT_RE = re.compile(
    r"\b[1-9]\d?\s*[A-Z][A-Z0-9&.'-]*(?:\s+[A-Z][A-Z0-9&.'-]*){0,2}\s+"
    r"(?:TEA\s+POWDER|TEA|COFFEE|MILK|JUICE|BISCUITS?|SOAP|CREAM|SHAMPOO|"
    r"YOGH?URT|CHEESE|BUTTER|FLOUR|SUGAR|OIL|DETERGENT)\b",
    re.IGNORECASE,
)
THREE_ROSES_OCR_RE = re.compile(r"\b3\s+R[O0]S[E3]S\b", re.IGNORECASE)


def _clean(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = " ".join(value.strip(" \t:;,.|-").split())
    return cleaned[:200] or None


def _product_name(text: str) -> str | None:
    explicit = PRODUCT_NAME_RE.search(text)
    if explicit:
        return _clean(explicit.group(1))
    numbered_branded = next(
        (
            match
            for match in NUMBERED_BRANDED_PRODUCT_RE.finditer(text)
            if not PRODUCT_NAME_NOISE_RE.search(match.group())
        ),
        None,
    )
    if numbered_branded:
        return _clean(numbered_branded.group())
    branded_candidates = [
        match.group(1)
        for match in BRANDED_PRODUCT_RE.finditer(text)
        if not PRODUCT_NAME_NOISE_RE.search(match.group(1))
    ]
    if branded_candidates:
        return _clean(min(branded_candidates, key=len))
    for line in text.splitlines():
        candidate = " ".join(NAME_CUTOFF_RE.split(line, maxsplit=1)[0].split())
        if (
            4 <= len(candidate) <= 100
            and re.search(r"[A-Z]", candidate, re.IGNORECASE)
            and not METADATA_LINE_RE.search(candidate)
            and not PRODUCT_NAME_NOISE_RE.search(candidate)
            and not URL_PREFIX_RE.match(candidate)
            and not re.match(
                r"^\d+(?:[.,]\d+)?\s*(?:CUPS?|TSP|TBSP|ML|GRAMS?)\b",
                candidate,
                re.IGNORECASE,
            )
            and not re.match(
                r"^\d+(?:[.,]\d+)?\s+\d+(?:[.,]\d+)?(?:\s|$)",
                candidate,
            )
            and not PHONE_NUMBER_RE.match(candidate)
        ):
            return _clean(candidate)
    return None


def _brand_from_product_name(product_name: str | None) -> str | None:
    if not product_name:
        return None
    match = re.match(
        r"^(.+?)\s+(?:COCOA|MILK|JUICE|COFFEE|TEA|BISCUITS?|SOAP|CREAM|"
        r"SHAMPOO|YOGH?URT|CHEESE|BUTTER|FLOUR|SUGAR|OIL|DETERGENT)\b",
        product_name,
        re.IGNORECASE,
    )
    return _clean(match.group(1)) if match else None


def _category(label: str, text: str) -> str | None:
    for sample in (text, label):
        sample = sample.casefold()
        if re.search(r"\b(?:tablet|capsule|medicine|medicinal|drug|pharma)\b", sample):
            return "medicine"
        if re.search(
            r"\b(?:milk|food|snack|ingredient|dairy|beverage|drink|cocoa|tea)\b",
            sample,
        ):
            return "food"
        if re.search(r"\b(?:cosmetic|cream|lotion|shampoo|conditioner|makeup)\b", sample):
            return "cosmetic"
        if re.search(r"\b(?:package|product|bottle|container|grocery)\b", sample):
            return "other"
    return None


def _batch_number(text: str) -> str | None:
    for match in BATCH_RE.finditer(text):
        value = _clean(match.group(1))
        if value and len(value) >= 4:
            return value.upper()
    return None


def _mrp(text: str) -> Decimal | None:
    match = MRP_RE.search(text)
    if not match:
        return None
    try:
        return Decimal(match.group(1).replace(",", ""))
    except InvalidOperation:
        return None


def _quantity(text: str) -> str | None:
    match = QUANTITY_RE.search(text)
    if match:
        return _clean(match.group(1))
    return None


def _ingredients(text: str) -> str | None:
    match = INGREDIENTS_RE.search(text)
    if not match:
        return None
    return _clean(match.group(1))


def extract_product(
    detection: DetectedProduct | None,
    text: str,
    ocr_confidence: float | None,
    product_index: int,
    as_of_date: date | None = None,
) -> ProductPreview:
    dates = date_parser.parse(text)
    product_text = THREE_ROSES_OCR_RE.sub("3 ROSES", text)
    effective_expiry = dates["printed_expiry_date"] or dates["best_before_date"]
    status = date_parser.status(
        effective_expiry,
        as_of_date or date.today(),
        settings.expiring_soon_days,
    )
    product_status = {
        "NOT_EXPIRED": "VALID",
        "EXPIRED": "EXPIRED",
        "EXPIRING_SOON": "EXPIRING_SOON",
        "UNKNOWN": "UNKNOWN",
    }[status]
    name = _product_name(product_text)
    brand = BRAND_RE.search(product_text)
    return ProductPreview(
        product_index=product_index,
        detected_label=detection.label if detection else None,
        detection_confidence=detection.confidence if detection else None,
        bounding_box=detection.bounding_box if detection else None,
        product_name=name,
        brand=_clean(brand.group(1)) if brand else _brand_from_product_name(name),
        category=_category(detection.label if detection else "", text),
        mfg_date=dates["mfg_date"],
        packing_date=dates["packing_date"],
        expiry_date=dates["printed_expiry_date"],
        best_before_date=dates["best_before_date"],
        best_before_duration=dates["best_before_duration"],
        batch_number=_batch_number(text),
        mrp=_mrp(text),
        quantity=_quantity(text),
        ingredients=_ingredients(text),
        other_information=None,
        expiry_status=product_status,
        ocr_confidence=ocr_confidence,
        ocr_text=text,
    )
