"""100% Pure Native Swiss Editorial PowerPoint (`.pptx`) Renderer for DeckLoom.

Zero full-slide rasterization. Zero OCR. Zero text erasure. Zero AI spelling errors.
Every title, bullet, KPI callout, hairline divider, table cell, and speaker note is a
real, native editable PowerPoint object. Extracted paper figures / photos are embedded
verbatim at full original resolution.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Sequence

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

from .schemas import ColorPalette, SlideCard


# ---------------------------------------------------------------------------
# Color & XML helpers
# ---------------------------------------------------------------------------

def _rgb(hex_color: str, fallback: tuple[int, int, int] = (15, 23, 42)) -> RGBColor:
    s = (hex_color or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) == 6:
        try:
            return RGBColor(int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except ValueError:
            pass
    return RGBColor(*fallback)


def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    *,
    fill: Optional[RGBColor] = None,
    line: Optional[RGBColor] = None,
    line_pt: float = 0.75,
    rounded: bool = False,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    sh.shadow.inherit = False
    if fill is not None:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    else:
        sh.fill.background()
    if line is not None:
        sh.line.color.rgb = line
        sh.line.width = Pt(line_pt)
    else:
        sh.line.fill.background()
    if rounded:
        try:
            sh.adjustments[0] = 0.04
        except Exception:
            pass
    return sh


def _add_hairline(slide, x: float, y: float, length: float, color: RGBColor, *, vertical: bool = False, thickness_pt: float = 1.0):
    if vertical:
        return _add_rect(slide, x, y, max(0.01, thickness_pt / 72.0), length, fill=color)
    return _add_rect(slide, x, y, length, max(0.01, thickness_pt / 72.0), fill=color)


def _add_text(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    *,
    font_name: str = "Arial",
    size_pt: float = 14.0,
    bold: bool = False,
    color: Optional[RGBColor] = None,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.22,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = valign
    lines = text.split("\n")
    for idx, ln in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        if idx < len(lines) - 1:
            p.space_after = Pt(4)
        r = p.add_run()
        r.text = ln
        r.font.name = font_name
        r.font.size = Pt(size_pt)
        r.font.bold = bold
        if color is not None:
            r.font.color.rgb = color
    return tb


def _set_cell_borders(cell, *, top_hex: Optional[str] = None, bottom_hex: Optional[str] = None, width_emu: str = "9525") -> None:
    """Apply clean editorial horizontal-only borders on a python-pptx table cell."""
    tc_pr = cell._tc.get_or_add_tcPr()
    for tag, col_hex in (("a:lnL", None), ("a:lnR", None), ("a:lnT", top_hex), ("a:lnB", bottom_hex)):
        existing = tc_pr.find(qn(tag))
        if existing is not None:
            tc_pr.remove(existing)
        ln = OxmlElement(tag)
        ln.set("w", width_emu if col_hex else "0")
        ln.set("cap", "flat")
        ln.set("cmpd", "sng")
        if col_hex:
            solid = OxmlElement("a:solidFill")
            srgb = OxmlElement("a:srgbClr")
            srgb.set("val", col_hex.lstrip("#").upper())
            solid.append(srgb)
            ln.append(solid)
        else:
            ln.append(OxmlElement("a:noFill"))
        tc_pr.append(ln)


# ---------------------------------------------------------------------------
# Markdown Content Parsers
# ---------------------------------------------------------------------------

def _strip_md(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\*(.+?)\*", r"\1", s)
    s = re.sub(r"`(.+?)`", r"\1", s)
    s = s.replace("$", "") if re.search(r"\\[a-zA-Z]+", s) else s
    s = s.replace("\\cdot", "·").replace("\\times", "×").replace("\\approx", "≈")
    s = s.replace("\\sqrt", "√").replace("\\le", "≤").replace("\\ge", "≥")
    return s.strip()


def _parse_markdown_table(content: str) -> Optional[tuple[list[str], list[list[str]]]]:
    lines = [ln.strip() for ln in (content or "").splitlines()]
    tbl_lines = [ln for ln in lines if ln.startswith("|") and ln.endswith("|") and ln.count("|") >= 3]
    if len(tbl_lines) < 3:
        return None
    sep_idx = next((i for i, ln in enumerate(tbl_lines) if re.match(r"^\|[\s:\-\|]+\|$", ln)), None)
    if sep_idx is None or sep_idx == 0:
        return None
    headers = [_strip_md(c) for c in tbl_lines[sep_idx - 1].strip("|").split("|")]
    rows: list[list[str]] = []
    for ln in tbl_lines[sep_idx + 1 :]:
        cells = [_strip_md(c) for c in ln.strip("|").split("|")]
        if len(cells) < len(headers):
            cells.extend([""] * (len(headers) - len(cells)))
        rows.append(cells[: len(headers)])
    return (headers, rows) if headers and rows else None


def _extract_bullets(content: str) -> list[str]:
    out: list[str] = []
    for raw in (content or "").splitlines():
        ln = raw.strip()
        if not ln or ln.startswith("|") or re.match(r"^---+$", ln):
            continue
        ln = re.sub(r"^(?:[-*•]+|\d+[.)、])\s+", "", ln)
        cleaned = _strip_md(ln)
        if cleaned:
            out.append(cleaned)
    return out


def _fit_image_box(img_path: Path, max_w: float, max_h: float) -> tuple[float, float]:
    try:
        with Image.open(img_path) as im:
            iw, ih = max(1, im.width), max(1, im.height)
    except Exception:
        return max_w, max_h
    ratio = iw / float(ih)
    w = max_w
    h = w / ratio
    if h > max_h:
        h = max_h
        w = h * ratio
    return w, h


def _draw_footer(slide, deck_title: str, page_num: int, total: int, *, font_name: str, muted: RGBColor, rule: RGBColor, w_in: float, h_in: float) -> None:
    _add_hairline(slide, 0.75, h_in - 0.56, w_in - 1.50, rule, thickness_pt=0.75)
    _add_text(slide, 0.75, h_in - 0.46, 9.5, 0.28, deck_title, font_name=font_name, size_pt=9.0, color=muted)
    _add_text(
        slide,
        w_in - 1.85,
        h_in - 0.46,
        1.10,
        0.28,
        f"{page_num:02d} / {total:02d}",
        font_name=font_name,
        size_pt=9.0,
        bold=True,
        color=muted,
        align=PP_ALIGN.RIGHT,
    )


def _draw_header(
    slide,
    kicker: str,
    title: str,
    *,
    font_name: str,
    ink: RGBColor,
    accent: RGBColor,
    rule: RGBColor,
    w_in: float,
) -> float:
    _add_text(
        slide,
        0.75,
        0.48,
        8.0,
        0.26,
        kicker.upper(),
        font_name=font_name,
        size_pt=9.5,
        bold=True,
        color=accent,
    )
    title_fs = 26.0 if len(title) <= 68 else 22.0
    title_h = 0.85 if len(title) <= 58 else 1.05
    _add_text(
        slide,
        0.75,
        0.74,
        w_in - 1.50,
        title_h,
        title,
        font_name=font_name,
        size_pt=title_fs,
        bold=True,
        color=ink,
        line_spacing=1.14,
    )
    rule_y = 0.74 + title_h + 0.08
    _add_rect(slide, 0.75, rule_y - 0.04, 0.65, 0.045, fill=accent)
    _add_hairline(slide, 0.75, rule_y + 0.08, w_in - 1.50, rule, thickness_pt=0.9)
    return rule_y + 0.30


# ---------------------------------------------------------------------------
# Slide Renderers (6 Swiss Editorial Native Layouts)
# ---------------------------------------------------------------------------

def _render_cover(slide, card: SlideCard, *, font_name: str, ink: RGBColor, muted: RGBColor, accent: RGBColor, rule: RGBColor, w_in: float, h_in: float) -> None:
    # Subtle architectural right accent strip
    _add_rect(slide, w_in - 0.28, 0.0, 0.28, h_in, fill=ink)
    _add_rect(slide, w_in - 0.28, 0.0, 0.28, 2.2, fill=accent)

    _add_rect(slide, 0.85, 1.35, 0.90, 0.06, fill=accent)
    t_len = len(card.title or "")
    title_fs = 44.0 if t_len <= 42 else (36.0 if t_len <= 72 else 30.0)
    _add_text(
        slide,
        0.85,
        1.65,
        w_in - 2.30,
        2.35,
        card.title or "Untitled Presentation",
        font_name=font_name,
        size_pt=title_fs,
        bold=True,
        color=ink,
        line_spacing=1.12,
    )

    _add_hairline(slide, 0.85, 4.45, w_in - 2.30, rule, thickness_pt=1.0)
    meta_lines = _extract_bullets(card.content)
    if meta_lines:
        _add_text(
            slide,
            0.85,
            4.72,
            w_in - 2.30,
            1.80,
            "\n".join(meta_lines[:4]),
            font_name=font_name,
            size_pt=14.0,
            color=muted,
            line_spacing=1.40,
        )


def _render_closing_qa(slide, card: SlideCard, deck_title: str, *, font_name: str, ink: RGBColor, muted: RGBColor, accent: RGBColor, rule: RGBColor, w_in: float, h_in: float) -> None:
    _add_rect(slide, 0.75, 0.72, 0.72, 0.05, fill=accent)
    _add_text(
        slide,
        0.75,
        0.92,
        w_in - 1.50,
        1.15,
        card.title or "Key Takeaways",
        font_name=font_name,
        size_pt=30.0,
        bold=True,
        color=ink,
        line_spacing=1.12,
    )
    _add_hairline(slide, 0.75, 2.25, w_in - 1.50, rule, thickness_pt=1.0)

    bullets = _extract_bullets(card.content)[:4]
    left_w = 7.75
    cy = 2.55
    for idx, b in enumerate(bullets, 1):
        _add_text(slide, 0.75, cy + 0.02, 0.55, 0.35, f"0{idx}", font_name=font_name, size_pt=12.0, bold=True, color=accent)
        _add_text(slide, 1.32, cy, left_w - 0.65, 0.72, b, font_name=font_name, size_pt=14.5, color=ink, line_spacing=1.28)
        if idx < len(bullets):
            _add_hairline(slide, 0.75, cy + 0.80, left_w, rule, thickness_pt=0.6)
        cy += 0.94

    # Vertical divider & clean typographic Q&A
    _add_hairline(slide, 8.95, 2.50, 3.85, rule, vertical=True, thickness_pt=0.9)
    qa_tb = slide.shapes.add_textbox(Inches(9.35), Inches(3.25), Inches(3.30), Inches(1.50))
    p = qa_tb.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    for ch, col in (("Q", ink), ("&", accent), ("A", ink)):
        r = p.add_run()
        r.text = ch
        r.font.name = font_name
        r.font.size = Pt(76)
        r.font.bold = True
        r.font.color.rgb = col

    _add_text(
        slide,
        9.35,
        4.75,
        3.30,
        0.70,
        deck_title,
        font_name=font_name,
        size_pt=11.5,
        bold=True,
        color=muted,
        align=PP_ALIGN.CENTER,
        line_spacing=1.30,
    )


def _render_split_figure(
    slide,
    card: SlideCard,
    fig_path: Path,
    body_top: float,
    *,
    font_name: str,
    ink: RGBColor,
    muted: RGBColor,
    accent: RGBColor,
    rule: RGBColor,
    w_in: float,
    h_in: float,
) -> None:
    avail_h = h_in - body_top - 0.82
    bullets = _extract_bullets(card.content)[:5]

    # Left: clean numbered editorial takeaways
    left_w = 5.25
    step_h = min(1.05, avail_h / max(1, len(bullets)))
    cy = body_top + 0.08
    for idx, b in enumerate(bullets, 1):
        _add_text(slide, 0.75, cy + 0.02, 0.42, 0.30, f"0{idx}", font_name=font_name, size_pt=11.0, bold=True, color=accent)
        _add_text(slide, 1.18, cy, left_w - 0.48, step_h - 0.14, b, font_name=font_name, size_pt=13.0, color=ink, line_spacing=1.24)
        if idx < len(bullets):
            _add_hairline(slide, 0.75, cy + step_h - 0.09, left_w, rule, thickness_pt=0.6)
        cy += step_h

    # Right: untouched high-DPI extracted paper figure inside crisp white card
    frame_x = 6.38
    frame_w = w_in - frame_x - 0.75
    frame_h = avail_h - 0.10
    _add_rect(slide, frame_x, body_top, frame_w, frame_h, fill=RGBColor(255, 255, 255), line=rule, line_pt=0.8)

    pad = 0.22
    iw, ih = _fit_image_box(fig_path, frame_w - pad * 2, frame_h - pad * 2 - 0.22)
    ix = frame_x + (frame_w - iw) / 2.0
    iy = body_top + (frame_h - 0.22 - ih) / 2.0
    slide.shapes.add_picture(str(fig_path), Inches(ix), Inches(iy), width=Inches(iw), height=Inches(ih))
    _add_text(
        slide,
        frame_x + 0.18,
        body_top + frame_h - 0.30,
        frame_w - 0.36,
        0.22,
        "Original figure extracted directly from source PDF",
        font_name=font_name,
        size_pt=8.5,
        color=muted,
        align=PP_ALIGN.CENTER,
    )


def _render_table_slide(
    slide,
    card: SlideCard,
    table_data: tuple[list[str], list[list[str]]],
    body_top: float,
    *,
    font_name: str,
    ink: RGBColor,
    muted: RGBColor,
    accent: RGBColor,
    accent_hex: str,
    rule_hex: str,
    paper_alt: RGBColor,
    w_in: float,
    h_in: float,
) -> None:
    headers, rows = table_data
    bullets = _extract_bullets(card.content)
    table_top = body_top

    # Optional crisp bullet summary row above table (max 3 short metrics/points)
    if bullets:
        shown = bullets[:3]
        gap = 0.26
        cw = (w_in - 1.50 - gap * (len(shown) - 1)) / len(shown)
        for i, txt in enumerate(shown):
            cx = 0.75 + i * (cw + gap)
            _add_rect(slide, cx, body_top, cw, 0.92, fill=paper_alt, line=_rgb(rule_hex), line_pt=0.7)
            _add_rect(slide, cx, body_top, 0.06, 0.92, fill=accent if i == 0 else ink)
            _add_text(slide, cx + 0.20, body_top + 0.14, cw - 0.32, 0.66, txt, font_name=font_name, size_pt=11.5, color=ink, line_spacing=1.22, valign=MSO_ANCHOR.MIDDLE)
        table_top = body_top + 1.18

    max_rows = min(len(rows), 7)
    n_rows = 1 + max_rows
    n_cols = len(headers)
    tbl_w = w_in - 1.50
    avail_h = h_in - table_top - 0.80
    tbl_h = min(avail_h, max(2.0, n_rows * 0.56))

    gf = slide.shapes.add_table(n_rows, n_cols, Inches(0.75), Inches(table_top), Inches(tbl_w), Inches(tbl_h))
    tbl = gf.table

    # Header row
    for ci, h_text in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = ink
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.14)
        cell.margin_right = Inches(0.10)
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = h_text
        r.font.name = font_name
        r.font.size = Pt(11.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)
        _set_cell_borders(cell, top_hex=None, bottom_hex=accent_hex, width_emu="19050")

    # Data rows
    for ri in range(max_rows):
        row = rows[ri]
        is_highlight = ri == 0 or any(kw in row[0].lower() for kw in ("transformer", "ours", "proposed", "deckloom"))
        bg_col = RGBColor(242, 236, 229) if is_highlight else (RGBColor(255, 255, 255) if ri % 2 == 0 else paper_alt)
        for ci in range(n_cols):
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg_col
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.14)
            cell.margin_right = Inches(0.10)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = row[ci]
            r.font.name = font_name
            r.font.size = Pt(11.5)
            r.font.bold = bool(ci == 0 or is_highlight)
            r.font.color.rgb = accent if (is_highlight and ci > 0) else ink
            _set_cell_borders(cell, top_hex=None, bottom_hex=rule_hex, width_emu="9525")


def _render_bullets_editorial(
    slide,
    card: SlideCard,
    body_top: float,
    *,
    font_name: str,
    ink: RGBColor,
    muted: RGBColor,
    accent: RGBColor,
    rule: RGBColor,
    w_in: float,
    h_in: float,
) -> None:
    bullets = _extract_bullets(card.content)[:6]
    avail_h = h_in - body_top - 0.80
    if not bullets:
        return
    if len(bullets) <= 4:
        # Clean numbered Swiss horizontal rows
        step_h = min(1.18, avail_h / len(bullets))
        cy = body_top + 0.10
        for idx, b in enumerate(bullets, 1):
            _add_text(slide, 0.75, cy + 0.04, 0.65, 0.42, f"0{idx}", font_name=font_name, size_pt=18.0, bold=True, color=accent)
            parts = b.split(":", 1)
            if len(parts) == 2 and len(parts[0]) <= 34:
                _add_text(slide, 1.50, cy, 3.15, step_h - 0.18, parts[0].strip(), font_name=font_name, size_pt=15.0, bold=True, color=ink, line_spacing=1.20)
                _add_text(slide, 4.90, cy, w_in - 5.65, step_h - 0.18, parts[1].strip(), font_name=font_name, size_pt=13.5, color=muted, line_spacing=1.28)
            else:
                _add_text(slide, 1.50, cy, w_in - 2.25, step_h - 0.18, b, font_name=font_name, size_pt=14.5, color=ink, line_spacing=1.28)
            if idx < len(bullets):
                _add_hairline(slide, 0.75, cy + step_h - 0.12, w_in - 1.50, rule, thickness_pt=0.7)
            cy += step_h
    else:
        # 2-column architectural grid
        gap_x = 0.65
        cw = (w_in - 1.50 - gap_x) / 2.0
        rows_per_col = (len(bullets) + 1) // 2
        row_h = min(1.30, avail_h / rows_per_col)
        _add_hairline(slide, 0.75 + cw + gap_x / 2.0, body_top + 0.10, avail_h - 0.25, rule, vertical=True, thickness_pt=0.7)
        for idx, b in enumerate(bullets):
            col = idx // rows_per_col
            row = idx % rows_per_col
            cx = 0.75 + col * (cw + gap_x)
            cy = body_top + 0.10 + row * row_h
            _add_text(slide, cx, cy, 0.50, 0.30, f"0{idx + 1}", font_name=font_name, size_pt=11.5, bold=True, color=accent)
            _add_text(slide, cx + 0.48, cy, cw - 0.52, row_h - 0.18, b, font_name=font_name, size_pt=13.0, color=ink, line_spacing=1.25)
            if row < rows_per_col - 1:
                _add_hairline(slide, cx, cy + row_h - 0.10, cw, rule, thickness_pt=0.6)


# ---------------------------------------------------------------------------
# Public Entry Point
# ---------------------------------------------------------------------------

def export_native_editorial_pptx(
    pages: Sequence[SlideCard],
    output_path: Path,
    *,
    deck_title: str = "DeckLoom Presentation",
    palette: Optional[ColorPalette] = None,
    font_name: str = "Arial",
    aspect_ratio: str = "16:9",
) -> Path:
    """Export a 100% pure native Swiss Editorial PowerPoint deck (zero OCR, zero raster text)."""
    pal = palette or ColorPalette(main="#0F172A", secondary="#F7F5F0", accent="#C2410C")
    bg = _rgb(pal.secondary, (247, 245, 240))
    ink = _rgb(pal.main, (15, 23, 42))
    accent = _rgb(pal.accent, (194, 65, 12))
    muted = RGBColor(71, 85, 105)
    rule_hex = "#D6D3CD"
    rule = _rgb(rule_hex)
    paper_alt = RGBColor(239, 236, 230)

    w_in, h_in = (13.333, 7.5) if aspect_ratio != "4:3" else (10.0, 7.5)
    prs = Presentation()
    prs.slide_width = Inches(w_in)
    prs.slide_height = Inches(h_in)
    prs.core_properties.author = "DeckLoom"
    prs.core_properties.title = deck_title
    blank = prs.slide_layouts[6]

    total = len(pages)
    for idx, card in enumerate(pages, 1):
        slide = prs.slides.add_slide(blank)
        _set_bg(slide, bg)

        role = card.page_role or ("封面页" if idx == 1 else ("结束页" if idx == total else "正文页"))
        valid_figs = [Path(p) for p in (card.asset_paths or []) if p and Path(p).exists()]
        table_data = _parse_markdown_table(card.content)

        if role == "封面页" or idx == 1:
            _render_cover(slide, card, font_name=font_name, ink=ink, muted=muted, accent=accent, rule=rule, w_in=w_in, h_in=h_in)
        elif role == "结束页" or idx == total:
            _render_closing_qa(slide, card, deck_title, font_name=font_name, ink=ink, muted=muted, accent=accent, rule=rule, w_in=w_in, h_in=h_in)
            _draw_footer(slide, deck_title, idx, total, font_name=font_name, muted=muted, rule=rule, w_in=w_in, h_in=h_in)
        elif valid_figs:
            body_top = _draw_header(slide, f"Section {idx - 1:02d}", card.title, font_name=font_name, ink=ink, accent=accent, rule=rule, w_in=w_in)
            _render_split_figure(slide, card, valid_figs[0], body_top, font_name=font_name, ink=ink, muted=muted, accent=accent, rule=rule, w_in=w_in, h_in=h_in)
            _draw_footer(slide, deck_title, idx, total, font_name=font_name, muted=muted, rule=rule, w_in=w_in, h_in=h_in)
        elif table_data:
            body_top = _draw_header(slide, f"Quantitative Results", card.title, font_name=font_name, ink=ink, accent=accent, rule=rule, w_in=w_in)
            _render_table_slide(
                slide,
                card,
                table_data,
                body_top,
                font_name=font_name,
                ink=ink,
                muted=muted,
                accent=accent,
                accent_hex=pal.accent,
                rule_hex=rule_hex,
                paper_alt=paper_alt,
                w_in=w_in,
                h_in=h_in,
            )
            _draw_footer(slide, deck_title, idx, total, font_name=font_name, muted=muted, rule=rule, w_in=w_in, h_in=h_in)
        else:
            body_top = _draw_header(slide, f"Section {idx - 1:02d}", card.title, font_name=font_name, ink=ink, accent=accent, rule=rule, w_in=w_in)
            _render_bullets_editorial(slide, card, body_top, font_name=font_name, ink=ink, muted=muted, accent=accent, rule=rule, w_in=w_in, h_in=h_in)
            _draw_footer(slide, deck_title, idx, total, font_name=font_name, muted=muted, rule=rule, w_in=w_in, h_in=h_in)

        # Write real oral defense script into PowerPoint Speaker Notes!
        notes_text = (card.speaker_notes or "").strip()
        if notes_text:
            notes_slide = slide.notes_slide
            notes_slide.notes_text_frame.text = notes_text

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    return output_path
