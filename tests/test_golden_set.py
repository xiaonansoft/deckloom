"""Deterministic Golden Set regression tests for art direction & skill fusion.

Covers all 4 DeckLoom art directions, fallback routing, anti-repetition polarity
rhythm, and fused prompt contracts — zero API keys or network calls required.
"""

from __future__ import annotations

import pytest

from ppt_engine.schemas import SlideCard
from ppt_engine.skill_prompts import (
    ALWAYS_INCLUDE_SKILL,
    DIRECTION_TO_SKILL,
    build_fused_deck_prompt,
    list_installed_skills,
)
from ppt_engine.style_matcher import assign_slide_compositions, build_match_report


GOLDEN_DECKS = [
    (
        "Attention Is All You Need",
        "Transformer architecture with multi-head self-attention for neural machine translation on GPU benchmarks.",
        "",
        "keynote_obsidian",
        "academic-paper-defense",
    ),
    (
        "CRISPR-Cas9 Clinical Trial Readout",
        "Phase 3 gene editing clinical study evaluating protein folding and patient survival outcomes in biomed imaging.",
        "",
        "nature_editorial",
        "academic-paper-defense",
    ),
    (
        "Q4 2026 Board Review",
        "Enterprise SaaS ARR growth, gross margin, EBITDA forecast, and FY2027 budget strategy KPIs.",
        "",
        "swiss_cobalt",
        "consulting-pyramid-deck",
    ),
    (
        "Series A Product Launch Pitch",
        "Our startup vision and creative brand story for the future of product design and live demo launch.",
        "pitch",
        "kinetic_studio",
        "yc-keynote-pitch",
    ),
]


@pytest.mark.parametrize(
    ("title", "context", "talk_format", "expected_dir", "expected_skill"),
    GOLDEN_DECKS,
)
def test_golden_art_direction_and_skill_fusion(
    title: str,
    context: str,
    talk_format: str,
    expected_dir: str,
    expected_skill: str,
) -> None:
    fused = build_fused_deck_prompt(
        title,
        context,
        talk_format=talk_format,
        max_body_words=35,
    )
    assert fused["art_direction_id"] == expected_dir
    assert fused["domain_skill"] == expected_skill
    assert fused["visual_skill"] == ALWAYS_INCLUDE_SKILL

    prompt = fused["system_prompt"]
    assert expected_dir in prompt
    assert "maximum 35 body words" in prompt
    assert f"# ACTIVE SKILL: {expected_skill}" in prompt
    assert f"# ACTIVE SKILL: {ALWAYS_INCLUDE_SKILL}" in prompt
    assert "\n---\nname:" not in prompt


def test_unmatched_deck_fallback_routing() -> None:
    plain = build_match_report("Weekend Notes", [SlideCard(title="Intro", content="Hello world.")])
    assert plain.direction.id == "swiss_cobalt"
    assert "No strong domain keyword match" in plain.rationale

    pitch = build_match_report(
        "Weekend Notes",
        [SlideCard(title="Intro", content="Hello world.")],
        talk_format="investor pitch",
    )
    assert pitch.direction.id == "kinetic_studio"


def test_golden_polarity_rhythm_no_triple_repeat() -> None:
    pages = [
        SlideCard(title="Attention Is All You Need", content="arXiv:1706.03762", page_role="封面页"),
        SlideCard(title="Sequential RNN Bottleneck", content="Traditional recurrent models block parallelization."),
        SlideCard(title="Transformer Architecture", content="Encoder-decoder stack.", asset_paths=["fig1.png"]),
        SlideCard(title="Scaled Dot-Product Attention", content="Attention(Q,K,V) = softmax(QK^T / √d_k) V", asset_paths=["fig2.png"]),
        SlideCard(title="WMT14 Benchmark Results", content="| Model | BLEU |\n|---|---|\n| Transformer | 28.4 |"),
        SlideCard(title="Key Takeaways & Q&A", content="Thank you.", page_role="结束页"),
    ]
    plan = assign_slide_compositions(pages)
    assert len(plan) == len(pages)
    assert plan[0]["polarity"] == "dark"
    assert plan[-1]["polarity"] == "dark"

    comps = [p["composition"] for p in plan]
    pols = [p["polarity"] for p in plan]
    for i in range(len(plan) - 2):
        assert len(set(comps[i : i + 3])) > 1, f"3 consecutive identical compositions at {i}: {comps}"
        assert len(set(pols[i : i + 3])) > 1, f"3 consecutive identical polarities at {i}: {pols}"


def _max_consecutive_same(items: list[str]) -> int:
    if not items:
        return 0
    best = cur = 1
    for prev, curr in zip(items, items[1:]):
        cur = cur + 1 if curr == prev else 1
        best = max(best, cur)
    return best


def test_narrative_rhythm_breaks_long_figure_streak() -> None:
    pages = [
        SlideCard(title="Deck Cover", content="Overview", page_role="封面页"),
        *(
            SlideCard(title=f"Figure Analysis {i}", content="Key findings.", asset_paths=[f"fig{i}.png"])
            for i in range(1, 6)
        ),
        SlideCard(title="Summary & Q&A", content="End", page_role="结束页"),
    ]
    plan = assign_slide_compositions(pages)
    pols = [p["polarity"] for p in plan]
    comps = [p["composition"] for p in plan]
    assert _max_consecutive_same(pols) < 3, f"Polarity streak too long: {pols}"
    assert _max_consecutive_same(comps) < 3, f"Composition streak too long: {comps}"


def test_all_direction_skills_are_installed() -> None:
    installed = set(list_installed_skills())
    assert ALWAYS_INCLUDE_SKILL in installed
    for direction_id, skill_name in DIRECTION_TO_SKILL.items():
        assert skill_name in installed, f"{direction_id} maps to missing skill '{skill_name}'"
