from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF
import pandas as pd
import pytesseract
from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from pdf2image import convert_from_path
from PIL import Image
from pptx import Presentation

from app.core.config import settings
from app.core.logging import logger


@dataclass
class ParsedPage:
    page: int | None
    text: str


def parse_document(file_path: str, file_type: str) -> list[ParsedPage]:
    ext = file_type.lower()
    parser = _PARSERS.get(ext)
    if parser is None:
        raise ValueError(f"No parser registered for file type '{ext}'")
    pages = parser(file_path)
    return [p for p in pages if p.text.strip()]


def _correct_orientation(image: Image.Image) -> Image.Image:
    try:
        osd = pytesseract.image_to_osd(image)
        rotation = next(int(line.split(":")[1]) for line in osd.splitlines() if line.startswith("Rotate:"))
        if rotation:
            return image.rotate(-rotation, expand=True)
    except pytesseract.TesseractError:
        pass  # OSD can fail on sparse/blank pages — keep the original orientation.
    return image


def _ocr_image(image: Image.Image) -> str:
    image = _correct_orientation(image)
    try:
        return pytesseract.image_to_string(image, lang=settings.ocr_languages)
    except pytesseract.TesseractError as exc:
        logger.warning(
            "OCR languages '{}' unavailable ({}); falling back to 'eng'", settings.ocr_languages, exc
        )
        return pytesseract.image_to_string(image, lang="eng")


def _parse_pdf(file_path: str) -> list[ParsedPage]:
    pages: list[ParsedPage] = []
    scanned_page_numbers: list[int] = []

    with fitz.open(file_path) as doc:
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text")
            if not text.strip():
                scanned_page_numbers.append(i)
            pages.append(ParsedPage(page=i, text=text))

    if scanned_page_numbers:
        logger.info("OCR: {} scanned page(s) detected in {}", len(scanned_page_numbers), file_path)
        for page_number in scanned_page_numbers:
            images = convert_from_path(
                file_path, dpi=settings.ocr_dpi, first_page=page_number, last_page=page_number
            )
            if not images:
                continue
            ocr_text = _ocr_image(images[0])
            pages[page_number - 1] = ParsedPage(page=page_number, text=ocr_text)

    return pages


def _parse_pptx(file_path: str) -> list[ParsedPage]:
    presentation = Presentation(file_path)
    pages: list[ParsedPage] = []
    for i, slide in enumerate(presentation.slides, start=1):
        lines: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    line = "".join(run.text for run in paragraph.runs)
                    if line.strip():
                        lines.append(line)
            if shape.has_table:
                for row in shape.table.rows:
                    row_text = " | ".join(cell.text for cell in row.cells)
                    if row_text.strip():
                        lines.append(row_text)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
            lines.append(f"[Notes] {slide.notes_slide.notes_text_frame.text}")
        pages.append(ParsedPage(page=i, text="\n".join(lines)))
    return pages


def _parse_docx(file_path: str) -> list[ParsedPage]:
    doc = DocxDocument(file_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text for cell in row.cells)
            if row_text.strip():
                paragraphs.append(row_text)
    return [ParsedPage(page=None, text="\n".join(paragraphs))]


def _parse_xlsx(file_path: str) -> list[ParsedPage]:
    sheets = pd.read_excel(file_path, sheet_name=None, dtype=str)
    pages: list[ParsedPage] = []
    for i, (sheet_name, frame) in enumerate(sheets.items(), start=1):
        frame = frame.fillna("")
        text = f"[Feuille: {sheet_name}]\n" + frame.to_csv(index=False, sep="\t")
        pages.append(ParsedPage(page=i, text=text))
    return pages


def _parse_csv(file_path: str) -> list[ParsedPage]:
    frame = pd.read_csv(file_path, dtype=str, keep_default_na=False, on_bad_lines="skip")
    return [ParsedPage(page=None, text=frame.to_csv(index=False, sep="\t"))]


def _parse_text(file_path: str) -> list[ParsedPage]:
    text = Path(file_path).read_text(encoding="utf-8", errors="replace")
    return [ParsedPage(page=None, text=text)]


def _parse_html(file_path: str) -> list[ParsedPage]:
    raw_html = Path(file_path).read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw_html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return [ParsedPage(page=None, text="\n".join(lines))]


_PARSERS = {
    ".pdf": _parse_pdf,
    ".docx": _parse_docx,
    ".xlsx": _parse_xlsx,
    ".csv": _parse_csv,
    ".txt": _parse_text,
    ".md": _parse_text,
    ".html": _parse_html,
    ".htm": _parse_html,
    ".pptx": _parse_pptx,
}
