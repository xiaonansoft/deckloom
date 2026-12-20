---
name: anti-slop-slides
description: Generates Keynote- and Stripe Press-grade HTML/Tailwind slide decks without generic AI SaaS card-soup templates. Auto-matches domain art direction, enforces non-repeating dark/light polarity rhythm, preserves original figures untouched, captures 2x Retina screenshots via headless Chrome, and runs a blind pairwise VLM critic loop that keeps improvements and reverts regressions.
---

# Anti-AI-Slop Slides (by DeckLoom)

Use this skill whenever building a presentation, keynote, research defense deck, board briefing, or investor pitch in HTML/Tailwind (printable to 16:9 PDF or convertible to `.pptx`).

## Core Philosophy: Kill AI Slop

Generic AI slide generators produce the same recognizable template every time: beige background, repetitive rounded white card boxes with drop shadows, generic pill badges, identical headers, and bloated bullet paragraphs.

**Hard Bans (Never Emit):**
- Repetitive rounded white SaaS cards (`rounded-xl shadow-md bg-white`) wrapping every bullet list.
- 3+ consecutive slides sharing the same layout skeleton or background polarity.
- Decorative pill badges, fake QR boxes, filler taglines, or redundant icon dots.
- Redrawing or hallucinating over original source paper figures, charts, or equations.
- Prose paragraphs longer than 18–22 words on a slide (move detail to Speaker Notes).

## Workflow (4 Mandatory Steps)

### Step 1: Auto-Match Art Direction & Anti-Repetition Rhythm
Run DeckLoom's matcher before writing a single line of HTML:
- **`keynote_obsidian`** (AI / ML / systems / robotics): `#090D16` obsidian × `#F4F2EC` warm paper × `#E05219` terracotta (`Instrument Serif` + `Inter` + `JetBrains Mono`).
- **`nature_editorial`** (biomed / clinical / climate / science): `#0E1F1A` deep forest × `#FAF8F3` ivory × `#1E6B52` emerald.
- **`swiss_cobalt`** (finance / board / strategy / enterprise): `#0B132B` slate × `#F2F3F5` concrete × `#1D4ED8` cobalt.
- **`kinetic_studio`** (product launch / pitch / brand): `#111111` matte black × `#FBFBF9` crisp white × `#E11D48` vermilion.

Enforce polarity alternation across adjacent slides (e.g. `dark -> split -> light -> dark -> light -> dark`) using distinct full-bleed compositions:
- `hero_cover` — Full-bleed dark art + calm left negative space + monumental serif title.
- `split_contrast_5050` — Edge-to-edge 50/50 light-vs-dark color block (no rounded cards).
- `asymmetric_figure` — Unboxed editorial column + full-height white gallery mat for untouched figures.
- `dark_cinema_equation` — Full-bleed dark stage spotlighting a giant formula alongside a crisp luminous figure plate.
- `monumental_data_wall` — Giant `108px–128px` hero numerals separated only by hairline dividers above a booktabs-style table (horizontal hairlines only).
- `hero_closing` — Bookend dark art + unboxed hairline takeaways + oversized `Q&A` monolith.

### Step 2: Action Titles & Radical Compression
- Every slide title is a sharp takeaway (Action Title), never a generic label like `Overview` or `Results`.
- Cut body copy by 30–40% on every content slide; place full spoken narration in `data-notes="..."`.
- Keep `.slide-stage` at exact `1280px × 720px` with `flex-shrink: 0` so narrow panes never clip the right edge.

### Step 3: Visual Verification (Headless Chrome)
Never ship slides blind. Capture 2× Retina screenshots of every slide:
```bash
python scripts/self_iterate_deck.py path/to/index.html --out /tmp/deck_audit
```
Fix any clipping, overlap, aspect-ratio drift, blank canvas, or monotony warnings immediately.

### Step 4: Blind Pairwise Hill-Climbing (Keep Wins, Revert Regressions)
Do **not** rely solely on a binary Yes/No checklist (it saturates quickly on good designs). When polishing a slide from `vN` to `vN+1`, compare both screenshots in a **blind, randomized A/B test**:
```bash
python scripts/self_iterate_deck.py path/to/index.html --compare slide_a.png slide_b.png --slide 2
```
- **Keep** `vN+1` only if the blind critic scores it higher.
- **Revert** `vN+1` immediately if the edit adds noise or weakens hierarchy.

## Quick Reference
- Style matcher: `ppt_engine/style_matcher.py`
- Visual critic & blind A/B judge: `ppt_engine/visual_critic.py`
- CLI runner: `scripts/self_iterate_deck.py`
- Reference 6-slide deck: `examples/html_tailwind_transformer/index.html`
