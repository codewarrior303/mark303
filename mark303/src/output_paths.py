from pathlib import Path


def markdown_output_path(source: Path, category: str) -> Path:
    """Return a free Markdown filename directly inside its output category."""
    output_dir = Path.home() / "Documents" / "Mark303" / category
    output = output_dir / f"{source.stem}.md"
    index = 2
    while output.exists():
        output = output_dir / f"{source.stem} ({index}).md"
        index += 1
    return output
