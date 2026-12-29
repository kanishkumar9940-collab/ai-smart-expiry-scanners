import re
from datetime import date
from hashlib import sha256

from app.schemas.scan import AnalyzeItem
from app.services import date_parser
from app.services.date_parser import status

BATCH_RE = re.compile(
    r"\b(?:BATCH(?:\s*(?:NO|NUMBER|#))?|LOT)\s*[:=#-]?\s*"
    r"([A-Z0-9][A-Z0-9._/-]*)",
    re.IGNORECASE,
)
QUANTITY_RE = re.compile(
    r"\b(?:QTY|QUANTITY)\s*[:=#x-]?\s*(\d+)",
    re.IGNORECASE,
)
UNIT_QUANTITY_RE = re.compile(
    r"\b(\d+)\s*(?:PCS|PACKS|TABLETS|CAPSULES|UNITS)\b",
    re.IGNORECASE,
)
DATE_LABEL_RE = re.compile(
    r"\b(?:MFG|MFD|MANUFACTUR(?:E|ED|ING)?|PKD|PACKED|EXP(?:IRY)?|"
    r"USE\s*BY|USE\s*BEFORE|BEST\s*BEFORE|BB)\b",
    re.IGNORECASE,
)
BATCH_STOPWORDS = {
    "A",
    "AN",
    "AND",
    "AT",
    "BY",
    "DATE",
    "FOR",
    "IN",
    "IS",
    "NO",
    "NUMBER",
    "OF",
    "ON",
    "THE",
    "TO",
}


def extract_items(raw_text: str) -> list[AnalyzeItem]:
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    candidates = []
    for line in lines:
        parsed = date_parser.parse(line)
        if _looks_like_medicine_row(line, parsed):
            candidates.append((line, parsed))

    if not candidates:
        parsed = date_parser.parse(raw_text)
        candidates = [(raw_text.strip(), parsed)]

    return [_build_item(line, parsed) for line, parsed in candidates]


def fingerprint(raw_text: str) -> str:
    normalized = " ".join(raw_text.casefold().split())
    return sha256(normalized.encode("utf-8")).hexdigest()


def _looks_like_medicine_row(line: str, parsed: dict) -> bool:
    return bool(
        parsed["candidates"]
        or _batch_number(line)
        or QUANTITY_RE.search(line)
        or UNIT_QUANTITY_RE.search(line)
    )


def _build_item(line: str, parsed: dict) -> AnalyzeItem:
    expiry = parsed["expiry_date"]
    return AnalyzeItem(
        product_name=_medicine_name(line, parsed),
        batch_number=_batch_number(line),
        quantity=_quantity(line),
        category="medicine",
        mfg_date=parsed["mfg_date"],
        expiry_date=expiry,
        source=parsed["source"],
        status=_status(expiry),
        raw_text=line,
        needs_correction=expiry is None,
    )


def _status(expiry) -> str:
    return status(expiry, date.today())


def _batch_number(line: str) -> str | None:
    match = BATCH_RE.search(line)
    if not match:
        return None
    batch_number = match.group(1).upper()
    return None if batch_number in BATCH_STOPWORDS else batch_number


def _quantity(line: str) -> int | None:
    match = QUANTITY_RE.search(line) or UNIT_QUANTITY_RE.search(line)
    return int(match.group(1)) if match else None


def _medicine_name(line: str, parsed: dict) -> str:
    cleaned = line
    cleaned = BATCH_RE.sub(" ", cleaned)
    cleaned = QUANTITY_RE.sub(" ", cleaned)
    cleaned = UNIT_QUANTITY_RE.sub(" ", cleaned)
    cleaned = DATE_LABEL_RE.sub(" ", cleaned)
    for candidate in parsed["candidates"]:
        cleaned = re.sub(re.escape(candidate.raw), " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b(?:MONTHS?|YEARS?|DAYS?)\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"[|;:,=]+", " ", cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned[:200].upper() or "UNNAMED MEDICINE"
