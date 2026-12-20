# DeckLoom Launch Drafts (Anti-AI-Slop Slide Engine & Agent Skill)

## 1. Hacker News (`Show HN`)

**Title:** `Show HN: DeckLoom – Anti-AI-slop slide engine with a blind VLM critic and rollback`

**Body:**
> I got tired of AI-generated slides looking like the same generic SaaS template (beige canvas, rounded white cards, drop shadows, bloated bullets).
>
> So I built **DeckLoom** (MIT): an open-source slide engine & Agent Skill (`SKILL.md`) that:
> 1. **Auto-matches art direction** based on domain (`Keynote Obsidian × Terracotta` for AI/ML papers, `Editorial Ivory × Forest` for biomed, `Swiss Concrete × Cobalt` for board decks, `Kinetic Studio` for launches).
> 2. **Enforces non-repeating polarity rhythm** (`dark → split → light → dark → light → dark`) — zero rounded SaaS card soup.
> 3. **Preserves original PDF figures untouched** at 200 DPI instead of redrawing them into garbled AI images.
> 4. **Runs a real blind A/B hill-climbing loop** using headless Chrome 2× Retina screenshots and a randomized pairwise VLM critic: keep edits that genuinely win, automatically revert edits that add visual noise.
>
> In our test on *Attention Is All You Need* (`arXiv:1706.03762`):
> - Slide 2 climbed `7.0 → 8.2 → 9.1`
> - Slide 5 climbed `6.0 → 8.2 → 9.1`
> - Slide 4 **dropped** `9.0 → 8.0` after adding an unnecessary accent dot — and the blind judge caught it and reverted cleanly.
>
> Repo (with side-by-side v1→v2→v3 images + installable `SKILL.md`): https://github.com/xiaonansoft/deckloom

---

## 2. X / Twitter Thread

**Post 1 (Attach `docs/assets/evolution_v1_v2_v3_slide_2.png` + `slide_4.png`):**
> I got tired of AI slides screaming "generic SaaS template."
>
> So I built an open-source Anti-AI-Slop slide engine & Agent Skill that critiques and rolls back its own ugly edits.
>
> On *Attention Is All You Need*:
> - Slide 2: `7.0 → 9.1`
> - Slide 4: caught an extra orange dot (`9.0 → 8.0`) & auto-reverted it
> - Slide 5: `6.0 → 9.1`
>
> MIT licensed: https://github.com/xiaonansoft/deckloom

---

## 3. Reddit (`r/MachineLearning` / `r/LocalLLaMA` / `r/ClaudeAI`)

**Title:** `I built an open-source "Anti-AI-Slop" slide skill that uses a blind A/B visual critic to keep wins and revert noisy edits`

**Body:**
> Most paper-to-slide tools either bake garbled text into raster images or dump bullets into identical rounded white cards.
>
> DeckLoom pairs an autonomous style matcher (`ppt_engine/style_matcher.py`), untouched 200 DPI figure extraction from arXiv PDFs, HTML/Tailwind full-bleed editorial layouts, and a headless Chrome + blind randomized A/B VLM critic (`ppt_engine/visual_critic.py`).
>
> You can install it as an Agent Skill (`skills/anti-slop-slides/SKILL.md`) or run the Python CLI directly. Includes a complete 6-slide *Attention Is All You Need* example and v1→v2→v3 visual evolution proof in the README: https://github.com/xiaonansoft/deckloom
