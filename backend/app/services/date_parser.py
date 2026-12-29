import calendar
import re
from dataclasses import dataclass
from datetime import date

MONTHS = {m.upper(): i for i, m in enumerate(calendar.month_abbr) if m}
MON = "|".join(MONTHS)
SEP = r"\s*[/.\-]\s*"

DATE_RE = re.compile(
    rf"(?<![A-Z0-9])(?:"
    rf"(?P<iy>20\d\d)-(?P<im>\d\d)-(?P<id>\d\d)"
    rf"|(?P<d>\d{{1,2}}){SEP}(?P<m>\d{{1,2}}){SEP}(?P<y>20\d\d|\d\d)"
    rf"|(?:(?P<td>\d{{1,2}})[\s\-/.]*)?(?P<mon>{MON})[A-Z]*[\s\-/.,']*(?P<ty>20\d\d|\d\d)"
    rf"|(?P<nm>\d{{1,2}}){SEP}(?P<ny>20\d\d|\d\d)"
    rf")(?!\d)"
)
LABELS = {
    "MFG": r"\b(?:MFG|MFD|MANUFACTUR(?:E|ED|ING)?(?:\s+DATE)?)\b",
    "PACKING": r"\b(?:PKD|PACK(?:ED|ING)?(?:\s+(?:ON|DATE))?)\b",
    "EXP": r"\b(?:EXP(?:IRY|IRATION)?(?:\s+DATE)?|USE\s*BY|USE\s*BEFORE)\b",
    "BEST_BEFORE": r"\b(?:BEST\s*BEFORE|BB)\b",
}
PAIRED_DATE_LABELS = re.compile(
    rf"(?P<first>{LABELS['MFG']}|{LABELS['PACKING']}|{LABELS['EXP']})\s*/\s*"
    rf"(?P<second>{LABELS['MFG']}|{LABELS['PACKING']}|{LABELS['EXP']})",
    re.IGNORECASE,
)
DATE_PAIR_SEPARATOR = re.compile(r"[\s/|,:;.\-]*")
DURATION_RE = re.compile(
    r"(?:BEST\s*BEFORE|USE\s*BEFORE|USE\s*WITHIN)\D{0,20}?"
    r"(\d{1,2})\s*(DAY|MONTH|YEAR)S?",
    re.IGNORECASE,
)
DURATION_START_RE = re.compile(
    r"\b(?:FROM|AFTER)\s+(?:THE\s+)?(?:DATE\s+OF\s+)?"
    r"(?P<kind>MFG|MFD|MANUFACTUR(?:E|ED|ING)|PKD|PACK(?:ED|ING))\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Found:
    value: date
    kind: str | None
    raw: str


def _build(m: re.Match[str], kind: str | None) -> date | None:
    g = m.groupdict()
    if g["iy"]:
        y, mo, d = g["iy"], g["im"], g["id"]
    elif g["d"]:
        y, mo, d = g["y"], g["m"], g["d"]
    elif g["mon"]:
        y, mo, d = g["ty"], MONTHS[g["mon"]], g["td"]
    else:
        y, mo, d = g["ny"], g["nm"], None
    y, mo = int(y), int(mo)
    y += 2000 if y < 100 else 0
    try:
        if d is None:
            d = calendar.monthrange(y, mo)[1] if kind in {"EXP", "BEST_BEFORE"} else 1
        return date(y, mo, int(d))
    except (ValueError, calendar.IllegalMonthError):
        return None


def _label_kind(text: str) -> str | None:
    matches = [
        (match.start(), kind)
        for kind, pattern in LABELS.items()
        for match in re.finditer(pattern, text)
    ]
    kinds = {kind for _, kind in matches}
    if DURATION_RE.search(text) and "BEST_BEFORE" in kinds:
        kinds.discard("BEST_BEFORE")
    return next(iter(kinds)) if len(kinds) == 1 else None


def _find_candidates(text: str) -> list[Found]:
    matches = list(DATE_RE.finditer(text))
    paired_kinds: dict[int, str] = {}
    for index in range(len(matches) - 1):
        current, following = matches[index], matches[index + 1]
        gap = text[current.end():following.start()]
        if len(gap) > 16 or not DATE_PAIR_SEPARATOR.fullmatch(gap):
            continue
        prefix_start = max(0, current.start() - 80)
        if index:
            prefix_start = max(prefix_start, matches[index - 1].end())
        pair = list(PAIRED_DATE_LABELS.finditer(text[prefix_start:current.start()]))
        if not pair:
            continue
        first_kind = _label_kind(pair[-1].group("first"))
        second_kind = _label_kind(pair[-1].group("second"))
        if first_kind and second_kind and first_kind != second_kind:
            paired_kinds[index] = first_kind
            paired_kinds[index + 1] = second_kind

    found = []
    last_end = 0
    for index, match in enumerate(matches):
        before = text[max(last_end, match.start() - 48):match.start()]
        kind = paired_kinds.get(index) or _label_kind(before)
        if kind is None and not any(re.search(pattern, before) for pattern in LABELS.values()):
            after = text[match.end():match.end() + 18]
            kind = _label_kind(after)
        value = _build(match, kind)
        if value is not None:
            found.append(Found(value, kind, match.group().strip()))
        last_end = match.end()
    return found


def add_months(start: date, months: int) -> date:
    y, m = divmod(start.month - 1 + months, 12)
    y, m = start.year + y, m + 1
    return date(y, m, min(start.day, calendar.monthrange(y, m)[1]))


def parse(text: str) -> dict:
    text = text.upper()
    found = _find_candidates(text)
    mfg = next((f.value for f in found if f.kind == "MFG"), None)
    packing = next((f.value for f in found if f.kind == "PACKING"), None)
    printed_expiry = next((f.value for f in found if f.kind == "EXP"), None)
    best_before = next((f.value for f in found if f.kind == "BEST_BEFORE"), None)
    duration = DURATION_RE.search(text)
    duration_text = duration.group(0).strip() if duration else None
    expiry_source = "printed" if printed_expiry or best_before else None

    if best_before is None and duration and mfg is not None:
        duration_tail = text[duration.end():duration.end() + 60]
        start_reference = DURATION_START_RE.search(duration_tail)
        if start_reference:
            start_kind = _label_kind(start_reference.group("kind"))
            start = mfg if start_kind == "MFG" else None
        elif re.search(r"\b(?:FROM|AFTER)\b", duration_tail):
            start = None
        elif mfg and packing and mfg != packing:
            start = None
        else:
            start = mfg

        if start is not None:
            amount, unit = int(duration[1]), duration[2].upper()
            best_before = (
                date.fromordinal(start.toordinal() + amount)
                if unit == "DAY"
                else add_months(start, amount * (12 if unit == "YEAR" else 1))
            )
            expiry_source = "calculated"

    exp = printed_expiry or best_before
    if exp and ((mfg and exp < mfg) or (packing and exp < packing)):
        exp, best_before, expiry_source = None, None, None

    return {
        "mfg_date": mfg,
        "packing_date": packing,
        "expiry_date": exp,
        "printed_expiry_date": printed_expiry,
        "best_before_date": best_before,
        "best_before_duration": duration_text,
        "source": expiry_source,
        "candidates": found,
    }


def status(expiry: date | None, today: date, soon_days: int = 30) -> str:
    if expiry is None:
        return "UNKNOWN"
    left = (expiry - today).days
    if left < 0:
        return "EXPIRED"
    return "EXPIRING_SOON" if left <= soon_days else "NOT_EXPIRED"

