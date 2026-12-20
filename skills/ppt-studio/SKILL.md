---
name: ppt-studio
description: Master router skill for DeckLoom Presentation Studio. Automatically routes tasks to the matching specialized DeckLoom skill (consulting-pyramid-deck, academic-paper-defense, yc-keynote-pitch) fused with anti-slop-slides visual verification and blind A/B hill-climbing.
---

# DeckLoom Studio (Master Router Skill)

Use this skill when driving **DeckLoom** end-to-end from a topic, PDF, arXiv paper, or raw document.

## Routing Matrix

DeckLoom automatically selects the right domain skill via `ppt_engine/skill_prompts.py` (always fused with [`anti-slop-slides`](../anti-slop-slides/SKILL.md)):

- **Board reviews, QBRs, strategy briefings, finance reports** → [`consulting-pyramid-deck`](../consulting-pyramid-deck/SKILL.md) (`swiss_cobalt`)
- **Research papers, arXiv PDFs, conference orals, thesis defenses, clinical trials** → [`academic-paper-defense`](../academic-paper-defense/SKILL.md) (`keynote_obsidian` / `nature_editorial`)
- **Startup pitch decks, product launches, keynote reveals** → [`yc-keynote-pitch`](../yc-keynote-pitch/SKILL.md) (`kinetic_studio`)

## Standard CLI Workflow

```bash
# 1. Paper / arXiv -> structured deck with untouched 200 DPI figures + HTML editorial export
gemini-ppt paper 1706.03762 --format conference_oral --pages 6 --html

# 2. Export any existing project as auto-matched HTML Editorial or Pure Native PPTX
gemini-ppt export <project_id> --mode html_editorial
gemini-ppt export <project_id> --mode native_editorial_pptx

# 3. Run headless Chrome 2x Retina visual audit
python scripts/self_iterate_deck.py path/to/deck.html --out /tmp/deck_audit

# 4. Run blind randomized A/B pairwise comparison between two iterations
python scripts/self_iterate_deck.py --compare slide_v2.png slide_v3.png --slide 2

# 5. Launch the Web Studio UI
gemini-ppt serve --port 8766
```

## Core Quality Gates

- Zero generic rounded white SaaS card-soup templates.
- Enforce `dark -> split -> light -> dark` polarity alternation.
- Preserve source paper figures untouched at 200 DPI.
- Keep slide prose compressed (≤40 body words); move narration to Speaker Notes.
- Keep `vN+1` edits only when they win the blind randomized A/B visual critic test.
