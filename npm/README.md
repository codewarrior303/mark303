a<div align="center">

# ⟦M303⟧ M A R K 3 0 3

### Convert documents into clean, token-efficient Markdown—right from your terminal, Python, or Node.js.

<p>
  <a href="https://github.com/codewarrior303/mark303"><img src="https://img.shields.io/github/stars/codewarrior303/mark303?style=flat-square&label=GitHub%20stars&color=e4c477" alt="GitHub stars"></a>
  <a href="https://pypi.org/project/mark303/"><img src="https://img.shields.io/github/v/release/codewarrior303/mark303?style=flat-square&label=PyPI&color=6f9e83" alt="Mark303 PyPI version"></a>
  <a href="https://www.npmjs.com/package/mark303"><img src="https://img.shields.io/npm/v/mark303?style=flat-square&label=npm&color=c6a86a" alt="Mark303 npm version"></a>
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-7287a3?style=flat-square" alt="Available for Windows, macOS, and Linux">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-8b949e?style=flat-square" alt="MIT License"></a>
  <a href="https://m8ven.ai/mcp/codewarrior303/mark303?s=readme"><img src="https://m8ven.ai/badge/mcp/codewarrior303/mark303?variant=verified" alt="M8ven Verified"></a>
</p>

</div>

**Mark303** converts documents, spreadsheets, slides, and scanned files into clean, LLM-ready Markdown. It comes with a responsive interactive terminal UI (`m303`), built-in **100% offline OCR**, and native libraries for **Python** and **Node.js / TypeScript**.

## Supported inputs

| File type | Extensions |
| --- | --- |
| PDF | `.pdf` |
| Word | `.docx` |
| Excel | `.xlsx`, `.xls` |
| PowerPoint | `.pptx` |
| Plain text | `.txt`, `.text`, `.log` |
| HTML | `.html`, `.htm` |
| CSV | `.csv` |
| JSON | `.json` |
| XML | `.xml` |

> **Offline OCR, Math LaTeX & Spatial Layout Support:** Mark303 uses **RapidOCR** (`rapidocr-onnxruntime` with automatic CPU thread capping, contrast enhancement, and per-page memory cleanup) plus a **built-in ONNX LaTeX Math OCR engine** to convert embedded formula images in PDFs, Word, PowerPoint, and images directly into `$$ ... $$` LaTeX—100% offline with zero NumPy/Pandas conflicts. Digital PDFs preserve subscripts/superscripts (`V_{dc}`, `10^{-3}`), and diagram/circuit pages include a **2D Spatial Diagram Layout** grid. For **scanned Bangla** or other non-Latin PDFs, the CLI installers (`install.sh` / `install.cmd`) and Docker image include Tesseract automatically, and Mark303 auto-downloads `ben.traineddata` (~1.2 MB) into `~/.cache/mark303/tessdata/` on first use (or override any language with `MARK303_OCR_LANG=ben+eng`).

## Install CLI (Recommended)

Python does not need to be installed first. Mark303's installer sets up the required runtime and dependencies automatically.

### Windows Command Prompt

```cmd
curl.exe --fail --location --silent --show-error https://raw.githubusercontent.com/codewarrior303/mark303/main/install.cmd --output "%TEMP%\mark303-install.cmd" && call "%TEMP%\mark303-install.cmd"
```

### macOS or Linux

```bash
set -o pipefail && curl -LsSf https://raw.githubusercontent.com/codewarrior303/mark303/main/install.sh | sh
```

## Use Mark303

Run `m303` in any folder to launch the interactive file picker:

```sh
m303
```

Or convert a single file directly:

```sh
m303 report.pdf
```

| Action | Control |
| --- | --- |
| Move through files | `↑` / `↓` |
| Change file type | `F2` / `F3` |
| Select or unselect a file | `Ctrl+↑` / `Ctrl+↓` or `Ctrl` + left-click (left-click a selected file to unselect) |
| Convert selected file(s) | `Enter` |
| Close the picker | `Esc` |

### Output folders

- **One file:** saved directly in `Documents/Mark303/<Type>/`, for example `Documents/Mark303/Excel/report.md`.
- **Multiple files:** saved as `Documents/Mark303/ZIP/Mark303 - YYYY-MM-DD.zip`. Extracting it creates one dated folder containing all selected Markdown files directly.

## Install Packages (For Developers)

### Python ([PyPI](https://pypi.org/project/mark303/))

```sh
pip install mark303
```

### Node.js / npx ([npm](https://www.npmjs.com/package/mark303))

```sh
npm install mark303
```

### Docker ([Docker Hub](https://hub.docker.com/r/codewarrior303/mark303))

```sh
docker pull codewarrior303/mark303:latest
```

## Use Packages

> **Image & Audio Support (Packages):** Both Python and Node.js APIs also accept direct image files (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tiff`) for EXIF metadata + offline OCR, and audio files (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`, `.webm`) for audio metadata + offline speech transcription (`faster-whisper`). Audio transcription automatically selects `tiny`, `base`, or `small` based on available RAM and audio duration (override with `MARK303_WHISPER_MODEL=tiny|base|small`).

### Python API

```python
from mark303 import Mark303

md = Mark303()
print(md.convert("lecture.pdf").text_content)   # Document + OCR
print(md.convert("photo.jpg").text_content)     # Image EXIF + OCR
print(md.convert("voice.mp3").text_content)     # Audio metadata + Transcript
```

### Node.js / TypeScript API

```js
import { convertToMarkdown, convertFile } from "mark303";

const docMd = await convertToMarkdown("lecture.pdf");   // Document + OCR
const imgMd = await convertToMarkdown("photo.jpg");     // Image EXIF + OCR
const audMd = await convertToMarkdown("voice.mp3");     // Audio metadata + Transcript
await convertFile("lecture.pdf", "lecture.md");
```

### MCP Server (For AI Agents)

Connect Mark303 to **Claude code**, **Cursor**, **Codex**, **Antigravity**, or **VS Code** so your AI agent can automatically convert documents, images, and audio into token-efficient Markdown:

```json
{
  "mcpServers": {
    "mark303": {
      "command": "m303-mcp"
    }
  }
}
```

## Uninstall

### Windows Command Prompt

```cmd
curl.exe --fail --location --silent --show-error https://raw.githubusercontent.com/codewarrior303/mark303/main/uninstall.cmd --output "%TEMP%\mark303-uninstall.cmd" && call "%TEMP%\mark303-uninstall.cmd"
```

### macOS or Linux

```bash
set -o pipefail && curl -LsSf https://raw.githubusercontent.com/codewarrior303/mark303/main/install.sh | sh -s -- --uninstall
```

## License

MIT © [Ahnaf Shahriar Abir](https://github.com/codewarrior303)
