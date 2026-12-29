import numpy as np

from app.schemas.scan import OCRBlock
from app.services import ocr_service


def test_product_ocr_checks_rotated_candidates(monkeypatch):
    results = iter(
        [
            [OCRBlock(text="Satl", score=0.8)],
            [OCRBlock(text="Tond mil", score=0.8)],
            [OCRBlock(text="Aavin Milk MFG", score=0.8)],
            [OCRBlock(text="FSSAI", score=0.8)],
        ]
    )
    calls = []

    def fake_read_blocks(image):
        calls.append(image)
        return next(results)

    monkeypatch.setattr(ocr_service, "read_blocks", fake_read_blocks)

    text, confidence = ocr_service.read_best_text(
        np.zeros((20, 20, 3), dtype=np.uint8),
        try_rotations=True,
    )

    assert len(calls) == 4
    assert text == "Aavin Milk MFG"
    assert confidence == 0.8


def test_orientation_selection_prefers_labeled_date_pairs_over_gibberish_length(monkeypatch):
    results = iter(
        [
            [OCRBlock(text="NUTRITIONAL INFORMATION " * 5, score=0.9)],
            [OCRBlock(text="PKD/Use By: 04DEC2024/03DEC2025", score=0.8)],
            [OCRBlock(text="Suggested recipe " * 2, score=0.8)],
            [OCRBlock(text="Hersheys Cocoa", score=0.8)],
        ]
    )
    monkeypatch.setattr(ocr_service, "read_blocks", lambda _: next(results))

    text, _ = ocr_service.read_best_text(
        np.zeros((20, 20, 3), dtype=np.uint8),
        try_rotations=True,
    )

    assert text == "PKD/Use By: 04DEC2024/03DEC2025"
