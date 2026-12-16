from __future__ import annotations

import argparse
import itertools
import os
import sys
import tempfile
import threading
import zipfile
from datetime import datetime
from pathlib import Path

from .init import Mark303, __version__
from .file_picker import EXTENSION_GROUP, choose_file
from .output_paths import ensure_output_directories, markdown_output_path


def _enable_windows_vt100() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        for handle_id in (-11, -12):  # STD_OUTPUT_HANDLE, STD_ERROR_HANDLE
            handle = kernel32.GetStdHandle(handle_id)
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def main() -> int:
    _enable_windows_vt100()
    parser = argparse.ArgumentParser(prog="m303", description="Convert supported files into Markdown.")
    parser.add_argument("source", nargs="?", help="Input file path")
    parser.add_argument("-o", "--output", type=Path, help="Custom Markdown output path")
    parser.add_argument("--version", action="version", version=f"Mark303 {__version__}")
    args = parser.parse_args()

    try:
        ensure_output_directories()
    except OSError as exc:
        print(f"Mark303: could not prepare Documents/Mark303 folders: {exc}", file=sys.stderr)
        return 1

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
                archive = _run_with_spinner(
                    f"Converting {len(selected)} files to Markdown",
                    lambda: _convert_many(selected),
                )
            except Exception as exc:
                print(f"Mark303: {exc}", file=sys.stderr)
                return 1
            _print_saved(f"Saved {len(selected)} Markdown files to {archive}")
            return 0
        try:
            output = _run_with_spinner(
                f"Converting {selected.name} to Markdown",
                lambda: _convert_one(selected),
            )
        except Exception as exc:
            print(f"Mark303: {exc}", file=sys.stderr)
            return 1
        _print_saved(f"Saved Markdown to {output}")
        return 0
    elif len(source_path) > 1 and source_path[0] == source_path[-1] and source_path[0] in {"'", '"'}:
        source_path = source_path[1:-1]

    try:
        source = Path(source_path)
        result = Mark303().convert(source_path)
        output = args.output or markdown_output_path(source, EXTENSION_GROUP[source.suffix.lower()])
        if output.resolve() == source.resolve():
            raise ValueError("Output path must not overwrite the input file.")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(result.text_content, encoding="utf-8")
    except Exception as exc:
        print(f"Mark303: {exc}", file=sys.stderr)
        return 1

    _print_saved(f"Saved Markdown to {output}")
    return 0


def _print_saved(message: str) -> None:
    if sys.stdout.isatty():
        print(f"\033[38;2;240;207;120m✓ {message}\033[0m")
    else:
        print(message)


def _run_with_spinner(label: str, fn):
    """Run fn in a background thread while showing a terminal spinner."""
    done = threading.Event()
    result_box: list = []
    error_box: list[BaseException] = []

    def worker() -> None:
        try:
            result_box.append(fn())
        except BaseException as exc:
            error_box.append(exc)
        finally:
            done.set()

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    frames = itertools.cycle(["|", "/", "-", "\\"])
    is_tty = sys.stdout.isatty()
    gold = "\033[38;2;240;207;120m"
    reset = "\033[0m"
    if is_tty:
        sys.stdout.write("\033[?25l")
        sys.stdout.flush()
    try:
        while not done.is_set():
            if is_tty:
                sys.stdout.write(f"\r{gold}{next(frames)}  {label}{reset}\033[K")
                sys.stdout.flush()
            done.wait(0.1)
    finally:
        if is_tty:
            sys.stdout.write("\r\033[K\033[?25h")
            sys.stdout.flush()
    if error_box:
        raise error_box[0]
    return result_box[0]


def _convert_one(source: Path) -> Path:
    result = Mark303().convert(source)
    output = markdown_output_path(source, EXTENSION_GROUP[source.suffix.lower()])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(result.text_content, encoding="utf-8")
    return output


def _convert_many(sources: list[Path]) -> Path:
    zip_directory = Path.home() / "Documents" / "Mark303" / "ZIP"
    zip_directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d")
    archive_name = f"Mark303 - {timestamp}"
    archive = zip_directory / f"{archive_name}.zip"
    suffix = 2
    while archive.exists():
        archive_name = f"Mark303 - {timestamp} ({suffix})"
        archive = zip_directory / f"{archive_name}.zip"
        suffix += 1

    temporary = tempfile.NamedTemporaryFile(prefix=".mark303-", suffix=".zip", dir=zip_directory, delete=False)
    temporary_path = Path(temporary.name)
    temporary.close()
    try:
        import gc

        converter = Mark303()
        used_names: set[str] = set()
        with zipfile.ZipFile(temporary_path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for source in sources:
                result = converter.convert(source)
                filename = f"{source.stem}.md"
                name_key = filename.casefold()
                duplicate = 2
                while name_key in used_names:
                    filename = f"{source.stem} ({duplicate}).md"
                    name_key = filename.casefold()
                    duplicate += 1
                used_names.add(name_key)
                bundle.writestr(f"{archive_name}/{filename}", result.text_content.encode("utf-8"))
                del result
                gc.collect()
        temporary_path.replace(archive)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise
    return archive


if __name__ == "__main__":
    raise SystemExit(main())
