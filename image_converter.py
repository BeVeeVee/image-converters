import base64
import io
from pathlib import Path
from cairosvg import svg2png
import pymupdf
from PIL import Image


class ImageConverter:
    """Handles format resolution, output path prompts, and file conversions."""

    def __init__(
        self,
        output_dir: str | Path = "output",
        pdf_dpi: int = 150,
        jpeg_quality: int = 95,
    ) -> None:
        """Initialize conversion settings and output directory.

        Args:
            output_dir: Directory where converted files are written.
            pdf_dpi: Resolution used when rasterizing PDF pages.
            jpeg_quality: Quality setting (1-100) for saved JPEG files.
        """
        self.output_dir = Path(output_dir)
        self.pdf_dpi = pdf_dpi
        self.jpeg_quality = jpeg_quality

    def ensure_output_dir(self) -> Path:
        """Create the output directory if it does not already exist."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        return self.output_dir

    @staticmethod
    def get_valid_formats(source_ext: str) -> list[str]:
        """Return allowed output formats for a given source file extension."""
        ext = source_ext.lower()
        if ext in {".svg", ".pdf"}:
            return ["png", "jpg"]
        if ext in {".png", ".jpg", ".jpeg"}:
            return ["svg", "pdf"]
        return []

    def prompt_output_path(self, source_path: Path, output_format: str) -> Path:
        """Prompt for an output filename and place it inside the output directory."""
        ext = f".{output_format}"
        default_path = self.output_dir / f"{source_path.stem}{ext}"
        raw = input(
            f"Output filename [{default_path.name}] (in {self.output_dir}): "
        ).strip()

        if not raw:
            return default_path

        chosen = Path(raw)
        valid_suffixes = {".jpg", ".jpeg"} if output_format == "jpg" else {ext}
        if chosen.suffix.lower() not in valid_suffixes:
            chosen = chosen.with_suffix(ext)

        # Always save inside self.output_dir using the chosen filename
        return self.output_dir / chosen.name

    @staticmethod
    def _flatten_alpha_to_rgb(img: Image.Image) -> Image.Image:
        """Composite transparent or paletted images onto a solid white RGB canvas."""
        if img.mode in ("RGBA", "LA") or (
            img.mode == "P" and "transparency" in img.info
        ):
            rgba_img = img.convert("RGBA")
            background = Image.new("RGB", rgba_img.size, (255, 255, 255))
            # Use the alpha channel as the paste mask so semi-transparency blends cleanly
            background.paste(rgba_img, mask=rgba_img.split()[3])
            return background
        if img.mode != "RGB":
            return img.convert("RGB")
        return img

    def _save_raster_image(
        self, img: Image.Image, output_path: Path, output_format: str
    ) -> None:
        """Save a Pillow image as PNG or JPEG."""
        if output_format == "jpg":
            rgb_img = self._flatten_alpha_to_rgb(img)
            rgb_img.save(output_path, format="JPEG", quality=self.jpeg_quality)
        else:
            img.save(output_path, format="PNG")

    def convert_svg(
        self, source_path: Path, output_path: Path, output_format: str
    ) -> None:
        """Convert an SVG file to PNG or JPG."""
        svg_bytes = source_path.read_bytes()
        if output_format == "png":
            svg2png(bytestring=svg_bytes, write_to=str(output_path))
        else:
            # Render to PNG bytes first, then convert to JPEG via Pillow
            png_bytes = svg2png(bytestring=svg_bytes)
            with Image.open(io.BytesIO(png_bytes)) as img:
                self._save_raster_image(img, output_path, "jpg")
        print(f"Saved {output_format.upper()} to: {output_path}")

    def convert_pdf(
        self, source_path: Path, output_path: Path, output_format: str
    ) -> None:
        """Convert each page of a PDF file into PNG or JPG images."""
        with pymupdf.open(source_path) as doc:
            page_count = len(doc)
            if page_count == 0:
                print("PDF has no pages.")
                return

            for i, page in enumerate(doc):
                pix = page.get_pixmap(dpi=self.pdf_dpi)
                img = Image.open(io.BytesIO(pix.tobytes("png")))

                # Keep clean naming for single-page PDFs; number multi-page outputs
                if page_count == 1:
                    page_output = output_path
                else:
                    page_output = output_path.with_name(
                        f"{output_path.stem}_page_{i + 1}{output_path.suffix}"
                    )

                self._save_raster_image(img, page_output, output_format)
                print(f"Saved {output_format.upper()} to: {page_output}")

    def convert_raster_to_pdf(self, source_path: Path, output_path: Path) -> None:
        """Convert a PNG or JPG image into a single-page PDF."""
        with Image.open(source_path) as img:
            rgb_img = self._flatten_alpha_to_rgb(img)
            rgb_img.save(output_path, format="PDF",
                         resolution=float(self.pdf_dpi))
        print(f"Saved PDF to: {output_path}")

    def convert_raster_to_svg(self, source_path: Path, output_path: Path) -> None:
        """Embed a PNG or JPG image as Base64 inside an SVG wrapper."""
        with Image.open(source_path) as img:
            width, height = img.size
            buf = io.BytesIO()
            if source_path.suffix.lower() in {".jpg", ".jpeg"}:
                mime_type = "image/jpeg"
                self._flatten_alpha_to_rgb(img).save(
                    buf, format="JPEG", quality=self.jpeg_quality
                )
            else:
                mime_type = "image/png"
                img.save(buf, format="PNG")

        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
        svg_content = (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
            f'  <image href="data:{mime_type};base64,{encoded}" '
            f'width="{width}" height="{height}" />\n'
            f"</svg>\n"
        )
        output_path.write_text(svg_content, encoding="utf-8")
        print(f"Saved SVG to: {output_path}")

    def convert(
        self, source_path: Path, output_path: Path, output_format: str
    ) -> None:
        """Dispatch conversion based on input file extension and target format."""
        # Ensure the destination directory exists right before writing files
        self.ensure_output_dir()

        ext = source_path.suffix.lower()
        if ext == ".svg":
            self.convert_svg(source_path, output_path, output_format)
        elif ext == ".pdf":
            self.convert_pdf(source_path, output_path, output_format)
        elif ext in {".png", ".jpg", ".jpeg"}:
            if output_format == "pdf":
                self.convert_raster_to_pdf(source_path, output_path)
            elif output_format == "svg":
                self.convert_raster_to_svg(source_path, output_path)
