import io

import pymupdf
import pytest
from docx import Document
from openpyxl import Workbook
from pptx import Presentation

from app.services.document_service import read_text, supported, validate_upload


def _pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "EXP 15/03/2027")
    data = document.tobytes()
    document.close()
    return data


def _docx() -> bytes:
    document = Document()
    document.add_paragraph("EXP 15/03/2027")
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def _xlsx() -> bytes:
    workbook = Workbook()
    workbook.active.append(["EXP 15/03/2027"])
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def _pptx() -> bytes:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.shapes.add_textbox(0, 0, 500, 100).text = "EXP 15/03/2027"
    output = io.BytesIO()
    presentation.save(output)
    return output.getvalue()


def test_pdf_text_is_read():
    assert "EXP 15/03/2027" in read_text(_pdf(), "invoice.pdf")


def test_text_file_is_read():
    assert read_text(b"EXP 15/03/2027", "invoice.txt") == "EXP 15/03/2027"


@pytest.mark.parametrize(
    ("filename", "data"),
    [
        ("invoice.docx", _docx()),
        ("invoice.xlsx", _xlsx()),
        ("invoice.pptx", _pptx()),
    ],
    ids=["docx", "xlsx", "pptx"],
)
def test_office_documents_are_validated_and_read(filename, data):
    validate_upload(data, filename)
    assert "EXP 15/03/2027" in read_text(data, filename)


@pytest.mark.parametrize(
    ("filename", "data"),
    [
        ("invoice.txt", b"EXP 15/03/2027"),
        ("invoice.csv", b"name,expiry\nMilk,2027-03-15"),
        ("invoice.tsv", b"name\texpiry\nMilk\t2027-03-15"),
        ("invoice.json", b'{"expiry":"2027-03-15"}'),
        ("invoice.xml", b"<item><expiry>2027-03-15</expiry></item>"),
        ("invoice.html", b"<p>EXP 15/03/2027</p>"),
        ("invoice.md", b"EXP 15/03/2027"),
        ("invoice.log", b"EXP 15/03/2027"),
        ("invoice.rtf", b"{\\rtf1 EXP 15/03/2027}"),
        ("invoice.pdf", _pdf()),
    ],
)
def test_supported_document_extensions_accept_matching_content(filename, data):
    assert supported(filename)
    validate_upload(data, filename)


def test_unsupported_extension_and_disguised_binary_are_rejected():
    assert not supported("invoice.exe")
    with pytest.raises(ValueError, match="UNSUPPORTED_FILE"):
        validate_upload(b"EXP 15/03/2027", "invoice.exe")
    with pytest.raises(ValueError, match="INVALID_FILE"):
        validate_upload(b"%PDF-1.7\x00binary", "invoice.txt")
    with pytest.raises(ValueError, match="INVALID_FILE"):
        validate_upload(b"not a pdf", "invoice.pdf")


def test_image_extension_requires_matching_decodable_image():
    with pytest.raises(ValueError, match="INVALID_FILE"):
        validate_upload(b"%PDF-1.7", "image.png")
