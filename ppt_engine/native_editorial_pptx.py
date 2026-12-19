"""Hybrid Hero Art + Elevated Native Swiss Editorial PowerPoint (`.pptx`) Renderer.

Architecture (DeckLoom Option 3 — Hybrid Powerhouse):
- Cover & Closing slides: optional text-free AI-generated editorial hero artwork
  (e.g. Seedream 5.5) blended with a smooth contrast scrim + sharp native editable typography.
- Body slides: 100% pure native editable PowerPoint objects — elevated surface cards,
  dark/light rhythm, alternating studio-framed untouched paper figures, auto-extracted
  big-number KPI highlight strips, and real native `<a:tbl>` comparison tables.
- Zero OCR. Zero text erasure. Zero AI spelling errors. Real PowerPoint Speaker Notes.
"""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Optional, Sequence

from PIL import Image, ImageDraw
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
    radius: float = 0.04,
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
            sh.adjustments[0] = radius
        except Exception:
            pass
    return sh


def _add_hairline(slide, x: float, y: float, length: float, color: RGBColor, *, vertical: bool = False, thickness_pt: float = 0.9):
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
    font_name: str = "Helvetica Neue",
    size_pt: float = 14.0,
    bold: bool = False,
    italic: bool = False,
    color: Optional[RGBColor] = None,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.22,
    space_after_pt: float = 4.0,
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
            p.space_after = Pt(space_after_pt)
        r = p.add_run()
        r.text = ln
        r.font.name = font_name
        r.font.size = Pt(size_pt)
        r.font.bold = bold
        r.font.italic = italic
        if color is not None:
            r.font.color.rgb = color
    return tb


def _add_rich_lead_text(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    lead: str,
    body: str,
    *,
    font_name: str,
    lead_size: float = 13.5,
    body_size: float = 12.2,
    lead_color: RGBColor,
    body_color: RGBColor,
    line_spacing: float = 1.26,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.line_spacing = line_spacing
    if lead:
        r1 = p.add_run()
        r1.text = lead
        r1.font.name = font_name
        r1.font.size = Pt(lead_size)
        r1.font.bold = True
        r1.font.color.rgb = lead_color
    if body:
        r2 = p.add_run()
        r2.text = ("\n" if lead and len(lead) <= 44 and "\n" not in lead else (" " if lead else "")) + body
        r2.font.name = font_name
        r2.font.size = Pt(body_size)
        r2.font.bold = False
        r2.font.color.rgb = body_color
    return tb


def _set_cell_borders(cell, *, top_hex: Optional[str] = None, bottom_hex: Optional[str] = None, width_emu: str = "9525") -> None:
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


def _compose_hero_scrim_jpeg(
    img_path: Path,
    *,
    target_w: int = 1920,
    target_h: int = 1080,
    left_alpha: int = 215,
    right_alpha: int = 45,
    base_rgb: tuple[int, int, int] = (11, 18, 32),
) -> io.BytesIO:
    """Center-crop hero artwork to 16:9 and bake a smooth dark horizontal scrim for crisp white text."""
    with Image.open(img_path) as raw:
        im = raw.convert("RGB")
        # Cover-crop to exact 16:9
        tw_ratio = target_w / float(target_h)
        iw, ih = im.size
        if iw / float(ih) > tw_ratio:
            new_w = int(ih * tw_ratio)
            x0 = (iw - new_w) // 2
            im = im.crop((x0, 0, x0 + new_w, ih))
        else:
            new_h = int(iw / tw_ratio)
            y0 = (ih - new_h) // 2
            im = im.crop((0, y0, iw, y0 + new_h))
        im = im.resize((target_w, target_h), Image.Resampling.LANCZOS).convert("RGBA")

    overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for x in range(target_w):
        t = x / float(target_w - 1)
        # Smooth ease-out curve so left 55% stays very calm & legible
        eased = t ** 1.35
        a = int(left_alpha + (right_alpha - left_alpha) * eased)
        draw.line([(x, 0), (x, target_h)], fill=(*base_rgb, max(0, min(255, a))))

    composed = Image.alpha_composite(im, overlay).convert("RGB")
    buf = io.BytesIO()
    composed.save(buf, format="JPEG", quality=92, optimize=True)
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------
# Markdown Content Parsers & Smart Extractors
# ---------------------------------------------------------------------------

def _strip_md(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\*(.+?)\*", r"\1", s)
    s = re.sub(r"`(.+?)`", r"\1", s)
    if re.search(r"\\[a-zA-Z]+", s):
        s = s.replace("$", "")
    s = (
        s.replace("\\cdot", "·")
        .replace("\\times", "×")
        .replace("\\approx", "≈")
        .replace("\\sqrt", "√")
        .replace("\\le", "≤")
        .replace("\\ge", "≥")
    )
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
    skip_heading_only = {"headline results", "key takeaways", "q&a"}
    for raw in (content or "").splitlines():
        ln = raw.strip()
        if not ln or ln.startswith("|") or re.match(r"^---+$", ln):
            continue
        if ln.lower().startswith("**table ") or ln.lower().startswith("table "):
            continue
        ln = re.sub(r"^(?:[-*•]+|\d+[.)、])\s+", "", ln)
        cleaned = _strip_md(ln)
        if not cleaned:
            continue
        if cleaned.lower() in skip_heading_only:
            continue
        out.append(cleaned)
    return out


def _split_lead_body(text: str) -> tuple[str, str]:
    """Split a bullet into a punchy lead-in phrase and supporting body detail."""
    t = text.strip()
    if ":" in t:
        left, right = t.split(":", 1)
        if 3 <= len(left.strip()) <= 44 and right.strip():
            return left.strip(), right.strip()
    if ";" in t:
        left, right = t.split(";", 1)
        if 6 <= len(left.strip()) <= 52 and right.strip():
            return left.strip(), right.strip()
    return "", t


def _extract_kpi_cards(bullets: list[str], table_data: Optional[tuple[list[str], list[list[str]]]]) -> list[tuple[str, str, str]]:
    """Extract up to 3 punchy (metric, label, subtext) KPI callouts from bullets/table."""
    kpis: list[tuple[str, str, str]] = []
    for b in bullets:
        m = re.search(r"(\d+(?:\.\d+)?\s*(?:BLEU|%|×|x|ms|s|days?|GPUs?|M|B|K))", b, re.IGNORECASE)
        if m:
            val = m.group(1).strip()
            # Avoid duplicate metric values
            if any(k[0].lower() == val.lower() for k in kpis):
                continue
            lead, rest = _split_lead_body(b)
            label = lead if lead else "Headline Metric"
            sub = rest if len(rest) <= 95 else rest[:92].rstrip() + "…"
            kpis.append((val, label, sub))
        if len(kpis) >= 3:
            break

    # Pull an algorithmic highlight like O(1) from the table if space remains
    if len(kpis) < 3 and table_data:
        headers, rows = table_data
        for row in rows:
            if any(kw in row[0].lower() for kw in ("self-attention", "transformer", "ours", "proposed")):
                for ci in range(len(headers) - 1, 0, -1):
                    val = row[ci].strip()
                    if val and len(val) <= 14:
                        kpis.append((val, headers[ci], f"{row[0]} vs. sequential baselines"))
                        break
            if len(kpis) >= 3:
                break

    return kpis[:3]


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


# ---------------------------------------------------------------------------
# Shared Chrome (Header / Footer)
# ---------------------------------------------------------------------------

def _draw_footer(
    slide,
    deck_title: str,
    page_num: int,
    total: int,
    *,
    body_font: str,
    muted: RGBColor,
    rule: RGBColor,
    w_in: float,
    h_in: float,
    dark: bool = False,
) -> None:
    line_col = RGBColor(42, 58, 85) if dark else rule
    txt_col = RGBColor(148, 163, 184) if dark else muted
    _add_hairline(slide, 0.72, h_in - 0.54, w_in - 1.44, line_col, thickness_pt=0.7)
    _add_text(slide, 0.72, h_in - 0.43, 8.8, 0.26, deck_title, font_name=body_font, size_pt=8.5, color=txt_col)
    _add_text(
        slide,
        w_in - 2.00,
        h_in - 0.43,
        1.28,
        0.26,
        f"{page_num:02d}  /  {total:02d}",
        font_name=body_font,
        size_pt=8.5,
        bold=True,
        color=txt_col,
        align=PP_ALIGN.RIGHT,
    )


def _draw_header(
    slide,
    kicker: str,
    title: str,
    *,
    display_font: str,
    body_font: str,
    ink: RGBColor,
    accent: RGBColor,
    rule: RGBColor,
    w_in: float,
) -> float:
    # Subtle category eyebrow with terracotta dot
    _add_rect(slide, 0.72, 0.46, 0.26, 0.045, fill=accent)
    _add_text(
        slide,
        1.08,
        0.37,
        8.0,
        0.24,
        kicker.upper(),
        font_name=body_font,
        size_pt=9.0,
        bold=True,
        color=accent,
    )
    t_len = len(title)
    title_fs = 26.5 if t_len <= 64 else (23.0 if t_len <= 86 else 20.5)
    title_h = 0.86 if t_len <= 56 else 1.02
    _add_text(
        slide,
        0.72,
        0.64,
        w_in - 1.44,
        title_h,
        title,
        font_name=display_font,
        size_pt=title_fs,
        bold=True,
        color=ink,
        line_spacing=1.14,
    )
    rule_y = 0.64 + title_h + 0.10
    _add_hairline(slide, 0.72, rule_y, w_in - 1.44, rule, thickness_pt=0.85)
    return rule_y + 0.26


# ---------------------------------------------------------------------------
# Slide Renderers (Hybrid Hero Art + Elevated Native Layouts)
# ---------------------------------------------------------------------------

def _render_cover(
    slide,
    card: SlideCard,
    deck_title: str,
    *,
    display_font: str,
    body_font: str,
    accent: RGBColor,
    bg_art_path: Optional[Path],
    w_in: float,
    h_in: float,
) -> None:
    obsidian = RGBColor(11, 18, 32)
    _set_bg(slide, obsidian)

    if bg_art_path and bg_art_path.exists():
        buf = _compose_hero_scrim_jpeg(bg_art_path, left_alpha=210, right_alpha=25, base_rgb=(11, 18, 32))
        slide.shapes.add_picture(buf, Inches(0), Inches(0), width=Inches(w_in), height=Inches(h_in))
    else:
        # Refined architectural dark fallback
        _add_rect(slide, w_in - 3.6, 0, 3.6, h_in, fill=RGBColor(17, 27, 46))
        _add_rect(slide, w_in - 3.6, 0, 0.04, h_in, fill=accent)

    # Eyebrow badge pill
    meta_lines = _extract_bullets(card.content)
    # Remove duplicate title line if present
    filtered_meta = [m for m in meta_lines if m.lower().strip() != (card.title or "").lower().strip()]
    pill_text = f"RESEARCH DEFENSE  ·  {deck_title.upper()}" if deck_title else "EXECUTIVE PRESENTATION"
    pill_w = min(5.4, max(2.8, len(pill_text) * 0.095 + 0.55))
    _add_rect(slide, 0.85, 1.15, pill_w, 0.36, fill=RGBColor(24, 34, 54), line=RGBColor(66, 82, 110), line_pt=0.75, rounded=True, radius=0.45)
    _add_rect(slide, 1.03, 1.29, 0.08, 0.08, fill=accent, rounded=True, radius=0.5)
    _add_text(slide, 1.20, 1.21, pill_w - 0.45, 0.24, pill_text, font_name=body_font, size_pt=8.5, bold=True, color=RGBColor(226, 232, 240))

    # Terracotta editorial accent bar
    _add_rect(slide, 0.85, 1.88, 0.88, 0.06, fill=accent)

    # Monumental Display Serif title
    t_len = len(card.title or "")
    title_fs = 50.0 if t_len <= 32 else (42.0 if t_len <= 56 else 34.0)
    _add_text(
        slide,
        0.85,
        2.12,
        w_in * 0.56,
        2.45,
        card.title or "Untitled Presentation",
        font_name=display_font,
        size_pt=title_fs,
        bold=True,
        color=RGBColor(250, 248, 245),
        line_spacing=1.10,
    )

    # Metadata block
    _add_hairline(slide, 0.85, 4.78, w_in * 0.48, RGBColor(71, 85, 105), thickness_pt=0.8)
    if filtered_meta:
        # First line authors, remaining venue/id
        _add_text(
            slide,
            0.85,
            5.00,
            w_in * 0.50,
            0.90,
            filtered_meta[0],
            font_name=body_font,
            size_pt=12.5,
            color=RGBColor(203, 213, 225),
            line_spacing=1.35,
        )
        if len(filtered_meta) > 1:
            _add_text(
                slide,
                0.85,
                5.95,
                w_in * 0.50,
                0.45,
                "   ·   ".join(filtered_meta[1:4]),
                font_name=body_font,
                size_pt=10.5,
                bold=True,
                color=RGBColor(245, 158, 118),
            )

    _add_text(
        slide,
        0.85,
        h_in - 0.52,
        5.0,
        0.24,
        "DECKLOOM  ·  HYBRID EDITORIAL EDITION",
        font_name=body_font,
        size_pt=8.0,
        bold=True,
        color=RGBColor(148, 163, 184),
    )


def _render_closing_qa(
    slide,
    card: SlideCard,
    deck_title: str,
    *,
    display_font: str,
    body_font: str,
    accent: RGBColor,
    bg_art_path: Optional[Path],
    w_in: float,
    h_in: float,
) -> None:
    obsidian = RGBColor(11, 18, 32)
    _set_bg(slide, obsidian)

    if bg_art_path and bg_art_path.exists():
        buf = _compose_hero_scrim_jpeg(bg_art_path, left_alpha=215, right_alpha=40, base_rgb=(11, 18, 32))
        slide.shapes.add_picture(buf, Inches(0), Inches(0), width=Inches(w_in), height=Inches(h_in))

    # Eyebrow + Display Title
    _add_rect(slide, 0.72, 0.58, 0.30, 0.045, fill=accent)
    _add_text(slide, 1.12, 0.49, 6.0, 0.24, "KEY TAKEAWAYS", font_name=body_font, size_pt=9.0, bold=True, color=RGBColor(245, 158, 118))
    _add_text(
        slide,
        0.72,
        0.82,
        w_in - 1.44,
        1.05,
        card.title or "Summary & Discussion",
        font_name=display_font,
        size_pt=29.0,
        bold=True,
        color=RGBColor(250, 248, 245),
        line_spacing=1.14,
    )
    _add_hairline(slide, 0.72, 2.02, w_in - 1.44, RGBColor(51, 65, 85), thickness_pt=0.8)

    # Filter out standalone arXiv ID duplicate line
    raw_bullets = _extract_bullets(card.content)
    bullets = [b for b in raw_bullets if b.lower().strip() != (deck_title or "").lower().strip() and not re.match(r"^arxiv:\d", b.lower())][:4]

    left_w = 7.70
    gap_y = 0.18
    avail_h = h_in - 2.38 - 0.80
    card_h = min(1.06, (avail_h - gap_y * max(0, len(bullets) - 1)) / max(1, len(bullets)))
    cy = 2.36
    for idx, b in enumerate(bullets, 1):
        _add_rect(slide, 0.72, cy, left_w, card_h, fill=RGBColor(21, 32, 51), line=RGBColor(45, 62, 90), line_pt=0.75, rounded=True, radius=0.06)
        _add_rect(slide, 0.72, cy + 0.18, 0.055, card_h - 0.36, fill=accent)
        _add_text(slide, 0.96, cy + 0.10, 0.60, 0.42, f"0{idx}", font_name=display_font, size_pt=19.0, bold=True, color=RGBColor(245, 158, 118))
        lead, body = _split_lead_body(b)
        _add_rich_lead_text(
            slide,
            1.60,
            cy + 0.12,
            left_w - 1.05,
            card_h - 0.24,
            lead,
            body,
            font_name=body_font,
            lead_size=13.5,
            body_size=12.8,
            lead_color=RGBColor(255, 255, 255),
            body_color=RGBColor(226, 232, 240),
            valign=MSO_ANCHOR.MIDDLE,
        )
        cy += card_h + gap_y

    # Right Q&A monolith
    _add_hairline(slide, 8.92, 2.36, 4.10, RGBColor(51, 65, 85), vertical=True, thickness_pt=0.8)
    qa_tb = slide.shapes.add_textbox(Inches(9.20), Inches(3.22), Inches(3.55), Inches(1.55))
    p = qa_tb.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    for ch, col in (("Q", RGBColor(250, 248, 245)), ("&", accent), ("A", RGBColor(250, 248, 245))):
        r = p.add_run()
        r.text = ch
        r.font.name = display_font
        r.font.size = Pt(82)
        r.font.bold = True
        r.font.color.rgb = col

    _add_rect(slide, 10.42, 4.78, 1.10, 0.04, fill=accent)
    _add_text(
        slide,
        9.20,
        4.98,
        3.55,
        0.70,
        f"Questions & Discussion\n{deck_title}",
        font_name=body_font,
        size_pt=11.0,
        color=RGBColor(148, 163, 184),
        align=PP_ALIGN.CENTER,
        line_spacing=1.38,
    )


def _render_split_figure(
    slide,
    card: SlideCard,
    fig_path: Path,
    body_top: float,
    *,
    fig_on_right: bool,
    display_font: str,
    body_font: str,
    ink: RGBColor,
    muted: RGBColor,
    accent: RGBColor,
    rule: RGBColor,
    w_in: float,
    h_in: float,
) -> None:
    avail_h = h_in - body_top - 0.78
    bullets = _extract_bullets(card.content)[:4]

    if fig_on_right:
        cards_x, cards_w = 0.72, 5.18
        frame_x, frame_w = 6.26, w_in - 6.26 - 0.72
    else:
        frame_x, frame_w = 0.72, 6.20
        cards_x, cards_w = 7.28, w_in - 7.28 - 0.72

    # Stacked elevated white insight cards
    gap_y = 0.18
    card_h = min(1.22, (avail_h - gap_y * max(0, len(bullets) - 1)) / max(1, len(bullets)))
    cy = body_top + 0.02
    for idx, b in enumerate(bullets, 1):
        _add_rect(slide, cards_x, cy, cards_w, card_h, fill=RGBColor(255, 255, 255), line=rule, line_pt=0.75, rounded=True, radius=0.05)
        _add_rect(slide, cards_x, cy + 0.18, 0.055, card_h - 0.36, fill=accent if idx == 1 else ink)
        _add_text(slide, cards_x + 0.22, cy + 0.12, 0.50, 0.34, f"0{idx}", font_name=display_font, size_pt=16.0, bold=True, color=accent if idx == 1 else RGBColor(148, 163, 184))
        lead, body = _split_lead_body(b)
        _add_rich_lead_text(
            slide,
            cards_x + 0.74,
            cy + 0.10,
            cards_w - 0.92,
            card_h - 0.20,
            lead,
            body,
            font_name=body_font,
            lead_size=12.8,
            body_size=12.0,
            lead_color=ink,
            body_color=RGBColor(51, 65, 85),
            valign=MSO_ANCHOR.MIDDLE,
        )
        cy += card_h + gap_y

    # Studio-framed untouched high-DPI paper figure with subtle offset backplate
    frame_h = avail_h - 0.06
    _add_rect(slide, frame_x + 0.07, body_top + 0.07, frame_w, frame_h, fill=RGBColor(226, 222, 214), rounded=True, radius=0.03)
    _add_rect(slide, frame_x, body_top, frame_w, frame_h, fill=RGBColor(255, 255, 255), line=rule, line_pt=0.85, rounded=True, radius=0.03)

    pad = 0.22
    iw, ih = _fit_image_box(fig_path, frame_w - pad * 2, frame_h - pad * 2 - 0.30)
    ix = frame_x + (frame_w - iw) / 2.0
    iy = body_top + 0.14 + (frame_h - 0.44 - ih) / 2.0
    slide.shapes.add_picture(str(fig_path), Inches(ix), Inches(iy), width=Inches(iw), height=Inches(ih))

    # Crisp caption strip inside bottom of studio frame
    _add_hairline(slide, frame_x + 0.20, body_top + frame_h - 0.36, frame_w - 0.40, rule, thickness_pt=0.6)
    _add_text(
        slide,
        frame_x + 0.20,
        body_top + frame_h - 0.28,
        frame_w - 0.40,
        0.22,
        "ORIGINAL FIGURE  ·  EXTRACTED UNMODIFIED FROM SOURCE PDF",
        font_name=body_font,
        size_pt=7.8,
        bold=True,
        color=muted,
        align=PP_ALIGN.CENTER,
    )


def _render_table_slide(
    slide,
    card: SlideCard,
    table_data: tuple[list[str], list[list[str]]],
    body_top: float,
    *,
    display_font: str,
    body_font: str,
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
    kpis = _extract_kpi_cards(bullets, table_data)
    table_top = body_top

    # Elevated Big-Number KPI Callout Strip (1 dark hero card + 2 crisp white cards)
    if kpis:
        gap = 0.26
        cw = (w_in - 1.44 - gap * (len(kpis) - 1)) / len(kpis)
        kpi_h = 1.48
        for i, (metric, label, sub) in enumerate(kpis):
            cx = 0.72 + i * (cw + gap)
            is_hero = i == 0
            bg_c = ink if is_hero else RGBColor(255, 255, 255)
            border_c = ink if is_hero else _rgb(rule_hex)
            val_c = RGBColor(245, 158, 118) if is_hero else (accent if i == 1 else ink)
            lbl_c = RGBColor(203, 213, 225) if is_hero else muted
            sub_c = RGBColor(148, 163, 184) if is_hero else RGBColor(71, 85, 105)

            _add_rect(slide, cx, body_top, cw, kpi_h, fill=bg_c, line=border_c, line_pt=0.8, rounded=True, radius=0.06)
            _add_rect(slide, cx, body_top, cw, 0.06, fill=accent if i < 2 else ink)
            _add_text(slide, cx + 0.24, body_top + 0.16, cw - 0.48, 0.24, label.upper(), font_name=body_font, size_pt=8.2, bold=True, color=lbl_c)
            m_fs = 30.0 if len(metric) <= 10 else 24.0
            _add_text(slide, cx + 0.24, body_top + 0.39, cw - 0.48, 0.56, metric, font_name=display_font, size_pt=m_fs, bold=True, color=val_c)
            _add_text(slide, cx + 0.24, body_top + 0.96, cw - 0.48, 0.42, sub, font_name=body_font, size_pt=9.6, color=sub_c, line_spacing=1.20)
        table_top = body_top + kpi_h + 0.28

    # Clean studio native `<a:tbl>` comparison table
    max_rows = min(len(rows), 7)
    n_rows = 1 + max_rows
    n_cols = len(headers)
    tbl_w = w_in - 1.44
    avail_h = h_in - table_top - 0.78
    tbl_h = min(avail_h, max(2.2, n_rows * 0.62))

    # Subtle outer card frame behind table
    _add_rect(slide, 0.72, table_top - 0.04, tbl_w, tbl_h + 0.08, fill=RGBColor(255, 255, 255), line=_rgb(rule_hex), line_pt=0.75)

    gf = slide.shapes.add_table(n_rows, n_cols, Inches(0.72), Inches(table_top), Inches(tbl_w), Inches(tbl_h))
    tbl = gf.table

    for ci, h_text in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = ink
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.18)
        cell.margin_right = Inches(0.12)
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = h_text
        r.font.name = body_font
        r.font.size = Pt(11.0)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)
        _set_cell_borders(cell, top_hex=None, bottom_hex=accent_hex, width_emu="25400")

    for ri in range(max_rows):
        row = rows[ri]
        is_winner = ri == 0 or any(kw in row[0].lower() for kw in ("self-attention", "transformer", "ours", "proposed", "deckloom"))
        # Restrict highlight so restricted self-attention isn't confused with full self-attention
        if "restricted" in row[0].lower():
            is_winner = False
        bg_col = RGBColor(252, 241, 235) if is_winner else (RGBColor(255, 255, 255) if ri % 2 == 0 else paper_alt)
        for ci in range(n_cols):
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg_col
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.18)
            cell.margin_right = Inches(0.12)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = row[ci]
            r.font.name = body_font
            r.font.size = Pt(11.5)
            r.font.bold = bool(ci == 0 or is_winner)
            r.font.color.rgb = accent if (is_winner and ci > 0) else ink
            _set_cell_borders(cell, top_hex=None, bottom_hex=rule_hex, width_emu="9525")


def _render_bullets_editorial(
    slide,
    card: SlideCard,
    body_top: float,
    *,
    display_font: str,
    body_font: str,
    ink: RGBColor,
    muted: RGBColor,
    accent: RGBColor,
    rule: RGBColor,
    w_in: float,
    h_in: float,
) -> None:
    bullets = _extract_bullets(card.content)[:6]
    avail_h = h_in - body_top - 0.78
    if not bullets:
        return

    if len(bullets) == 4:
        # Signature layout: 3 elevated white pillar cards + 1 full-width dark contrast takeaway banner
        top_bullets = bullets[:3]
        banner_bullet = bullets[3]
        gap_x = 0.28
        cw = (w_in - 1.44 - gap_x * 2) / 3.0
        card_h = avail_h - 1.48

        for idx, b in enumerate(top_bullets):
            cx = 0.72 + idx * (cw + gap_x)
            # Subtle offset backplate for depth
            _add_rect(slide, cx + 0.05, body_top + 0.06, cw, card_h, fill=RGBColor(230, 226, 219), rounded=True, radius=0.05)
            _add_rect(slide, cx, body_top, cw, card_h, fill=RGBColor(255, 255, 255), line=rule, line_pt=0.8, rounded=True, radius=0.05)
            _add_rect(slide, cx, body_top, cw, 0.07, fill=accent if idx == 0 else ink)
            _add_text(
                slide,
                cx + 0.28,
                body_top + 0.24,
                1.10,
                0.68,
                f"0{idx + 1}",
                font_name=display_font,
                size_pt=36.0,
                bold=True,
                color=RGBColor(234, 229, 222) if idx > 0 else RGBColor(246, 213, 199),
            )
            lead, body = _split_lead_body(b)
            _add_rich_lead_text(
                slide,
                cx + 0.28,
                body_top + 0.98,
                cw - 0.56,
                card_h - 1.24,
                lead,
                body,
                font_name=body_font,
                lead_size=14.0,
                body_size=13.0,
                lead_color=ink,
                body_color=RGBColor(51, 65, 85),
                line_spacing=1.32,
            )

        # Full-width Deep Obsidian contrast takeaway banner
        by = body_top + card_h + 0.28
        bh = 1.14
        _add_rect(slide, 0.72, by, w_in - 1.44, bh, fill=ink, rounded=True, radius=0.06)
        _add_rect(slide, 0.72, by, 0.10, bh, fill=accent)
        _add_text(slide, 1.04, by + 0.18, 2.20, 0.24, "DESIGN TARGET", font_name=body_font, size_pt=8.8, bold=True, color=RGBColor(245, 158, 118))
        lead, body = _split_lead_body(banner_bullet)
        _add_text(
            slide,
            1.04,
            by + 0.42,
            w_in - 2.15,
            0.56,
            f"{lead}: {body}" if lead else body,
            font_name=display_font,
            size_pt=16.5,
            color=RGBColor(250, 248, 245),
            line_spacing=1.22,
            valign=MSO_ANCHOR.MIDDLE,
        )
        return

    # General 1-3 or 5-6 card grid
    cols = len(bullets) if len(bullets) <= 3 else (3 if len(bullets) == 6 else 2)
    rows_n = (len(bullets) + cols - 1) // cols
    gap_x, gap_y = 0.26, 0.24
    cw = (w_in - 1.44 - gap_x * (cols - 1)) / cols
    ch = (avail_h - gap_y * (rows_n - 1)) / rows_n
    for idx, b in enumerate(bullets):
        r, c = divmod(idx, cols)
        cx = 0.72 + c * (cw + gap_x)
        cy = body_top + r * (ch + gap_y)
        _add_rect(slide, cx, cy, cw, ch, fill=RGBColor(255, 255, 255), line=rule, line_pt=0.8, rounded=True, radius=0.05)
        _add_rect(slide, cx, cy, cw, 0.06, fill=accent if idx == 0 else ink)
        _add_text(slide, cx + 0.24, cy + 0.18, 0.80, 0.50, f"0{idx + 1}", font_name=display_font, size_pt=26.0, bold=True, color=accent if idx == 0 else RGBColor(203, 213, 225))
        lead, body = _split_lead_body(b)
        _add_rich_lead_text(
            slide,
            cx + 0.24,
            cy + 0.74,
            cw - 0.48,
            ch - 0.92,
            lead,
            body,
            font_name=body_font,
            lead_size=13.5,
            body_size=12.6,
            lead_color=ink,
            body_color=muted,
            line_spacing=1.28,
        )


# ---------------------------------------------------------------------------
# Public Entry Point
# ---------------------------------------------------------------------------

def export_native_editorial_pptx(
    pages: Sequence[SlideCard],
    output_path: Path,
    *,
    deck_title: str = "DeckLoom Presentation",
    palette: Optional[ColorPalette] = None,
    font_name: str = "Helvetica Neue",
    display_font: str = "Georgia",
    aspect_ratio: str = "16:9",
    cover_bg_path: Optional[Path] = None,
    closing_bg_path: Optional[Path] = None,
) -> Path:
    """Export a Hybrid Hero-Art + Elevated Native Swiss Editorial PowerPoint deck."""
    pal = palette or ColorPalette(main="#0F172A", secondary="#F6F4EF", accent="#C2410C")
    bg = _rgb(pal.secondary, (246, 244, 239))
    ink = _rgb(pal.main, (15, 23, 42))
    accent = _rgb(pal.accent, (194, 65, 12))
    muted = RGBColor(71, 85, 105)
    rule_hex = "#DBD6CC"
    rule = _rgb(rule_hex)
    paper_alt = RGBColor(242, 239, 233)

    w_in, h_in = (13.333, 7.5) if aspect_ratio != "4:3" else (10.0, 7.5)
    prs = Presentation()
    prs.slide_width = Inches(w_in)
    prs.slide_height = Inches(h_in)
    prs.core_properties.author = "DeckLoom"
    prs.core_properties.title = deck_title
    blank = prs.slide_layouts[6]

    total = len(pages)
    fig_counter = 0
    for idx, card in enumerate(pages, 1):
        slide = prs.slides.add_slide(blank)
        _set_bg(slide, bg)

        role = card.page_role or ("封面页" if idx == 1 else ("结束页" if idx == total else "正文页"))
        valid_figs = [Path(p) for p in (card.asset_paths or []) if p and Path(p).exists()]
        table_data = _parse_markdown_table(card.content)

        if role == "封面页" or idx == 1:
            _render_cover(
                slide,
                card,
                deck_title,
                display_font=display_font,
                body_font=font_name,
                accent=accent,
                bg_art_path=cover_bg_path,
                w_in=w_in,
                h_in=h_in,
            )
        elif role == "结束页" or idx == total:
            _render_closing_qa(
                slide,
                card,
                deck_title,
                display_font=display_font,
                body_font=font_name,
                accent=accent,
                bg_art_path=closing_bg_path or cover_bg_path,
                w_in=w_in,
                h_in=h_in,
            )
            _draw_footer(slide, deck_title, idx, total, body_font=font_name, muted=muted, rule=rule, w_in=w_in, h_in=h_in, dark=True)
        elif valid_figs:
            fig_counter += 1
            kicker = f"Architecture & Mechanism  ·  0{idx - 1}" if fig_counter == 1 else f"Core Method  ·  0{idx - 1}"
            body_top = _draw_header(slide, kicker, card.title, display_font=display_font, body_font=font_name, ink=ink, accent=accent, rule=rule, w_in=w_in)
            _render_split_figure(
                slide,
                card,
                valid_figs[0],
                body_top,
                fig_on_right=(fig_counter % 2 == 1),
                display_font=display_font,
                body_font=font_name,
                ink=ink,
                muted=muted,
                accent=accent,
                rule=rule,
                w_in=w_in,
                h_in=h_in,
            )
            _draw_footer(slide, deck_title, idx, total, body_font=font_name, muted=muted, rule=rule, w_in=w_in, h_in=h_in)
        elif table_data:
            body_top = _draw_header(slide, "Quantitative Results", card.title, display_font=display_font, body_font=font_name, ink=ink, accent=accent, rule=rule, w_in=w_in)
            _render_table_slide(
                slide,
                card,
                table_data,
                body_top,
                display_font=display_font,
                body_font=font_name,
                ink=ink,
                muted=muted,
                accent=accent,
                accent_hex=pal.accent,
                rule_hex=rule_hex,
                paper_alt=paper_alt,
                w_in=w_in,
                h_in=h_in,
            )
            _draw_footer(slide, deck_title, idx, total, body_font=font_name, muted=muted, rule=rule, w_in=w_in, h_in=h_in)
        else:
            body_top = _draw_header(slide, f"Motivation  ·  0{idx - 1}" if idx == 2 else f"Section 0{idx - 1}", card.title, display_font=display_font, body_font=font_name, ink=ink, accent=accent, rule=rule, w_in=w_in)
            _render_bullets_editorial(
                slide,
                card,
                body_top,
                display_font=display_font,
                body_font=font_name,
                ink=ink,
                muted=muted,
                accent=accent,
                rule=rule,
                w_in=w_in,
                h_in=h_in,
            )
            _draw_footer(slide, deck_title, idx, total, body_font=font_name, muted=muted, rule=rule, w_in=w_in, h_in=h_in)

        notes_text = (card.speaker_notes or "").strip()
        if notes_text:
            notes_slide = slide.notes_slide
            notes_slide.notes_text_frame.text = notes_text

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    return output_path
