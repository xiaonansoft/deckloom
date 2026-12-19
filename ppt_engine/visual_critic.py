"""Automated Visual Critic & Self-Iteration Loop for DeckLoom HTML/Tailwind Decks.

Implements the PPTAgent-style reflective review loop using local headless Chrome:
1. Render every slide at 1280×720 (2× Retina) with zero LibreOffice dependency.
2. Run deterministic pixel/hygiene checks (blank canvas, extreme darkness/brightness,
   aspect ratio, missing assets, file size sanity).
3. Check layout polarity rhythm (`dark -> split -> light -> dark...`) to prevent
   monotonous consecutive slide templates.
4. Persist every run's structured JSON report into an append-only iteration log
   (`iteration_log.jsonl`) so quality improvements are tracked across iterations.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

from PIL import Image, ImageStat


DEFAULT_CHROME_PATHS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
)


@dataclass
class SlideAudit:
    slide_index: int
    screenshot_path: str
    width: int
    height: int
    mean_luminance: float
    luminance_std: float
    polarity: str  # "dark" | "light" | "balanced"
    score: float
    issues: list[str] = field(default_factory=list)


@dataclass
class DeckIterationReport:
    deck_path: str
    timestamp: str
    slide_count: int
    avg_score: float
    polarity_rhythm: list[str]
    monotony_warnings: list[str]
    passed: bool
    slides: list[SlideAudit] = field(default_factory=list)


def find_chrome() -> Optional[str]:
    for p in DEFAULT_CHROME_PATHS:
        if Path(p).exists():
            return p
    return None


def count_slides_in_html(html_path: Path) -> int:
    text = html_path.read_text(encoding="utf-8", errors="ignore")
    matches = re.findall(r'<section[^>]*class="[^"]*\bslide\b[^"]*"', text)
    return max(1, len(matches))


def render_html_slide_png(
    html_path: Path,
    slide_index: int,
    output_png: Path,
    *,
    chrome_bin: str,
    width: int = 1280,
    height: int = 720,
    dpr: int = 2,
    timeout_s: int = 30,
) -> Path:
    output_png.parent.mkdir(parents=True, exist_ok=True)
    url = f"file://{html_path.resolve()}?slide={slide_index}"
    cmd = [
        chrome_bin,
        "--headless=new",
        "--disable-gpu",
        f"--window-size={width},{height}",
        f"--force-device-scale-factor={dpr}",
        "--hide-scrollbars",
        "--virtual-time-budget=4000",
        f"--screenshot={output_png}",
        url,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout_s)
    return output_png


def audit_slide_png(slide_index: int, png_path: Path) -> SlideAudit:
    with Image.open(png_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        gray = rgb.convert("L")
        stat = ImageStat.Stat(gray)
        mean_l = float(stat.mean[0])
        std_l = float(stat.stddev[0])

    # Classify visual polarity from mean luminance
    if mean_l < 65:
        polarity = "dark"
    elif mean_l > 195:
        polarity = "light"
    else:
        polarity = "balanced"

    issues: list[str] = []
    score = 10.0

    # Check exact 16:9 ratio
    ratio = w / float(max(1, h))
    if abs(ratio - (16.0 / 9.0)) > 0.03:
        issues.append(f"Unexpected aspect ratio {ratio:.2f} (expected 1.78)")
        score -= 2.0

    # Blank or near-empty slide check
    if std_l < 8.0:
        issues.append(f"Very low visual contrast (std={std_l:.1f}); slide may be blank or broken")
        score -= 4.0
    elif std_l < 18.0:
        issues.append(f"Low visual contrast (std={std_l:.1f}); strengthen visual hierarchy")
        score -= 1.0

    # Tiny file size check (often signals failed image load)
    if png_path.stat().st_size < 15_000:
        issues.append(f"Suspiciously small PNG ({png_path.stat().st_size} bytes)")
        score -= 2.0

    return SlideAudit(
        slide_index=slide_index,
        screenshot_path=str(png_path),
        width=w,
        height=h,
        mean_luminance=round(mean_l, 1),
        luminance_std=round(std_l, 1),
        polarity=polarity,
        score=round(max(0.0, score), 2),
        issues=issues,
    )


def run_visual_iteration(
    html_path: Path,
    output_dir: Path,
    *,
    log_path: Optional[Path] = None,
    pass_threshold: float = 8.5,
) -> DeckIterationReport:
    """Render every slide, audit quality + rhythm, and append metrics to iteration log."""
    chrome = find_chrome()
    if not chrome:
        raise RuntimeError("No local Chrome/Chromium binary found for headless screenshot auditing.")

    n_slides = count_slides_in_html(html_path)
    audits: list[SlideAudit] = []
    for idx in range(1, n_slides + 1):
        png = output_dir / f"slide_{idx}.png"
        render_html_slide_png(html_path, idx, png, chrome_bin=chrome)
        audits.append(audit_slide_png(idx, png))

    rhythm = [a.polarity for a in audits]
    monotony_warnings: list[str] = []
    # Flag 3+ identical polarities in a row on body slides
    for i in range(len(rhythm) - 2):
        if rhythm[i] == rhythm[i + 1] == rhythm[i + 2]:
            monotony_warnings.append(
                f"Slides {i+1}-{i+3} share '{rhythm[i]}' polarity — flip one slide for better visual rhythm."
            )

    avg_score = round(sum(a.score for a in audits) / max(1, len(audits)), 2)
    if monotony_warnings:
        avg_score = round(max(0.0, avg_score - 0.5 * len(monotony_warnings)), 2)

    all_issues = sum(len(a.issues) for a in audits) + len(monotony_warnings)
    report = DeckIterationReport(
        deck_path=str(html_path),
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        slide_count=n_slides,
        avg_score=avg_score,
        polarity_rhythm=rhythm,
        monotony_warnings=monotony_warnings,
        passed=(avg_score >= pass_threshold and all_issues == 0),
        slides=audits,
    )

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(report), ensure_ascii=False) + "\n")

    return report
