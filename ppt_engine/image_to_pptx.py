"""Standalone Image-to-Editable-PPTX & SVG Hybrid Reconstruction Tool.

Inspired by `giszzt/figedit` hybrid reconstruction:
1. Accepts any raster scientific figure (PNG/JPG/WebP) + detected text boxes
   (either auto-extracted via optional `rapidocr_onnxruntime` / `pytesseract`,
   or supplied explicitly from a VLM/JSON detector).
2. Samples the local border color around each text region and cleanly erases
   flattened text onto `clean_baseplate.png` (preserving arrows, charts, and
   complex artwork untouched).
3. Reconstructs every text label as a TRUE editable text box in BOTH:
   - `editable.pptx` (native `python-pptx`, full-bleed baseplate + native text)
   - `editable_embedded.svg` (Base64 baseplate + crisp native `<text>` layer)
4. Writes an honest `editability_report.md` listing exact text-box counts and
   explicitly noting which visual layer remains raster.
"""

from __future__ import annotations

import base64
import html
import json
import mimetypes
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, Optional, Sequence

from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


Align = Literal["left", "center", "right"]


@dataclass
class DetectedTextBox:
    """Normalized pixel-space text region on the source raster image."""

    text: str
    x: float
    y: float
    w: float
    h: float
    font_size_px: Optional[float] = None
    color: Optional[str] = None
    bold: bool = False
    align: Align = "center"
    bg_color: Optional[str] = None


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(rgb[0], rgb[1], rgb[2])


def _hex_to_rgb(color: str, fallback: tuple[int, int, int] = (15, 23, 42)) -> RGBColor:
    s = (color or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) == 6:
        try:
            return RGBColor(int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except ValueError:
            pass
    return RGBColor(*fallback)


def _sample_border_color(img: Image.Image, x0: int, y0: int, x1: int, y1: int) -> tuple[int, int, int]:
    """Sample median RGB along a 2px border ring outside the box."""
    w, h = img.size
    samples: list[tuple[int, int, int]] = []
    px = img.load()
    ring_pad = 3
    for xx in range(max(0, x0 - ring_pad), min(w, x1 + ring_pad), 2):
        for yy in (max(0, y0 - ring_pad), min(h - 1, y1 + ring_pad)):
            samples.append(px[xx, yy][:3])
    for yy in range(max(0, y0 - ring_pad), min(h, y1 + ring_pad), 2):
        for xx in (max(0, x0 - ring_pad), min(w - 1, x1 + ring_pad)):
            samples.append(px[xx, yy][:3])
    if not samples:
        return (255, 255, 255)
    r = int(statistics.median(c[0] for c in samples))
    g = int(statistics.median(c[1] for c in samples))
    b = int(statistics.median(c[2] for c in samples))
    return (r, g, b)


def _estimate_ink_color(bg_rgb: tuple[int, int, int]) -> str:
    lum = 0.2126 * bg_rgb[0] + 0.7152 * bg_rgb[1] + 0.0722 * bg_rgb[2]
    return "#0F172A" if lum >= 128 else "#F8FAFC"


def auto_detect_text_boxes(image_path: Path) -> list[DetectedTextBox]:
    """Attempt local OCR using optional `rapidocr_onnxruntime` or `pytesseract`."""
    if not image_path.exists():
        raise FileNotFoundError(f"Input image not found: {image_path}")

    # 1. RapidOCR (best accuracy on scientific diagrams)
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore

        engine = RapidOCR()
        result, _ = engine(str(image_path))
        boxes: list[DetectedTextBox] = []
        for item in result or []:
            poly, text, _score = item
            xs = [float(p[0]) for p in poly]
            ys = [float(p[1]) for p in poly]
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            if str(text).strip():
                boxes.append(
                    DetectedTextBox(
                        text=str(text).strip(),
                        x=x0,
                        y=y0,
                        w=max(8.0, x1 - x0),
                        h=max(8.0, y1 - y0),
                    )
                )
        return boxes
    except ImportError:
        pass

    # 2. pytesseract fallback
    try:
        import pytesseract  # type: ignore

        img = Image.open(image_path).convert("RGB")
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        boxes = []
        n = len(data.get("text", []))
        for i in range(n):
            txt = (data["text"][i] or "").strip()
            conf = float(data["conf"][i]) if str(data["conf"][i]).strip() not in ("", "-1") else -1.0
            if txt and conf >= 40:
                boxes.append(
                    DetectedTextBox(
                        text=txt,
                        x=float(data["left"][i]),
                        y=float(data["top"][i]),
                        w=max(8.0, float(data["width"][i])),
                        h=max(8.0, float(data["height"][i])),
                    )
                )
        return boxes
    except ImportError:
        pass

    raise RuntimeError(
        "No local OCR backend found. Install `rapidocr-onnxruntime` or `pytesseract`, "
        "or pass pre-detected `text_boxes` directly (e.g. from a VLM or JSON file)."
    )


def erase_text_regions(
    image_path: Path,
    text_boxes: Sequence[DetectedTextBox],
    output_path: Path,
    *,
    pad_px: int = 2,
) -> tuple[Path, list[DetectedTextBox]]:
    """Erase flattened text regions on a copy of the image using local border median fill."""
    img = Image.open(image_path).convert("RGB")
    w, h = img.size
    draw = ImageDraw.Draw(img)
    enriched: list[DetectedTextBox] = []

    for box in text_boxes:
        x0 = max(0, int(box.x) - pad_px)
        y0 = max(0, int(box.y) - pad_px)
        x1 = min(w - 1, int(box.x + box.w) + pad_px)
        y1 = min(h - 1, int(box.y + box.h) + pad_px)
        bg_rgb = _hex_to_tuple(box.bg_color) if box.bg_color else _sample_border_color(img, x0, y0, x1, y1)
        draw.rectangle([x0, y0, x1, y1], fill=bg_rgb)
        enriched.append(
            DetectedTextBox(
                text=box.text,
                x=box.x,
                y=box.y,
                w=box.w,
                h=box.h,
                font_size_px=box.font_size_px or round(max(10.0, box.h * 0.72), 1),
                color=box.color or _estimate_ink_color(bg_rgb),
                bold=box.bold,
                align=box.align,
                bg_color=_rgb_to_hex(bg_rgb),
            )
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path)
    return output_path, enriched


def _hex_to_tuple(color: str) -> tuple[int, int, int]:
    rgb = _hex_to_rgb(color, (255, 255, 255))
    return (int(rgb[0]), int(rgb[1]), int(rgb[2]))


def _build_layered_svg(
    baseplate_path: Path,
    img_w: int,
    img_h: int,
    boxes: Sequence[DetectedTextBox],
) -> str:
    mime, _ = mimetypes.guess_type(str(baseplate_path))
    mime = mime or "image/png"
    b64 = base64.b64encode(baseplate_path.read_bytes()).decode("ascii")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{img_w}" height="{img_h}" '
        f'viewBox="0 0 {img_w} {img_h}" role="img" aria-label="Reconstructed Editable Figure">',
        f'<g id="layer-baseplate"><image href="data:{mime};base64,{b64}" x="0" y="0" width="{img_w}" height="{img_h}"/></g>',
        '<g id="layer-editable-text">',
    ]
    anchor_map = {"left": "start", "center": "middle", "right": "end"}
    for b in boxes:
        fs = b.font_size_px or max(10.0, b.h * 0.72)
        fw = "700" if b.bold else "400"
        anchor = anchor_map.get(b.align, "middle")
        tx = b.x if b.align == "left" else (b.x + b.w if b.align == "right" else b.x + b.w / 2)
        ty = b.y + b.h / 2 + fs * 0.34
        parts.append(
            f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="{anchor}" '
            f'fill="{html.escape(b.color or "#0F172A", quote=True)}" '
            f'font-family="Helvetica Neue, Inter, Arial, sans-serif" '
            f'font-size="{fs:.1f}" font-weight="{fw}">{html.escape(b.text)}</text>'
        )
    parts.append("</g></svg>")
    return "\n".join(parts)


def image_to_editable_pptx(
    input_image: Path,
    output_dir: Path,
    *,
    text_boxes: Optional[Sequence[DetectedTextBox]] = None,
    pad_px: int = 2,
) -> dict[str, Path]:
    """Convert a raster figure into a hybrid editable PPTX + layered SVG package."""
    if not input_image.exists():
        raise FileNotFoundError(f"Input image not found: {input_image}")

    output_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(input_image) as im:
        img_w, img_h = im.size

    boxes_in = list(text_boxes) if text_boxes is not None else auto_detect_text_boxes(input_image)

    baseplate_path = output_dir / "clean_baseplate.png"
    _, enriched_boxes = erase_text_regions(input_image, boxes_in, baseplate_path, pad_px=pad_px)

    # Build native PPTX matching source aspect ratio (anchored to 13.333" width)
    slide_w_in = 13.333
    slide_h_in = round(slide_w_in * (img_h / max(1, img_w)), 3)
    sx = slide_w_in / max(1, img_w)
    sy = slide_h_in / max(1, img_h)

    prs = Presentation()
    prs.slide_width = Inches(slide_w_in)
    prs.slide_height = Inches(slide_h_in)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.shapes.add_picture(str(baseplate_path), Inches(0), Inches(0), width=Inches(slide_w_in), height=Inches(slide_h_in))

    align_map = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
    for b in enriched_boxes:
        tb = slide.shapes.add_textbox(Inches(b.x * sx), Inches(b.y * sy), Inches(b.w * sx), Inches(b.h * sy))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.01)
        tf.margin_right = Inches(0.01)
        tf.margin_top = Inches(0.0)
        tf.margin_bottom = Inches(0.0)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = align_map.get(b.align, PP_ALIGN.CENTER)
        run = p.add_run()
        run.text = b.text
        run.font.name = "Helvetica Neue"
        fs_px = b.font_size_px or max(10.0, b.h * 0.72)
        run.font.size = Pt(round(fs_px * sx * 72.0, 1))
        run.font.bold = b.bold
        run.font.color.rgb = _hex_to_rgb(b.color or "#0F172A")

    notes = slide.notes_slide.notes_text_frame
    notes.text = (
        f"Reconstructed from {input_image.name} via DeckLoom image_to_pptx "
        f"({len(enriched_boxes)} editable text boxes overlaid on cleaned raster baseplate)."
    )

    pptx_path = output_dir / "editable.pptx"
    prs.save(str(pptx_path))

    svg_path = output_dir / "editable_embedded.svg"
    svg_path.write_text(_build_layered_svg(baseplate_path, img_w, img_h, enriched_boxes), encoding="utf-8")

    manifest_path = output_dir / "manifest.json"
    manifest_payload = {
        "source_image": str(input_image),
        "width_px": img_w,
        "height_px": img_h,
        "mode": "hybrid_raster_plus_native_text",
        "text_boxes": [asdict(b) for b in enriched_boxes],
    }
    manifest_path.write_text(json.dumps(manifest_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    report_path = output_dir / "editability_report.md"
    report_lines = [
        "# Hybrid Reconstruction Report",
        "",
        f"- **Source image:** `{input_image.name}` ({img_w} x {img_h} px)",
        f"- **Mode:** Hybrid (cleaned raster baseplate + native editable text boxes)",
        f"- **Editable text boxes reconstructed:** {len(enriched_boxes)}",
        f"- **Shapes/arrows layer:** Retained in `clean_baseplate.png` (non-destructive)",
        "",
        "## Output Artifacts",
        f"- `editable.pptx`: {round(pptx_path.stat().st_size / 1024, 1)} KB",
        f"- `editable_embedded.svg`: {round(svg_path.stat().st_size / 1024, 1)} KB",
        f"- `clean_baseplate.png`: {round(baseplate_path.stat().st_size / 1024, 1)} KB",
        f"- `manifest.json`: {round(manifest_path.stat().st_size / 1024, 1)} KB",
    ]
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    return {
        "pptx": pptx_path,
        "svg": svg_path,
        "baseplate": baseplate_path,
        "blueprint": manifest_path,
        "report": report_path,
    }
