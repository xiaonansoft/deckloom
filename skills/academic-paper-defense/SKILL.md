---
name: academic-paper-defense
description: Turns research papers, arXiv PDFs, and theses into publication-grade conference oral talks, seminar slides, and defense decks. Enforces Action Titles, untouched 200 DPI source figures, clean mathematical axes, and subtle citation footers. Pairs with DeckLoom's `keynote_obsidian` and `nature_editorial` art directions.
---

# Academic Paper Defense (Conference Oral & Seminar Standard)

Use this skill for **NeurIPS/ICML/CVPR/ACL oral talks, thesis defenses, group meetings, and clinical/scientific readouts**.

## Non-Negotiable Scientific Rules

1. **Original Figures Are Sacred**  
   Never ask an image generator to redraw architecture diagrams, scatter plots, ablation curves, or microscopy photos. Crop them verbatim at **200 DPI** (`paper_workflow.py`) and mount them cleanly in unboxed white gallery mats.
2. **Takeaway-First Action Titles**  
   - **Bad:** `Method` / `Experiments` / `Table 1`
   - **Good:** `Transformer reaches 28.4 BLEU EN–DE with O(1) sequential operations`
3. **Strict Exhibit Discipline**  
   - Monochrome or muted baselines + **one single accent color** reserved exclusively for the proposed method / winning row.
   - Keep formulas large, centered, and aligned on a clean horizontal axis (`dark_cinema_equation` spotlight).
   - Cite exact paper ID, venue, page number, and cohort/CI ranges in subtle footer metadata.
4. **Compression Over Transcript**  
   A slide is a visual anchor, not a printed page. Cut prose by 35–45% and put full verbal walkthroughs and anticipated **Reviewer #2 Q&A** in `data-notes="..."` Speaker Notes.

## Canonical Talk Arc (6–10 Slides)

1. **Title Cover:** Paper title, authors, venue, year, arXiv/DOI ID.
2. **Motivation / Prior Bottleneck:** Full-bleed `50/50` contrast (`Prior Paradigms` vs `Our Breakthrough`).
3. **Architecture / Study Design:** Untouched Figure 1 + 3 tight structural callouts.
4. **Core Mechanism / Equation:** Dark cinema polarity flip — Figure 2 + highlighted equation.
5. **Main Quantitative Results:** Giant KPI readouts + booktabs Table 1 (proposed row highlighted).
6. **Ablation / Safety / Generalization:** Clean visual comparison + honest limitations.
7. **Key Takeaways & Q&A:** 3–4 crisp hairline conclusions + `Q&A` monolith.

## DeckLoom Pairing

- AI / ML / Systems / Robotics → `keynote_obsidian` (`#090D16` obsidian × `#F4F2EC` paper × `#E05219` terracotta).
- Biomed / Clinical / Climate / Life Sciences → `nature_editorial` (`#0E1F1A` forest × `#FAF8F3` ivory × `#1E6B52` emerald).
