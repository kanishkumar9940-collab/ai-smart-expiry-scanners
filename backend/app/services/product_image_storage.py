from pathlib import Path
from uuid import uuid4

import cv2

from app.core.config import settings
from app.services.image_service import decode_image


def _directory() -> Path:
    configured = Path(settings.product_image_directory)
    if configured.is_absolute():
        return configured
    backend_root = Path(__file__).resolve().parents[2]
    return backend_root / configured


def _path(image_reference: str) -> Path:
    if Path(image_reference).name != image_reference:
        raise ValueError("Invalid image reference")
    return _directory() / image_reference


def save(data: bytes) -> str:
    image = decode_image(data)
    success, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not success:
        raise ValueError("INVALID_IMAGE")
    image_reference = f"{uuid4().hex}.jpg"
    directory = _directory()
    directory.mkdir(parents=True, exist_ok=True)
    _path(image_reference).write_bytes(encoded.tobytes())
    return image_reference


def read(image_reference: str) -> Path | None:
    path = _path(image_reference)
    return path if path.is_file() else None


def delete(image_reference: str) -> None:
    try:
        _path(image_reference).unlink(missing_ok=True)
    except FileNotFoundError:
        return
