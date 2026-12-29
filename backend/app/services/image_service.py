import cv2
import numpy as np

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 12_000_000


def decode_image(data: bytes) -> np.ndarray:
    if len(data) > MAX_BYTES:
        raise ValueError("IMAGE_TOO_LARGE")
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("INVALID_IMAGE")
    if image.shape[0] * image.shape[1] > MAX_PIXELS:
        raise ValueError("IMAGE_TOO_LARGE")
    scale = min(1, 1600 / max(image.shape[:2]))
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return image


def preprocess(data: bytes) -> np.ndarray:
    img = decode_image(data)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def process_document_scan(data: bytes) -> tuple[bytes, bool]:
    image = decode_image(data)

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 50, 150)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=2)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

    boundary = None
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        perimeter = cv2.arcLength(contour, True)
        polygon = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
        if (
            len(polygon) == 4
            and cv2.isContourConvex(polygon)
            and cv2.contourArea(polygon) >= image.shape[0] * image.shape[1] * 0.2
        ):
            boundary = polygon.reshape(4, 2).astype(np.float32)
            break

    detected = boundary is not None
    if boundary is not None:
        ordered = _order_points(boundary)
        top_left, top_right, bottom_right, bottom_left = ordered
        width = round(
            max(np.linalg.norm(bottom_right - bottom_left), np.linalg.norm(top_right - top_left))
        )
        height = round(
            max(np.linalg.norm(top_right - bottom_right), np.linalg.norm(top_left - bottom_left))
        )
        if width > 1 and height > 1:
            target = np.float32(
                [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]]
            )
            transform = cv2.getPerspectiveTransform(ordered, target)
            image = cv2.warpPerspective(image, transform, (width, height))
        else:
            detected = False

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    success, encoded = cv2.imencode(".jpg", enhanced, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if not success:
        raise ValueError("INVALID_IMAGE")
    return encoded.tobytes(), detected


def _order_points(points: np.ndarray) -> np.ndarray:
    ordered = np.zeros((4, 2), dtype=np.float32)
    sums = points.sum(axis=1)
    differences = np.diff(points, axis=1).reshape(-1)
    ordered[0] = points[np.argmin(sums)]
    ordered[2] = points[np.argmax(sums)]
    ordered[1] = points[np.argmin(differences)]
    ordered[3] = points[np.argmax(differences)]
    return ordered

