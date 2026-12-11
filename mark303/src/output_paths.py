from pathlib import Path


OUTPUT_CATEGORIES = (
    "PDF",
    "Word",
    "Excel",
    "PowerPoint",
    "Plain text",
    "HTML",
    "CSV",
    "JSON",
    "XML",
    "ZIP",
)


def ensure_output_directories() -> Path:
    """Create Mark303's output folders if they were removed."""
    output_root = Path.home() / "Documents" / "Mark303"
    for category in OUTPUT_CATEGORIES:
        (output_root / category).mkdir(parents=True, exist_ok=True)
    return output_root


def markdown_output_path(source: Path, category: str) -> Path:
    """Return a free Markdown filename directly inside its output category."""
    output_dir = Path.home() / "Documents" / "Mark303" / category
    output = output_dir / f"{source.stem}.md"
    index = 2
    while output.exists():
        output = output_dir / f"{source.stem} ({index}).md"
        index += 1
    return output
