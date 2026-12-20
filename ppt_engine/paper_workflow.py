"""Research Paper (PDF / ArXiv) -> Editable Defense Deck pipeline for DeckLoom.

Extracts structured paper text, authentic figures/charts (via PyMuPDF embedded image
inspection + caption-anchored high-DPI crops), and compiles a structured academic
presentation with speaker notes and real figure bindings.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

import fitz  # PyMuPDF
import httpx
from pydantic import BaseModel, Field

from .schemas import ConcreteRenderMode, PageRole

logger = logging.getLogger(__name__)

TalkFormat = Literal["conference_oral", "group_meeting", "lightning_pitch"]

_ARXIV_ID_RE = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf)/)?(?P<id>(?:\d{4}\.\d{4,5}|[a-z\-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?)(?:\.pdf)?",
    re.IGNORECASE,
)
_CAPTION_RE = re.compile(
    r"^\s*(?:Figure|Fig\.?)\s*(\d+[a-z]?)\s*[:.\-–—]\s*(.+)",
    re.IGNORECASE | re.DOTALL,
)

TALK_FORMAT_SPECS: dict[TalkFormat, dict[str, str]] = {
    "conference_oral": {
        "label": "Conference Oral (10–15 min)",
        "structure": (
            "1. Title & Authors (Cover)\n"
            "2. Motivation & Problem Gap (why existing approaches fail)\n"
            "3. Key Insight & Core Contributions (3 crisp takeaways)\n"
            "4. Method / Architecture Overview (bind primary architecture figure if available)\n"
            "5. Core Technical Mechanism / Formulation (intuitive explanation, avoid walls of math)\n"
            "6. Experimental Setup & Benchmarks\n"
            "7. Main Quantitative Results (use exact Markdown table with bold SOTA numbers)\n"
            "8. Ablation Study & Qualitative Analysis (bind secondary result figure if available)\n"
            "9. Limitations & Broader Impact\n"
            "10. Summary, Takeaways & Q&A (Closing)"
        ),
    },
    "group_meeting": {
        "label": "Lab Seminar / Reading Group",
        "structure": (
            "1. Paper Title, Venue & Authors (Cover)\n"
            "2. Problem Context & Prior Work Limitations\n"
            "3. Core Idea & Architecture (bind architecture figure)\n"
            "4. Implementation Details & Key Equations\n"
            "5. Main Benchmark Table & Gain Breakdown\n"
            "6. Ablations, Failure Cases & Critical Discussion\n"
            "7. Relevance to Our Research & Takeaways (Closing)"
        ),
    },
    "lightning_pitch": {
        "label": "Spotlight / Lightning Talk (3 min)",
        "structure": (
            "1. Title & Hook (Cover)\n"
            "2. The Bottleneck in One Slide\n"
            "3. Our Approach (bind hero architecture figure)\n"
            "4. Headline Numbers & Benchmark Table\n"
            "5. Headline Numbers & Key Takeaways (Closing — show paper arXiv ID as clean text; NEVER draw placeholder QR code boxes)"
        ),
    },
}


@dataclass
class ExtractedPaperFigure:
    fig_id: str
    label: str
    caption: str
    page_num: int
    image_path: Path
    width: int
    height: int


@dataclass
class ParsedPaper:
    title: str
    full_text: str
    page_count: int
    figures: list[ExtractedPaperFigure] = field(default_factory=list)


class PaperSlidePlanSchema(BaseModel):
    title: str = Field(description="Action-oriented slide headline (conclusion-first)")
    page_role: PageRole = Field(default="正文页", description="封面页 | 目录页 | 章节过渡页 | 正文页 | 结束页")
    content: str = Field(
        description="Clean on-screen slide copy: crisp bullets or exact Markdown comparison table from the paper (zero fabricated numbers)"
    )
    speaker_notes: str = Field(
        default="",
        description="Natural spoken English oral-defense script for this slide (70-120 words) with clear transition cues",
    )
    figure_ids: list[str] = Field(
        default_factory=list,
        description="List of extracted paper figure IDs (e.g. ['fig_1']) that belong on this slide; empty if none",
    )
    custom_prompt: str = Field(
        default="",
        description="Visual composition & layout guidance (never specify colors)",
    )
    recommended_mode: ConcreteRenderMode = Field(
        default="raster_editable",
        description="vector_svg (pure benchmark table/list) | hybrid_layered (diagram + cards) | raster_editable (cover or slide embedding real paper figure)",
    )


class PaperDeckPlanSchema(BaseModel):
    paper_title: str = Field(default="", description="Clean title of the research paper")
    slides: list[PaperSlidePlanSchema] = Field(default_factory=list)


def parse_arxiv_id(raw: str) -> Optional[str]:
    """Extract a canonical ArXiv paper ID from a URL or bare ID string."""
    s = (raw or "").strip()
    if not s:
        return None
    m = _ARXIV_ID_RE.search(s)
    return m.group("id") if m else None


def fetch_arxiv_pdf(arxiv_input: str, *, max_bytes: int = 45 * 1024 * 1024) -> tuple[str, bytes]:
    """Download an ArXiv paper PDF strictly from https://arxiv.org/pdf/{id}.pdf."""
    arxiv_id = parse_arxiv_id(arxiv_input)
    if not arxiv_id:
        raise ValueError("Invalid ArXiv URL or ID (example: 1706.03762 or https://arxiv.org/abs/1706.03762).")
    pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    try:
        with httpx.Client(timeout=35.0, follow_redirects=True, headers={"User-Agent": "DeckLoom/0.5 (Open-Source Academic Slides)"}) as client:
            resp = client.get(pdf_url)
    except httpx.HTTPError as exc:
        raise ValueError(f"Failed to download ArXiv PDF ({arxiv_id}): {exc}") from exc

    if resp.status_code != 200:
        raise ValueError(f"ArXiv returned HTTP {resp.status_code} for {arxiv_id}.")
    raw = resp.content
    if len(raw) > max_bytes:
        raise ValueError("ArXiv PDF exceeds the 45 MB limit.")
    if not raw.startswith(b"%PDF"):
        raise ValueError(f"ArXiv did not return a valid PDF for {arxiv_id}.")
    return arxiv_id, raw


def _guess_paper_title(doc: fitz.Document) -> str:
    meta_title = (doc.metadata or {}).get("title") or ""
    if meta_title.strip() and len(meta_title.strip()) >= 8 and not meta_title.lower().startswith(("untitled", "microsoft word", "arxiv")):
        return meta_title.strip()[:160]
    if len(doc) == 0:
        return "Research Paper Presentation"
    # Heuristic: largest font span on page 1 top half
    page = doc[0]
    best_size = 0.0
    best_lines: list[str] = []
    try:
        d = page.get_text("dict")
        for blk in d.get("blocks", []):
            if blk.get("type") != 0:
                continue
            bbox = blk.get("bbox", [0, 0, 0, 0])
            if bbox[1] > page.rect.height * 0.45:
                continue
            for ln in blk.get("lines", []):
                spans = ln.get("spans", [])
                if not spans:
                    continue
                max_sz = max(float(sp.get("size", 0)) for sp in spans)
                txt = "".join(sp.get("text", "") for sp in spans).strip()
                if not txt or len(txt) < 4:
                    continue
                if max_sz > best_size + 0.5:
                    best_size = max_sz
                    best_lines = [txt]
                elif abs(max_sz - best_size) <= 0.5:
                    best_lines.append(txt)
    except Exception:
        pass
    joined = " ".join(best_lines).strip()
    return joined[:160] if len(joined) >= 6 else "Research Paper Presentation"


def extract_paper_content_and_figures(
    pdf_bytes: bytes,
    output_dir: Path,
    *,
    max_figures: int = 6,
    max_text_chars: int = 24000,
) -> ParsedPaper:
    """Parse an academic PDF into clean reading-order text and high-DPI cropped figure PNGs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        title = _guess_paper_title(doc)
        page_count = len(doc)

        # 1. Extract reading-order text across pages (stop before lengthy References/Appendix noise if huge)
        text_chunks: list[str] = []
        total_chars = 0
        for p_idx in range(page_count):
            page = doc[p_idx]
            txt = (page.get_text("text", sort=True) or "").strip()
            if not txt:
                continue
            # Trim after References section if already past page 3
            if p_idx >= 3:
                ref_m = re.search(r"(?m)^\s*(?:References|REFERENCES|Bibliography)\s*$", txt)
                if ref_m:
                    txt = txt[: ref_m.start()].strip()
                    if txt:
                        text_chunks.append(f"--- Page {p_idx + 1} ---\n{txt}")
                    break
            block = f"--- Page {p_idx + 1} ---\n{txt}"
            if total_chars + len(block) > max_text_chars:
                remain = max(0, max_text_chars - total_chars)
                if remain > 300:
                    text_chunks.append(block[:remain])
                break
            text_chunks.append(block)
            total_chars += len(block)

        # 2. Extract authentic figures using caption-anchored high-DPI crops (captures vector diagrams too!)
        figures: list[ExtractedPaperFigure] = []
        seen_fig_nums: set[str] = set()

        for p_idx in range(min(page_count, 16)):
            if len(figures) >= max_figures:
                break
            page = doc[p_idx]
            pw, ph = page.rect.width, page.rect.height
            blocks = page.get_text("blocks") or []
            # Sort top-to-bottom
            blocks_sorted = sorted(blocks, key=lambda b: (b[1], b[0]))
            page_images = page.get_images(full=True)
            img_rects: list[fitz.Rect] = []
            for img_info in page_images:
                xref = img_info[0]
                try:
                    for r in page.get_image_rects(xref):
                        if r.width >= pw * 0.16 and r.height >= ph * 0.08:
                            img_rects.append(r)
                except Exception:
                    continue

            for b_idx, blk in enumerate(blocks_sorted):
                if len(figures) >= max_figures:
                    break
                if len(blk) < 5 or blk[6] != 0:
                    continue
                cap_text = " ".join(str(blk[4]).split())
                m = _CAPTION_RE.match(cap_text)
                if not m:
                    continue
                fig_num = m.group(1)
                if fig_num in seen_fig_nums:
                    continue
                cap_rect = fitz.Rect(blk[0], blk[1], blk[2], blk[3])

                # Strategy A: find embedded image(s) immediately above this caption
                above_imgs = [
                    r
                    for r in img_rects
                    if r.y1 <= cap_rect.y0 + 18 and (cap_rect.y0 - r.y1) <= ph * 0.35
                ]
                crop_rect: Optional[fitz.Rect] = None
                if above_imgs:
                    union = fitz.Rect(above_imgs[0])
                    for r in above_imgs[1:]:
                        union.include_rect(r)
                    crop_rect = fitz.Rect(
                        max(0.0, union.x0 - 12),
                        max(0.0, union.y0 - 24),
                        min(pw, union.x1 + 12),
                        min(ph, union.y1 + 8),
                    )
                else:
                    # Strategy B: vector figure above caption (between previous text block and caption)
                    col_left = 0.0 if cap_rect.x0 < pw * 0.45 else pw * 0.48
                    col_right = pw if cap_rect.x1 > pw * 0.55 else pw * 0.52
                    prev_y1 = ph * 0.05
                    for prev in blocks_sorted[:b_idx]:
                        pr = fitz.Rect(prev[0], prev[1], prev[2], prev[3])
                        if pr.y1 <= cap_rect.y0 - 4 and pr.x1 > col_left + 15 and pr.x0 < col_right - 15:
                            # Skip tiny axis labels inside vector figures (< 35 chars)
                            prev_txt = " ".join(str(prev[4]).split())
                            if len(prev_txt) >= 45:
                                prev_y1 = max(prev_y1, pr.y1)
                    fig_h = cap_rect.y0 - prev_y1
                    if fig_h >= ph * 0.11:
                        crop_rect = fitz.Rect(
                            max(0.0, col_left + 8),
                            max(0.0, prev_y1 - 2),
                            min(pw, col_right - 8),
                            max(prev_y1 + 20, cap_rect.y0 - 4),
                        )

                if crop_rect is None or crop_rect.width < pw * 0.18 or crop_rect.height < ph * 0.09:
                    continue

                seen_fig_nums.add(fig_num)
                fig_id = f"fig_{fig_num}"
                out_file = output_dir / f"paper_{fig_id}_p{p_idx + 1}.png"
                pix = page.get_pixmap(clip=crop_rect, dpi=200)
                pix.save(str(out_file))
                figures.append(
                    ExtractedPaperFigure(
                        fig_id=fig_id,
                        label=f"Figure {fig_num}",
                        caption=cap_text[:280],
                        page_num=p_idx + 1,
                        image_path=out_file,
                        width=pix.width,
                        height=pix.height,
                    )
                )

        # Fallback: if no captions matched (e.g., figure-only PDF), harvest largest embedded images
        if not figures:
            fig_idx = 0
            for p_idx in range(min(page_count, 10)):
                if fig_idx >= max_figures:
                    break
                page = doc[p_idx]
                pw, ph = page.rect.width, page.rect.height
                for img_info in page.get_images(full=True):
                    if fig_idx >= max_figures:
                        break
                    xref = img_info[0]
                    try:
                        rects = [r for r in page.get_image_rects(xref) if r.width >= pw * 0.25 and r.height >= ph * 0.14]
                        if not rects:
                            continue
                        r = rects[0]
                        fig_idx += 1
                        fig_id = f"fig_{fig_idx}"
                        out_file = output_dir / f"paper_{fig_id}_p{p_idx + 1}.png"
                        pix = page.get_pixmap(clip=r, dpi=200)
                        pix.save(str(out_file))
                        figures.append(
                            ExtractedPaperFigure(
                                fig_id=fig_id,
                                label=f"Figure {fig_idx}",
                                caption=f"Extracted figure from page {p_idx + 1}",
                                page_num=p_idx + 1,
                                image_path=out_file,
                                width=pix.width,
                                height=pix.height,
                            )
                        )
                    except Exception:
                        continue

        return ParsedPaper(
            title=title,
            full_text="\n\n".join(text_chunks),
            page_count=page_count,
            figures=figures,
        )
    finally:
        doc.close()


def build_paper_defense_prompt(
    parsed: ParsedPaper,
    *,
    talk_format: TalkFormat = "conference_oral",
    page_count: int = 10,
    language: str = "en",
) -> str:
    """Build the structured prompt that transforms a parsed academic paper into a defense deck plan."""
    spec = TALK_FORMAT_SPECS.get(talk_format, TALK_FORMAT_SPECS["conference_oral"])
    fig_catalog = (
        "\n".join(
            f"- `{f.fig_id}` ({f.label}, Page {f.page_num}): {f.caption}"
            for f in parsed.figures
        )
        if parsed.figures
        else "(No figures extracted; design clean conceptual diagrams/tables strictly from paper text.)"
    )
    out_lang = "English" if language == "en" else "Chinese (keep technical terms, metrics, and paper title in English)"

    return f"""You are a senior NeurIPS / ICML / CVPR oral-presentation coach and scientific deck architect.
Transform the academic paper below into a crisp, authoritative **{spec['label']}** slide deck of EXACTLY {page_count} slides.
Output ALL slide copy and speaker notes in **{out_lang}**.

[TARGET NARRATIVE ARC]
{spec['structure']}

[AUTHENTIC EXTRACTED PAPER FIGURES — BIND BY `figure_ids`]
{fig_catalog}

[STRICT ACADEMIC INTEGRITY & DESIGN RULES]
1. **ZERO FABRICATED NUMBERS**: Every benchmark metric, dataset name, model size, latency, p-value, and ablation result MUST come verbatim from the paper text below. Never invent numbers.
2. **ACTION TITLES**: Every content slide title must state the scientific conclusion (e.g., "Sparse Attention Cuts Memory by 62% with Zero Perplexity Loss"), NOT generic labels like "Experiments" or "Method".
3. **USE REAL PAPER FIGURES**: Attach relevant `figure_ids` (e.g., `["fig_1"]`) to the slides that explain that figure (at most 1–2 figures per slide). On slides with a bound figure, keep text concise (3–4 short bullets) so the authentic figure dominates visual focus.
4. **BENCHMARK TABLES**: Put the paper's main quantitative comparison into a clean Markdown table (4–5 columns max, bold the proposed method's best metrics).
5. **ORAL SPEAKER NOTES**: Write natural, engaging spoken `speaker_notes` (70–120 words per slide) that explain the intuition, point the audience to the figure/table, and transition smoothly to the next slide.
6. **PAGE ROLES**: Slide 1 must be `封面页` (paper title, authors, venue/year); last slide must be `结束页` (key takeaways + Q&A); middle slides `正文页`.
7. **NO META PREFIXES, NO COLOR NAMES, NO DUMMY PLACEHOLDERS**: Never write "Main Title:" in content, never mention color names in `custom_prompt`, NEVER include placeholder "QR code" boxes or "Insert Image Here" frames, and NEVER add decorative taglines/slogans not present in the paper.
8. **MATH FORMATTING**: Write subscripts/superscripts with clean Unicode characters (`O(n² · d)`, `O(logₖ(n))`, `dₘ`, `xᵢ`) instead of HTML/SVG `<sub>` or `<tspan baseline-shift="sub">` tags.

[PAPER TITLE]
{parsed.title}

[EXTRACTED PAPER TEXT]
{parsed.full_text}

Output strictly matching the JSON schema."""
