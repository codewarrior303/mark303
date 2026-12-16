from __future__ import annotations

import asyncio
import os
import stat
import textwrap
import time
from collections import defaultdict
from pathlib import Path

from prompt_toolkit import Application
from prompt_toolkit.application.current import get_app
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.filters import Condition
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import Layout, VSplit
from prompt_toolkit.layout.containers import ConditionalContainer, HSplit, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.layout.dimension import Dimension
from prompt_toolkit.mouse_events import MouseButton, MouseEventType, MouseModifier
from prompt_toolkit.styles import Style
from prompt_toolkit.utils import get_cwidth
from prompt_toolkit.widgets import Frame, TextArea

from .output_paths import markdown_output_path


GROUPS = (
    ("PDF", {".pdf"}),
    ("Word", {".docx"}),
    ("Excel", {".xlsx", ".xls"}),
    ("PowerPoint", {".pptx"}),
    ("Plain text", {".txt", ".text", ".log"}),
    ("HTML", {".html", ".htm"}),
    ("CSV", {".csv"}),
    ("JSON", {".json"}),
    ("XML", {".xml"}),
)
EXTENSION_GROUP = {extension: name for name, extensions in GROUPS for extension in extensions}
GROUP_ORDER = {name: index for index, (name, _) in enumerate(GROUPS)}
def choose_file(root: Path) -> Path | list[Path] | None:
    """Show a styled, searchable picker rooted at the current directory."""
    files: list[Path] = []
    indexing = [True]
    search = TextArea(
        prompt="  ",
        multiline=False,
        height=1,
        style="class:search",
    )
    selected = [0]
    selected_files: set[Path] = set()
    selected_group: list[str | None] = [None]
    file_window: Window | None = None
    group_window: Window | None = None
    details_window: Window | None = None
    bindings = KeyBindings()
    app: Application[Path | list[Path] | None]
    groups = [name for name, _ in GROUPS]

    def terminal_columns() -> int:
        try:
            return get_app().output.get_size().columns
        except Exception:
            return 120

    def terminal_rows() -> int:
        try:
            return get_app().output.get_size().rows
        except Exception:
            return 40

    def filtered() -> list[Path]:
        query = search.text.strip().casefold()
        return [
            path
            for path in files
            if (selected_group[0] is None or EXTENSION_GROUP[path.suffix.lower()] == selected_group[0])
            and (not query or query in path.name.casefold())
        ]

    def move(delta: int) -> None:
        matches = filtered()
        if matches:
            selected[0] = max(0, min(selected[0] + delta, len(matches) - 1))
            if file_window is not None:
                file_window.vertical_scroll = 0

    def move_group(delta: int) -> None:
        choices = [None, *groups]
        current = choices.index(selected_group[0])
        selected_group[0] = choices[(current + delta) % len(choices)]
        selected[0] = 0
        if file_window is not None:
            file_window.vertical_scroll = 0

    def render_groups() -> FormattedText:
        counts: dict[str, int] = defaultdict(int)
        query = search.text.strip().casefold()
        for path in files:
            if not query or query in path.name.casefold():
                counts[EXTENSION_GROUP[path.suffix.lower()]] += 1
        entries: list[tuple[str, str]] = []
        options: list[tuple[str | None, str, int]] = [(None, "All files", sum(counts.values()))]
        options.extend((name, name, counts[name]) for name in groups)
        sidebar_width = (
            group_window.render_info.window_width
            if group_window and group_window.render_info
            else max(24, terminal_columns() // 7 - 2)
        )
        for option_index, (group, label, count) in enumerate(options):
            active = group == selected_group[0]
            handler = _group_click(group)
            icon = "▣" if group is None else _group_icon(group)
            title = f"  {'›' if active else ' '} {icon}  {label}"
            title_width = get_cwidth(title)
            count_text = str(count)
            right_inset = 5
            rule_width = max(4, sidebar_width - 8)
            rule_indent = max(1, (sidebar_width - rule_width) // 2)
            category_style = "class:category.active" if active else "class:category"
            count_style = "class:count.active" if active else "class:count"
            gap = max(1, sidebar_width - title_width - get_cwidth(count_text) - right_inset)
            row_width = title_width + gap + get_cwidth(count_text)
            pad_line = f"{' ' * sidebar_width}\n"
            entries.append((category_style, pad_line, handler))
            entries.append((category_style, title, handler))
            entries.append((category_style, " " * gap, handler))
            entries.append((count_style, count_text, handler))
            entries.append((category_style, f"{' ' * max(right_inset, sidebar_width - row_width)}\n", handler))
            entries.append((category_style, pad_line, handler))
            if option_index < len(options) - 1:
                entries.append(("class:category.divider", f"{' ' * rule_indent}{'─' * rule_width}\n"))
        return FormattedText(entries)

    def _group_click(group: str | None):
        def handle(mouse_event) -> None:
            if mouse_event.event_type == MouseEventType.MOUSE_UP and mouse_event.button == MouseButton.LEFT:
                selected_group[0] = group
                selected[0] = 0
                selected_files.clear()
                if file_window is not None:
                    file_window.vertical_scroll = 0
                get_app().invalidate()
            elif mouse_event.event_type == MouseEventType.SCROLL_DOWN:
                move_group(1)
                get_app().invalidate()
            elif mouse_event.event_type == MouseEventType.SCROLL_UP:
                move_group(-1)
                get_app().invalidate()
        return handle

    last_click: list[tuple[int, float] | None] = [None]

    def _file_click(index: int):
        def handle(mouse_event) -> None:
            if mouse_event.event_type == MouseEventType.SCROLL_DOWN:
                move(1)
                get_app().invalidate()
                return
            if mouse_event.event_type == MouseEventType.SCROLL_UP:
                move(-1)
                get_app().invalidate()
                return
            if mouse_event.event_type != MouseEventType.MOUSE_UP or mouse_event.button != MouseButton.LEFT:
                return
            matches = filtered()
            if index >= len(matches):
                return
            now = time.monotonic()
            previous = last_click[0]
            path = matches[index]
            ctrl_click = MouseModifier.CONTROL in mouse_event.modifiers
            if ctrl_click:
                if path in selected_files:
                    selected_files.remove(path)
                else:
                    selected_files.add(path)
                selected[0] = index
                last_click[0] = None
            elif previous is not None and previous[0] == index and now - previous[1] < 0.45:
                get_app().exit(result=matches[index])
                return
            elif path in selected_files:
                selected_files.remove(path)
                selected[0] = index
                last_click[0] = (index, now)
            else:
                selected_files.clear()
                selected[0] = index
                last_click[0] = (index, now)
            if file_window is not None:
                file_window.vertical_scroll = 0
            get_app().invalidate()
        return handle

    def render_files() -> FormattedText:
        matches = filtered()
        if not matches:
            if indexing[0]:
                return FormattedText([("class:empty", "\n  Scanning folders…\n  You can search while indexing continues.\n")])
            window_width = file_window.render_info.window_width if file_window and file_window.render_info else 48
            window_height = file_window.render_info.window_height if file_window and file_window.render_info else 12
            top_pad = max(1, (window_height - 4) // 2)
            def center_line(text: str, style: str) -> tuple[str, str]:
                pad = max(0, (window_width - get_cwidth(text)) // 2)
                return (style, f"{' ' * pad}{text}\n")
            return FormattedText(
                [
                    ("class:empty", "\n" * top_pad),
                    center_line("⌕  No matching files", "class:detail.label"),
                    center_line("──────────────────────", "class:frame.border"),
                    center_line("Try a different search or file group.", "class:muted"),
                ]
            )

        selected[0] = min(selected[0], len(matches) - 1)
        window_height = file_window.render_info.window_height if file_window and file_window.render_info else 30
        window_width = file_window.render_info.window_width if file_window and file_window.render_info else 48
        compact_rows = window_height < 18 or window_width < 54
        medium_rows = not compact_rows and (window_height < 30 or window_width < 78)
        row_height = 2 if compact_rows else 3 if medium_rows else 4
        page_size = max(1, min(100, max(1, window_height - 1) // row_height))
        start = max(0, min(selected[0] - page_size // 3, len(matches) - page_size))
        visible = matches[start : start + page_size]
        lines: list[tuple[str, str]] = []
        if terminal_columns() < 76 or terminal_rows() < 16:
            active_type = selected_group[0] or "All files"
            lines.append(("class:empty", f"  FILE TYPE · {active_type}  (F2/F3 to change)\n"))
        for offset, path in enumerate(visible):
            index = start + offset
            relative = str(path.relative_to(root))
            is_multi = path in selected_files
            is_cursor = index == selected[0]
            if is_multi:
                style = "class:file.selected"
                path_style = "class:path.selected"
            elif is_cursor:
                style = "class:file.cursor"
                path_style = "class:path.cursor"
            else:
                style = "class:file"
                path_style = "class:path"
            icon = _file_icon(path.suffix.lower())
            marker = "  ▸ " if index == selected[0] else "    "
            checkbox = "▣" if path in selected_files else "□"
            click = _file_click(index)
            item_indent = len(marker) + len(checkbox) + 1 + len(icon) + 4
            indent = " " * item_indent
            name_line = f"{marker}{checkbox} {icon}    {path.name}"
            path_line = f"{indent}{relative}"
            if window_width > 6 and get_cwidth(name_line) > window_width - 2:
                name_line = name_line[: max(1, window_width - 3)] + "…"
            if window_width > 6 and get_cwidth(path_line) > window_width - 2:
                path_line = path_line[: max(1, window_width - 3)] + "…"
            lines.append((style, f"{' ' * window_width}\n", click))
            lines.append((style, f"{name_line}{' ' * max(0, window_width - get_cwidth(name_line))}\n", click))
            lines.append((style, f"{' ' * window_width}\n", click))
            lines.append((path_style, f"{path_line}{' ' * max(0, window_width - get_cwidth(path_line))}\n", click))
            lines.append((path_style, f"{' ' * window_width}\n", click))
            if not compact_rows and offset < len(visible) - 1:
                divider_width = max(4, window_width - item_indent - 2)
                lines.append(("class:file.divider", f"{indent}{'─' * divider_width}  \n"))
        return FormattedText(lines)

    def render_details() -> FormattedText:
        matches = filtered()
        if len(selected_files) > 1:
            return FormattedText(
                [
                    ("class:detail.label", "\n  MULTIPLE FILES SELECTED\n"),
                    ("class:detail.name", f"\n  {len(selected_files)} documents ready\n"),
                    ("class:detail.label", "\n  OUTPUT\n"),
                    ("class:detail.output", "\n  Mark303 - YYYY-MM-DD.zip · Documents/Mark303/ZIP\n"),
                    ("class:detail.note", "\n  Extract one dated folder with all selected files.\n"),
                ]
            )
        if not matches:
            w = details_window.render_info.window_width if details_window and details_window.render_info else 32
            h = details_window.render_info.window_height if details_window and details_window.render_info else 12
            top_pad = max(1, (h - 4) // 2)
            def center_detail(text: str, style: str) -> tuple[str, str]:
                pad = max(0, (w - get_cwidth(text)) // 2)
                return (style, f"{' ' * pad}{text}\n")
            title = "◈  Indexing files…" if indexing[0] else "◈  No file selected"
            subtitle = "Scanning workspace" if indexing[0] else "Select a file to see its details."
            return FormattedText(
                [
                    ("class:muted", "\n" * top_pad),
                    center_detail(title, "class:detail.label"),
                    center_detail("────────────────────", "class:frame.border"),
                    center_detail(subtitle, "class:muted"),
                ]
            )
        path = next(iter(selected_files)) if selected_files else matches[min(selected[0], len(matches) - 1)]
        try:
            size = _format_size(path.stat().st_size)
        except OSError:
            size = "Unavailable"
        relative = str(path.relative_to(root))
        category = EXTENSION_GROUP[path.suffix.lower()]
        output = markdown_output_path(path, category).relative_to(Path.home() / "Documents" / "Mark303")
        detail_width = details_window.render_info.window_width if details_window and details_window.render_info else 34
        wrap_width = max(16, detail_width - 6)
        location_lines = textwrap.wrap(relative, width=wrap_width, break_long_words=True, break_on_hyphens=False) or [""]
        output_lines = textwrap.wrap(output.as_posix(), width=wrap_width, break_long_words=True, break_on_hyphens=False) or [""]
        return FormattedText(
            [
                ("class:detail.label", "\n  SELECTED FILE\n"),
                ("class:detail.name", f"\n  {_file_icon(path.suffix.lower())}  {path.name}\n"),
                ("class:detail.value", f"\n  {EXTENSION_GROUP[path.suffix.lower()]} · {size}\n"),
                ("class:detail.label", "\n  LOCATION\n"),
                ("class:detail.value", "\n" + "\n".join(f"  {line}" for line in location_lines) + "\n"),
                ("class:detail.label", "\n  OUTPUT\n"),
                ("class:detail.output", "\n" + "\n".join(f"  {line}" for line in output_lines) + "\n"),
                ("class:detail.value", "  Documents/Mark303\n"),
                ("class:detail.note", "\n  Saved directly in its file type folder.\n"),
            ]
        )

    groups_control = FormattedTextControl(render_groups, focusable=False)
    files_control = FormattedTextControl(render_files, focusable=False)
    details_control = FormattedTextControl(render_details, focusable=False)

    @bindings.add("up")
    def _up(event) -> None:
        move(-1)

    @bindings.add("down")
    def _down(event) -> None:
        move(1)

    @bindings.add("c-down")
    @bindings.add("c-up")
    def _toggle_selected(event) -> None:
        matches = filtered()
        if not matches:
            return
        path = matches[selected[0]]
        if path in selected_files:
            selected_files.remove(path)
        else:
            selected_files.add(path)
        last_click[0] = None
        event.app.invalidate()

    @bindings.add("f2")
    def _previous_group(event) -> None:
        move_group(-1)

    @bindings.add("f3")
    def _next_group(event) -> None:
        move_group(1)

    @bindings.add("c-c")
    @bindings.add("escape")
    def _exit(event) -> None:
        event.app.exit(result=None)

    @bindings.add("enter")
    def _select(event) -> None:
        matches = filtered()
        picked = sorted(selected_files, key=lambda path: str(path).casefold())
        if len(picked) > 1:
            event.app.exit(result=picked)
        elif picked:
            event.app.exit(result=picked[0])
        elif matches:
            event.app.exit(result=matches[selected[0]])

    style = Style.from_dict(
        {
            "": "bg:#090b10 #e7e1d5",
            "header": "bg:#131711",
            "brand": "bold #fff8e6 bg:#131711",
            "brand.logo": "bold #f0cf78 bg:#131711",
            "search.frame": "bg:#111711",
            "search": "#f5f0e5 bg:#111711",
            "frame.border": "#334039",
            "frame.label": "bold #b7a975 bg:#090b10",
            "sidebar": "bg:#101510",
            "category": "#b5b8aa bg:#101510",
            "category.active": "bold #e4c477 bg:#282619",
            "category.divider": "#51472b bg:#101510",
            "count": "#778277 bg:#101510",
            "count.active": "bold #d2bd7b bg:#282619",
            "file": "bold bg:#111510 #f2efe4",
            "file.cursor": "bold bg:#34452f #fff6dc",
            "file.selected": "bold #e4c477 bg:#282619",
            "file.divider": "#6c5a2c bg:#111510",
            "path": "bg:#111510 #849184",
            "path.cursor": "bg:#34452f #c5d1b1",
            "path.selected": "#d2bd7b bg:#282619",
            "empty": "#929c8c",
            "detail.label": "bold #b7a975",
            "detail.name": "bold #f5f0e5",
            "detail.value": "#bec6b5",
            "detail.output": "bold #c8aa59",
            "detail.note": "italic #89958d",
            "muted": "#89958d",
            "footer": "bg:#131711 #b5b8aa",
            "footer.key": "bold #e4c477 bg:#131711",
            "footer.credit": "bold #e4c477 bg:#131711",
        }
    )
    group_window = Window(groups_control, wrap_lines=False, style="class:sidebar")
    group_frame = Frame(group_window, title=" FILE TYPES ", width=Dimension(weight=1, min=20))
    file_window = Window(files_control, wrap_lines=False, style="")
    files_frame = Frame(file_window, title=" FILES ", width=Dimension(weight=4, min=32))
    details_window = Window(details_control, wrap_lines=False)
    details_frame = Frame(details_window, title=" DETAILS ", width=Dimension(weight=2, min=24))
    def render_header() -> FormattedText:
        logo = "[M303]  "
        brand = "M A R K 3 0 3"
        total_w = get_cwidth(logo) + get_cwidth(brand)
        cols = terminal_columns()
        rows = terminal_rows()
        show_groups = cols >= 76 and rows >= 16
        if show_groups:
            if group_window and group_window.render_info:
                box_w = group_window.render_info.window_width + 2
            else:
                show_details = cols >= 112 and rows >= 22
                total_weight = 1 + 4 + (2 if show_details else 0)
                box_w = max(22, cols // total_weight)
            pad = max(2, (box_w - total_w) // 2)
        else:
            pad = max(1, (cols - total_w) // 2)
        if rows < 14:
            return FormattedText([("class:header", " " * pad), ("class:brand.logo", logo), ("class:brand", brand)])
        return FormattedText(
            [
                ("class:header", "\n"),
                ("class:header", " " * pad),
                ("class:brand.logo", logo),
                ("class:brand", brand),
                ("class:header", "\n"),
            ]
        )

    header = Window(
        FormattedTextControl(render_header),
        height=lambda: 1 if terminal_rows() < 14 else 3,
        style="class:header",
    )
    def render_footer() -> FormattedText:
        columns = terminal_columns()
        full = [
            ("class:footer.key", "  TYPE "), ("class:footer", "filename search   "),
            ("class:footer.key", "F2/F3 "), ("class:footer", "file type   "),
            ("class:footer.key", "↑ ↓ "), ("class:footer", "select   "),
            ("class:footer.key", "CTRL+CLICK / CTRL+↑↓ "), ("class:footer", "multi-select   "),
            ("class:footer.key", "ENTER "), ("class:footer", "convert · multiple → ZIP   "),
            ("class:footer.key", "ESC "), ("class:footer", "quit  "),
        ]
        compact = [
            ("class:footer.key", "TYPE "), ("class:footer", "search  "),
            ("class:footer.key", "F2/3 "), ("class:footer", "type  "),
            ("class:footer.key", "↑↓ "), ("class:footer", "move  "),
            ("class:footer.key", "^↑↓ "), ("class:footer", "multi  "),
            ("class:footer.key", "ENTER "), ("class:footer", "convert  "),
            ("class:footer.key", "ESC "), ("class:footer", "quit"),
        ]
        credit = "Developed by Ahnaf Shahriar Abir"

        def align_credit(parts: list[tuple[str, str]]) -> FormattedText | None:
            content_width = sum(get_cwidth(text) for _, text in parts)
            right_margin = 4
            gap = columns - content_width - get_cwidth(credit) - right_margin
            if gap < 2:
                return None
            return FormattedText(
                parts
                + [
                    ("class:footer", " " * gap),
                    ("class:footer.credit", credit),
                    ("class:footer", " " * right_margin),
                ]
            )

        aligned = align_credit(full)
        if aligned is not None:
            return aligned
        aligned = align_credit(compact)
        if aligned is not None:
            return aligned
        if columns < 56:
            return FormattedText([
                ("class:footer.key", "F2/3 "), ("class:footer", "type  "),
                ("class:footer.key", "↑↓ "), ("class:footer", "move  "),
                ("class:footer.key", "^↑↓ "), ("class:footer", "multi  "),
                ("class:footer.key", "↵ "), ("class:footer", "open  "),
                ("class:footer.key", "ESC "), ("class:footer", "quit"),
            ])
        if columns < 76:
            return FormattedText([
                ("class:footer.key", " TYPE "), ("class:footer", "search  "),
                ("class:footer.key", "F2/F3 "), ("class:footer", "type  "),
                ("class:footer.key", "↑↓ "), ("class:footer", "move  "),
                ("class:footer.key", "ENTER "), ("class:footer", "convert  "),
                ("class:footer.key", "ESC "), ("class:footer", "quit"),
            ])
        if columns < 107:
            return FormattedText(compact)
        return FormattedText(full)

    footer = Window(
        FormattedTextControl(render_footer),
        height=1,
        style="class:footer",
    )
    body = HSplit(
        [
            header,
            VSplit(
                [
                    ConditionalContainer(group_frame, Condition(lambda: terminal_columns() >= 76 and terminal_rows() >= 16)),
                    HSplit(
                        [
                            Frame(search, title=" ⌕  SEARCH FILES ", style="class:search.frame", height=3),
                            files_frame,
                        ],
                        width=Dimension(weight=4, min=20),
                    ),
                    ConditionalContainer(details_frame, Condition(lambda: terminal_columns() >= 112 and terminal_rows() >= 22)),
                ],
                padding=0,
                padding_char="",
                padding_style="class:frame.border",
            ),
            footer,
        ],
        padding=0,
        padding_char="",
        padding_style="class:frame.border",
    )

    async def index_files() -> None:
        try:
            found = await asyncio.to_thread(_find_files, root)
        except Exception:
            indexing[0] = False
            app.invalidate()
            return
        files.extend(found)
        indexing[0] = False
        app.invalidate()

    app = Application(
        layout=Layout(body, focused_element=search),
        key_bindings=bindings,
        style=style,
        full_screen=True,
        mouse_support=True,
    )
    try:
        return app.run(pre_run=lambda: app.create_background_task(index_files()))
    finally:
        # A few terminal emulators can leave SGR mouse reporting enabled if the
        # UI exits while a mouse event is still being processed. Disable mouse
        # tracking with ECHO suppressed, wait briefly for in-flight packets,
        # flush stdin, then restore terminal attributes.
        if os.name == "posix" and os.isatty(0):
            try:
                import termios

                old_attrs = termios.tcgetattr(0)
                quiet_attrs = list(old_attrs)
                quiet_attrs[3] &= ~termios.ECHO
                termios.tcsetattr(0, termios.TCSANOW, quiet_attrs)
                os.write(1, b"\x1b[?1003l\x1b[?1006l\x1b[?1015l\x1b[?1002l\x1b[?1000l\x1b[?25h\x1b[0m")
                time.sleep(0.08)
                termios.tcflush(0, termios.TCIFLUSH)
                termios.tcsetattr(0, termios.TCSANOW, old_attrs)
            except (ImportError, OSError):
                os.write(1, b"\x1b[?1003l\x1b[?1006l\x1b[?1015l\x1b[?1002l\x1b[?1000l\x1b[?25h\x1b[0m")


def _file_icon(suffix: str) -> str:
    if os.name == "nt":
        return {
            ".pdf": "[P]",
            ".pptx": "[S]",
            ".docx": "[W]",
            ".xlsx": "[X]",
            ".xls": "[X]",
            ".html": "< >",
            ".htm": "< >",
            ".csv": "[C]",
            ".json": "{ }",
            ".xml": "< >",
        }.get(suffix, "=")
    return {
        ".pdf": "▤",
        ".pptx": "◩",
        ".docx": "▧",
        ".xlsx": "▦",
        ".xls": "▦",
        ".html": "◇",
        ".htm": "◇",
        ".csv": "▦",
        ".json": "{ }",
        ".xml": "‹ ›",
    }.get(suffix, "=")


def _group_icon(group: str) -> str:
    if os.name == "nt":
        return {
            "PDF": "[P]",
            "Word": "[W]",
            "Excel": "[X]",
            "PowerPoint": "[S]",
            "Plain text": "=",
            "HTML": "< >",
            "CSV": "[C]",
            "JSON": "{ }",
            "XML": "<>",
        }.get(group, "*")
    return {
        "PDF": "▤",
        "Word": "▧",
        "Excel": "▦",
        "PowerPoint": "◩",
        "Plain text": "=",
        "HTML": "◇",
        "CSV": "▥",
        "JSON": "{ }",
        "XML": "‹›",
    }.get(group, "▫")


def _format_size(size: int) -> str:
    units = ("B", "KB", "MB", "GB", "TB")
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024


def _find_files(root: Path) -> list[Path]:
    results: list[Path] = []
    ignored_directories = {"node_modules", "__pycache__", "site-packages", "venv"}
    for current, directories, filenames in os.walk(root, followlinks=False):
        directories[:] = sorted(
            name
            for name in directories
            if name.lower() not in ignored_directories
            if not _is_hidden(Path(current) / name)
            and not (Path(current) / name).is_symlink()
        )
        for name in filenames:
            path = Path(current) / name
            if path.suffix.lower() in EXTENSION_GROUP and not _is_hidden(path) and not path.is_symlink() and path.is_file():
                results.append(path)
    return sorted(
        results,
        key=lambda path: (
            GROUP_ORDER[EXTENSION_GROUP[path.suffix.lower()]],
            str(path).casefold(),
        ),
    )


def _is_hidden(path: Path) -> bool:
    if path.name.startswith("."):
        return True
    if os.name != "nt" and not hasattr(stat, "UF_HIDDEN"):
        return False
    try:
        metadata = path.stat()
    except OSError:
        return False
    if os.name == "nt":
        return bool(getattr(metadata, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0x2))
    return bool(getattr(metadata, "st_flags", 0) & getattr(stat, "UF_HIDDEN", 0))
