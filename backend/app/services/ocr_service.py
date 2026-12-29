import re
from functools import lru_cache

import cv2
import numpy as np
from rapidocr import RapidOCR

from app.schemas.scan import OCRBlock
from app.services import date_parser


@lru_cache
def _engine() -> RapidOCR:
    return RapidOCR()


def read_blocks(image: np.ndarray) -> list[OCRBlock]:
    result = _engine()(image)
    if result.txts is None:
        return []

    blocks = []
    boxes = getattr(result, "boxes", None)
    for index, (text, score) in enumerate(zip(result.txts, result.scores)):
        if score < 0.5:
            continue
        box = boxes[index] if boxes is not None and index < len(boxes) else None
        blocks.append(OCRBlock(text=text, score=float(score), box=box))
    return blocks


def read_text(image: np.ndarray) -> str:
    blocks = read_blocks(image)
    return _format_blocks(blocks)


def read_best_text(
    image: np.ndarray,
    try_rotations: bool = False,
) -> tuple[str, float | None]:
    candidates = [read_blocks(image)]
    if try_rotations or _quality(candidates[0]) < 30:
        candidates.extend(
            read_blocks(cv2.rotate(image, rotation))
            for rotation in (
                cv2.ROTATE_90_CLOCKWISE,
                cv2.ROTATE_180,
                cv2.ROTATE_90_COUNTERCLOCKWISE,
            )
        )
    blocks = max(candidates, key=_candidate_quality)
    confidence = (
        sum(block.score for block in blocks) / len(blocks)
        if blocks
        else None
    )
    return _format_blocks(blocks), confidence


def _quality(blocks: list[OCRBlock]) -> float:
    return sum(
        len(re.sub(r"[^A-Z0-9]", "", block.text.upper())) * block.score
        for block in blocks
    )


def _candidate_quality(blocks: list[OCRBlock]) -> float:
    text = _format_blocks(blocks)
    parsed_dates = date_parser.parse(text)
    labeled_dates = sum(
        parsed_dates[field] is not None
        for field in ("mfg_date", "packing_date", "printed_expiry_date", "best_before_date")
    )
    return _quality(blocks) + labeled_dates * 150


def _format_blocks(blocks: list[OCRBlock]) -> str:
    if not blocks:
        return ""

    rows: list[list[OCRBlock]] = []
    for block in sorted(blocks, key=lambda item: item.center_y):
        if not rows:
            rows.append([block])
            continue
        current = rows[-1]
        row_height = max(item.height for item in current)
        row_center = sum(item.center_y for item in current) / len(current)
        if abs(block.center_y - row_center) <= row_height * 0.6:
            current.append(block)
        else:
            rows.append([block])

    return "\n".join(
        " ".join(block.text for block in sorted(row, key=lambda item: item.center_x))
        for row in rows
    )

