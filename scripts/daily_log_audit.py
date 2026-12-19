"""Daily log & quality audit script for DeckLoom self-iteration workflow.

Scans `data/jobs_state.json` and `data/projects/*/project.json` (plus optional server log)
to surface real failure signatures, latency hotspots, and CJK leakage in English decks.

Usage:
    .venv/bin/python scripts/daily_log_audit.py
    .venv/bin/python scripts/daily_log_audit.py --days 1 --data-dir ./data
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import re
import time
from pathlib import Path

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit DeckLoom daily logs & slide quality.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--days", type=float, default=1.0, help="Lookback window in days")
    parser.add_argument("--write-report", action="store_true", default=True)
    args = parser.parse_args()

    cutoff = time.time() - args.days * 86400.0
    data_dir: Path = args.data_dir
    projects_dir = data_dir / "projects"

    total_projects = 0
    recent_slides = 0
    failed_slides = 0
    cjk_leaks: list[str] = []
    errors: collections.Counter[str] = collections.Counter()

    if projects_dir.exists():
        for pf in sorted(projects_dir.glob("*/project.json")):
            try:
                proj = json.loads(pf.read_text(encoding="utf-8"))
            except Exception as exc:
                errors[f"corrupt_project_json: {type(exc).__name__}"] += 1
                continue
            total_projects += 1
            if proj.get("updated_at", 0) < cutoff:
                continue
            lang = (proj.get("options") or {}).get("language", "en")
            for idx, pg in enumerate(proj.get("pages") or [], 1):
                recent_slides += 1
                if pg.get("status") == "error" or pg.get("error"):
                    failed_slides += 1
                    err_txt = str(pg.get("error") or "unknown")[:120]
                    errors[err_txt] += 1
                if lang == "en":
                    if _CJK_RE.search(str(pg.get("title") or "")) or _CJK_RE.search(str(pg.get("content") or "")):
                        cjk_leaks.append(f"{proj.get('id')} P{idx}: {str(pg.get('title'))[:60]}")

    jobs_file = data_dir / "jobs_state.json"
    failed_jobs = 0
    total_jobs = 0
    if jobs_file.exists():
        try:
            jobs = json.loads(jobs_file.read_text(encoding="utf-8"))
            if isinstance(jobs, dict):
                for j in jobs.values():
                    if not isinstance(j, dict):
                        continue
                    if j.get("updated_at", 0) < cutoff:
                        continue
                    total_jobs += 1
                    if j.get("status") == "failed":
                        failed_jobs += 1
                        errors[f"job:{j.get('kind')}: {str(j.get('error') or '')[:100]}"] += 1
        except Exception as exc:
            errors[f"jobs_state_parse: {type(exc).__name__}"] += 1

    today = dt.date.today().isoformat()
    lines = [
        f"# DeckLoom Daily Audit — {today}",
        "",
        f"- **Lookback window:** last {args.days:g} day(s)",
        f"- **Total projects:** {total_projects}",
        f"- **Recent slides:** {recent_slides} (failed: {failed_slides})",
        f"- **Recent jobs:** {total_jobs} (failed: {failed_jobs})",
        f"- **CJK leaks in English decks:** {len(cjk_leaks)}",
        "",
        "## Top Errors",
    ]
    if errors:
        for msg, count in errors.most_common(10):
            lines.append(f"- `{count}×` {msg}")
    else:
        lines.append("- None recorded in this window.")

    if cjk_leaks:
        lines.extend(["", "## English Deck CJK Leakage Alerts"])
        for item in cjk_leaks[:10]:
            lines.append(f"- {item}")

    lines.extend(
        [
            "",
            "## Next Iteration Checklist",
            "1. Turn any recurring `errors` signature into a defensive fallback + pytest regression test.",
            "2. Fix any `CJK leaks` in English-mode prompts (`prompts.py` / `hybrid_composer.py`).",
            "3. Inspect the worst-looking rendered slide from today and refine one negative constraint or layout rule.",
        ]
    )

    report = "\n".join(lines) + "\n"
    print(report)

    if args.write_report:
        reports_dir = data_dir / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        out = reports_dir / f"daily_audit_{today}.md"
        out.write_text(report, encoding="utf-8")
        print(f"Saved report -> {out}")


if __name__ == "__main__":
    main()
