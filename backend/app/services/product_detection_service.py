from functools import lru_cache

import cv2

from app.core.config import settings
from app.schemas.scan import (
    DetectedProduct,
    PhysicalDetection,
    ProductBoundingBox,
)
from app.services.image_service import decode_image

PRODUCT_QUERIES = (
    "a physical packaged food product",
    "a physical medicine package",
    "a physical medicine bottle",
    "a physical cosmetic product package",
    "a physical cosmetic bottle",
    "a physical product bottle",
    "a physical product container",
    "a physical grocery package",
)
BOX_THRESHOLD = 0.35
TEXT_THRESHOLD = 0.25
NMS_IOU_THRESHOLD = 0.75
CONTAINMENT_THRESHOLD = 0.9
MAX_CONTAINED_AREA_RATIO = 0.1


class ProductDetectorUnavailable(Exception):
    pass


@lru_cache(maxsize=1)
def _engine():
    try:
        import torch
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
    except (ImportError, RuntimeError) as exc:
        raise ProductDetectorUnavailable(
            'Install the optional local detector dependencies with: pip install -e ".[vision]"'
        ) from exc

    try:
        processor = AutoProcessor.from_pretrained(
            settings.product_detector_model,
            revision=settings.product_detector_revision,
            local_files_only=True,
        )
        model = AutoModelForZeroShotObjectDetection.from_pretrained(
            settings.product_detector_model,
            revision=settings.product_detector_revision,
            local_files_only=True,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        raise ProductDetectorUnavailable(
            f"Grounding DINO could not be loaded from the local Hugging Face cache: {exc}"
        ) from exc

    try:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model.to(device)
        model.eval()
    except (OSError, RuntimeError, ValueError) as exc:
        raise ProductDetectorUnavailable(
            "The local product detector could not be initialized; OCR analysis remains available."
        ) from exc
    return torch, processor, model, device


def detect_products(data: bytes) -> PhysicalDetection:
    image = decode_image(data)
    image_height, image_width = image.shape[:2]

    try:
        from PIL import Image

        torch, processor, model, device = _engine()
    except ImportError as exc:
        raise ProductDetectorUnavailable(
            'Install the optional local detector dependencies with: pip install -e ".[vision]"'
        ) from exc

    rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    pil_image = Image.fromarray(rgb_image)
    prompt = ". ".join(PRODUCT_QUERIES) + "."
    try:
        inputs = processor(images=pil_image, text=prompt, return_tensors="pt").to(device)
        with torch.inference_mode():
            outputs = model(**inputs)
        result = processor.post_process_grounded_object_detection(
            outputs,
            inputs.input_ids,
            threshold=BOX_THRESHOLD,
            text_threshold=TEXT_THRESHOLD,
            target_sizes=[(image_height, image_width)],
        )[0]
        labels = result.get("text_labels")
        if labels is None:
            raise ProductDetectorUnavailable(
                "The local detector returned no text labels; OCR analysis remains available."
            )
        boxes = result["boxes"]
        scores = result["scores"]
        if len(boxes) != len(scores) or len(boxes) != len(labels):
            raise ProductDetectorUnavailable(
                "The local detector returned inconsistent predictions; "
                "OCR analysis remains available."
            )
        predictions = []
        for box, score, label in zip(boxes, scores, labels):
            x_min, y_min, x_max, y_max = (float(value) for value in box.tolist())
            predictions.append(
                DetectedProduct(
                    label=label,
                    confidence=float(score.item()),
                    bounding_box=ProductBoundingBox(
                        x_min=x_min,
                        y_min=y_min,
                        x_max=x_max,
                        y_max=y_max,
                    ),
                )
            )
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        raise ProductDetectorUnavailable(
            "The local product detector could not process this image; "
            "OCR analysis remains available."
        ) from exc

    products = non_max_suppression(predictions)
    return PhysicalDetection(
        status="complete",
        product_count=len(products),
        products=products,
        image_width=image_width,
        image_height=image_height,
        model=settings.product_detector_model,
    )


def non_max_suppression(
    detections: list[DetectedProduct],
    iou_threshold: float = NMS_IOU_THRESHOLD,
) -> list[DetectedProduct]:
    selected: list[DetectedProduct] = []
    for candidate in sorted(detections, key=lambda detection: detection.confidence, reverse=True):
        if any(
            _is_contained_detail(candidate, other) for other in detections if other is not candidate
        ):
            continue
        if all(
            _intersection_over_union(candidate, existing) < iou_threshold for existing in selected
        ):
            selected.append(candidate)
    return selected


def _is_contained_detail(
    candidate: DetectedProduct,
    parent: DetectedProduct,
) -> bool:
    candidate_area = _area(candidate)
    parent_area = _area(parent)
    if not candidate_area or candidate_area > parent_area * MAX_CONTAINED_AREA_RATIO:
        return False
    intersection = _intersection_area(candidate, parent)
    return intersection / candidate_area >= CONTAINMENT_THRESHOLD


def _area(detection: DetectedProduct) -> float:
    box = detection.bounding_box
    return max(0, box.x_max - box.x_min) * max(0, box.y_max - box.y_min)


def _intersection_area(left: DetectedProduct, right: DetectedProduct) -> float:
    left_box = left.bounding_box
    right_box = right.bounding_box
    x_min = max(left_box.x_min, right_box.x_min)
    y_min = max(left_box.y_min, right_box.y_min)
    x_max = min(left_box.x_max, right_box.x_max)
    y_max = min(left_box.y_max, right_box.y_max)
    return max(0, x_max - x_min) * max(0, y_max - y_min)


def _intersection_over_union(
    left: DetectedProduct,
    right: DetectedProduct,
) -> float:
    intersection = _intersection_area(left, right)
    left_area = _area(left)
    right_area = _area(right)
    union = left_area + right_area - intersection
    return intersection / union if union else 0
