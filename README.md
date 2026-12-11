# ⟦M303⟧ Mark303

Mark303 converts supported documents and text files into Markdown files. It builds on Microsoft's MarkItDown project; original licensing and third-party notices are retained in this repository.

## Supported inputs

- PDF (`.pdf`)
- Word (`.docx`)
- Excel (`.xlsx`, `.xls`)
- PowerPoint (`.pptx`)
- Plain text (`.txt`, `.text`, `.log`)
- HTML (`.html`, `.htm`)
- CSV (`.csv`)
- JSON (`.json`)
- XML (`.xml`)

Scanned PDFs are not OCR-processed.

## Install from GitHub without installing Python first

The installer uses `uv` to manage Python and install Mark303. Internet access is required.

**Windows Command Prompt:**

```cmd
curl.exe --fail --location https://raw.githubusercontent.com/codewarrior303/mark303/main/install.cmd --output "%TEMP%\mark303-install.cmd" && call "%TEMP%\mark303-install.cmd"
```

**macOS / Linux (Bash, Zsh, or Fish):**

```bash
set -o pipefail && curl -LsSf https://raw.githubusercontent.com/codewarrior303/mark303/main/install.sh | sh
```

After installation, open a new terminal and run `md`, `Md`, or `MD` to open the interactive file picker. It searches recursively by filename from the terminal's current folder, groups supported files by type in the order above, and skips hidden files, folders, and dependency folders. The installer creates `Documents/Mark303` if needed and reuses it if it already exists. A single conversion saves its `.md` under a type folder such as `Documents/Mark303/PDF`, preserving the source folder structure. Select multiple files with Ctrl+left-click or use the arrow keys with Ctrl+T, then press Enter to create a ZIP in `Documents/Mark303/ZIP`. Each ZIP contains one `Mark303` folder with type folders and selected Markdown files arranged in their original folder structure. Use F2/F3 to switch file groups or the arrow keys and mouse to select files. You can also run `md report.pdf` directly. Use `mkdir` to create folders.

If the account already has a custom Command Prompt `AutoRun` setting, the installer preserves it and stops instead of replacing it.

Both install commands stop if GitHub cannot download the installer; a 404 means the installer files have not been published on `main` yet.

## Uninstall

**Windows Command Prompt:**

```cmd
curl.exe --fail --location https://raw.githubusercontent.com/codewarrior303/mark303/main/uninstall.cmd --output "%TEMP%\mark303-uninstall.cmd" && call "%TEMP%\mark303-uninstall.cmd"
```

**macOS / Linux (Bash, Zsh, or Fish):**

```bash
curl -LsSf https://raw.githubusercontent.com/codewarrior303/mark303/main/install.sh | sh -s -- --uninstall
```

The uninstall command removes Mark303 and its `md`, `Md`, and `MD` shell shortcuts. Restart the terminal afterward.

## License

MIT. See [LICENSE](LICENSE).
