# DeckLoom — Agent Guidelines

Minimal, high-signal operating rules inspired by `@poteto` (`pstack`) engineering discipline:
go deep before going fast, prove it works on the real artifact, and encode lessons in structure.

## Project Map

- `ppt_engine/` — core Python engine (FastAPI routes, art direction matcher, PPTX/SVG/HTML renderers, visual critic).
- `server.py` — API server entrypoint (1,855 lines — grandfathered ceiling).
- `web/` — React 19 + Vite + TypeScript + Tailwind frontend.
- `skills/` — modular slide-generation agent skills:
  - `ppt-studio/` — master router skill (routes tasks to the domain skills below + `anti-slop-slides`).
  - `anti-slop-slides/` — always-active visual gate (card-soup bans, polarity rhythm, 2× Chrome audit, blind A/B rollback).
  - `consulting-pyramid-deck/` — McKinsey Pyramid / SCQ / MECE / Action Titles (`swiss_cobalt`).
  - `academic-paper-defense/` — untouched 200 DPI figures, monochrome + 1 accent (`keynote_obsidian` / `nature_editorial`).
  - `yc-keynote-pitch/` — 10-slide YC arc, extreme scale contrast (`kinetic_studio`).
- `scripts/check_repo_health.py` — zero-dependency ratchet gate (file sizes, skill manifests, tracked `.env`).
- `tests/` — pytest suite covering engine APIs, layout, export, and security fixes.
- `.github/workflows/ci.yml` — merge gate (`check_repo_health.py` + `pytest` + `web` typecheck & build).
- `.github/workflows/pages.yml` — GitHub Pages gallery deployment.

## Verification Gate ("Lander" Rule)

Never claim a change is done because it "looks right" or imports cleanly. Run the real checks before handing back or merging to `main`:

```bash
# Repo health ratchet (file sizes, skill frontmatter, tracked .env)
.venv/bin/python scripts/check_repo_health.py

# Python backend & engine tests
.venv/bin/pytest -q

# Frontend typecheck & build
cd web && npm run build
```

When changing slide rendering, art direction, or visual prompts, also run a visual check (`ppt_engine/visual_critic.py` / headless Chrome 2× screenshot audit) and confirm no regression in polarity rhythm or typography.

## Core Engineering Principles

1. **Name the data shape first** — across function boundaries, define types/contracts before writing logic.
2. **Fix root causes** — reproduce and trace to the first place things went wrong; never ship speculative patches.
3. **Subtract before you add** — delete dead code and collapse redundant wrappers before adding new paths.
4. **Respect the 1,000-line ratchet** — enforced by `scripts/check_repo_health.py` and `scripts/file_size_baseline.json`. Grandfathered files (`workflow.py` 2,640L, `server.py` 1,855L, `reconstruct.py` 1,533L, `image_ops.py` 1,308L, `svg_to_pptx.py` 1,217L, `template_engine.py` 1,170L, `native_restyle.py` 1,088L, `native_editorial_pptx.py` 1,066L) may not grow; extract a focused helper/module instead.
5. **Prove blast radius** — for risky changes, write a quick script calling the real code path instead of guessing from grep.

## Workflow Hygiene

- Use isolated branches/worktrees when running parallel agent tasks; treat `main` as single-writer (CI green before merge).
- Avoid committing unrelated `web/dist/` build churn unless explicitly updating built assets.
- Never commit secrets or `.env` files.
