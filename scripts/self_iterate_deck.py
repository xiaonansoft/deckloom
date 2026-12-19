#!/usr/bin/env python3
"""Run a single visual self-iteration audit on any DeckLoom HTML/Tailwind deck."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ppt_engine.visual_critic import run_visual_iteration  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Render & audit a DeckLoom HTML deck via headless Chrome.")
    parser.add_argument("html_path", type=Path, help="Path to presentation index.html")
    parser.add_argument("--out", type=Path, default=Path("/tmp/deckloom_visual_audit"), help="Screenshot output directory")
    parser.add_argument("--log", type=Path, default=ROOT / "data" / "visual_audit_history.jsonl", help="Append-only JSONL history log")
    args = parser.parse_args()

    if not args.html_path.exists():
        print(f"ERROR: file not found: {args.html_path}", file=sys.stderr)
        return 2

    report = run_visual_iteration(args.html_path, args.out, log_path=args.log)
    status = "PASS" if report.passed else "NEEDS_ITERATION"
    print(f"[{status}] {report.slide_count} slides | avg_score={report.avg_score}/10 | rhythm={' -> '.join(report.polarity_rhythm)}")
    for s in report.slides:
        issue_txt = f" | issues={s.issues}" if s.issues else ""
        print(f"  Slide {s.slide_index}: [{s.polarity:8s}] lum={s.mean_luminance:5.1f} std={s.luminance_std:4.1f} score={s.score:4.1f}{issue_txt}")
    for w in report.monotony_warnings:
        print(f"  WARN: {w}")
    print(f"Logged to: {args.log}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
