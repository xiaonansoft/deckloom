## Goal
<!-- One sentence: what problem this solves or behavior it changes. -->

## Changes
- 

## Verification Evidence ("Prove It Works")
<!-- Paste actual command outputs; "compiles" or "looks right" is not proof. -->
- [ ] `.venv/bin/python scripts/check_repo_health.py`
- [ ] `.venv/bin/pytest -q`
- [ ] `cd web && npm run build`
- [ ] Visual check (if touching rendering, art direction, or prompts): `visual_critic.py` / 2× Chrome screenshot

## Blast Radius & Large-File Note
- Does this touch a grandfathered >1,000-line module (`workflow.py`, `server.py`, `reconstruct.py`, `image_ops.py`, `svg_to_pptx.py`, `template_engine.py`, `native_restyle.py`, `native_editorial_pptx.py`)?
- Any hidden downstream impact (API JSON shape, PPTX XML, SVG export, skill routing)?
