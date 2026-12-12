from __future__ import annotations

import csv
import io
import json
import shutil
import subprocess
import tempfile
import wave
import zipfile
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
        if suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}:
            return _image_to_markdown(content)
        if suffix in {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm"}:
            return _audio_to_markdown(content, suffix)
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


_RAPID_OCR: Any = None


def _get_rapid_ocr() -> Any:
    global _RAPID_OCR
    if _RAPID_OCR is None:
        from rapidocr_onnxruntime import RapidOCR

        _RAPID_OCR = RapidOCR()
    return _RAPID_OCR


def _ocr_image_bytes(image_bytes: bytes) -> str:
    """Run RapidOCR (with Tesseract fallback) on raw image bytes."""
    try:
        ocr = _get_rapid_ocr()
        result, _ = ocr(image_bytes)
        if result:
            return "\n".join(item[1].strip() for item in result if len(item) >= 2 and item[1].strip())
    except Exception:
        pass

    tesseract = shutil.which("tesseract")
    if not tesseract:
        return ""
    try:
        proc = subprocess.run(
            [tesseract, "stdin", "stdout", "--psm", "6"],
            input=image_bytes,
            capture_output=True,
            timeout=30,
        )
        if proc.returncode == 0:
            return proc.stdout.decode("utf-8", errors="replace").strip()
    except Exception:
        return ""
    return ""


def _ocr_zip_media(content: bytes, media_prefix: str) -> str:
    """Extract embedded images from an OOXML zip archive and run OCR on them."""
    image_exts = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}
    texts: list[str] = []
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            for name in sorted(zf.namelist()):
                if name.startswith(media_prefix) and Path(name).suffix.lower() in image_exts:
                    ocr_text = _ocr_image_bytes(zf.read(name))
                    if ocr_text:
                        texts.append(ocr_text)
    except Exception:
        return ""
    return "\n\n".join(texts)


def _ocr_page_image(page: Any) -> str:
    """Run Tesseract OCR on a rendered pdfplumber page if tesseract is installed."""
    if not shutil.which("tesseract"):
        return ""
    try:
        pil_image = page.to_image(resolution=200).original
        buf = io.BytesIO()
        pil_image.save(buf, format="PNG")
        return _ocr_image_bytes(buf.getvalue())
    except Exception:
        return ""


def _clean_ocr_text(ocr_text: str, existing_text: str = "") -> str:
    """Drop diagram-noise lines and lines already present in extracted text."""
    existing_lines = {
        " ".join(line.split()).casefold()
        for line in existing_text.splitlines()
        if line.strip()
    }
    cleaned: list[str] = []
    for raw_line in ocr_text.splitlines():
        line = " ".join(raw_line.split())
        if not line:
            continue
        # Keep lines that contain at least one 2+ char alphanumeric token.
        if not any(len(token) >= 2 and any(ch.isalnum() for ch in token) for token in line.split()):
            continue
        if line.casefold() in existing_lines:
            continue
        existing_lines.add(line.casefold())
        cleaned.append(line)
    return "\n".join(cleaned)


_WHISPER_MODEL: Any = None


def _get_whisper_model() -> Any:
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        from faster_whisper import WhisperModel

        _WHISPER_MODEL = WhisperModel("tiny", device="cpu", compute_type="int8")
    return _WHISPER_MODEL


def _audio_to_markdown(content: bytes, suffix: str) -> str:
    """Extract audio metadata and offline speech transcription into Markdown."""
    sections: list[str] = []
    meta_lines = [f"- **Format:** {suffix.lstrip('.').upper()} ({len(content) / 1024:.1f} KB)"]
    if suffix == ".wav":
        try:
            with wave.open(io.BytesIO(content), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                duration = frames / float(rate) if rate else 0.0
                meta_lines.append(f"- **Duration:** {duration:.1f}s")
                meta_lines.append(f"- **Sample Rate:** {rate} Hz")
                meta_lines.append(f"- **Channels:** {wf.getnchannels()}")
        except Exception:
            pass
    sections.append("## Audio Metadata\n\n" + "\n".join(meta_lines))

    try:
        model = _get_whisper_model()
        with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
            tmp.write(content)
            tmp.flush()
            segments, _ = model.transcribe(tmp.name, beam_size=1)
            transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
        if transcript:
            sections.append(f"## Transcript\n\n{transcript}")
    except Exception:
        pass

    return "\n\n".join(sections)


def _image_to_markdown(content: bytes) -> str:
    """Extract EXIF metadata and offline OCR text from an image into Markdown."""
    sections: list[str] = []
    try:
        from PIL import ExifTags, Image

        with Image.open(io.BytesIO(content)) as img:
            meta_lines = [f"- **Format:** {img.format or 'Image'} ({img.width}x{img.height})"]
            exif = img.getexif()
            if exif:
                for tag_id in (271, 272, 306):  # Make, Model, DateTime
                    val = exif.get(tag_id)
                    if val:
                        tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                        meta_lines.append(f"- **{tag_name}:** {val}")
            sections.append("## Image Metadata\n\n" + "\n".join(meta_lines))
    except Exception:
        pass

    ocr_text = _clean_ocr_text(_ocr_image_bytes(content))
    if ocr_text:
        sections.append(f"## Extracted Text (OCR)\n\n{ocr_text}")

    return "\n\n".join(sections)


def _pdf_to_markdown(content: bytes) -> str:
    try:
        import pdfplumber
    except ImportError as exc:
        raise RuntimeError("PDF support requires pdfplumber.") from exc

    with pdfplumber.open(io.BytesIO(content)) as pdf:
        pages = []
        for index, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text or page.images:
                ocr_text = _clean_ocr_text(_ocr_page_image(page), text)
                if ocr_text:
                    text = f"{text}\n\n{ocr_text}".strip() if text else ocr_text
            if text:
                pages.append(f"## Page {index}\n\n{text}")
    return "\n\n".join(pages)


def _docx_to_markdown(content: bytes) -> str:
    try:
        import mammoth
    except ImportError as exc:
        raise RuntimeError("Word support requires Mammoth.") from exc
    result = mammoth.convert_to_html(io.BytesIO(content))
    text = _html_to_markdown(result.value)
    ocr_text = _ocr_zip_media(content, "word/media/")
    if ocr_text:
        return f"{text}\n\n## Image Text (OCR)\n\n{ocr_text}".strip()
    return text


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
    text = "\n\n".join(slides)
    ocr_text = _ocr_zip_media(content, "ppt/media/")
    if ocr_text:
        return f"{text}\n\n## Image Text (OCR)\n\n{ocr_text}".strip()
    return text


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
    text = "\n\n".join(sections)
    if suffix == ".xlsx":
        ocr_text = _ocr_zip_media(content, "xl/media/")
        if ocr_text:
            return f"{text}\n\n## Image Text (OCR)\n\n{ocr_text}".strip()
    return text
