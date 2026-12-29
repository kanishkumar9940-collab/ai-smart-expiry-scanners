from contextlib import nullcontext
from types import ModuleType, SimpleNamespace

import cv2
import numpy as np

from app.schemas.scan import DetectedProduct, ProductBoundingBox
from app.services import product_detection_service
from app.services.product_detection_service import non_max_suppression


def _detection(
    label: str,
    confidence: float,
    bounds: tuple[float, float, float, float],
) -> DetectedProduct:
    return DetectedProduct(
        label=label,
        confidence=confidence,
        bounding_box=ProductBoundingBox(
            x_min=bounds[0],
            y_min=bounds[1],
            x_max=bounds[2],
            y_max=bounds[3],
        ),
    )


def test_nms_suppresses_duplicate_overlapping_query_boxes():
    detections = [
        _detection("a milk packet", 0.81, (10, 10, 110, 210)),
        _detection("a packaged dairy product", 0.92, (12, 12, 108, 208)),
    ]

    kept = non_max_suppression(detections)

    assert len(kept) == 1
    assert kept[0].label == "a packaged dairy product"


def test_nms_keeps_separate_similar_product_instances():
    detections = [
        _detection("a milk packet", 0.91, (10, 10, 110, 210)),
        _detection("a milk packet", 0.88, (120, 10, 220, 210)),
    ]

    kept = non_max_suppression(detections)

    assert len(kept) == 2


def test_nms_removes_small_nested_label_boxes_from_one_package():
    detections = [
        _detection("a physical cocoa container", 0.52, (10, 10, 910, 1160)),
        _detection("a product label", 0.45, (570, 310, 710, 440)),
        _detection("a printed recipe section", 0.41, (550, 570, 790, 745)),
    ]

    kept = non_max_suppression(detections)

    assert len(kept) == 1
    assert kept[0].label == "a physical cocoa container"


def test_nms_keeps_partially_overlapping_separate_products():
    detections = [
        _detection("a milk packet", 0.9, (10, 10, 110, 210)),
        _detection("a milk packet", 0.88, (100, 10, 200, 210)),
    ]

    assert len(non_max_suppression(detections)) == 2


def test_detector_uses_transformers_threshold_parameter(monkeypatch):
    class Inputs(dict):
        def __init__(self):
            super().__init__(input_ids=[[1]])
            self.input_ids = self["input_ids"]

        def to(self, _device):
            return self

    class Tensor:
        def __init__(self, values):
            self.values = values

        def tolist(self):
            return self.values

        def item(self):
            return self.values

    class FakeTorch:
        @staticmethod
        def inference_mode():
            return nullcontext()

    class FakeProcessor:
        def __call__(self, **_kwargs):
            return Inputs()

        def post_process_grounded_object_detection(
            self,
            _outputs,
            _input_ids,
            threshold,
            text_threshold,
            target_sizes,
        ):
            assert threshold == product_detection_service.BOX_THRESHOLD
            assert text_threshold == product_detection_service.TEXT_THRESHOLD
            assert target_sizes == [(100, 100)]
            return [
                {
                    "text_labels": ["a physical milk package"],
                    "boxes": [Tensor([10, 10, 90, 90])],
                    "scores": [Tensor(0.9)],
                }
            ]

    class FakeModel:
        def __call__(self, **_kwargs):
            return object()

    success, encoded = cv2.imencode(
        ".png",
        np.full((100, 100, 3), 255, dtype=np.uint8),
    )
    assert success
    monkeypatch.setattr(
        product_detection_service,
        "_engine",
        lambda: (FakeTorch(), FakeProcessor(), FakeModel(), "cpu"),
    )

    result = product_detection_service.detect_products(encoded.tobytes())

    assert result.product_count == 1
    assert result.products[0].label == "a physical milk package"


def test_engine_loads_processor_and_weights_from_cache_only(monkeypatch):
    calls = []

    class FakeProcessor:
        @classmethod
        def from_pretrained(cls, model_name, **kwargs):
            calls.append(("processor", model_name, kwargs))
            return cls()

    class FakeModel:
        @classmethod
        def from_pretrained(cls, model_name, **kwargs):
            calls.append(("model", model_name, kwargs))
            return cls()

        def to(self, _device):
            return self

        def eval(self):
            return self

    fake_torch = ModuleType("torch")
    fake_torch.cuda = SimpleNamespace(is_available=lambda: False)
    fake_transformers = ModuleType("transformers")
    fake_transformers.AutoProcessor = FakeProcessor
    fake_transformers.AutoModelForZeroShotObjectDetection = FakeModel
    monkeypatch.setitem(__import__("sys").modules, "torch", fake_torch)
    monkeypatch.setitem(__import__("sys").modules, "transformers", fake_transformers)
    product_detection_service._engine.cache_clear()
    try:
        product_detection_service._engine()
    finally:
        product_detection_service._engine.cache_clear()

    assert calls == [
        (
            "processor",
            product_detection_service.settings.product_detector_model,
            {
                "revision": product_detection_service.settings.product_detector_revision,
                "local_files_only": True,
            },
        ),
        (
            "model",
            product_detection_service.settings.product_detector_model,
            {
                "revision": product_detection_service.settings.product_detector_revision,
                "local_files_only": True,
            },
        ),
    ]
