from __future__ import annotations

import csv
import io
import json
import os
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
_LATEX_OCR: Any = None


def _get_rapid_ocr() -> Any:
    global _RAPID_OCR
    if _RAPID_OCR is None:
        from rapidocr_onnxruntime import RapidOCR

        threads = min(4, max(1, (os.cpu_count() or 2) // 2))
        try:
            _RAPID_OCR = RapidOCR(intra_op_num_threads=threads, inter_op_num_threads=1)
        except TypeError:
            _RAPID_OCR = RapidOCR()
    return _RAPID_OCR


def _get_latex_ocr() -> Any | None:
    global _LATEX_OCR
    if _LATEX_OCR is None:
        try:
            from .latex_ocr import OnnxLaTeXOCR

            _LATEX_OCR = OnnxLaTeXOCR()
        except Exception:
            return None
    return _LATEX_OCR


def _ocr_math_latex(image_bytes: bytes) -> str:
    """Run built-in ONNX LaTeX OCR on a formula/equation image."""
    model = _get_latex_ocr()
    if model is None:
        return ""
    try:
        res = model(image_bytes)
        if isinstance(res, tuple):
            res = res[0]
        return res.strip() if isinstance(res, str) else ""
    except Exception:
        return ""


def _is_formula_like_box(width: float, height: float, ocr_text: str = "") -> bool:
    """Heuristic for cropped equation/formula strips vs full photos/pages."""
    if height <= 0 or width <= 0:
        return False
    aspect = width / height
    if aspect < 1.8 or height > 300:
        return False
    return len(ocr_text.strip()) < 45


def _ocr_image_boxes(image_bytes: bytes) -> list[tuple[list[Any], str]]:
    """Return RapidOCR bounding boxes and text strings for image bytes."""
    try:
        ocr = _get_rapid_ocr()
        result, _ = ocr(image_bytes)
        if result:
            return [
                (item[0], item[1].strip())
                for item in result
                if len(item) >= 2 and item[0] and item[1].strip()
            ]
    except Exception:
        pass
    return []


def _render_ocr_spatial_grid(
    boxes: list[tuple[list[Any], str]],
    img_width: int,
    img_height: int,
    cols: int = 84,
    rows: int = 28,
) -> str | None:
    """Render RapidOCR bounding boxes onto a 2D ASCII spatial grid."""
    if not boxes or img_width <= 0 or img_height <= 0:
        return None
    grid = [[" " for _ in range(cols)] for _ in range(rows)]
    placed = 0
    for box, txt in boxes:
        clean = " ".join(txt.split())
        if not clean:
            continue
        xs = [pt[0] for pt in box]
        ys = [pt[1] for pt in box]
        cx = min(xs)
        cy = (min(ys) + max(ys)) / 2.0
        c = max(0, min(cols - 1, int((cx / img_width) * (cols - 1))))
        r = max(0, min(rows - 1, int((cy / img_height) * (rows - 1))))
        for offset, ch in enumerate(clean[: cols - c]):
            grid[r][c + offset] = ch
        placed += 1
    if not placed:
        return None
    rendered = ["".join(row).rstrip() for row in grid]
    non_empty = [i for i, row in enumerate(rendered) if row]
    if not non_empty:
        return None
    trimmed = rendered[non_empty[0] : non_empty[-1] + 1]
    return "```text\n" + "\n".join(trimmed) + "\n```"


_TESSERACT_LANGS: set[str] | None = None


def _find_tesseract() -> str | None:
    """Locate tesseract executable on PATH or default Windows install location."""
    found = shutil.which("tesseract")
    if found:
        return found
    if os.name == "nt":
        for candidate in (
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
        ):
            if candidate.exists():
                return str(candidate)
    return None


def _get_tesseract_langs() -> set[str]:
    """Return cached set of installed Tesseract language packs."""
    global _TESSERACT_LANGS
    if _TESSERACT_LANGS is not None:
        return _TESSERACT_LANGS
    tesseract = _find_tesseract()
    if not tesseract:
        _TESSERACT_LANGS = set()
        return _TESSERACT_LANGS
    try:
        proc = subprocess.run(
            [tesseract, "--list-langs"],
            capture_output=True,
            timeout=10,
        )
        if proc.returncode == 0:
            lines = proc.stdout.decode("utf-8", errors="replace").splitlines()
            _TESSERACT_LANGS = {line.strip() for line in lines[1:] if line.strip()}
            return _TESSERACT_LANGS
    except Exception:
        pass
    _TESSERACT_LANGS = set()
    return _TESSERACT_LANGS


def _ensure_tessdata_dir(lang_spec: str) -> Path | None:
    """Ensure required Tesseract language packs exist (auto-downloading tessdata_fast if needed)."""
    needed = [part.strip() for part in lang_spec.split("+") if part.strip()]
    if not needed:
        return None
    installed = _get_tesseract_langs()
    if all(lang in installed for lang in needed):
        return None
    cache_dir = Path.home() / ".cache" / "mark303" / "tessdata"
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        import urllib.request

        for lang in needed:
            target = cache_dir / f"{lang}.traineddata"
            if not target.exists() or target.stat().st_size == 0:
                url = f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/{lang}.traineddata"
                tmp = cache_dir / f".{lang}.traineddata.tmp"
                urllib.request.urlretrieve(url, tmp)
                tmp.replace(target)
        return cache_dir
    except Exception:
        return None


def _run_tesseract_ocr(image_bytes: bytes, lang: str | None = None, threads: int | None = None) -> str:
    """Run Tesseract OCR with capped CPU threads (OMP_THREAD_LIMIT)."""
    tesseract = _find_tesseract()
    if not tesseract:
        return ""
    omp = threads if threads is not None else min(2, max(1, (os.cpu_count() or 2) // 2))
    env = {**os.environ, "OMP_THREAD_LIMIT": str(omp)}
    cmd = [tesseract, "stdin", "stdout", "--psm", "6"]
    chosen_lang = lang or os.environ.get("MARK303_OCR_LANG", "").strip()
    if chosen_lang:
        tess_dir = _ensure_tessdata_dir(chosen_lang)
        if tess_dir is not None:
            cmd.extend(["--tessdata-dir", str(tess_dir)])
        cmd.extend(["-l", chosen_lang])
    try:
        proc = subprocess.run(cmd, input=image_bytes, capture_output=True, timeout=30, env=env)
        if proc.returncode == 0:
            return proc.stdout.decode("utf-8", errors="replace").strip()
    except Exception:
        return ""
    return ""


def _looks_like_rapidocr_gibberish(text: str) -> bool:
    """Detect when RapidOCR (ch/en) outputs garbled CJK+ASCII noise on non-Latin scripts like Bangla."""
    stripped = "".join(text.split())
    if len(stripped) < 3:
        return False
    cjk = sum(1 for ch in stripped if "\u4e00" <= ch <= "\u9fff")
    ascii_alnum = sum(1 for ch in stripped if ch.isascii() and ch.isalnum())
    weird = sum(1 for ch in stripped if not ch.isalnum() and ch not in ".,:;!?()[]{}-+=/_%$#@&*'\"")
    # Any CJK mixed with ASCII or pure short CJK on a non-CJK doc, or high symbol noise
    if cjk >= 1 and (ascii_alnum >= 2 or len(stripped) <= 20):
        return True
    if weird / len(stripped) > 0.22:
        return True
    return False


def _ocr_image_bytes(image_bytes: bytes) -> str:
    """Run RapidOCR (with smart multilingual/Bangla Tesseract fallback) on raw image bytes."""
    forced_lang = os.environ.get("MARK303_OCR_LANG", "").strip()
    if forced_lang:
        text = _run_tesseract_ocr(image_bytes, lang=forced_lang)
        if text:
            return text

    boxes = _ocr_image_boxes(image_bytes)
    if boxes:
        flat = "\n".join(text for _, text in boxes)
        if _looks_like_rapidocr_gibberish(flat) and _find_tesseract():
            ben_text = _run_tesseract_ocr(image_bytes, lang="ben+eng")
            if ben_text and any("\u0980" <= ch <= "\u09ff" for ch in ben_text):
                return ben_text
        return flat

    return _run_tesseract_ocr(image_bytes)


def _ocr_zip_media(content: bytes, media_prefix: str) -> str:
    """Extract embedded images from an OOXML zip archive and run OCR (plus formula LaTeX OCR)."""
    from PIL import Image

    image_exts = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}
    texts: list[str] = []
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            for name in sorted(zf.namelist()):
                if name.startswith(media_prefix) and Path(name).suffix.lower() in image_exts:
                    raw = zf.read(name)
                    ocr_text = _ocr_image_bytes(raw)
                    w, h = 0, 0
                    try:
                        with Image.open(io.BytesIO(raw)) as im:
                            w, h = im.size
                    except Exception:
                        pass
                    if _is_formula_like_box(w, h, ocr_text):
                        latex = _ocr_math_latex(raw)
                        if latex:
                            texts.append(f"$$\n{latex}\n$$")
                            continue
                    if ocr_text:
                        texts.append(ocr_text)
    except Exception:
        return ""
    return "\n\n".join(texts)


def _enhance_pil_for_ocr(pil_image: Any) -> bytes:
    """Convert PIL image to sharpened high-contrast grayscale PNG bytes for OCR."""
    from PIL import ImageEnhance, ImageOps

    gray = ImageOps.grayscale(pil_image)
    contrasted = ImageEnhance.Contrast(gray).enhance(1.5)
    buf = io.BytesIO()
    contrasted.save(buf, format="PNG")
    return buf.getvalue()


def _ocr_page_image_with_layout(
    page: Any,
    resolution: int = 160,
    prefer_lang: str | None = None,
) -> tuple[str, str | None, str | None]:
    """Run RapidOCR/Tesseract on a rendered pdfplumber page and return (text, 2D grid, detected_lang)."""
    try:
        pil_image = page.to_image(resolution=resolution).original
        img_bytes = _enhance_pil_for_ocr(pil_image)
        forced_lang = prefer_lang or os.environ.get("MARK303_OCR_LANG", "").strip()
        if forced_lang:
            tess = _run_tesseract_ocr(img_bytes, lang=forced_lang)
            if tess:
                return tess, None, forced_lang
        boxes = _ocr_image_boxes(img_bytes)
        if boxes:
            flat = "\n".join(text for _, text in boxes)
            if _looks_like_rapidocr_gibberish(flat) and _find_tesseract():
                ben_text = _run_tesseract_ocr(img_bytes, lang="ben+eng")
                if ben_text and any("\u0980" <= ch <= "\u09ff" for ch in ben_text):
                    return ben_text, None, "ben+eng"
            grid = _render_ocr_spatial_grid(boxes, pil_image.width, pil_image.height)
            return flat, grid, None
        return _run_tesseract_ocr(img_bytes), None, None
    except Exception:
        return "", None, None


def _ocr_page_image(page: Any) -> str:
    """Run OCR on a rendered pdfplumber page."""
    text, _, _ = _ocr_page_image_with_layout(page)
    return text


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


_WHISPER_CACHE: tuple[str, Any] | None = None


def _available_ram_gb() -> float | None:
    """Return approximate available system RAM in GB, or None if unavailable."""
    try:
        if os.name == "nt":
            import ctypes

            class _MemStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemStatus()
            stat.dwLength = ctypes.sizeof(_MemStatus)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return stat.ullAvailPhys / (1024**3)
        elif hasattr(os, "sysconf") and "SC_AVPHYS_PAGES" in os.sysconf_names:
            pages = os.sysconf("SC_AVPHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            if pages > 0 and page_size > 0:
                return (pages * page_size) / (1024**3)
    except Exception:
        pass
    return None


def _select_whisper_model(duration_sec: float | None) -> str:
    """Choose tiny, base, or small based on env override, available RAM, and duration."""
    override = os.environ.get("MARK303_WHISPER_MODEL", "").strip().lower()
    if override in {"tiny", "base", "small"}:
        return override
    ram_gb = _available_ram_gb()
    if ram_gb is not None and ram_gb < 2.0:
        return "tiny"
    if duration_sec is not None and duration_sec <= 180.0 and (ram_gb is None or ram_gb >= 4.0):
        return "small"
    return "base"


def _get_whisper_model(model_name: str) -> Any:
    global _WHISPER_CACHE
    if _WHISPER_CACHE is not None and _WHISPER_CACHE[0] == model_name:
        return _WHISPER_CACHE[1]
    _WHISPER_CACHE = None
    from faster_whisper import WhisperModel

    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    _WHISPER_CACHE = (model_name, model)
    return model


def _decode_audio_16k(content: bytes) -> tuple[Any, float | None]:
    """Decode audio bytes into a 16kHz mono float32 numpy array and duration."""
    import av
    import numpy as np

    with av.open(io.BytesIO(content), mode="r") as container:
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
        chunks = [
            resampled.to_ndarray().reshape(-1)
            for frame in container.decode(audio=0)
            for resampled in resampler.resample(frame)
        ]
    if not chunks:
        return np.zeros(0, dtype=np.float32), 0.0
    audio = np.concatenate(chunks).astype(np.float32)
    return audio, len(audio) / 16000.0


def _audio_to_markdown(content: bytes, suffix: str) -> str:
    """Extract audio metadata and offline speech transcription into Markdown."""
    sections: list[str] = []
    duration_sec: float | None = None
    meta_lines = [f"- **Format:** {suffix.lstrip('.').upper()} ({len(content) / 1024:.1f} KB)"]
    if suffix == ".wav":
        try:
            with wave.open(io.BytesIO(content), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                duration_sec = frames / float(rate) if rate else 0.0
                meta_lines.append(f"- **Duration:** {duration_sec:.1f}s")
                meta_lines.append(f"- **Sample Rate:** {rate} Hz")
                meta_lines.append(f"- **Channels:** {wf.getnchannels()}")
        except Exception:
            pass

    audio_array: Any = None
    try:
        audio_array, decoded_duration = _decode_audio_16k(content)
        if duration_sec is None and decoded_duration is not None:
            duration_sec = decoded_duration
            meta_lines.append(f"- **Duration:** {duration_sec:.1f}s")
    except Exception:
        pass

    sections.append("## Audio Metadata\n\n" + "\n".join(meta_lines))

    try:
        model_name = _select_whisper_model(duration_sec)
        model = _get_whisper_model(model_name)
        if audio_array is not None and len(audio_array) > 0:
            segments, info = model.transcribe(audio_array, beam_size=5, vad_filter=True)
        else:
            with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
                tmp.write(content)
                tmp.flush()
                segments, info = model.transcribe(tmp.name, beam_size=5, vad_filter=True)
        transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
        if transcript:
            lang = getattr(info, "language", None)
            heading = f"## Transcript ({lang})" if lang else "## Transcript"
            sections.append(f"{heading}\n\n{transcript}")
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

    # Run optional LaTeX math OCR when standard OCR output is short/sparse
    if len(ocr_text) < 40:
        latex = _ocr_math_latex(content)
        if latex:
            sections.append(f"## Formula (LaTeX)\n\n$$\n{latex}\n$$")

    return "\n\n".join(sections)


def _extract_page_text_with_scripts(page: Any) -> str:
    """Extract PDF page text while preserving simple subscripts/superscripts."""
    chars = getattr(page, "chars", None) or []
    if not chars:
        return (page.extract_text() or "").strip()
    try:
        # Group by vertical baseline (tolerant enough to keep sub/superscripts on the same line)
        sorted_chars = sorted(chars, key=lambda c: (round(c["top"], 1), c["x0"]))
        lines: list[list[dict[str, Any]]] = []
        for ch in sorted_chars:
            if not ch.get("text"):
                continue
            if not lines:
                lines.append([ch])
                continue
            anchor_top = max(c["top"] for c in lines[-1]) if len(lines[-1]) == 1 else sorted(c["top"] for c in lines[-1])[len(lines[-1]) // 2]
            tol = max(6.5, max(c.get("size", 10) for c in lines[-1]) * 0.6)
            if abs(ch["top"] - anchor_top) <= tol:
                lines[-1].append(ch)
            else:
                lines.append([ch])

        out_lines: list[str] = []
        for line_chars in lines:
            line_chars.sort(key=lambda c: c["x0"])
            sizes = sorted(c.get("size", 10.0) for c in line_chars if c["text"].strip())
            if not sizes:
                continue
            base_size = sizes[len(sizes) // 2]
            normal_bottoms = sorted(
                c["bottom"] for c in line_chars if c["text"].strip() and c.get("size", 10.0) >= base_size * 0.85
            )
            base_bottom = normal_bottoms[len(normal_bottoms) // 2] if normal_bottoms else line_chars[0]["bottom"]

            parts: list[str] = []
            prev_x1: float | None = None
            active_script: str | None = None
            script_buf: list[str] = []

            def flush_script() -> None:
                nonlocal active_script, script_buf
                if active_script and script_buf:
                    token = "".join(script_buf).strip()
                    if token:
                        prefix = "^" if active_script == "sup" else "_"
                        parts.append(f"{prefix}{{{token}}}" if len(token) > 1 else f"{prefix}{token}")
                active_script = None
                script_buf = []

            for ch in line_chars:
                txt = ch["text"]
                if prev_x1 is not None and ch["x0"] - prev_x1 > base_size * 0.28:
                    flush_script()
                    parts.append(" ")
                prev_x1 = ch["x1"]
                if not txt.strip():
                    if active_script:
                        script_buf.append(" ")
                    else:
                        parts.append(" ")
                    continue
                size = ch.get("size", base_size)
                dy = ch["bottom"] - base_bottom
                is_small = size < base_size * 0.85
                if is_small and dy < -base_size * 0.16:
                    kind = "sup"
                elif is_small and dy > base_size * 0.16:
                    kind = "sub"
                else:
                    kind = None
                if kind:
                    if active_script and active_script != kind:
                        flush_script()
                    active_script = kind
                    script_buf.append(txt)
                else:
                    flush_script()
                    parts.append(txt)
            flush_script()
            rendered = "".join(parts).strip()
            if rendered:
                out_lines.append(rendered)
        return "\n".join(out_lines).strip()
    except Exception:
        return (page.extract_text() or "").strip()


def _render_vector_diagram_map(page: Any, cols: int = 76, rows: int = 24) -> str | None:
    """Render a compact 2D ASCII spatial map of vector lines and text labels."""
    width = float(getattr(page, "width", 0) or 0)
    height = float(getattr(page, "height", 0) or 0)
    if width <= 0 or height <= 0:
        return None
    grid = [[" " for _ in range(cols)] for _ in range(rows)]

    def to_col(x: float) -> int:
        return max(0, min(cols - 1, int((x / width) * (cols - 1))))

    def to_row(y: float) -> int:
        return max(0, min(rows - 1, int((y / height) * (rows - 1))))

    for line in getattr(page, "lines", None) or []:
        c0, r0 = to_col(line["x0"]), to_row(line["top"])
        c1, r1 = to_col(line["x1"]), to_row(line["bottom"])
        if r0 == r1:
            for c in range(min(c0, c1), max(c0, c1) + 1):
                grid[r0][c] = "┼" if grid[r0][c] == "│" else "─"
        elif c0 == c1:
            for r in range(min(r0, r1), max(r0, r1) + 1):
                grid[r][c0] = "┼" if grid[r][c0] == "─" else "│"

    for word in page.extract_words() or []:
        txt = word.get("text", "").strip()
        if not txt:
            continue
        r = to_row((word["top"] + word["bottom"]) / 2)
        c = to_col(word["x0"])
        for offset, ch in enumerate(txt[: cols - c]):
            grid[r][c + offset] = ch

    rendered = ["".join(row).rstrip() for row in grid]
    non_empty = [i for i, row in enumerate(rendered) if row]
    if not non_empty:
        return None
    trimmed = rendered[non_empty[0] : non_empty[-1] + 1]
    return "```text\n" + "\n".join(trimmed) + "\n```"


def _has_diagram_image(page: Any) -> bool:
    """Return True if the page contains a substantial embedded image (ignoring tiny logos/icons)."""
    images = getattr(page, "images", None) or []
    if not images:
        return False
    page_area = float(getattr(page, "width", 0) or 0) * float(getattr(page, "height", 0) or 0)
    if page_area <= 0:
        return True
    for img in images:
        w = max(0.0, float(img.get("x1", 0)) - float(img.get("x0", 0)))
        h = max(0.0, float(img.get("bottom", 0)) - float(img.get("top", 0)))
        if (w * h) / page_area >= 0.08:
            return True
    return False


def _extract_pdf_page_formulas(page: Any) -> list[str]:
    """Detect equation-shaped embedded images on a PDF page and convert them to LaTeX."""
    images = getattr(page, "images", None) or []
    if not images:
        return []
    pw = float(getattr(page, "width", 0) or 0)
    ph = float(getattr(page, "height", 0) or 0)
    page_area = pw * ph
    if page_area <= 0:
        return []
    formulas: list[str] = []
    for img in images[:6]:
        x0 = max(0.0, float(img.get("x0", 0)))
        top = max(0.0, float(img.get("top", 0)))
        x1 = min(pw, float(img.get("x1", 0)))
        bottom = min(ph, float(img.get("bottom", 0)))
        w, h = x1 - x0, bottom - top
        if w <= 0 or h <= 0 or (w * h) / page_area > 0.35:
            continue
        if w / h < 1.8 or not (14.0 <= h <= 160.0):
            continue
        try:
            cropped = page.within_bbox((x0, top, x1, bottom))
            if len((cropped.extract_text() or "").strip()) >= 20:
                continue
            pil_crop = cropped.to_image(resolution=200).original
            buf = io.BytesIO()
            pil_crop.save(buf, format="PNG")
            raw = buf.getvalue()
            quick_ocr = _clean_ocr_text(_ocr_image_bytes(raw))
            if len(quick_ocr) < 45:
                latex = _ocr_math_latex(raw)
                if latex:
                    formulas.append(f"$$\n{latex}\n$$")
        except Exception:
            continue
    return formulas


def _pdf_to_markdown(content: bytes) -> str:
    try:
        import pdfplumber
    except ImportError as exc:
        raise RuntimeError("PDF support requires pdfplumber.") from exc

    # Fast path using pypdfium2 for pure-text digital pages (10x faster than char-by-char pdfplumber)
    fast_texts: list[str] | None = None
    try:
        import pypdfium2 as pdfium

        doc = pdfium.PdfDocument(content)
        try:
            fast_texts = []
            for i in range(len(doc)):
                p = doc[i]
                tp = p.get_textpage()
                fast_texts.append((tp.get_text_bounded() or "").strip())
                tp.close()
                p.close()
        finally:
            doc.close()
    except Exception:
        fast_texts = None

    with pdfplumber.open(io.BytesIO(content)) as pdf:
        total_pages = len(pdf.pages)
        # If nearly all pages are scanned (0 digital text), use parallel OCR workers (3x faster, ~40% CPU)
        if fast_texts is not None and total_pages >= 4:
            scanned_count = sum(1 for t in fast_texts if len(t) < 40)
            if scanned_count >= total_pages * 0.8:
                return _pdf_scanned_parallel_to_markdown(content, total_pages)

        pages = []
        sticky_ocr_lang: str | None = None
        for index, page in enumerate(pdf.pages, start=1):
            try:
                fast_text = fast_texts[index - 1] if fast_texts and index - 1 < len(fast_texts) else None
                has_diagram_img = _has_diagram_image(page)
                vector_count = len(getattr(page, "lines", None) or []) + len(getattr(page, "curves", None) or [])
                has_vector_diagram = vector_count >= 12
                # Use fast pypdfium2 text on normal prose pages; use script-aware extraction on diagram/short pages
                if fast_text is not None and len(fast_text) >= 40 and not has_vector_diagram and not has_diagram_img:
                    text = fast_text
                else:
                    text = _extract_page_text_with_scripts(page)
                ocr_grid: str | None = None
                if len(text) < 40 or has_diagram_img:
                    raw_ocr, ocr_grid, detected_lang = _ocr_page_image_with_layout(page, prefer_lang=sticky_ocr_lang)
                    if detected_lang and not sticky_ocr_lang:
                        sticky_ocr_lang = detected_lang
                    ocr_text = _clean_ocr_text(raw_ocr, text)
                    if ocr_text:
                        text = f"{text}\n\n{ocr_text}".strip() if text else ocr_text
                diagram_map = ocr_grid if (has_diagram_img and ocr_grid) else (
                    _render_vector_diagram_map(page) if has_vector_diagram and not has_diagram_img else None
                )
                blocks: list[str] = []
                if text:
                    blocks.append(text)
                formulas = _extract_pdf_page_formulas(page) if page.images else []
                if formulas:
                    blocks.append("### Formulas (LaTeX)\n\n" + "\n\n".join(formulas))
                if diagram_map:
                    blocks.append(f"### Spatial Diagram Layout\n\n{diagram_map}")
                if blocks:
                    pages.append(f"## Page {index}\n\n" + "\n\n".join(blocks))
            finally:
                try:
                    page.flush_cache()
                except Exception:
                    pass
    return "\n\n".join(pages)


def _pdf_scanned_parallel_to_markdown(content: bytes, total_pages: int) -> str:
    """Fast parallel OCR pipeline for scanned PDFs with thread-safe PDFium rendering & CPU capping."""
    from concurrent.futures import ThreadPoolExecutor
    import threading
    import pypdfium2 as pdfium

    render_lock = threading.Lock()
    doc = pdfium.PdfDocument(content)
    try:
        def render_png(page_idx: int, scale: float = 160 / 72.0) -> tuple[int, bytes, int, int]:
            with render_lock:
                page = doc[page_idx]
                try:
                    bitmap = page.render(scale=scale)
                    try:
                        pil_img = bitmap.to_pil()
                        w, h = pil_img.width, pil_img.height
                        img_bytes = _enhance_pil_for_ocr(pil_img)
                        return page_idx, img_bytes, w, h
                    finally:
                        bitmap.close()
                finally:
                    page.close()

        # Step 1: Detect language once from a sample of early/middle pages so even cover pages use ben+eng
        forced_lang = os.environ.get("MARK303_OCR_LANG", "").strip() or None
        detected_lang: str | None = forced_lang
        if not detected_lang and _find_tesseract():
            sample_indices = sorted({min(i, total_pages - 1) for i in (0, 2, 5, 10)})
            for idx in sample_indices:
                _, img_bytes, _, _ = render_png(idx)
                boxes = _ocr_image_boxes(img_bytes)
                flat = "\n".join(t for _, t in boxes)
                if flat and _looks_like_rapidocr_gibberish(flat):
                    ben_text = _run_tesseract_ocr(img_bytes, lang="ben+eng", threads=1)
                    if ben_text and any("\u0980" <= ch <= "\u09ff" for ch in ben_text):
                        detected_lang = "ben+eng"
                        break

        # Step 2: Process all pages in parallel with capped workers (~40-50% CPU)
        workers = min(4, max(1, (os.cpu_count() or 2) // 2))

        def process_page(page_idx: int) -> tuple[int, str]:
            _, img_bytes, w, h = render_png(page_idx)
            if detected_lang:
                raw = _run_tesseract_ocr(img_bytes, lang=detected_lang, threads=1)
                cleaned = _clean_ocr_text(raw)
                return page_idx, f"## Page {page_idx + 1}\n\n{cleaned}" if cleaned else ""
            boxes = _ocr_image_boxes(img_bytes)
            if boxes:
                flat = "\n".join(t for _, t in boxes)
                cleaned = _clean_ocr_text(flat)
                grid = _render_ocr_spatial_grid(boxes, w, h)
                blocks = []
                if cleaned:
                    blocks.append(cleaned)
                if grid:
                    blocks.append(f"### Spatial Diagram Layout\n\n{grid}")
                return page_idx, f"## Page {page_idx + 1}\n\n" + "\n\n".join(blocks) if blocks else ""
            raw = _run_tesseract_ocr(img_bytes, threads=1)
            cleaned = _clean_ocr_text(raw)
            return page_idx, f"## Page {page_idx + 1}\n\n{cleaned}" if cleaned else ""

        results: dict[int, str] = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for idx, block in pool.map(process_page, range(total_pages)):
                if block:
                    results[idx] = block
        return "\n\n".join(results[i] for i in sorted(results))
    finally:
        doc.close()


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
