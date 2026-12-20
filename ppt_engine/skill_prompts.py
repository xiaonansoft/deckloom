"""DeckLoom Skill Fusion Layer — connects `skills/*/SKILL.md` directly to the engine.

Instead of leaving prompt best practices as static docs, this module maps the
auto-matched `ArtDirection` (from `style_matcher.py`) to the matching domain
SKILL.md and assembles a unified, pure-English system prompt for outline,
content compression, and HTML/Tailwind slide generation.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Sequence

from .schemas import SlideCard
from .style_matcher import ArtDirectionId, build_match_report


SKILLS_ROOT = Path(__file__).resolve().parent.parent / "skills"

DIRECTION_TO_SKILL: dict[ArtDirectionId, str] = {
    "swiss_cobalt": "consulting-pyramid-deck",
    "keynote_obsidian": "academic-paper-defense",
    "nature_editorial": "academic-paper-defense",
    "kinetic_studio": "yc-keynote-pitch",
}

ALWAYS_INCLUDE_SKILL = "anti-slop-slides"


def list_installed_skills() -> list[str]:
    if not SKILLS_ROOT.exists():
        return []
    return sorted(
        p.parent.name
        for p in SKILLS_ROOT.glob("*/SKILL.md")
        if p.is_file()
    )


def load_skill_body(skill_id: str) -> str:
    """Read a SKILL.md file and strip its YAML frontmatter for clean prompt injection."""
    skill_file = SKILLS_ROOT / skill_id / "SKILL.md"
    if not skill_file.exists():
        raise FileNotFoundError(f"Skill not found: {skill_id} ({skill_file})")
    raw = skill_file.read_text(encoding="utf-8")
    return re.sub(r"^---\s*\n.*?\n---\s*\n*", "", raw, flags=re.DOTALL).strip()


def recommend_skill_for_direction(direction_id: ArtDirectionId) -> str:
    return DIRECTION_TO_SKILL.get(direction_id, "consulting-pyramid-deck")


def build_fused_deck_prompt(
    title: str,
    context_text: str,
    *,
    pages: Optional[Sequence[SlideCard]] = None,
    talk_format: str = "",
    max_body_words: int = 40,
) -> dict[str, str]:
    """Return the auto-matched art direction, active skills, and fused LLM system prompt."""
    sample_pages = list(pages) if pages else [SlideCard(title=title, content=context_text[:800])]
    report = build_match_report(title, sample_pages, talk_format=talk_format)
    ad = report.direction
    domain_skill = recommend_skill_for_direction(ad.id)

    sections = [
        f"You are DeckLoom's elite presentation architect. Target art direction: **{ad.name}** (`{ad.id}`).",
        f"Design tokens: bg_dark={ad.bg_dark}, bg_light={ad.bg_light}, ink={ad.ink}, accent={ad.accent}, display_font={ad.display_font}, body_font={ad.body_font}.",
        f"Hard compression rule: maximum {max_body_words} body words per slide. Place spoken details inside Speaker Notes.",
        f"Auto-matched layout rationale: {report.rationale}",
    ]

    for sid in (domain_skill, ALWAYS_INCLUDE_SKILL):
        try:
            body = load_skill_body(sid)
            sections.append(f"\n---\n# ACTIVE SKILL: {sid}\n{body}")
        except FileNotFoundError:
            pass

    return {
        "art_direction_id": ad.id,
        "art_direction_name": ad.name,
        "domain_skill": domain_skill,
        "visual_skill": ALWAYS_INCLUDE_SKILL,
        "rationale": report.rationale,
        "system_prompt": "\n\n".join(sections),
    }
