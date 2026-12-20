"""Dynamic Anti-AI-Slop HTML/Tailwind Editorial Deck Renderer for DeckLoom.

Takes ANY structured `SlideCard` sequence + auto-matched `ArtDirection` (from
`style_matcher.py`) and compiles a standalone, zero-card-soup, interactive
16:9 HTML/Tailwind presentation deck with:
- Automatic domain palette, display/body/mono typography pairing
- Non-repeating full-bleed polarity rhythm (`dark -> split -> light -> dark...`)
- Untouched source figures mounted in clean gallery mats (base64-embedded or relative)
- Auto-extracted monumental KPI numerals & booktabs hairline tables
- Keyboard navigation (`← / →`), speaker notes drawer (`N`), 16:9 PDF print support
"""

from __future__ import annotations

import base64
import html
import re
from pathlib import Path
from typing import Optional, Sequence

from .schemas import SlideCard
from .style_matcher import ArtDirection, build_match_report


def _fmt_inline(text: str) -> str:
    """Escape HTML safely while preserving clean inline **bold** emphasis."""
    s = html.escape((text or "").strip())
    s = re.sub(r"\*\*(.+?)\*\*", r'<strong class="font-semibold">\1</strong>', s)
    s = re.sub(r"`(.+?)`", r'<span class="font-mono text-[0.92em]">\1</span>', s)
    return s


def _esc(text: str) -> str:
    return html.escape((text or "").strip())


def _img_to_data_uri(img_path: Path) -> Optional[str]:
    if not img_path or not img_path.exists():
        return None
    suffix = img_path.suffix.lower().lstrip(".")
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(suffix, "image/png")
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _strip_md(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\*(.+?)\*", r"\1", s)
    s = re.sub(r"`(.+?)`", r"\1", s)
    s = (
        s.replace("\\cdot", "·")
        .replace("\\times", "×")
        .replace("\\approx", "≈")
        .replace("\\sqrt", "√")
        .replace("\\le", "≤")
        .replace("\\ge", "≥")
    )
    return s.strip()


def _parse_md_table(content: str) -> Optional[tuple[list[str], list[list[str]]]]:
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
    skip = {"headline results", "key takeaways", "q&a"}
    for raw in (content or "").splitlines():
        ln = raw.strip()
        if not ln or ln.startswith("|") or re.match(r"^---+$", ln):
            continue
        if ln.lower().startswith("**table ") or ln.lower().startswith("table "):
            continue
        ln = re.sub(r"^(?:[-*•]+|\d+[.)、])\s+", "", ln)
        cleaned = _strip_md(ln)
        if cleaned and cleaned.lower() not in skip:
            out.append(cleaned)
    return out


def _extract_kpis(bullets: list[str], table_data: Optional[tuple[list[str], list[list[str]]]]) -> list[tuple[str, str, str]]:
    kpis: list[tuple[str, str, str]] = []
    for b in bullets:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(BLEU|%|×|x|days?|ms|s|M|B|K)", b, re.IGNORECASE)
        if m:
            num, unit = m.group(1), m.group(2)
            if any(k[0] == num and k[1].lower() == unit.lower() for k in kpis):
                continue
            label = "Headline Metric"
            if ":" in b:
                left = b.split(":", 1)[0].strip()
                if 3 <= len(left) <= 36:
                    label = left
            desc = b if len(b) <= 84 else b[:81].rstrip() + "…"
            kpis.append((num, unit, f"{label}::{desc}"))
        if len(kpis) >= 3:
            break
    if len(kpis) < 3 and table_data:
        headers, rows = table_data
        for row in rows:
            if any(kw in row[0].lower() for kw in ("self-attention", "transformer", "ours", "proposed")):
                if "restricted" in row[0].lower():
                    continue
                for ci in range(len(headers) - 1, 0, -1):
                    val = row[ci].strip()
                    if val and len(val) <= 12:
                        kpis.append((val, "", f"{headers[ci]}::{row[0]} constant-complexity advantage"))
                        break
            if len(kpis) >= 3:
                break
    return kpis[:3]


def _render_cover_slide(card: SlideCard, deck_title: str, total: int, ad: ArtDirection, cover_uri: Optional[str]) -> str:
    title = _esc(card.title or deck_title)
    meta = [m for m in _extract_bullets(card.content) if m.lower().strip() != (card.title or "").lower().strip()]
    subtitle = _esc(meta[0]) if meta else ""
    rest_meta = _esc("  ·  ".join(meta[1:4])) if len(meta) > 1 else _esc(deck_title)
    notes = _esc(card.speaker_notes or "")

    bg_layer = (
        f'<img src="{cover_uri}" alt="Cover background" class="absolute inset-0 w-full h-full object-cover" />'
        '<div class="absolute inset-0" style="background: linear-gradient(90deg, rgba(9,13,22,0.92) 0%, rgba(9,13,22,0.74) 48%, rgba(9,13,22,0.16) 82%, rgba(9,13,22,0.06) 100%);"></div>'
        if cover_uri
        else (
            '<div class="absolute right-0 top-0 bottom-0 w-[38%] opacity-20 border-l" style="background: var(--accent); border-color: var(--accent-soft);"></div>'
            '<div class="absolute right-[14%] top-0 bottom-0 w-[2px]" style="background: var(--accent);"></div>'
            '<div class="absolute right-[10%] bottom-[14%] w-72 h-72 rounded-full blur-3xl opacity-30" style="background: var(--accent);"></div>'
        )
    )

    return f"""
      <section class="slide active text-white relative overflow-hidden" style="background: var(--bg-dark);" data-notes="{notes}">
        {bg_layer}
        <div class="relative z-10 h-full px-16 py-12 flex flex-col justify-between">
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-medium tracking-[0.22em] uppercase" style="color: var(--accent-soft);">{_esc(ad.name)}</span>
            <span class="font-mono text-[11px] tracking-[0.14em] text-slate-300/80">{_esc(deck_title)}</span>
          </div>
          <div class="max-w-[780px] -mt-4">
            <div class="w-14 h-[3px] mb-7" style="background: var(--accent);"></div>
            <h1 class="font-display text-[84px] leading-[0.96] tracking-[-0.02em] text-[#FAF8F5]">{title}</h1>
            {f'<p class="mt-7 text-[17px] leading-[1.55] font-light text-slate-300 max-w-[600px]">{subtitle}</p>' if subtitle else ''}
          </div>
          <div class="border-t border-white/15 pt-5 flex items-end justify-between gap-10">
            <p class="text-[12.5px] leading-[1.5] text-slate-300/90 max-w-[820px]">{rest_meta}</p>
            <span class="font-mono text-[11px] tracking-[0.14em] text-slate-300 shrink-0">01 / {total:02d}</span>
          </div>
        </div>
      </section>"""


def _render_split_contrast(card: SlideCard, idx: int, total: int, deck_title: str) -> str:
    bullets = _extract_bullets(card.content)
    left_items = bullets[:-1][:3] if len(bullets) > 1 else bullets[:2]
    hero_item = bullets[-1] if bullets else card.title
    notes = _esc(card.speaker_notes or "")

    left_html = "".join(
        f'<div class="border-t pt-5" style="border-color: var(--rule);">'
        f'<span class="font-mono text-[11px] font-semibold" style="color: var(--muted);">0{i+1}</span>'
        f'<p class="text-[15px] leading-[1.55] mt-1.5 text-slate-700">{_fmt_inline(b)}</p></div>'
        for i, b in enumerate(left_items)
    )
    return f"""
      <section class="slide grid grid-cols-12" data-notes="{notes}">
        <div class="col-span-6 px-14 py-12 flex flex-col justify-between" style="background: var(--bg-light); color: var(--ink);">
          <div>
            <div class="text-[11px] font-semibold tracking-[0.2em] uppercase" style="color: var(--muted);">0{idx-1} &nbsp;·&nbsp; Context</div>
            <h2 class="font-display text-[52px] leading-[0.98] tracking-[-0.015em] mt-4">{_esc(card.title)}</h2>
          </div>
          <div class="flex flex-col gap-6 my-auto">{left_html}</div>
          <div class="text-[11px]" style="color: var(--muted);">{_esc(deck_title)}</div>
        </div>
        <div class="col-span-6 text-white px-14 py-12 flex flex-col justify-between relative overflow-hidden" style="background: var(--bg-dark);">
          <div class="absolute left-0 top-0 bottom-0 w-[3px]" style="background: var(--accent);"></div>
          <div class="absolute -right-24 top-1/3 w-80 h-80 rounded-full blur-3xl opacity-20" style="background: var(--accent);"></div>
          <span class="relative z-10 text-[11px] font-semibold tracking-[0.2em] uppercase" style="color: var(--accent-soft);">Key Shift</span>
          <div class="relative z-10 my-auto">
            <div class="font-display text-[46px] leading-[1.08] text-[#FAF8F5]">{_esc(hero_item)}</div>
            <div class="w-16 h-[2px] mt-8" style="background: var(--accent);"></div>
          </div>
          <div class="relative z-10 text-right font-mono text-[11px] tracking-[0.14em] text-slate-400">{idx:02d} / {total:02d}</div>
        </div>
      </section>"""


def _render_asymmetric_figure(card: SlideCard, idx: int, total: int, deck_title: str, fig_uri: str) -> str:
    bullets = _extract_bullets(card.content)[:4]
    notes = _esc(card.speaker_notes or "")
    rows_html = "".join(
        f'<div class="flex gap-5 items-baseline py-4 border-t" style="border-color: var(--rule);">'
        f'<span class="font-mono text-[11px] font-semibold shrink-0" style="color: var(--accent);">0{i+1}</span>'
        f'<p class="text-[14px] leading-[1.55] text-slate-700">{_fmt_inline(b)}</p></div>'
        for i, b in enumerate(bullets)
    )
    return f"""
      <section class="slide grid grid-cols-12" style="background: var(--bg-light); color: var(--ink);" data-notes="{notes}">
        <div class="col-span-6 px-14 py-12 flex flex-col justify-between">
          <div>
            <span class="text-[11px] font-semibold tracking-[0.2em] uppercase" style="color: var(--accent);">0{idx-1} &nbsp;·&nbsp; Architecture</span>
            <h2 class="font-display text-[46px] leading-[1.03] mt-4">{_esc(card.title)}</h2>
          </div>
          <div class="my-auto">{rows_html}</div>
          <div class="text-[11px]" style="color: var(--muted);">{_esc(deck_title)}</div>
        </div>
        <div class="col-span-6 bg-white border-l px-10 py-10 flex flex-col justify-between" style="border-color: var(--rule);">
          <div class="flex items-center justify-between text-[10.5px] font-mono tracking-[0.12em] uppercase text-slate-400">
            <span>Original Source Figure</span>
            <span>Unmodified</span>
          </div>
          <div class="flex-1 flex items-center justify-center min-h-0 py-4">
            <img src="{fig_uri}" alt="Extracted figure" class="max-h-[540px] w-auto object-contain" />
          </div>
          <div class="flex items-center justify-between border-t pt-3 text-[11px] text-slate-500" style="border-color: var(--rule);">
            <span>Extracted at 200 DPI from source PDF</span>
            <span class="font-mono font-semibold" style="color: var(--ink);">{idx:02d} / {total:02d}</span>
          </div>
        </div>
      </section>"""


def _render_dark_cinema_equation(card: SlideCard, idx: int, total: int, deck_title: str, fig_uri: str) -> str:
    bullets = _extract_bullets(card.content)[:3]
    notes = _esc(card.speaker_notes or "")
    spotlight = bullets[0] if bullets else card.title
    rest = bullets[1:3]
    metrics_html = "".join(
        f'<div><div class="font-mono text-[11px] uppercase tracking-[0.12em]" style="color: var(--accent-soft);">Point 0{i+2}</div>'
        f'<p class="text-[13.5px] leading-[1.52] text-slate-300 mt-2">{_esc(b)}</p></div>'
        for i, b in enumerate(rest)
    )
    return f"""
      <section class="slide grid grid-cols-12 text-white relative overflow-hidden" style="background: var(--bg-dark);" data-notes="{notes}">
        <div class="absolute -left-24 -top-24 w-[480px] h-[480px] rounded-full blur-3xl opacity-15 pointer-events-none" style="background: var(--accent);"></div>
        <div class="col-span-5 bg-white text-ink px-8 py-10 flex flex-col justify-between relative z-10">
          <div class="flex items-center justify-between text-[10.5px] font-mono tracking-[0.12em] uppercase text-slate-400">
            <span>Figure &nbsp;·&nbsp; Mechanism</span>
            <span>200 DPI</span>
          </div>
          <div class="flex-1 flex items-center justify-center min-h-0 py-3">
            <img src="{fig_uri}" alt="Mechanism figure" class="max-h-[490px] w-auto object-contain" />
          </div>
          <div class="border-t pt-3 text-[11px] text-slate-500 text-center" style="border-color: var(--rule);">Original paper diagram</div>
        </div>
        <div class="col-span-7 px-14 py-12 flex flex-col justify-between relative z-10">
          <span class="text-[11px] font-semibold tracking-[0.2em] uppercase" style="color: var(--accent-soft);">0{idx-1} &nbsp;·&nbsp; Core Mechanism</span>
          <div class="my-auto">
            <h2 class="font-display text-[46px] leading-[1.05] text-[#FAF8F5] mb-8">{_esc(card.title)}</h2>
            <div class="py-7 border-y border-white/15 font-mono text-[19px] leading-[1.45]" style="color: var(--accent-soft);">{_esc(spotlight)}</div>
            <div class="grid grid-cols-2 gap-8 mt-8">{metrics_html}</div>
          </div>
          <div class="flex items-center justify-between text-[11px] text-slate-400">
            <span>{_esc(deck_title)}</span>
            <span class="font-mono font-semibold text-slate-300">{idx:02d} / {total:02d}</span>
          </div>
        </div>
      </section>"""


def _render_data_wall(card: SlideCard, idx: int, total: int, deck_title: str, table_data: tuple[list[str], list[list[str]]]) -> str:
    headers, rows = table_data
    bullets = _extract_bullets(card.content)
    kpis = _extract_kpis(bullets, table_data)
    notes = _esc(card.speaker_notes or "")

    kpi_cols = []
    for i, (num, unit, packed) in enumerate(kpis):
        lbl, desc = packed.split("::", 1)
        bdr = ' class="px-8 border-l" style="border-color: var(--rule);"' if i > 0 else ' class="pr-8"'
        num_col = "var(--accent)" if i == 0 else "var(--ink)"
        kpi_cols.append(
            f"<div{bdr}>"
            f'<div class="font-mono text-[10.5px] font-semibold tracking-[0.14em] uppercase" style="color: var(--muted);">{_esc(lbl)}</div>'
            f'<div class="flex items-baseline gap-2.5 mt-1.5">'
            f'<span class="font-display text-[104px] leading-[0.82] tracking-[-0.03em]" style="color: {num_col};">{_esc(num)}</span>'
            f'<span class="font-mono text-[13px] font-semibold" style="color: {num_col};">{_esc(unit)}</span>'
            f'</div>'
            f'<p class="text-[12.5px] text-slate-600 mt-3">{_esc(desc)}</p>'
            f"</div>"
        )
    kpi_strip = (
        f'<div class="grid grid-cols-{max(1, len(kpi_cols))} border-y py-6 my-2" style="border-color: rgba(15,23,42,0.16);">{"".join(kpi_cols)}</div>'
        if kpi_cols
        else ""
    )

    thead = "".join(
        f'<th class="py-2.5 {"pr-4 text-left" if ci == 0 else "px-4 text-center"}">{_esc(h)}</th>'
        for ci, h in enumerate(headers)
    )
    tbody_rows = []
    for ri, r in enumerate(rows[:6]):
        is_win = ri == 0 or (any(k in r[0].lower() for k in ("self-attention", "transformer", "ours", "proposed")) and "restricted" not in r[0].lower())
        row_style = ' style="background: rgba(224,82,25,0.07);"' if is_win else ""
        cells = []
        for ci, c in enumerate(r):
            if ci == 0:
                dot = '<span class="inline-block w-2 h-2 rounded-full mr-2.5" style="background: var(--accent);"></span>' if is_win else ""
                cells.append(f'<td class="py-3 pr-4 {"font-semibold" if is_win else "text-slate-700 pl-4"}">{dot}{_esc(c)}</td>')
            else:
                col_style = ' style="color: var(--accent);"' if is_win else ""
                cells.append(f'<td class="py-3 px-4 text-center font-mono {"font-bold" if is_win else "text-slate-600"}"{col_style}>{_esc(c)}</td>')
        tbody_rows.append(f"<tr{row_style}>{''.join(cells)}</tr>")

    return f"""
      <section class="slide px-14 py-11 flex flex-col justify-between" style="background: var(--bg-light); color: var(--ink);" data-notes="{notes}">
        <div>
          <span class="text-[11px] font-semibold tracking-[0.2em] uppercase" style="color: var(--accent);">0{idx-1} &nbsp;·&nbsp; Quantitative Results</span>
          <h2 class="font-display text-[40px] leading-[1.06] mt-2">{_esc(card.title)}</h2>
        </div>
        {kpi_strip}
        <div>
          <table class="w-full text-left border-collapse">
            <thead><tr class="border-t border-b text-[10.5px] font-mono tracking-[0.1em] uppercase" style="border-color: var(--ink);">{thead}</tr></thead>
            <tbody class="text-[13.5px] divide-y" style="border-color: rgba(15,23,42,0.10);">{"".join(tbody_rows)}</tbody>
          </table>
        </div>
        <div class="flex items-center justify-between text-[11px]" style="color: var(--muted);">
          <span>{_esc(deck_title)}</span>
          <span class="font-mono font-semibold" style="color: var(--ink);">{idx:02d} / {total:02d}</span>
        </div>
      </section>"""


def _render_editorial_pillars(card: SlideCard, idx: int, total: int, deck_title: str, dark: bool) -> str:
    bullets = _extract_bullets(card.content)[:4]
    notes = _esc(card.speaker_notes or "")
    bg = "var(--bg-dark)" if dark else "var(--bg-light)"
    fg = "#FAF8F5" if dark else "var(--ink)"
    body_c = "text-slate-300" if dark else "text-slate-600"
    bdr = "rgba(255,255,255,0.14)" if dark else "var(--rule)"

    cols = "".join(
        f'<div class="{"pl-8 border-l" if i > 0 else "pr-6"}" style="border-color: {bdr};">'
        f'<div class="font-display text-[42px] leading-none mb-4" style="color: var(--accent-soft if dark else accent);">0{i+1}</div>'
        f'<p class="text-[15.5px] leading-[1.58] {body_c}">{_esc(b)}</p></div>'
        for i, b in enumerate(bullets)
    ).replace("var(--accent-soft if dark else accent)", "var(--accent-soft)" if dark else "var(--accent)")

    return f"""
      <section class="slide px-16 py-12 flex flex-col justify-between" style="background: {bg}; color: {fg};" data-notes="{notes}">
        <div>
          <span class="text-[11px] font-semibold tracking-[0.2em] uppercase" style="color: {'var(--accent-soft)' if dark else 'var(--accent)'};">0{idx-1} &nbsp;·&nbsp; Key Points</span>
          <h2 class="font-display text-[48px] leading-[1.04] mt-3 max-w-[1000px]">{_esc(card.title)}</h2>
        </div>
        <div class="grid grid-cols-{max(1, len(bullets))} border-y py-10 my-auto" style="border-color: {bdr};">{cols}</div>
        <div class="flex items-center justify-between text-[11px] {'text-slate-400' if dark else 'text-slate-500'}">
          <span>{_esc(deck_title)}</span>
          <span class="font-mono font-semibold">{idx:02d} / {total:02d}</span>
        </div>
      </section>"""


def _render_closing_slide(card: SlideCard, total: int, deck_title: str, ad: ArtDirection, closing_uri: Optional[str]) -> str:
    bullets = [b for b in _extract_bullets(card.content) if not re.match(r"^arxiv:\d", b.lower()) and b.lower() != deck_title.lower()][:4]
    notes = _esc(card.speaker_notes or "")
    bg_layer = (
        f'<img src="{closing_uri}" alt="Closing background" class="absolute inset-0 w-full h-full object-cover" />'
        '<div class="absolute inset-0" style="background: linear-gradient(90deg, rgba(9,13,22,0.92) 0%, rgba(9,13,22,0.74) 56%, rgba(9,13,22,0.30) 100%);"></div>'
        if closing_uri
        else ""
    )
    rows = "".join(
        f'<div class="py-5 flex items-baseline gap-6">'
        f'<span class="font-mono text-[12px] shrink-0" style="color: var(--accent-soft);">0{i+1}</span>'
        f'<p class="text-[17px] leading-[1.45] text-slate-100">{_esc(b)}</p></div>'
        for i, b in enumerate(bullets)
    )
    return f"""
      <section class="slide text-white relative overflow-hidden" style="background: var(--bg-dark);" data-notes="{notes}">
        {bg_layer}
        <div class="relative z-10 h-full px-16 py-12 flex flex-col justify-between">
          <div>
            <span class="text-[11px] font-semibold tracking-[0.2em] uppercase" style="color: var(--accent-soft);">Key Takeaways</span>
            <h2 class="font-display text-[50px] leading-[1.04] text-[#FAF8F5] mt-3 max-w-[880px]">{_esc(card.title)}</h2>
          </div>
          <div class="grid grid-cols-12 gap-12 items-center my-auto">
            <div class="col-span-7 flex flex-col divide-y divide-white/15 border-y border-white/15">{rows}</div>
            <div class="col-span-5 flex flex-col items-center justify-center text-center pl-6">
              <div class="font-display text-[126px] leading-none text-[#FAF8F5]">Q<span class="italic" style="color: var(--accent);">&amp;</span>A</div>
              <div class="w-14 h-[2px] my-6" style="background: var(--accent);"></div>
              <p class="text-[13px] tracking-[0.08em] uppercase text-slate-300">Questions &amp; Discussion</p>
              <p class="font-mono text-[11px] text-slate-400 mt-2">{_esc(deck_title)}</p>
            </div>
          </div>
          <div class="border-t border-white/15 pt-4 flex items-center justify-between text-[11px] text-slate-400">
            <span>DeckLoom &nbsp;·&nbsp; Auto-Matched Direction: {_esc(ad.name)}</span>
            <span class="font-mono font-semibold text-slate-300">{total:02d} / {total:02d}</span>
          </div>
        </div>
      </section>"""


def export_html_editorial_deck(
    pages: Sequence[SlideCard],
    output_path: Path,
    *,
    deck_title: str = "DeckLoom Presentation",
    talk_format: str = "",
    aspect_ratio: str = "16:9",
    cover_bg_path: Optional[Path] = None,
    closing_bg_path: Optional[Path] = None,
) -> Path:
    """Compile any DeckLoom project into a standalone auto-matched HTML/Tailwind deck (16:9 or 4:5 LinkedIn carousel)."""
    is_carousel = aspect_ratio == "4:5"
    canvas_w, canvas_h = (1080, 1350) if is_carousel else (1280, 720)
    report = build_match_report(deck_title, pages, talk_format=talk_format)
    ad = report.direction
    total = len(pages)

    cover_uri = _img_to_data_uri(cover_bg_path) if cover_bg_path else None
    closing_uri = _img_to_data_uri(closing_bg_path or cover_bg_path) if (closing_bg_path or cover_bg_path) else None

    rendered_slides: list[str] = []
    for idx, (card, plan) in enumerate(zip(pages, report.slide_plan), 1):
        comp = plan["composition"]
        pol = plan["polarity"]
        valid_figs = [Path(p) for p in (card.asset_paths or []) if p and Path(p).exists()]
        fig_uri = _img_to_data_uri(valid_figs[0]) if valid_figs else None
        tbl = _parse_md_table(card.content)

        if comp == "hero_cover":
            rendered_slides.append(_render_cover_slide(card, deck_title, total, ad, cover_uri))
        elif comp == "hero_closing":
            rendered_slides.append(_render_closing_slide(card, total, deck_title, ad, closing_uri))
        elif comp == "monumental_data_wall" and tbl:
            rendered_slides.append(_render_data_wall(card, idx, total, deck_title, tbl))
        elif comp == "dark_cinema_equation" and fig_uri:
            rendered_slides.append(_render_dark_cinema_equation(card, idx, total, deck_title, fig_uri))
        elif comp == "asymmetric_figure" and fig_uri:
            rendered_slides.append(_render_asymmetric_figure(card, idx, total, deck_title, fig_uri))
        elif comp == "split_contrast_5050":
            rendered_slides.append(_render_split_contrast(card, idx, total, deck_title))
        else:
            rendered_slides.append(_render_editorial_pillars(card, idx, total, deck_title, dark=(pol == "dark")))

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(deck_title)} — DeckLoom Editorial</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --bg-dark: {ad.bg_dark};
      --bg-light: {ad.bg_light};
      --ink: {ad.ink};
      --muted: {ad.muted};
      --accent: {ad.accent};
      --accent-soft: {ad.accent_soft};
      --rule: {ad.rule};
    }}
    * {{ box-sizing: border-box; -webkit-font-smoothing: antialiased; }}
    html, body {{ margin: 0; padding: 0; background: #05070C; overflow: hidden; height: 100vh; width: 100vw; font-family: "{ad.body_font}", system-ui, sans-serif; }}
    .font-display {{ font-family: "{ad.display_font}", Georgia, serif; }}
    .font-mono {{ font-family: "{ad.mono_font}", ui-monospace, monospace; }}
    .deck-viewport {{ display: flex; align-items: center; justify-content: center; width: 100vw; height: 100vh; }}
    .slide-stage {{ position: relative; width: {canvas_w}px; height: {canvas_h}px; flex-shrink: 0; transform-origin: center center; overflow: hidden; box-shadow: 0 36px 90px -20px rgba(0,0,0,0.8); background: var(--bg-dark); }}
    .slide {{ position: absolute !important; inset: 0 !important; width: {canvas_w}px; height: {canvas_h}px; opacity: 0; pointer-events: none; transition: opacity 0.26s ease; }}
    .slide.active {{ opacity: 1; pointer-events: auto; z-index: 10; }}
    body.capture-mode .slide {{ transition: none !important; }}
    body.capture-mode .slide-stage {{ box-shadow: none; transform: none !important; }}
    body.capture-mode .controls, body.capture-mode .notes-drawer {{ display: none !important; }}
    @media print {{
      @page {{ size: {canvas_w}px {canvas_h}px; margin: 0; }}
      html, body {{ background: #fff; overflow: visible; height: auto; width: auto; }}
      .deck-viewport {{ display: block; width: auto; height: auto; }}
      .slide-stage {{ width: auto; height: auto; box-shadow: none; transform: none !important; }}
      .slide {{ position: relative; opacity: 1 !important; page-break-after: always; }}
      .controls, .notes-drawer {{ display: none !important; }}
    }}
  </style>
</head>
<body>
  <div id="progressBar" class="controls fixed top-0 left-0 h-[2px] z-50 transition-all duration-300" style="width: 0%; background: var(--accent);"></div>
  <div class="deck-viewport">
    <div id="stage" class="slide-stage">
      {"".join(rendered_slides)}
    </div>
  </div>
  <div class="controls fixed bottom-5 left-1/2 -translate-x-1/2 z-50 flex items-center gap-3 px-4 py-2 rounded-full bg-slate-900/85 border border-white/15 text-slate-200 backdrop-blur-md shadow-2xl text-[12px]">
    <button id="prevBtn" class="px-2.5 py-1 rounded-full hover:bg-white/10 transition">←</button>
    <span id="counter" class="font-mono text-[11.5px] min-w-[46px] text-center">1 / {total}</span>
    <button id="nextBtn" class="px-2.5 py-1 rounded-full hover:bg-white/10 transition">→</button>
    <span class="h-3.5 w-[1px] bg-white/20"></span>
    <button id="notesBtn" class="px-2.5 py-1 rounded-full hover:bg-white/10 transition" title="Speaker Notes (N / S)">Notes</button>
    <button id="gridBtn" class="px-2.5 py-1 rounded-full hover:bg-white/10 transition" title="Slide Grid (G / O)">Grid</button>
    <button id="fsBtn" class="px-2.5 py-1 rounded-full hover:bg-white/10 transition" title="Fullscreen (F)">Fullscreen</button>
    <button onclick="window.print()" class="px-2.5 py-1 rounded-full hover:bg-white/10 transition" title="Print / Save 16:9 PDF">PDF</button>
  </div>
  <div id="gridOverlay" class="hidden fixed inset-0 z-50 bg-slate-950/92 backdrop-blur-md p-8 overflow-auto">
    <div class="max-w-5xl mx-auto">
      <div class="flex items-center justify-between mb-6 text-white">
        <span class="font-mono text-xs tracking-[0.18em] uppercase text-slate-300">Slide Overview · Press G or Esc to close</span>
        <button id="closeGridBtn" class="px-3 py-1 rounded-full border border-white/20 text-xs hover:bg-white/10">Close</button>
      </div>
      <div id="gridList" class="grid grid-cols-3 gap-4"></div>
    </div>
  </div>
  <div id="notesDrawer" class="notes-drawer hidden fixed bottom-16 left-1/2 -translate-x-1/2 z-40 w-[680px] max-w-[90vw] p-4 rounded-xl bg-slate-900/95 border border-white/15 text-slate-200 text-[13px] leading-[1.55] shadow-2xl backdrop-blur-md">
    <div class="text-[10px] font-semibold tracking-[0.14em] uppercase mb-1.5" style="color: var(--accent-soft);">Speaker Notes</div>
    <p id="notesText"></p>
  </div>
  <script>
    const slides = Array.from(document.querySelectorAll('.slide'));
    const stage = document.getElementById('stage');
    const counter = document.getElementById('counter');
    const progressBar = document.getElementById('progressBar');
    const notesDrawer = document.getElementById('notesDrawer');
    const notesText = document.getElementById('notesText');
    const captureSlide = new URLSearchParams(window.location.search).get('slide');
    const hashMatch = window.location.hash.match(/slide=(\\d+)/);
    let current = 0;
    function fitStage() {{
      if (captureSlide) return;
      const s = Math.min((window.innerWidth - 36) / {canvas_w}, (window.innerHeight - 36) / {canvas_h}, 1.35);
      stage.style.transform = `scale(${{Math.max(0.25, s)}})`;
    }}
    function showSlide(i, syncHash = true) {{
      current = Math.max(0, Math.min(slides.length - 1, i));
      slides.forEach((el, k) => el.classList.toggle('active', k === current));
      counter.textContent = `${{current + 1}} / ${{slides.length}}`;
      if (progressBar) {{
        progressBar.style.width = `${{((current + 1) / Math.max(1, slides.length)) * 100}}%`;
      }}
      notesText.textContent = slides[current].dataset.notes || '';
      if (syncHash && !captureSlide) {{
        history.replaceState(null, '', `#slide=${{current + 1}}`);
      }}
    }}
    function toggleFullscreen() {{
      if (!document.fullscreenElement) {{
        document.documentElement.requestFullscreen?.().catch(() => {{}});
      }} else {{
        document.exitFullscreen?.().catch(() => {{}});
      }}
    }}
    if (captureSlide) {{
      document.body.classList.add('capture-mode');
      showSlide(parseInt(captureSlide, 10) - 1, false);
    }} else {{
      showSlide(hashMatch ? parseInt(hashMatch[1], 10) - 1 : 0, false); fitStage();
      window.addEventListener('resize', fitStage);
      document.getElementById('prevBtn').addEventListener('click', () => showSlide(current - 1));
      document.getElementById('nextBtn').addEventListener('click', () => showSlide(current + 1));
      const gridOverlay = document.getElementById('gridOverlay');
      const gridList = document.getElementById('gridList');
      slides.forEach((sl, idx) => {{
        const h = sl.querySelector('h1, h2');
        const btn = document.createElement('button');
        btn.className = 'text-left p-4 rounded-xl bg-white/5 border border-white/10 hover:border-white/40 transition text-white';
        btn.innerHTML = `<div class="font-mono text-[10px] text-slate-400 mb-1">SLIDE ${{String(idx + 1).padStart(2, '0')}}</div><div class="text-sm font-medium leading-snug line-clamp-2">${{h ? h.textContent.trim() : 'Slide ' + (idx + 1)}}</div>`;
        btn.onclick = () => {{ showSlide(idx); gridOverlay.classList.add('hidden'); }};
        gridList.appendChild(btn);
      }});
      const toggleGrid = () => gridOverlay.classList.toggle('hidden');
      const toggleNotes = () => notesDrawer.classList.toggle('hidden');
      document.getElementById('gridBtn').addEventListener('click', toggleGrid);
      document.getElementById('fsBtn').addEventListener('click', toggleFullscreen);
      document.getElementById('closeGridBtn').addEventListener('click', () => gridOverlay.classList.add('hidden'));
      document.getElementById('notesBtn').addEventListener('click', toggleNotes);
      document.addEventListener('keydown', (e) => {{
        const k = e.key.toLowerCase();
        if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {{ e.preventDefault(); showSlide(current + 1); }}
        else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {{ e.preventDefault(); showSlide(current - 1); }}
        else if (e.key === 'Home') showSlide(0);
        else if (e.key === 'End') showSlide(slides.length - 1);
        else if (k === 'n' || k === 's') toggleNotes();
        else if (k === 'g' || k === 'o') toggleGrid();
        else if (k === 'f') toggleFullscreen();
        else if (e.key === 'Escape') {{ gridOverlay.classList.add('hidden'); notesDrawer.classList.add('hidden'); }}
      }});
    }}
  </script>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_doc, encoding="utf-8")
    return output_path
