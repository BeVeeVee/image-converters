import curses
import io
from pathlib import Path
from cairosvg import svg2png  # type: ignore
import pymupdf  # PyMuPDF
from PIL import Image


SUPPORTED_EXTENSIONS = {".svg", ".pdf", ".jpg", ".jpeg", ".png"}


def pick_file_to_convert(start_dir: str = ".") -> Path | None:
    def _menu(stdscr):
        curses.curs_set(0)
        curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_CYAN)

        current_dir = Path(start_dir).resolve()
        index = 0

        while True:
            entries: list[tuple[str, Path, bool]] = []
            if current_dir.parent != current_dir:
                entries.append((".. (up a folder)", current_dir.parent, True))

            items = sorted(
                current_dir.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())
            )
            for item in items:
                if item.is_dir():
                    entries.append((f"{item.name}/", item, True))
                elif item.is_file() and item.suffix.lower() in SUPPORTED_EXTENSIONS:
                    entries.append((item.name, item, False))

            if not entries:
                entries.append(
                    ("(no .svg/.pdf files or folders here)", current_dir, False)
                )

            index = max(0, min(index, len(entries) - 1))

            stdscr.clear()
            height, width = stdscr.getmaxyx()

            header = f"Folder: {current_dir}  [Up/Down: move, Enter: open/select, q: quit]"
            stdscr.addnstr(0, 0, header, width - 1, curses.A_BOLD)

            max_rows = max(1, height - 3)
            scroll_offset = max(0, index - max_rows + 1)

            for row_idx in range(max_rows):
                entry_idx = row_idx + scroll_offset
                if entry_idx >= len(entries):
                    break

                label, _, _ = entries[entry_idx]
                y = row_idx + 2
                attr = curses.color_pair(
                    1) if entry_idx == index else curses.A_NORMAL
                stdscr.addnstr(y, 0, f"  {label}", width - 1, attr)

            stdscr.refresh()
            key = stdscr.getch()

            if key == curses.KEY_UP:
                index = (index - 1) % len(entries)
            elif key == curses.KEY_DOWN:
                index = (index + 1) % len(entries)
            elif key in (curses.KEY_ENTER, 10, 13):
                label, target, is_dir = entries[index]
                if label.startswith("("):
                    continue
                if is_dir:
                    current_dir = target
                    index = 0
                else:
                    return target
            elif key in (ord("q"), ord("Q"), 27):
                return None

    return curses.wrapper(_menu)


def prompt_output_format() -> str:
    """Ask the user to choose between PNG and JPEG output."""
    while True:
        choice = input(
            "Output format [png/jpg] (default: png): ").strip().lower()
        if choice in ("", "png"):
            return "png"
        if choice in ("jpg", "jpeg"):
            return "jpg"
        print("Invalid choice. Please enter 'png' or 'jpg'.")


def prompt_output_path(source_path: Path, output_format: str) -> Path:
    """Ask the user for the output path/base filename."""
    ext = f".{output_format}"
    default_path = source_path.with_suffix(ext)
    raw = input(
        f"Output filename [{default_path.name}] (in {source_path.parent}): "
    ).strip()

    if not raw:
        return default_path

    chosen = Path(raw)
    valid_suffixes = {".png"} if output_format == "png" else {".jpg", ".jpeg"}
    if chosen.suffix.lower() not in valid_suffixes:
        chosen = chosen.with_suffix(ext)

    if len(chosen.parts) == 1:
        chosen = source_path.parent / chosen

    return chosen


def save_pil_image(img: Image.Image, output_path: Path, output_format: str) -> None:
    """Save a PIL Image as PNG or JPEG (flattening alpha to white for JPEG)."""
    if output_format == "jpg":
        if img.mode in ("RGBA", "LA") or (
            img.mode == "P" and "transparency" in img.info
        ):
            rgba_img = img.convert("RGBA")
            background = Image.new("RGB", rgba_img.size, (255, 255, 255))
            background.paste(rgba_img, mask=rgba_img.split()[3])
            img = background
        elif img.mode != "RGB":
            img = img.convert("RGB")
        img.save(output_path, format="JPEG", quality=95)
    else:
        img.save(output_path, format="PNG")


def convert_svg(source_path: Path, output_path: Path, output_format: str) -> None:
    svg_bytes = source_path.read_bytes()
    if output_format == "png":
        svg2png(bytestring=svg_bytes, write_to=str(output_path))
    else:
        png_bytes = svg2png(bytestring=svg_bytes)
        with Image.open(io.BytesIO(png_bytes)) as img:
            save_pil_image(img, output_path, "jpg")
    print(f"Saved {output_format.upper()} to: {output_path}")


def convert_pdf(
    source_path: Path, output_path: Path, output_format: str, dpi: int = 150
) -> None:
    with pymupdf.open(source_path) as doc:
        page_count = len(doc)
        if page_count == 0:
            print("PDF has no pages.")
            return

        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=dpi)
            img = Image.open(io.BytesIO(pix.tobytes("png")))

            if page_count == 1:
                page_output = output_path
            else:
                page_output = output_path.with_name(
                    f"{output_path.stem}_page_{i + 1}{output_path.suffix}"
                )

            save_pil_image(img, page_output, output_format)
            print(f"Saved {output_format.upper()} to: {page_output}")


def main() -> None:
    selected_path = pick_file_to_convert(".")
    if not selected_path:
        print("No file selected.")
        return

    output_format = prompt_output_format()
    output_path = prompt_output_path(selected_path, output_format)

    ext = selected_path.suffix.lower()
    if ext == ".svg":
        convert_svg(selected_path, output_path, output_format)
    elif ext == ".pdf":
        convert_pdf(selected_path, output_path, output_format)


if __name__ == "__main__":
    main()
