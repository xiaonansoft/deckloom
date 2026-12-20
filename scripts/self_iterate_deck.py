#!/usr/bin/env python3
"""Run a single visual self-iteration audit on any DeckLoom HTML/Tailwind deck."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ppt_engine.visual_critic import (  # noqa: E402
    apply_vlm_judge_to_report,
    call_vlm_pairwise_judge,
    run_visual_iteration,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render & audit a DeckLoom HTML deck via headless Chrome (+ optional VLM judge).")
    parser.add_argument("html_path", type=Path, nargs="?", help="Path to presentation index.html")
    parser.add_argument("--out", type=Path, default=Path("/tmp/deckloom_visual_audit"), help="Screenshot output directory")
    parser.add_argument("--log", type=Path, default=ROOT / "data" / "visual_audit_history.jsonl", help="Append-only JSONL history log")
    parser.add_argument("--vlm-judge", action="store_true", help="Run Volcengine VLM binary Checklist Rubric judge on each slide")
    parser.add_argument("--domain", default="keynote_obsidian", help="Style matcher domain rubric id")
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("IMG_A", "IMG_B"), help="Blind randomized A/B pairwise comparison of two slide PNGs")
    parser.add_argument("--slide", type=int, default=1, help="Slide number context for --compare")
    args = parser.parse_args()

    if args.compare:
        img_a, img_b = args.compare
        res = call_vlm_pairwise_judge(img_a, img_b, slide_index=args.slide)
        print(f"[BLIND A/B Slide {args.slide}] WINNER={res['winner']} ({res['winner_path']}) | score_a={res['score_a']} | score_b={res['score_b']} | swapped={res['swapped_for_blindness']}")
        print(f"  WHY:    {res['why']}")
        if res["polish"]:
            print(f"  POLISH: {res['polish']}")
        return 0

    if not args.html_path or not args.html_path.exists():
        print(f"ERROR: file not found: {args.html_path}", file=sys.stderr)
        return 2

    report = run_visual_iteration(args.html_path, args.out, log_path=None if args.vlm_judge else args.log)
    if args.vlm_judge:
        report = apply_vlm_judge_to_report(report, domain_id=args.domain, log_path=args.log)
    status = "PASS" if report.passed else "NEEDS_ITERATION"
    print(f"[{status}] {report.slide_count} slides | avg_score={report.avg_score}/10 | rhythm={' -> '.join(report.polarity_rhythm)}")
    for s in report.slides:
        eff_score = s.vlm_score if s.vlm_score is not None else s.score
        issue_txt = f" | issues={s.issues}" if s.issues else ""
        print(f"  Slide {s.slide_index}: [{s.polarity:8s}] lum={s.mean_luminance:5.1f} std={s.luminance_std:4.1f} score={eff_score:4.1f}{issue_txt}")
        if s.vlm_issues:
            print(f"    VLM issues: {s.vlm_issues}")
        if s.vlm_exact_fix:
            print(f"    Exact fix:  {s.vlm_exact_fix}")
    for w in report.monotony_warnings:
        print(f"  WARN: {w}")
    print(f"Logged to: {args.log}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
