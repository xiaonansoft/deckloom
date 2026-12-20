"""Autonomous Art-Direction & Anti-Repetition Layout Matcher for DeckLoom.

Instead of forcing every presentation into one generic template (e.g. "beige
background + rounded white cards"), this engine inspects the deck's topic,
audience, math/data density, and per-slide content signals to automatically select:
1. A cohesive **Art Direction** (palette, polarity rhythm, typography pairing).
2. A **Non-Repeating Composition Sequence** so consecutive slides vary in density,
   scale, visual weight, and dark/light polarity.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal, Sequence

from .schemas import SlideCard


ArtDirectionId = Literal[
    "keynote_obsidian",
    "nature_editorial",
    "swiss_cobalt",
    "kinetic_studio",
]

CompositionId = Literal[
    "hero_cover",
    "split_contrast_5050",
    "asymmetric_figure",
    "dark_cinema_equation",
    "monumental_data_wall",
    "editorial_pillars",
    "hero_closing",
]


@dataclass(frozen=True)
class ArtDirection:
    id: ArtDirectionId
    name: str
    tagline: str
    domain_keywords: tuple[str, ...]
    bg_dark: str
    bg_light: str
    ink: str
    muted: str
    accent: str
    accent_soft: str
    rule: str
    display_font: str
    body_font: str
    mono_font: str
    hero_art_style: str


ART_DIRECTIONS: dict[ArtDirectionId, ArtDirection] = {
    "keynote_obsidian": ArtDirection(
        id="keynote_obsidian",
        name="Keynote Obsidian × Terracotta",
        tagline="Cinema-grade dark/light alternation for AI, ML & systems talks",
        domain_keywords=(
            "transformer", "attention", "neural", "llm", "diffusion", "model",
            "deep learning", "benchmark", "gpu", "algorithm", "architecture",
            "robotics", "reinforcement", "inference", "training", "token",
            "ai", "machine learning", "computer vision", "nlp", "bleu", "arxiv",
            "技术分享", "架构", "算法", "大模型", "人工智能", "深度学习", "神经网络",
            "工程", "性能优化", "系统设计", "开源", "后端", "前端", "微调", "推理", "论文",
        ),
        bg_dark="#090D16",
        bg_light="#F4F2EC",
        ink="#0D111A",
        muted="#5A6475",
        accent="#E05219",
        accent_soft="#F7A078",
        rule="#D8D3C8",
        display_font="Instrument Serif",
        body_font="Inter",
        mono_font="JetBrains Mono",
        hero_art_style=(
            "Deep obsidian midnight navy studio canvas, translucent architectural "
            "glass prisms with warm terracotta and cool ice-blue rim light beams, "
            "minimal calm left negative space, strictly zero text."
        ),
    ),
    "nature_editorial": ArtDirection(
        id="nature_editorial",
        name="Editorial Ivory × Botanical Forest",
        tagline="High-craft magazine spread for biology, medicine, climate & science",
        domain_keywords=(
            "clinical", "protein", "gene", "cell", "patient", "biology", "medicine",
            "climate", "ecology", "molecule", "drug", "rna", "dna", "biomed",
            "sustainability", "carbon", "vaccine", "neuroscience", "imaging",
            "论文答辩", "临床", "实验", "生物", "医学", "基因", "细胞", "药物",
            "环境", "气候", "研究", "课题", "开题", "毕业设计", "答辩",
        ),
        bg_dark="#0E1F1A",
        bg_light="#FAF8F3",
        ink="#13221D",
        muted="#54665F",
        accent="#1E6B52",
        accent_soft="#7BC4AA",
        rule="#DDD8CE",
        display_font="Instrument Serif",
        body_font="Inter",
        mono_font="JetBrains Mono",
        hero_art_style=(
            "Deep botanical forest studio canvas, delicate translucent organic glass "
            "forms catching soft emerald and warm ivory rim light, quiet calm negative "
            "space for serif typography, strictly zero text."
        ),
    ),
    "swiss_cobalt": ArtDirection(
        id="swiss_cobalt",
        name="Swiss Concrete × Electric Cobalt",
        tagline="Razor-sharp grid & monumental metrics for finance, strategy & board decks",
        domain_keywords=(
            "revenue", "ebitda", "margin", "quarter", "q1", "q2", "q3", "q4",
            "forecast", "market", "arr", "saas", "board", "financial", "growth",
            "strategy", "valuation", "kpi", "budget", "enterprise", "roi",
            "工作汇报", "汇报", "复盘", "季度", "年度", "月报", "周报", "述职",
            "营收", "增长", "指标", "预算", "财报", "战略", "运营", "成本", "业绩",
        ),
        bg_dark="#0B132B",
        bg_light="#F2F3F5",
        ink="#0E131F",
        muted="#596275",
        accent="#1D4ED8",
        accent_soft="#7AA2F7",
        rule="#D2D6DC",
        display_font="Inter",
        body_font="Inter",
        mono_font="JetBrains Mono",
        hero_art_style=(
            "Precision brutalist architectural dark slate canvas, crisp geometric brushed "
            "aluminum planes lit by a single electric cobalt blue edge beam, calm open "
            "negative space, strictly zero text."
        ),
    ),
    "kinetic_studio": ArtDirection(
        id="kinetic_studio",
        name="Kinetic Studio × Vermilion",
        tagline="Bold full-bleed color statements for launches, keynotes & pitch decks",
        domain_keywords=(
            "launch", "product", "brand", "seed", "series a", "pitch", "startup",
            "vision", "future", "design", "creative", "campaign", "story", "demo",
            "方案提案", "方案", "提案", "客户", "合作", "发布", "路演", "产品规划",
            "品牌", "营销", "创意", "商业计划", "项目计划", "报价", "竞标",
        ),
        bg_dark="#111111",
        bg_light="#FBFBF9",
        ink="#111111",
        muted="#5E5E5E",
        accent="#E11D48",
        accent_soft="#FB7185",
        rule="#E0E0DC",
        display_font="Instrument Serif",
        body_font="Inter",
        mono_font="JetBrains Mono",
        hero_art_style=(
            "Gallery-grade minimalist matte obsidian canvas, sculpted glossy liquid glass "
            "ribbon illuminated with subtle vermilion rim glow, dramatic negative space, "
            "strictly zero text."
        ),
    ),
}


@dataclass
class MatchReport:
    direction: ArtDirection
    scores: dict[str, int] = field(default_factory=dict)
    rationale: str = ""
    slide_plan: list[dict[str, str]] = field(default_factory=list)


def _match_kw(kw: str, corpus: str) -> bool:
    if any("\u4e00" <= ch <= "\u9fff" for ch in kw):
        return kw in corpus
    return bool(re.search(rf"\b{re.escape(kw)}\b", corpus))


def match_art_direction(
    title: str,
    text_sample: str,
    *,
    talk_format: str = "",
) -> tuple[ArtDirection, dict[str, int], str]:
    """Automatically score and pick the strongest art direction for this deck."""
    corpus = f"{title} {text_sample} {talk_format}".lower()
    scores: dict[str, int] = {}
    hits: dict[str, list[str]] = {}
    for did, ad in ART_DIRECTIONS.items():
        matched = [kw for kw in ad.domain_keywords if _match_kw(kw, corpus)]
        scores[did] = len(matched)
        hits[did] = matched[:5]

    best_id: ArtDirectionId = max(scores, key=lambda k: scores[k])  # type: ignore[assignment]
    if scores[best_id] == 0:
        best_id = "kinetic_studio" if "pitch" in talk_format.lower() else "swiss_cobalt"
        rationale = f"No strong domain keyword match; defaulted to {ART_DIRECTIONS[best_id].name}."
    else:
        kw_str = ", ".join(hits[best_id])
        rationale = f"Detected [{kw_str}] → matched {ART_DIRECTIONS[best_id].name}."
    return ART_DIRECTIONS[best_id], scores, rationale


def _has_markdown_table(content: str) -> bool:
    lines = [ln.strip() for ln in (content or "").splitlines()]
    return sum(1 for ln in lines if ln.startswith("|") and ln.endswith("|")) >= 3


def _has_equation(content: str) -> bool:
    return bool(re.search(r"(softmax|attention\(|\\frac|\\sqrt|√d|QK|f\(h|∑|∇|arg\s*max|log\s*p)", content or "", re.IGNORECASE))


def _is_contrast_slide(title: str, content: str) -> bool:
    corpus = f"{title} {content}".lower()
    return any(kw in corpus for kw in ("sequential", "blocks", "versus", "vs.", "limitation", "problem", "bottleneck", "prior", "traditional", "baseline", "challenge"))


def assign_slide_compositions(pages: Sequence[SlideCard]) -> list[dict[str, str]]:
    """Assign varied, non-repeating full-bleed compositions with deliberate dark/light polarity."""
    total = len(pages)
    plan: list[dict[str, str]] = []
    prev_comp: str = ""
    prev_polarity: str = ""

    for idx, card in enumerate(pages, 1):
        role = card.page_role or ("封面页" if idx == 1 else ("结束页" if idx == total else "正文页"))
        has_fig = bool(card.asset_paths)
        has_tbl = _has_markdown_table(card.content)
        has_eq = _has_equation(card.content)

        if role == "封面页" or idx == 1:
            comp: CompositionId = "hero_cover"
            polarity = "dark"
            reason = "Cover opens with full-bleed hero art & monumental typography."
        elif role == "结束页" or idx == total:
            comp = "hero_closing"
            polarity = "dark"
            reason = "Closing bookends cover with dark hero art & Q&A monolith."
        elif has_tbl:
            comp = "monumental_data_wall"
            polarity = "light"
            reason = "Quantitative table detected → giant edge-to-edge KPI numerals + hairline table."
        elif has_fig and (has_eq or prev_polarity == "light"):
            comp = "dark_cinema_equation"
            polarity = "dark"
            reason = "Core figure + formula detected (breaking light streak) → dark cinema spotlight."
        elif has_fig:
            comp = "asymmetric_figure"
            polarity = "light"
            reason = "Original figure detected → unboxed asymmetric magazine spread."
        elif _is_contrast_slide(card.title, card.content) and prev_comp != "split_contrast_5050":
            comp = "split_contrast_5050"
            polarity = "split"
            reason = "Problem/motivation contrast detected → full-bleed 50/50 light-vs-dark split."
        else:
            comp = "editorial_pillars"
            polarity = "dark" if prev_polarity == "light" else "light"
            reason = "Structured prose → unboxed typographic pillar layout with polarity flip."

        prev_comp = comp
        prev_polarity = polarity
        plan.append({
            "slide": str(idx),
            "title": card.title,
            "composition": comp,
            "polarity": polarity,
            "reason": reason,
        })
    return plan


def build_match_report(
    deck_title: str,
    pages: Sequence[SlideCard],
    *,
    talk_format: str = "",
) -> MatchReport:
    """Run full deck-level + slide-level auto style & composition matching."""
    sample = " ".join(f"{p.title} {p.content[:300]}" for p in pages)
    direction, scores, rationale = match_art_direction(deck_title, sample, talk_format=talk_format)
    slide_plan = assign_slide_compositions(pages)
    return MatchReport(direction=direction, scores=scores, rationale=rationale, slide_plan=slide_plan)
