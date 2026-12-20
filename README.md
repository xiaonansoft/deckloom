# DeckLoom

**The Anti-AI-Slop Slide Engine & Agent Skill.**  
*Give your AI agent taste — auto-matched editorial art direction, untouched source figures, and a blind VLM critic loop that keeps wins and reverts regressions.*

[![License: MIT](https://img.shields.io/badge/License-MIT-0F172A.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-1D4ED8.svg)](pyproject.toml)
[![Live Demo](https://img.shields.io/badge/Live_Gallery-GitHub_Pages-E05219.svg)](https://xiaonansoft.github.io/deckloom/)

---

## Why We Built This

Most AI slide generators produce the same instantly recognizable **AI slop**: beige backgrounds, repetitive rounded white SaaS cards, drop shadows, pill badges, and bloated bullet text.

**DeckLoom takes the opposite path** — built like a Stripe Press / Apple Keynote design director with a real visual feedback loop:

1. **Auto-Matches Art Direction (`ppt_engine/style_matcher.py`)** — detects your deck's domain and picks the right visual system automatically (`Keynote Obsidian × Terracotta` for AI/ML, `Editorial Ivory × Botanical Forest` for biomed/climate, `Swiss Concrete × Electric Cobalt` for finance/board decks, `Kinetic Studio × Vermilion` for launches/pitches).
2. **Enforces Anti-Repetition Polarity Rhythm** — never emits 3 consecutive slides with the same skeleton or background polarity (`dark → split → light → dark → light → dark`).
3. **Preserves Source Figures Untouched** — crops original figures at 200 DPI from arXiv PDFs and mounts them in clean gallery frames. Zero hallucinated diagrams, zero OCR text erasure.
4. **Blind Pairwise VLM Self-Iteration (`ppt_engine/visual_critic.py`)** — captures 2× Retina screenshots via local headless Chrome (no LibreOffice required), runs a binary defect gate, and runs a **blind, randomized A/B pairwise judge** to keep genuine improvements and automatically revert regressions.

---

## Proof: `v1 → v2 → v3` Blind A/B Hill-Climbing

Real output on *Attention Is All You Need* (`arXiv:1706.03762`). Every iteration was scored blindly with randomized A/B ordering:

### Slide 2 — `7.0 → 8.2 → 9.1` (Kept `v3`)
*50/50 full-bleed color block replaces 3 rounded SaaS cards; v3 tightens headline lockup & trims redundant copy.*
![Slide 2 Evolution](docs/assets/evolution_v1_v2_v3_slide_2.png)

### Slide 4 — `6.0 → 9.0 → 8.0` (Automatically Reverted `v3` Regression!)
*v3 added a redundant orange dot & extra badge next to `h`; the blind critic caught the visual noise and reverted to cleaner `v2`.*
![Slide 4 Evolution](docs/assets/evolution_v1_v2_v3_slide_4.png)

### Slide 5 — `6.0 → 8.2 → 9.1` (Kept `v3`)
*124px monumental numerals separated only by hairline dividers above a crisp booktabs Table 1.*
![Slide 5 Evolution](docs/assets/evolution_v1_v2_v3_slide_5.png)

### Cover & Closing (Text-Free Hero Art + Native Typography)
| Cover (`dark`) | Closing (`dark`) |
|---|---|
| ![Cover](docs/assets/auto_v2_slide_1.png) | ![Closing](docs/assets/auto_v2_slide_6.png) |

---

## One Engine. Four Completely Different Worlds.

Zero manual template picking — `ppt_engine/style_matcher.py` inspects your deck's content and switches palette, typography, and layout polarity automatically:

### Product Launch / Keynote → `Kinetic Studio × Vermilion`
![iPhone 2007 Keynote](docs/assets/domain_launch_kinetic.png)

### Deterministic Architecture Diagrams (`DeckLoom × svgdiagram`)
One JSON spec rendered locally in `<1s` with zero API keys (36 KB SVG, embedded WOFF2 fonts & real brand logos):

| Dark Obsidian | Light Paper (Polarity Flipped) |
|---|---|
| ![DeckLoom x svgdiagram Dark](docs/assets/svgdiagram_deckloom_dark.png) | ![DeckLoom x svgdiagram Light](docs/assets/svgdiagram_deckloom_light.png) |

### Finance / Board Review → `Swiss Concrete × Electric Cobalt`
![Q4 2026 Board Review](docs/assets/domain_finance_cobalt.png)

### Biomed / Clinical Science → `Editorial Ivory × Botanical Forest`
![CRISPR-Cas9 Clinical Trial](docs/assets/domain_biomed_forest.png)

Open any live interactive prototype directly in your browser:
- AI / ML Paper: [`examples/html_tailwind_transformer/index.html`](examples/html_tailwind_transformer/index.html) (`← / →` navigate, `N` speaker notes, `G` slide grid, `PDF` print 16:9)
- Product Launch / Keynote: [`examples/domain_launch_kinetic/index.html`](examples/domain_launch_kinetic/index.html)
- Finance / Board Deck: [`examples/domain_finance_cobalt/index.html`](examples/domain_finance_cobalt/index.html)
- Biomed / Clinical Trial: [`examples/domain_biomed_forest/index.html`](examples/domain_biomed_forest/index.html)

---

## Use as an Agent Skill Suite (Claude Code / Cursor / Codex / Antigravity)

DeckLoom bundles **4 modular, pure-English Skills** fused automatically by `ppt_engine/skill_prompts.py` based on your deck's domain:

| Skill | Best For | Key Frameworks Fused | Auto-Matched Art Direction |
|---|---|---|---|
| [`anti-slop-slides`](skills/anti-slop-slides/SKILL.md) | **Always active** (Visual gate) | Hard bans on card soup, polarity rhythm, Chrome 2× audit, blind A/B rollback | All 4 directions |
| [`consulting-pyramid-deck`](skills/consulting-pyramid-deck/SKILL.md) | Board reviews, QBRs, strategy reports | McKinsey Pyramid Principle, SCQ, MECE, Ghost Deck test, Action Titles | `swiss_cobalt` |
| [`academic-paper-defense`](skills/academic-paper-defense/SKILL.md) | Conference orals, thesis defenses, clinical readouts | Untouched 200 DPI figures, monochrome + 1 accent, equation axis discipline | `keynote_obsidian` / `nature_editorial` |
| [`yc-keynote-pitch`](skills/yc-keynote-pitch/SKILL.md) | Seed/Series A pitches, product launches | 10-slide YC arc, 40-word cap, extreme scale contrast, keyboard HTML/Tailwind | `kinetic_studio` |

```bash
git clone https://github.com/xiaonansoft/deckloom.git
# Install all 4 skills into Claude Code / Antigravity:
cp -r deckloom/skills/anti-slop-slides deckloom/skills/consulting-pyramid-deck \
      deckloom/skills/academic-paper-defense deckloom/skills/yc-keynote-pitch ~/.claude/skills/
```

Or fuse them directly in Python:
```python
from ppt_engine.skill_prompts import build_fused_deck_prompt
fused = build_fused_deck_prompt("Q4 2026 Board Review", "ARR growth, gross margin, FY2027 forecast")
print(fused["art_direction_id"], fused["domain_skill"], fused["visual_skill"])
```

---

## Quick Start (Python CLI)

```bash
git clone https://github.com/xiaonansoft/deckloom.git
cd deckloom
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### 1. Auto-match art direction & anti-repetition layout plan
```python
from ppt_engine.style_matcher import build_match_report
report = build_match_report("Attention Is All You Need", slides)
print(report.direction.name, report.rationale)
```

### 2. Run headless Chrome visual audit (zero LibreOffice needed)
```bash
python scripts/self_iterate_deck.py examples/html_tailwind_transformer/index.html
```

### 3. Run blind randomized A/B pairwise judge
```bash
export ARK_API_KEY="your-volcengine-ark-key"
python scripts/self_iterate_deck.py --compare slide_v2.png slide_v3.png --slide 2
```

### 4. Parse an arXiv paper into a structured deck + untouched 200 DPI figures
```bash
deckloom paper 1706.03762 --format conference_oral --pages 6 --export
```

### 5. Launch the Web Studio
```bash
deckloom serve --port 8766
```

---

## How DeckLoom Compares

| | Generic AI Slide Generators | **DeckLoom** |
|---|---|---|
| Visual style | One-size-fits-all rounded SaaS cards | **Auto-matched editorial art directions** |
| Layout rhythm | Repeated skeleton on every page | **Enforced `dark → split → light` alternation** |
| Source figures / charts | Often redrawn into garbled AI art | **Extracted untouched at 200 DPI** |
| Quality assurance | Ship blind on first generation | **Headless Chrome + blind A/B critic & rollback** |
| Agent workflow | Heavy Docker / closed SaaS UI | **Lightweight `SKILL.md` + CLI + MIT license** |

---

## License

MIT — see [LICENSE](LICENSE).
