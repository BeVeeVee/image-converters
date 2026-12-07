import curses
from pathlib import Path


SUPPORTED_EXTENSIONS = {".svg", ".pdf", ".png", ".jpg", ".jpeg"}


class TerminalMenu:
    """Interactive terminal selector using curses for arrow and Enter navigation."""

    @staticmethod
    def select_item(
        items: list[tuple[str, object]],
        header: str,
        empty_label: str = "(no options available)",
    ) -> object | None:
        """Display a vertical selection menu and return the chosen item value.

        Args:
            items: Pairs of (display_label, associated_value).
            header: Title/instruction line shown at the top of the screen.
            empty_label: Placeholder text shown when `items` is empty.

        Returns:
            The selected value, or `None` if the user quits/cancels.
        """
        display_entries: list[tuple[str, object, bool]] = (
            [(label, val, True) for label, val in items]
            if items
            else [(empty_label, None, False)]
        )

        def _menu(stdscr):
            # Hide the terminal cursor and set up highlight styling for the active row
            curses.curs_set(0)
            curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_CYAN)
            index = 0

            while True:
                stdscr.clear()
                height, width = stdscr.getmaxyx()

                # Render header bar safely within terminal width
                stdscr.addnstr(0, 0, header, width - 1, curses.A_BOLD)

                max_rows = max(1, height - 3)
                scroll_offset = max(0, index - max_rows + 1)

                for row_idx in range(max_rows):
                    entry_idx = row_idx + scroll_offset
                    if entry_idx >= len(display_entries):
                        break

                    label, _, _ = display_entries[entry_idx]
                    y = row_idx + 2
                    attr = (
                        curses.color_pair(1)
                        if entry_idx == index
                        else curses.A_NORMAL
                    )
                    stdscr.addnstr(y, 0, f"  {label}", width - 1, attr)

                stdscr.refresh()
                key = stdscr.getch()

                if key == curses.KEY_UP:
                    index = (index - 1) % len(display_entries)
                elif key == curses.KEY_DOWN:
                    index = (index + 1) % len(display_entries)
                elif key in (curses.KEY_ENTER, 10, 13):
                    _, value, is_selectable = display_entries[index]
                    if is_selectable:
                        return value
                elif key in (ord("q"), ord("Q"), 27):
                    return None

        return curses.wrapper(_menu)

    @classmethod
    def pick_file(cls, start_dir: str = ".") -> Path | None:
        """Browse directories and pick a file with a supported extension."""
        current_dir = Path(start_dir).resolve()

        while True:
            entries: list[tuple[str, tuple[str, Path] | None]] = []

            # Allow navigating up unless already at the filesystem root
            if current_dir.parent != current_dir:
                entries.append(
                    (".. (up a folder)", ("dir", current_dir.parent)))

            # List subdirectories first, then supported files, sorted case-insensitively
            items = sorted(
                current_dir.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())
            )
            for item in items:
                if item.is_dir():
                    entries.append((f"{item.name}/", ("dir", item)))
                elif item.is_file() and item.suffix.lower() in SUPPORTED_EXTENSIONS:
                    entries.append((item.name, ("file", item)))

            header = (
                f"Folder: {current_dir}  "
                f"[Up/Down: move, Enter: open/select, q: quit]"
            )
            choice = cls.select_item(
                items=entries,
                header=header,
                empty_label="(no supported files or folders here)",
            )

            if choice is None:
                return None

            kind, target = choice  # type: ignore[misc]
            if kind == "dir":
                current_dir = target
            elif kind == "file":
                return target

    @classmethod
    def pick_format(cls, valid_formats: list[str], source_name: str) -> str | None:
        """Pick a target output format using Up/Down arrows and Enter."""
        format_entries = [(fmt.upper(), fmt) for fmt in valid_formats]
        header = (
            f"Convert '{source_name}' to:  "
            f"[Up/Down: move, Enter: select, q: quit]"
        )
        result = cls.select_item(
            items=format_entries,
            header=header,
            empty_label="(no output formats available)",
        )
        return result  # type: ignore[return-value]
