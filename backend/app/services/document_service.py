import io
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pymupdf
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from striprtf.striprtf import rtf_to_text

from app.services import image_service, ocr_service

TEXT_EXTENSIONS = {
    ".txt",
    ".csv",
    ".tsv",
    ".json",
    ".xml",
    ".html",
    ".htm",
    ".md",
    ".log",
}
DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".pptx", ".rtf"}
IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | DOCUMENT_EXTENSIONS | IMAGE_EXTENSIONS


def supported(filename: str) -> bool:
    return Path(filename).suffix.lower() in SUPPORTED_EXTENSIONS


def validate_upload(data: bytes, filename: str) -> None:
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("UNSUPPORTED_FILE")
    if len(data) > image_service.MAX_BYTES:
        raise ValueError("UPLOAD_TOO_LARGE")

    if extension in IMAGE_EXTENSIONS:
        if not _has_image_signature(data, extension):
            raise ValueError("INVALID_FILE")
        try:
            image_service.decode_image(data)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        return

    if extension == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("INVALID_FILE")
        return
    if extension in {".docx", ".xlsx", ".pptx"}:
        _validate_office_document(data, extension)
        return
    if extension == ".rtf":
        if not data.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"{\\rtf"):
            raise ValueError("INVALID_FILE")
        return

    text = _decode_text(data)
    if extension == ".json":
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError("INVALID_FILE") from exc
    elif extension == ".xml":
        try:
            ElementTree.fromstring(text)
        except ElementTree.ParseError as exc:
            raise ValueError("INVALID_FILE") from exc


def _has_image_signature(data: bytes, extension: str) -> bool:
    signatures = {
        ".jpg": data.startswith(b"\xff\xd8\xff"),
        ".jpeg": data.startswith(b"\xff\xd8\xff"),
        ".png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        ".webp": len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP",
        ".bmp": data.startswith(b"BM"),
        ".tif": data.startswith((b"II*\x00", b"MM\x00*")),
        ".tiff": data.startswith((b"II*\x00", b"MM\x00*")),
    }
    return signatures.get(extension, False)


def _validate_office_document(data: bytes, extension: str) -> None:
    required_entries = {
        ".docx": "word/document.xml",
        ".xlsx": "xl/workbook.xml",
        ".pptx": "ppt/presentation.xml",
    }
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            names = {entry.filename for entry in entries}
            if (
                "[Content_Types].xml" not in names
                or required_entries[extension] not in names
                or len(entries) > 2000
            ):
                raise ValueError("INVALID_FILE")
            if sum(entry.file_size for entry in entries) > 25 * 1024 * 1024:
                raise ValueError("INVALID_FILE")
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("INVALID_FILE") from exc


def _decode_text(data: bytes) -> str:
    try:
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            text = data.decode("utf-16")
        else:
            text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("INVALID_FILE") from exc

    if any(ord(char) < 32 and char not in "\t\n\r\f" for char in text):
        raise ValueError("INVALID_FILE")
    return text


def is_image(filename: str) -> bool:
    return Path(filename).suffix.lower() in IMAGE_EXTENSIONS


def read_text(data: bytes, filename: str) -> str:
    validate_upload(data, filename)
    extension = Path(filename).suffix.lower()
    if extension == ".pdf":
        return _read_pdf(data)
    if extension in TEXT_EXTENSIONS:
        return _decode_text(data)
    if extension == ".docx":
        return _read_docx(data)
    if extension == ".xlsx":
        return _read_xlsx(data)
    if extension == ".pptx":
        return _read_pptx(data)
    if extension == ".rtf":
        return rtf_to_text(data.decode("utf-8-sig", errors="replace"))
    if extension in IMAGE_EXTENSIONS:
        return ocr_service.read_text(image_service.preprocess(data))
    raise ValueError("UNSUPPORTED_FILE")


def _read_pdf(data: bytes) -> str:
    document = pymupdf.open(stream=data, filetype="pdf")
    try:
        text_parts = [page.get_text("text") for page in document]
        text = "\n".join(text_parts).strip()
        if text:
            return text

        ocr_parts = []
        for page in document:
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
            image = image_service.preprocess(pixmap.tobytes("png"))
            ocr_parts.append(ocr_service.read_text(image))
        return "\n".join(ocr_parts)
    finally:
        document.close()


def _read_docx(data: bytes) -> str:
    document = Document(io.BytesIO(data))
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        parts.extend(" ".join(cell.text for cell in row.cells) for row in table.rows)
    return "\n".join(parts)


def _read_xlsx(data: bytes) -> str:
    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    parts = []
    for sheet in workbook:
        parts.append(sheet.title)
        for row in sheet.iter_rows(values_only=True):
            parts.append(" ".join("" if value is None else str(value) for value in row))
    workbook.close()
    return "\n".join(parts)


def _read_pptx(data: bytes) -> str:
    presentation = Presentation(io.BytesIO(data))
    parts = []
    for slide in presentation.slides:
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                parts.append(shape.text)
    return "\n".join(parts)

