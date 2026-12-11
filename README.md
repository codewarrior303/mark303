<div align="center">

# ⟦M303⟧ M A R K 3 0 3

### Convert documents into Markdown. Find files, select, and convert—all from your terminal.

<p>
  <a href="https://github.com/codewarrior303/mark303"><img src="https://img.shields.io/github/stars/codewarrior303/mark303?style=flat-square&label=GitHub%20stars&color=e4c477" alt="GitHub stars"></a>
  <img src="https://img.shields.io/badge/version-v1.0.2-6f9e83?style=flat-square" alt="Mark303 version 1.0.2">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-7287a3?style=flat-square" alt="Available for Windows, macOS, and Linux">
  <img src="https://img.shields.io/badge/install-from%20GitHub-c6a86a?style=flat-square" alt="Install from GitHub">
</p>

</div>

Mark303 converts common document and text files into Markdown. Its terminal file picker searches your current folder and helps you convert one file or bundle multiple files together.

## Supported inputs

| File type | Extensions | Notes |
| --- | --- | --- |
| PDF | `.pdf` | Text extraction + automatic OCR for scanned pages & images |
| Word | `.docx` | Full formatting + OCR on embedded images |
| Excel | `.xlsx`, `.xls` | Markdown tables + OCR on embedded images (`.xlsx`) |
| PowerPoint | `.pptx` | Slide text, tables + OCR on embedded images |
| Plain text | `.txt`, `.text`, `.log` | Direct text output |
| HTML | `.html`, `.htm` | Clean Markdown conversion |
| CSV | `.csv` | Markdown tables |
| JSON | `.json` | Formatted JSON code block |
| XML | `.xml` | Formatted XML code block |

> **OCR Support:** When `tesseract` is installed on your system, Mark303 automatically scans images and scanned PDF pages, deduplicating repeated text and filtering diagram noise for clean, token-efficient Markdown.

## Install

Python does not need to be installed first. Mark303's installer sets up the required Python runtime and dependencies. Internet access is required.

### Windows Command Prompt

Run this in **Command Prompt**:

```cmd
curl.exe --fail --location https://raw.githubusercontent.com/codewarrior303/mark303/main/install.cmd --output "%TEMP%\mark303-install.cmd" && call "%TEMP%\mark303-install.cmd"
```

### macOS or Linux

Run this in a Bash or Zsh terminal:

```bash
set -o pipefail && curl -LsSf https://raw.githubusercontent.com/codewarrior303/mark303/main/install.sh | sh
```

## Use Mark303

Open a new terminal after installation, then run:

```sh
m303
```

The file picker searches from your current folder and skips hidden files and folders. Type part of a filename to filter the list.

| Action | Control |
| --- | --- |
| Move through files | `↑` / `↓` |
| Change file type | `F2` / `F3` |
| Select or unselect a file | `Ctrl+↑` / `Ctrl+↓` or `Ctrl` + left-click (left-click a selected file to unselect) |
| Convert selected file(s) | `Enter` |
| Close the picker | `Esc` |

### Output folders

During installation, Mark303 creates `Documents/Mark303` and all output folders inside it:

```text
Documents/Mark303/
├── PDF/
├── Word/
├── Excel/
├── PowerPoint/
├── Plain text/
├── HTML/
├── CSV/
├── JSON/
├── XML/
└── ZIP/
```

If Mark303 was installed before these folders were added, run the install command again. It reuses `Documents/Mark303` and creates any missing folders.

### Where converted files go

- **One file:** saved directly in its type folder, for example `Documents/Mark303/Excel/report.md`. Mark303 does not create a `Downloads` subfolder.
- **Multiple files:** saved as `Documents/Mark303/ZIP/Mark303 - YYYY-MM-DD.zip`. Extracting it creates one dated folder containing all selected Markdown files directly, with no extra type or source folders.

If two converted files have the same name, Mark303 adds a number to the new Markdown filename so it does not overwrite the earlier file.

```text
After extracting Mark303 - YYYY-MM-DD.zip:
Mark303 - YYYY-MM-DD/
├── report.md
└── notes.md
```

You can also convert a file directly:

```sh
m303 report.pdf
```

## Uninstall

### Windows Command Prompt

```cmd
curl.exe --fail --location https://raw.githubusercontent.com/codewarrior303/mark303/main/uninstall.cmd --output "%TEMP%\mark303-uninstall.cmd" && call "%TEMP%\mark303-uninstall.cmd"
```

### macOS or Linux

```bash
curl -LsSf https://raw.githubusercontent.com/codewarrior303/mark303/main/install.sh | sh -s -- --uninstall
```

Uninstall removes Mark303 and its `m303` command setup. Converted files in `Documents/Mark303` are kept. Restart the terminal to refresh its commands.
