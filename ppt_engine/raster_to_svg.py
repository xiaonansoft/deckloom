"""Lightweight local raster-to-SVG vectorization bridge (via `vtracer`).

Routing rule (scientific figure best practice):
- Use `raster_to_svg()` for flat icons, logos, silhouettes, and text-free
  illustrations — fast, zero API cost, Rust-backed spline tracing.
- For scientific diagrams containing text, equations, or box-and-arrow topology,
  DO NOT trace pixels; use `figure_manifest.py` / `method_to_manifest.py` so
  every label remains native editable `<text>` in both SVG and PowerPoint.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal


ColorMode = Literal["color", "binary"]
Hierarchical = Literal["stacked", "cutout"]


def is_vtracer_available() -> bool:
    try:
        import vtracer  # noqa: F401
        return True
    except ImportError:
        return False


def raster_to_svg(
    input_image: Path,
    output_svg: Path,
    *,
    colormode: ColorMode = "color",
    hierarchical: Hierarchical = "stacked",
    filter_speckle: int = 4,
    color_precision: int = 6,
    layer_difference: int = 16,
    corner_threshold: int = 60,
    length_threshold: float = 4.0,
    splice_threshold: int = 45,
    path_precision: int = 3,
) -> Path:
    """Convert a flat raster PNG/JPG into a scalable SVG using local `vtracer`."""
    if not input_image.exists():
        raise FileNotFoundError(f"Input image not found: {input_image}")

    try:
        import vtracer
    except ImportError as exc:
        raise RuntimeError(
            "Optional dependency `vtracer` is not installed. "
            "Install it with: pip install vtracer"
        ) from exc

    output_svg.parent.mkdir(parents=True, exist_ok=True)
    vtracer.convert_image_to_svg_py(
        str(input_image),
        str(output_svg),
        colormode=colormode,
        hierarchical=hierarchical,
        mode="spline",
        filter_speckle=filter_speckle,
        color_precision=color_precision,
        layer_difference=layer_difference,
        corner_threshold=corner_threshold,
        length_threshold=length_threshold,
        max_iterations=10,
        splice_threshold=splice_threshold,
        path_precision=path_precision,
    )
    return output_svg
