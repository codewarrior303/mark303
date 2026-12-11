from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from defusedxml import ElementTree


@dataclass(frozen=True)
class ConversionResult:
    text_content: str
    title: str


class Mark303:
    """Convert supported documents and text files to Markdown."""

    def convert(self, source: str | Path) -> ConversionResult:
        path = Path(source)
        if not path.is_file():
            raise FileNotFoundError(f"Input file does not exist: {path}")

        text = self._convert_bytes(path.suffix.lower(), path.read_bytes())
        return ConversionResult(text, path.stem)

    def _convert_bytes(self, suffix: str, content: bytes) -> str:
        if suffix in {".txt", ".text", ".log"}:
            return _decode(content)
        if suffix == ".csv":
            return _csv_to_markdown(content)
        if suffix == ".json":
            value = json.loads(_decode(content))
            return f"```json\n{json.dumps(value, ensure_ascii=False, indent=2)}\n```"
        if suffix == ".xml":
            root = ElementTree.fromstring(content)
            xml_text = ElementTree.tostring(root, encoding="unicode")
            return f"```xml\n{xml_text}\n```"
        if suffix in {".html", ".htm"}:
            return _html_to_markdown(_decode(content))
        if suffix == ".pdf":
            return _pdf_to_markdown(content)
        if suffix == ".docx":
            return _docx_to_markdown(content)
        if suffix == ".pptx":
            return _pptx_to_markdown(content)
        if suffix in {".xlsx", ".xls"}:
            return _excel_to_markdown(content, suffix)
        supported = ".pdf, .pptx, .docx, .xlsx, .xls, .html, .htm, .csv, .json, .xml, .txt"
        raise ValueError(f"Unsupported file type '{suffix or '(no extension)'}'. Supported types: {supported}.")


def _decode(content: bytes) -> str:
    return content.decode("utf-8-sig", errors="replace")


def _markdown_table(headers: list[Any], rows: list[list[Any]]) -> str:
    def cell(value: Any) -> str:
        return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ").strip()

    width = max(len(headers), max((len(row) for row in rows), default=0))
    if width == 0:
        return ""

    headers = headers + [""] * (width - len(headers))
    lines = ["| " + " | ".join(cell(value) for value in headers) + " |"]
    lines.append("| " + " | ".join("---" for _ in range(width)) + " |")
    for row in rows:
        padded_row = row + [""] * (width - len(row))
        lines.append("| " + " | ".join(cell(value) for value in padded_row) + " |")
    return "\n".join(lines)


def _csv_to_markdown(content: bytes) -> str:
    text = _decode(content)
    try:
        dialect = csv.Sniffer().sniff(text[:4096])
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    if not rows:
        return ""
    return _markdown_table(rows[0], rows[1:])


def _html_to_markdown(source: str) -> str:
    from markdownify import markdownify

    return markdownify(source, heading_style="ATX").strip()


def _pdf_to_markdown(content: bytes) -> str:
    try:
        import pdfplumber
    except ImportError as exc:
        raise RuntimeError("PDF support requires pdfplumber.") from exc

    with pdfplumber.open(io.BytesIO(content)) as pdf:
        pages = []
        for index, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append(f"## Page {index}\n\n{text}")
    return "\n\n".join(pages)


def _docx_to_markdown(content: bytes) -> str:
    try:
        import mammoth
    except ImportError as exc:
        raise RuntimeError("Word support requires Mammoth.") from exc
    result = mammoth.convert_to_html(io.BytesIO(content))
    return _html_to_markdown(result.value)


def _pptx_to_markdown(content: bytes) -> str:
    try:
        from pptx import Presentation
    except ImportError as exc:
        raise RuntimeError("PowerPoint support requires python-pptx.") from exc

    presentation = Presentation(io.BytesIO(content))
    slides = []
    for index, slide in enumerate(presentation.slides, start=1):
        blocks = [f"## Slide {index}"]
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False) and shape.text.strip():
                blocks.append(shape.text.strip())
            if getattr(shape, "has_table", False):
                rows = [[cell.text for cell in row.cells] for row in shape.table.rows]
                if rows:
                    blocks.append(_markdown_table(rows[0], rows[1:]))
        slides.append("\n\n".join(blocks))
    return "\n\n".join(slides)


def _excel_to_markdown(content: bytes, suffix: str) -> str:
    try:
        import pandas as pd
    except ImportError as exc:
        raise RuntimeError("Excel support requires pandas.") from exc

    engine = "openpyxl" if suffix == ".xlsx" else "xlrd"
    sheets = pd.read_excel(io.BytesIO(content), sheet_name=None, engine=engine)
    sections = []
    for name, frame in sheets.items():
        rows = frame.fillna("").values.tolist()
        sections.append(f"## {name}\n\n" + _markdown_table(list(frame.columns), rows))
    return "\n\n".join(sections)
