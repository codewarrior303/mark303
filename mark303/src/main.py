from __future__ import annotations

import argparse
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from .init import Mark303, __version__
from .file_picker import EXTENSION_GROUP, choose_file


def main() -> int:
    parser = argparse.ArgumentParser(prog="Mark303", description="Convert supported files into Markdown.")
    parser.add_argument("source", nargs="?", help="Input file path")
    parser.add_argument("-o", "--output", type=Path, help="Custom Markdown output path")
    parser.add_argument("--version", action="version", version=f"Mark303 {__version__}")
    args = parser.parse_args()

    source_path = args.source
    if not source_path:
        try:
            selected = choose_file(Path.cwd())
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if selected is None:
            return 0
        if isinstance(selected, list):
            try:
                archive = _convert_many(selected, Path.cwd())
            except Exception as exc:
                print(f"Mark303: {exc}", file=sys.stderr)
                return 1
            print(f"Saved {len(selected)} Markdown files to {archive}")
            return 0
        try:
            output = _convert_one(selected, Path.cwd())
        except Exception as exc:
            print(f"Mark303: {exc}", file=sys.stderr)
            return 1
        print(f"Saved Markdown to {output}")
        return 0
    elif len(source_path) > 1 and source_path[0] == source_path[-1] and source_path[0] in {"'", '"'}:
        source_path = source_path[1:-1]

    try:
        source = Path(source_path)
        result = Mark303().convert(source_path)
        output = args.output or _single_output_path(source, source.resolve().parent)
        if output.resolve() == source.resolve():
            raise ValueError("Output path must not overwrite the input file.")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(result.text_content, encoding="utf-8")
    except Exception as exc:
        print(f"Mark303: {exc}", file=sys.stderr)
        return 1

    print(f"Saved Markdown to {output}")
    return 0


def _single_output_path(source: Path, root: Path) -> Path:
    relative = source.resolve().relative_to(root.resolve()).with_suffix(".md")
    category = EXTENSION_GROUP[source.suffix.lower()]
    return Path.home() / "Documents" / "Mark303" / category / relative


def _convert_one(source: Path, root: Path) -> Path:
    result = Mark303().convert(source)
    output = _single_output_path(source, root)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(result.text_content, encoding="utf-8")
    return output


def _convert_many(sources: list[Path], root: Path) -> Path:
    zip_directory = Path.home() / "Documents" / "Mark303" / "ZIP"
    zip_directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    archive = zip_directory / f"Mark303_{timestamp}.zip"
    suffix = 2
    while archive.exists():
        archive = zip_directory / f"Mark303_{timestamp}_{suffix}.zip"
        suffix += 1

    temporary = tempfile.NamedTemporaryFile(prefix=".mark303-", suffix=".zip", dir=zip_directory, delete=False)
    temporary_path = Path(temporary.name)
    temporary.close()
    try:
        used_names: set[str] = set()
        with zipfile.ZipFile(temporary_path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for source in sources:
                result = Mark303().convert(source)
                relative = source.resolve().relative_to(root.resolve())
                category = EXTENSION_GROUP[source.suffix.lower()]
                member = Path(category) / relative.with_suffix(".md")
                name = member.as_posix()
                if name.casefold() in used_names:
                    member = Path(category) / relative.with_name(f"{relative.stem} [{source.suffix.lstrip('.')}].md")
                    name = member.as_posix()
                    duplicate = 2
                    while name.casefold() in used_names:
                        member = Path(category) / relative.with_name(f"{relative.stem} [{source.suffix.lstrip('.')} {duplicate}].md")
                        name = member.as_posix()
                        duplicate += 1
                used_names.add(name.casefold())
                bundle.writestr(f"Mark303/{name}", result.text_content.encode("utf-8"))
        temporary_path.replace(archive)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise
    return archive


if __name__ == "__main__":
    raise SystemExit(main())
