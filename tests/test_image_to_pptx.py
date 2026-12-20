"""Unit tests for standalone image_to_pptx hybrid reconstruction."""

from pathlib import Path
from PIL import Image, ImageDraw
import pytest
from pptx import Presentation

from ppt_engine.image_to_pptx import (
    DetectedTextBox,
    erase_text_regions,
    image_to_editable_pptx,
)


def _make_sample_raster(path: Path) -> Path:
    img = Image.new("RGB", (640, 360), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    # Draw a colored box with flattened text
    draw.rectangle([80, 120, 280, 220], fill=(240, 249, 255), outline=(14, 165, 233), width=3)
    draw.text((130, 160), "Encoder", fill=(15, 23, 42))
    img.save(path)
    return path


def test_erase_text_regions_samples_local_bg(tmp_path: Path):
    src = _make_sample_raster(tmp_path / "src.png")
    out = tmp_path / "clean.png"
    boxes = [DetectedTextBox(text="Encoder", x=125, y=155, w=90, h=26, bold=True)]
    cleaned_path, enriched = erase_text_regions(src, boxes, out)
    assert cleaned_path.exists()
    assert len(enriched) == 1
    assert enriched[0].bg_color is not None
    # Light box interior should yield dark ink auto-selection
    assert enriched[0].color == "#0F172A"


def test_image_to_editable_pptx_roundtrip(tmp_path: Path):
    src = _make_sample_raster(tmp_path / "fig.png")
    boxes = [
        DetectedTextBox(text="Encoder", x=120, y=150, w=110, h=30, bold=True),
        DetectedTextBox(text="Output", x=420, y=150, w=100, h=30),
    ]
    artifacts = image_to_editable_pptx(src, tmp_path / "pkg", text_boxes=boxes)

    assert set(artifacts.keys()) == {"pptx", "svg", "baseplate", "blueprint", "report"}
    for p in artifacts.values():
        assert p.exists() and p.stat().st_size > 0

    prs = Presentation(str(artifacts["pptx"]))
    assert len(prs.slides) == 1
    texts = [sh.text_frame.text for sh in prs.slides[0].shapes if sh.has_text_frame]
    assert "Encoder" in texts
    assert "Output" in texts

    svg = artifacts["svg"].read_text(encoding="utf-8")
    assert "data:image/png;base64," in svg
    assert "<text" in svg
    assert "Encoder" in svg

    report = artifacts["report"].read_text(encoding="utf-8")
    assert "Editable text boxes reconstructed:** 2" in report


def test_image_to_editable_pptx_missing_file(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        image_to_editable_pptx(tmp_path / "missing.png", tmp_path / "out", text_boxes=[])
