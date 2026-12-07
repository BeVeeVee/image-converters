from terminal_menu import TerminalMenu
from image_converter import ImageConverter


def main() -> None:
    """Run the interactive file converter flow."""
    selected_path = TerminalMenu.pick_file(".")
    if not selected_path:
        print("No file selected.")
        return

    converter = ImageConverter(
        output_dir="output", pdf_dpi=150, jpeg_quality=95)
    valid_formats = converter.get_valid_formats(selected_path.suffix)

    output_format = TerminalMenu.pick_format(valid_formats, selected_path.name)
    if not output_format:
        print("No output format selected.")
        return

    output_path = converter.prompt_output_path(selected_path, output_format)
    converter.convert(selected_path, output_path, output_format)


if __name__ == "__main__":
    main()
