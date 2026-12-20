"""Deterministic Scientific Figure Manifest -> Editable SVG + Native PPTX + Preview.

Combines the strongest engineering patterns from two open-source workflows:
- Single source of truth `manifest.json` + multi-format editable package
  (`editable_embedded.svg`, `editable.pptx`, `editability_report.md`, `preview.png`).
- Strict separation of concerns: deterministic Python owns all coordinates,
  typography, and connector geometry; raster images (icons/photos/crops) stay
  isolated as optional embedded assets and never contain baked-in text or arrows.
"""

from __future__ import annotations

import base64
import html
import json
import mimetypes
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal, Optional

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

from .visual_critic import find_chrome


Side = Literal["top", "bottom", "left", "right"]
NodeKind = Literal["box", "pill", "callout", "formula"]
EdgeRoute = Literal["straight", "ortho"]


@dataclass(frozen=True)
class JournalPreset:
    """Standard journal column widths (mm) for submission-ready vector export."""

    id: str
    label: str
    width_mm: float
    default_dpi: int = 300


JOURNAL_PRESETS: dict[str, JournalPreset] = {
    "nature_single": JournalPreset("nature_single", "Nature — Single Column (89 mm)", 89.0, 300),
    "nature_double": JournalPreset("nature_double", "Nature — Double Column (183 mm)", 183.0, 300),
    "cell_single": JournalPreset("cell_single", "Cell — Single Column (85 mm)", 85.0, 300),
    "cell_1_5": JournalPreset("cell_1_5", "Cell — 1.5 Column (114 mm)", 114.0, 300),
    "cell_double": JournalPreset("cell_double", "Cell — Double Column (174 mm)", 174.0, 300),
    "science_single": JournalPreset("science_single", "Science — Single Column (57 mm)", 57.0, 300),
    "science_1_5": JournalPreset("science_1_5", "Science — 1.5 Column (121 mm)", 121.0, 300),
    "science_double": JournalPreset("science_double", "Science — Double Column (184 mm)", 184.0, 300),
    "ieee_single": JournalPreset("ieee_single", "IEEE — Single Column (88.9 mm)", 88.9, 300),
    "ieee_double": JournalPreset("ieee_double", "IEEE — Double Column (181.6 mm)", 181.6, 300),
    "slide_16_9": JournalPreset("slide_16_9", "Presentation — 16:9 Widescreen (338.7 mm)", 338.7, 150),
}


def resolve_journal_preset(preset_id: str, *, aspect_ratio: float = 16.0 / 9.0, dpi: Optional[int] = None) -> dict[str, Any]:
    """Return physical (mm) and pixel dimensions for a named journal column preset."""
    if preset_id not in JOURNAL_PRESETS:
        raise ValueError(f"Unknown journal preset '{preset_id}'. Valid options: {sorted(JOURNAL_PRESETS)}")
    p = JOURNAL_PRESETS[preset_id]
    use_dpi = dpi or p.default_dpi
    width_in = p.width_mm / 25.4
    height_mm = round(p.width_mm / max(0.25, aspect_ratio), 1)
    height_in = height_mm / 25.4
    return {
        "preset_id": p.id,
        "label": p.label,
        "width_mm": p.width_mm,
        "height_mm": height_mm,
        "dpi": use_dpi,
        "width_px": round(width_in * use_dpi),
        "height_px": round(height_in * use_dpi),
    }


@dataclass
class FigureCanvas:
    width: int = 1280
    height: int = 720
    bg: str = "#0B1120"
    title: str = ""
    subtitle: str = ""
    title_color: str = "#F8FAFC"
    subtitle_color: str = "#94A3B8"
    accent: str = "#38BDF8"
    font_sans: str = "Helvetica Neue, Inter, Arial, sans-serif"
    font_serif: str = "Georgia, Times New Roman, serif"
    font_mono: str = "Menlo, Consolas, monospace"
    journal_preset: Optional[str] = None


@dataclass
class FigureZone:
    id: str
    label: str
    x: float
    y: float
    w: float
    h: float
    fill: str = "#111C34"
    stroke: str = "#243452"
    label_color: str = "#94A3B8"
    dashed: bool = True
    radius: float = 14.0


@dataclass
class FigureNode:
    id: str
    title: str
    x: float
    y: float
    w: float
    h: float
    subtitle: str = ""
    fill: str = "#162440"
    stroke: str = "#334155"
    text_color: str = "#F8FAFC"
    muted_color: str = "#94A3B8"
    accent_bar: Optional[str] = None
    radius: float = 10.0
    font_size: float = 15.0
    subtitle_size: float = 11.5
    kind: NodeKind = "box"
    image_path: Optional[str] = None


@dataclass
class FigureEdge:
    source: str
    target: str
    label: str = ""
    color: str = "#64748B"
    width: float = 2.0
    dashed: bool = False
    from_side: Optional[Side] = None
    to_side: Optional[Side] = None
    route: EdgeRoute = "ortho"
    label_bg: Optional[str] = None
    label_color: str = "#CBD5E1"
    waypoints: list[list[float]] = field(default_factory=list)


@dataclass
class FigureManifest:
    canvas: FigureCanvas = field(default_factory=FigureCanvas)
    zones: list[FigureZone] = field(default_factory=list)
    nodes: list[FigureNode] = field(default_factory=list)
    edges: list[FigureEdge] = field(default_factory=list)
    caption: str = ""
    source_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FigureManifest":
        return cls(
            canvas=FigureCanvas(**data.get("canvas", {})),
            zones=[FigureZone(**z) for z in data.get("zones", [])],
            nodes=[FigureNode(**n) for n in data.get("nodes", [])],
            edges=[FigureEdge(**e) for e in data.get("edges", [])],
            caption=data.get("caption", ""),
            source_note=data.get("source_note", ""),
        )

    @classmethod
    def load_json(cls, path: Path) -> "FigureManifest":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))


# ---------------------------------------------------------------------------
# Validation & geometry helpers
# ---------------------------------------------------------------------------

def _hex_to_rgb(color: str, fallback: tuple[int, int, int] = (248, 250, 252)) -> RGBColor:
    s = (color or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) == 6:
        try:
            return RGBColor(int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except ValueError:
            pass
    return RGBColor(*fallback)


def _nodes_overlap(a: FigureNode, b: FigureNode, pad: float = 0.0) -> bool:
    return not (
        a.x + a.w + pad <= b.x
        or b.x + b.w + pad <= a.x
        or a.y + a.h + pad <= b.y
        or b.y + b.h + pad <= a.y
    )


def validate_manifest(manifest: FigureManifest) -> list[str]:
    """Return human-readable validation warnings (empty list means clean)."""
    warnings: list[str] = []
    seen_ids: set[str] = set()
    node_map: dict[str, FigureNode] = {}

    for node in manifest.nodes:
        if node.id in seen_ids:
            warnings.append(f"Duplicate node id: '{node.id}'")
        seen_ids.add(node.id)
        node_map[node.id] = node

        if node.x < 0 or node.y < 0 or node.x + node.w > manifest.canvas.width or node.y + node.h > manifest.canvas.height:
            warnings.append(
                f"Node '{node.id}' extends outside canvas "
                f"({node.x},{node.y},{node.w}x{node.h} vs {manifest.canvas.width}x{manifest.canvas.height})"
            )
        if node.image_path and not Path(node.image_path).exists():
            warnings.append(f"Missing image asset for node '{node.id}': {node.image_path}")

    for i, a in enumerate(manifest.nodes):
        for b in manifest.nodes[i + 1 :]:
            if _nodes_overlap(a, b, pad=0.0):
                warnings.append(f"Overlapping nodes: '{a.id}' and '{b.id}'")

    for idx, edge in enumerate(manifest.edges):
        if edge.source not in node_map:
            warnings.append(f"Edge {idx} references missing source node '{edge.source}'")
        if edge.target not in node_map:
            warnings.append(f"Edge {idx} references missing target node '{edge.target}'")

    return warnings


def _auto_sides(src: FigureNode, dst: FigureNode) -> tuple[Side, Side]:
    sx, sy = src.x + src.w / 2, src.y + src.h / 2
    dx, dy = dst.x + dst.w / 2, dst.y + dst.h / 2
    vx, vy = dx - sx, dy - sy
    if abs(vx) >= abs(vy):
        return ("right", "left") if vx >= 0 else ("left", "right")
    return ("bottom", "top") if vy >= 0 else ("top", "bottom")


def _anchor_point(node: FigureNode, side: Side) -> tuple[float, float]:
    if side == "left":
        return (node.x, node.y + node.h / 2)
    if side == "right":
        return (node.x + node.w, node.y + node.h / 2)
    if side == "top":
        return (node.x + node.w / 2, node.y)
    return (node.x + node.w / 2, node.y + node.h)


def _edge_polyline(edge: FigureEdge, src: FigureNode, dst: FigureNode) -> list[tuple[float, float]]:
    auto_from, auto_to = _auto_sides(src, dst)
    from_side = edge.from_side or auto_from
    to_side = edge.to_side or auto_to
    p0 = _anchor_point(src, from_side)
    p3 = _anchor_point(dst, to_side)

    if edge.waypoints:
        return [p0] + [(float(pt[0]), float(pt[1])) for pt in edge.waypoints] + [p3]

    if edge.route == "straight":
        return [p0, p3]

    # Orthogonal routing that stays clean and avoids diagonal clutter
    if from_side in ("left", "right") and to_side in ("left", "right"):
        if abs(p0[1] - p3[1]) < 1.5:
            return [p0, p3]
        mx = (p0[0] + p3[0]) / 2
        return [p0, (mx, p0[1]), (mx, p3[1]), p3]
    if from_side in ("top", "bottom") and to_side in ("top", "bottom"):
        if abs(p0[0] - p3[0]) < 1.5:
            return [p0, p3]
        my = (p0[1] + p3[1]) / 2
        return [p0, (p0[0], my), (p3[0], my), p3]
    # L-bend
    if from_side in ("left", "right"):
        return [p0, (p3[0], p0[1]), p3]
    return [p0, (p0[0], p3[1]), p3]


def _polyline_midpoint(pts: list[tuple[float, float]]) -> tuple[float, float]:
    if len(pts) == 2:
        return ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
    lengths: list[float] = []
    total = 0.0
    for i in range(len(pts) - 1):
        seg = ((pts[i + 1][0] - pts[i][0]) ** 2 + (pts[i + 1][1] - pts[i][1]) ** 2) ** 0.5
        lengths.append(seg)
        total += seg
    half = total / 2
    acc = 0.0
    for i, seg in enumerate(lengths):
        if acc + seg >= half and seg > 0:
            t = (half - acc) / seg
            return (
                pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t,
                pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t,
            )
        acc += seg
    return pts[len(pts) // 2]


def _image_to_data_uri(path_str: str) -> Optional[str]:
    p = Path(path_str)
    if not p.exists():
        return None
    mime, _ = mimetypes.guess_type(str(p))
    mime = mime or "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


# ---------------------------------------------------------------------------
# SVG renderer (self-contained, vector text, editable in Figma/Illustrator)
# ---------------------------------------------------------------------------

def render_editable_svg(manifest: FigureManifest, *, embed_assets: bool = True) -> str:
    c = manifest.canvas
    node_map = {n.id: n for n in manifest.nodes}

    # Unique arrowhead markers keyed by hex color
    edge_colors = sorted({e.color for e in manifest.edges})
    marker_defs = []
    color_to_marker: dict[str, str] = {}
    for idx, col in enumerate(edge_colors):
        mid = f"arrow-{idx}"
        color_to_marker[col] = mid
        marker_defs.append(
            f'<marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M 0 1 L 10 5 L 0 9 z" fill="{_esc(col)}"/></marker>'
        )

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{c.width}" height="{c.height}" '
        f'viewBox="0 0 {c.width} {c.height}" role="img" aria-label="{_esc(c.title or "Scientific Figure")}">',
        f'<defs>{"".join(marker_defs)}</defs>',
        f'<rect x="0" y="0" width="{c.width}" height="{c.height}" fill="{_esc(c.bg)}"/>',
    ]

    # Header typography
    if c.title:
        parts.append(
            f'<text x="56" y="54" fill="{_esc(c.title_color)}" '
            f'font-family="{_esc(c.font_serif)}" font-size="30" font-weight="700">{_esc(c.title)}</text>'
        )
    if c.subtitle:
        parts.append(
            f'<text x="56" y="80" fill="{_esc(c.subtitle_color)}" '
            f'font-family="{_esc(c.font_sans)}" font-size="13.5" letter-spacing="0.2">{_esc(c.subtitle)}</text>'
        )

    # Layer 1: Zones
    parts.append('<g id="layer-zones">')
    for z in manifest.zones:
        dash = ' stroke-dasharray="6 5"' if z.dashed else ""
        parts.append(
            f'<rect id="zone-{_esc(z.id)}" x="{z.x:.1f}" y="{z.y:.1f}" width="{z.w:.1f}" height="{z.h:.1f}" '
            f'rx="{z.radius:.1f}" ry="{z.radius:.1f}" fill="{_esc(z.fill)}" '
            f'stroke="{_esc(z.stroke)}" stroke-width="1.2"{dash}/>'
        )
        if z.label:
            parts.append(
                f'<text x="{z.x + 14:.1f}" y="{z.y + 22:.1f}" fill="{_esc(z.label_color)}" '
                f'font-family="{_esc(c.font_sans)}" font-size="11" font-weight="700" '
                f'letter-spacing="1.2">{_esc(z.label.upper())}</text>'
            )
    parts.append("</g>")

    # Layer 2: Edges (behind nodes for clean joins)
    parts.append('<g id="layer-edges">')
    for idx, e in enumerate(manifest.edges):
        src = node_map.get(e.source)
        dst = node_map.get(e.target)
        if not src or not dst:
            continue
        pts = _edge_polyline(e, src, dst)
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        dash = ' stroke-dasharray="5 4"' if e.dashed else ""
        mid = color_to_marker[e.color]
        parts.append(
            f'<path id="edge-{idx}" d="{d}" fill="none" stroke="{_esc(e.color)}" '
            f'stroke-width="{e.width:.1f}" stroke-linejoin="round" stroke-linecap="round"{dash} '
            f'marker-end="url(#{mid})"/>'
        )
        if e.label:
            mx, my = _polyline_midpoint(pts)
            lw = max(44.0, len(e.label) * 6.8 + 14.0)
            lh = 20.0
            lbg = e.label_bg or c.bg
            parts.append(
                f'<rect x="{mx - lw / 2:.1f}" y="{my - lh / 2:.1f}" width="{lw:.1f}" height="{lh:.1f}" '
                f'rx="4" fill="{_esc(lbg)}" stroke="{_esc(e.color)}" stroke-opacity="0.35" stroke-width="0.8"/>'
            )
            parts.append(
                f'<text x="{mx:.1f}" y="{my + 4:.1f}" text-anchor="middle" fill="{_esc(e.label_color)}" '
                f'font-family="{_esc(c.font_mono)}" font-size="10.5">{_esc(e.label)}</text>'
            )
    parts.append("</g>")

    # Layer 3: Nodes
    parts.append('<g id="layer-nodes">')
    for n in manifest.nodes:
        rx = n.h / 2 if n.kind == "pill" else n.radius
        parts.append(f'<g id="node-{_esc(n.id)}">')
        parts.append(
            f'<rect x="{n.x:.1f}" y="{n.y:.1f}" width="{n.w:.1f}" height="{n.h:.1f}" '
            f'rx="{rx:.1f}" ry="{rx:.1f}" fill="{_esc(n.fill)}" '
            f'stroke="{_esc(n.stroke)}" stroke-width="1.3"/>'
        )
        if n.accent_bar and n.kind != "pill":
            parts.append(
                f'<rect x="{n.x:.1f}" y="{n.y + 8:.1f}" width="4" height="{max(8.0, n.h - 16):.1f}" '
                f'rx="2" fill="{_esc(n.accent_bar)}"/>'
            )
        if n.image_path:
            href = _image_to_data_uri(n.image_path) if embed_assets else n.image_path
            if href:
                img_size = min(n.h - 16, 40)
                parts.append(
                    f'<image href="{_esc(href)}" x="{n.x + 12:.1f}" y="{n.y + (n.h - img_size) / 2:.1f}" '
                    f'width="{img_size:.1f}" height="{img_size:.1f}" preserveAspectRatio="xMidYMid meet"/>'
                )

        font_fam = c.font_mono if n.kind == "formula" else c.font_sans
        cx = n.x + n.w / 2
        if n.subtitle:
            ty = n.y + n.h * 0.43
            sy = n.y + n.h * 0.72
            parts.append(
                f'<text x="{cx:.1f}" y="{ty:.1f}" text-anchor="middle" fill="{_esc(n.text_color)}" '
                f'font-family="{_esc(font_fam)}" font-size="{n.font_size:.1f}" font-weight="600">{_esc(n.title)}</text>'
            )
            parts.append(
                f'<text x="{cx:.1f}" y="{sy:.1f}" text-anchor="middle" fill="{_esc(n.muted_color)}" '
                f'font-family="{_esc(c.font_sans)}" font-size="{n.subtitle_size:.1f}">{_esc(n.subtitle)}</text>'
            )
        else:
            ty = n.y + n.h / 2 + n.font_size * 0.34
            parts.append(
                f'<text x="{cx:.1f}" y="{ty:.1f}" text-anchor="middle" fill="{_esc(n.text_color)}" '
                f'font-family="{_esc(font_fam)}" font-size="{n.font_size:.1f}" font-weight="600">{_esc(n.title)}</text>'
            )
        parts.append("</g>")
    parts.append("</g>")

    # Footer caption
    if manifest.caption:
        parts.append(
            f'<text x="56" y="{c.height - 26}" fill="{_esc(c.subtitle_color)}" '
            f'font-family="{_esc(c.font_sans)}" font-size="11.5">{_esc(manifest.caption)}</text>'
        )
    if manifest.source_note:
        parts.append(
            f'<text x="{c.width - 56}" y="{c.height - 26}" text-anchor="end" fill="{_esc(c.subtitle_color)}" '
            f'font-family="{_esc(c.font_mono)}" font-size="10.5">{_esc(manifest.source_note)}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Native PowerPoint (.pptx) renderer — real editable shapes, lines & text
# ---------------------------------------------------------------------------

def _add_arrowhead_xml(connector_shape, color_hex: str, width_pt: float, dashed: bool) -> None:
    ln = connector_shape.line
    ln.color.rgb = _hex_to_rgb(color_hex, (100, 116, 139))
    ln.width = Pt(width_pt)
    ln_el = connector_shape._element.spPr.find(qn("a:ln"))
    if ln_el is None:
        return
    if dashed:
        prst_dash = OxmlElement("a:prstDash")
        prst_dash.set("val", "dash")
        ln_el.append(prst_dash)
    tail = OxmlElement("a:tailEnd")
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    ln_el.append(tail)


def _add_textbox(
    slide,
    x_in: float,
    y_in: float,
    w_in: float,
    h_in: float,
    text: str,
    *,
    font_name: str,
    font_size_pt: float,
    color_hex: str,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    anchor: MSO_ANCHOR = MSO_ANCHOR.MIDDLE,
) -> None:
    tb = slide.shapes.add_textbox(Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = Pt(font_size_pt)
    run.font.bold = bold
    run.font.color.rgb = _hex_to_rgb(color_hex)


def render_editable_pptx(manifest: FigureManifest, output_pptx: Path) -> Path:
    c = manifest.canvas
    prs = Presentation()
    slide_w_in = 13.333
    slide_h_in = 7.5
    prs.slide_width = Inches(slide_w_in)
    prs.slide_height = Inches(slide_h_in)

    sx = slide_w_in / c.width
    sy = slide_h_in / c.height
    pt_scale = 0.75  # 1 px at 96 dpi == 0.75 pt

    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg_fill = slide.background.fill
    bg_fill.solid()
    bg_fill.fore_color.rgb = _hex_to_rgb(c.bg, (11, 17, 32))

    node_map = {n.id: n for n in manifest.nodes}

    # Header
    if c.title:
        _add_textbox(
            slide,
            56 * sx,
            24 * sy,
            (c.width - 112) * sx,
            38 * sy,
            c.title,
            font_name="Georgia",
            font_size_pt=30 * pt_scale,
            color_hex=c.title_color,
            bold=True,
        )
    if c.subtitle:
        _add_textbox(
            slide,
            56 * sx,
            62 * sy,
            (c.width - 112) * sx,
            24 * sy,
            c.subtitle,
            font_name="Helvetica Neue",
            font_size_pt=13.5 * pt_scale,
            color_hex=c.subtitle_color,
        )

    # Layer 1: Zones
    for z in manifest.zones:
        sh = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Inches(z.x * sx),
            Inches(z.y * sy),
            Inches(z.w * sx),
            Inches(z.h * sy),
        )
        sh.shadow.inherit = False
        sh.fill.solid()
        sh.fill.fore_color.rgb = _hex_to_rgb(z.fill)
        sh.line.color.rgb = _hex_to_rgb(z.stroke)
        sh.line.width = Pt(1.0)
        if z.dashed:
            ln_el = sh._element.spPr.find(qn("a:ln"))
            if ln_el is not None:
                pd = OxmlElement("a:prstDash")
                pd.set("val", "dash")
                ln_el.append(pd)
        try:
            sh.adjustments[0] = min(0.12, z.radius / max(1.0, min(z.w, z.h)))
        except (IndexError, ValueError):
            pass
        if z.label:
            _add_textbox(
                slide,
                (z.x + 12) * sx,
                (z.y + 6) * sy,
                (z.w - 24) * sx,
                20 * sy,
                z.label.upper(),
                font_name="Helvetica Neue",
                font_size_pt=11 * pt_scale,
                color_hex=z.label_color,
                bold=True,
            )

    # Layer 2: Edges (native line segments; triangle arrowhead on final segment)
    for e in manifest.edges:
        src = node_map.get(e.source)
        dst = node_map.get(e.target)
        if not src or not dst:
            continue
        pts = _edge_polyline(e, src, dst)
        for i in range(len(pts) - 1):
            p1, p2 = pts[i], pts[i + 1]
            conn = slide.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT,
                Inches(p1[0] * sx),
                Inches(p1[1] * sy),
                Inches(p2[0] * sx),
                Inches(p2[1] * sy),
            )
            conn.shadow.inherit = False
            if i == len(pts) - 2:
                _add_arrowhead_xml(conn, e.color, e.width * pt_scale, e.dashed)
            else:
                conn.line.color.rgb = _hex_to_rgb(e.color)
                conn.line.width = Pt(e.width * pt_scale)
                if e.dashed:
                    ln_el = conn._element.spPr.find(qn("a:ln"))
                    if ln_el is not None:
                        pd = OxmlElement("a:prstDash")
                        pd.set("val", "dash")
                        ln_el.append(pd)
        if e.label:
            mx, my = _polyline_midpoint(pts)
            lw = max(46.0, len(e.label) * 6.8 + 14.0)
            lh = 20.0
            pill = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches((mx - lw / 2) * sx),
                Inches((my - lh / 2) * sy),
                Inches(lw * sx),
                Inches(lh * sy),
            )
            pill.shadow.inherit = False
            pill.fill.solid()
            pill.fill.fore_color.rgb = _hex_to_rgb(e.label_bg or c.bg)
            pill.line.color.rgb = _hex_to_rgb(e.color)
            pill.line.width = Pt(0.6)
            _add_textbox(
                slide,
                (mx - lw / 2) * sx,
                (my - lh / 2) * sy,
                lw * sx,
                lh * sy,
                e.label,
                font_name="Menlo",
                font_size_pt=10 * pt_scale,
                color_hex=e.label_color,
                align=PP_ALIGN.CENTER,
            )

    # Layer 3: Nodes
    for n in manifest.nodes:
        shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if n.radius > 0 or n.kind == "pill" else MSO_SHAPE.RECTANGLE
        sh = slide.shapes.add_shape(
            shape_type,
            Inches(n.x * sx),
            Inches(n.y * sy),
            Inches(n.w * sx),
            Inches(n.h * sy),
        )
        sh.shadow.inherit = False
        sh.fill.solid()
        sh.fill.fore_color.rgb = _hex_to_rgb(n.fill)
        sh.line.color.rgb = _hex_to_rgb(n.stroke)
        sh.line.width = Pt(1.0)
        if shape_type == MSO_SHAPE.ROUNDED_RECTANGLE:
            try:
                adj = 0.5 if n.kind == "pill" else min(0.25, n.radius / max(1.0, min(n.w, n.h)))
                sh.adjustments[0] = adj
            except (IndexError, ValueError):
                pass

        if n.accent_bar and n.kind != "pill":
            bar = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches(n.x * sx),
                Inches((n.y + 8) * sy),
                Inches(4 * sx),
                Inches(max(8.0, n.h - 16) * sy),
            )
            bar.shadow.inherit = False
            bar.fill.solid()
            bar.fill.fore_color.rgb = _hex_to_rgb(n.accent_bar)
            bar.line.fill.background()

        if n.image_path and Path(n.image_path).exists():
            img_size = min(n.h - 16, 40)
            slide.shapes.add_picture(
                str(n.image_path),
                Inches((n.x + 12) * sx),
                Inches((n.y + (n.h - img_size) / 2) * sy),
                width=Inches(img_size * sx),
                height=Inches(img_size * sy),
            )

        font_name = "Menlo" if n.kind == "formula" else "Helvetica Neue"
        if n.subtitle:
            _add_textbox(
                slide,
                (n.x + 6) * sx,
                (n.y + n.h * 0.14) * sy,
                (n.w - 12) * sx,
                (n.h * 0.42) * sy,
                n.title,
                font_name=font_name,
                font_size_pt=n.font_size * pt_scale,
                color_hex=n.text_color,
                bold=True,
                align=PP_ALIGN.CENTER,
            )
            _add_textbox(
                slide,
                (n.x + 6) * sx,
                (n.y + n.h * 0.52) * sy,
                (n.w - 12) * sx,
                (n.h * 0.36) * sy,
                n.subtitle,
                font_name="Helvetica Neue",
                font_size_pt=n.subtitle_size * pt_scale,
                color_hex=n.muted_color,
                align=PP_ALIGN.CENTER,
            )
        else:
            _add_textbox(
                slide,
                (n.x + 6) * sx,
                (n.y + 4) * sy,
                (n.w - 12) * sx,
                (n.h - 8) * sy,
                n.title,
                font_name=font_name,
                font_size_pt=n.font_size * pt_scale,
                color_hex=n.text_color,
                bold=True,
                align=PP_ALIGN.CENTER,
            )

    # Footer
    if manifest.caption:
        _add_textbox(
            slide,
            56 * sx,
            (c.height - 40) * sy,
            (c.width * 0.65) * sx,
            24 * sy,
            manifest.caption,
            font_name="Helvetica Neue",
            font_size_pt=11.5 * pt_scale,
            color_hex=c.subtitle_color,
        )
    if manifest.source_note:
        _add_textbox(
            slide,
            (c.width * 0.70) * sx,
            (c.height - 40) * sy,
            (c.width * 0.30 - 56) * sx,
            24 * sy,
            manifest.source_note,
            font_name="Menlo",
            font_size_pt=10.5 * pt_scale,
            color_hex=c.subtitle_color,
            align=PP_ALIGN.RIGHT,
        )

    # Put manifest metadata inside speaker notes for full traceability
    notes = slide.notes_slide.notes_text_frame
    notes.text = (
        f"Generated from DeckLoom figure_manifest.json ({len(manifest.nodes)} nodes, "
        f"{len(manifest.edges)} edges, {len(manifest.zones)} zones).\n"
        f"{manifest.caption}"
    ).strip()

    output_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_pptx))
    return output_pptx


# ---------------------------------------------------------------------------
# Preview screenshot (headless Chrome 2x Retina) & Editability Report
# ---------------------------------------------------------------------------

def render_svg_preview_png(
    svg_path: Path,
    output_png: Path,
    *,
    width: int = 1280,
    height: int = 720,
    dpr: int = 2,
    timeout_s: int = 30,
) -> Optional[Path]:
    chrome = find_chrome()
    if not chrome:
        return None
    output_png.parent.mkdir(parents=True, exist_ok=True)
    svg_uri = svg_path.resolve().as_uri()
    html_doc = (
        f'<!doctype html><html><head><meta charset="utf-8">'
        f'<style>html,body{{margin:0;padding:0;overflow:hidden;background:#000;}}'
        f'img{{display:block;width:{width}px;height:{height}px;}}</style></head>'
        f'<body><img src="{svg_uri}" alt="preview"></body></html>'
    )
    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as tf:
        tf.write(html_doc)
        tmp_html = Path(tf.name)
    try:
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--force-device-scale-factor={dpr}",
            f"--window-size={width},{height}",
            f"--screenshot={output_png}",
            tmp_html.resolve().as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout_s)
    finally:
        tmp_html.unlink(missing_ok=True)
    return output_png if output_png.exists() else None


def build_editability_report(
    manifest: FigureManifest,
    warnings: list[str],
    artifacts: dict[str, Path],
) -> str:
    node_count = len(manifest.nodes)
    edge_count = len(manifest.edges)
    zone_count = len(manifest.zones)
    text_items = sum(1 for n in manifest.nodes if n.title) + sum(1 for n in manifest.nodes if n.subtitle)
    image_assets = sum(1 for n in manifest.nodes if n.image_path)
    vector_ratio = 100.0 if image_assets == 0 else max(0.0, round(100.0 * (node_count - image_assets) / max(1, node_count), 1))

    lines = [
        "# Editability & Geometry Report",
        "",
        f"- **Title:** {manifest.canvas.title or 'Untitled Figure'}",
        f"- **Canvas:** {manifest.canvas.width} x {manifest.canvas.height} px",
    ]
    if manifest.canvas.journal_preset and manifest.canvas.journal_preset in JOURNAL_PRESETS:
        info = resolve_journal_preset(
            manifest.canvas.journal_preset,
            aspect_ratio=manifest.canvas.width / max(1.0, manifest.canvas.height),
        )
        lines.append(
            f"- **Journal target:** {info['label']} -> "
            f"{info['width_mm']} x {info['height_mm']} mm "
            f"({info['width_px']} x {info['height_px']} px @ {info['dpi']} DPI)"
        )
    lines.extend([
        f"- **Zones:** {zone_count} | **Nodes:** {node_count} | **Edges:** {edge_count}",
        f"- **Editable text items:** {text_items} (100% native vector text, zero OCR)",
        f"- **Isolated image assets:** {image_assets}",
        f"- **Pure vector node ratio:** {vector_ratio}%",
        "",
        "## Output Artifacts",
    ])
    for name, path in artifacts.items():
        size_kb = round(path.stat().st_size / 1024, 1) if path.exists() else 0.0
        lines.append(f"- `{path.name}` ({name}): {size_kb} KB")

    lines.append("")
    lines.append("## Geometry Validation")
    if warnings:
        for w in warnings:
            lines.append(f"- [WARN] {w}")
    else:
        lines.append("- [PASS] No overlaps, no out-of-bounds nodes, all edge endpoints valid.")

    return "\n".join(lines) + "\n"


def export_figure_package(
    manifest: FigureManifest,
    output_dir: Path,
    *,
    render_preview: bool = True,
    journal_preset: Optional[str] = None,
) -> dict[str, Path]:
    """Export one `FigureManifest` into a complete editable package."""
    if journal_preset:
        if journal_preset not in JOURNAL_PRESETS:
            raise ValueError(f"Unknown journal preset '{journal_preset}'. Valid: {sorted(JOURNAL_PRESETS)}")
        manifest.canvas.journal_preset = journal_preset
    output_dir.mkdir(parents=True, exist_ok=True)
    warnings = validate_manifest(manifest)

    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    svg_path = output_dir / "editable_embedded.svg"
    svg_path.write_text(render_editable_svg(manifest, embed_assets=True), encoding="utf-8")

    pptx_path = output_dir / "editable.pptx"
    render_editable_pptx(manifest, pptx_path)

    artifacts: dict[str, Path] = {
        "blueprint": manifest_path,
        "svg": svg_path,
        "pptx": pptx_path,
    }

    if render_preview:
        preview_path = output_dir / "preview.png"
        rendered = render_svg_preview_png(
            svg_path,
            preview_path,
            width=manifest.canvas.width,
            height=manifest.canvas.height,
        )
        if rendered:
            artifacts["preview"] = rendered

    report_path = output_dir / "editability_report.md"
    report_path.write_text(build_editability_report(manifest, warnings, artifacts), encoding="utf-8")
    artifacts["report"] = report_path

    return artifacts
