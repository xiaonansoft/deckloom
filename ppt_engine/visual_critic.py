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

import base64
import io
import json
import os
import re
import subprocess
import time
import urllib.request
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
    vlm_checks: dict[str, bool] = field(default_factory=dict)
    vlm_score: Optional[float] = None
    vlm_issues: list[str] = field(default_factory=list)
    vlm_exact_fix: str = ""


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


# ---------------------------------------------------------------------------
# VLM-as-a-Judge Checklist Rubric (PresentBench / PPTAgent / mllm-ui-judge)
# ---------------------------------------------------------------------------

DOMAIN_RUBRIC_ITEMS: dict[str, list[tuple[str, str]]] = {
    "keynote_obsidian": [
        ("figures_and_formulas_crisp", "Any diagram, chart, or mathematical equation is sharp, unclipped, and visually centered."),
    ],
    "nature_editorial": [
        ("scientific_rigor_visual", "Scientific figures, labels, and captions are legible, unclipped, and cleanly spaced."),
    ],
    "swiss_cobalt": [
        ("metrics_and_table_aligned", "KPI numbers and table columns align strictly on a crisp grid with unambiguous units."),
    ],
    "kinetic_studio": [
        ("hero_focus_singular", "Slide communicates one bold visual takeaway without visual clutter."),
    ],
}

UNIVERSAL_RUBRIC_ITEMS: list[tuple[str, str]] = [
    ("no_overlap", "Zero text-on-text or element-on-element overlap anywhere on the slide."),
    ("no_edge_clipping", "No headline, body line, diagram, caption, or page number is clipped by slide edges."),
    ("high_contrast_readable", "All body text, labels, and metadata have strong contrast against their background."),
    ("balanced_whitespace", "Whitespace feels intentional and balanced — neither cramped nor awkwardly empty."),
    ("clear_visual_hierarchy", "Eye moves immediately from focal point (title/KPI/hero) to supporting details."),
    ("not_generic_card_soup", "Layout feels editorial and bespoke, not cluttered with repetitive rounded white boxes."),
    ("zero_placeholder_artifacts", "No lorem ipsum, broken image icons, stray markup, dummy QR codes, or clipped labels."),
]


def _build_rubric_prompt(domain_id: str, slide_index: int, slide_count: int) -> str:
    items = UNIVERSAL_RUBRIC_ITEMS + DOMAIN_RUBRIC_ITEMS.get(domain_id, [])
    checklist_lines = "\n".join(f'- "{k}": {desc}' for k, desc in items)
    return (
        f"You are a strict executive presentation design critic (Slide {slide_index}/{slide_count}, "
        f"style={domain_id}). Inspect this 16:9 slide screenshot ruthlessly for real pixel defects.\n\n"
        f"Evaluate every binary checklist item (true = strictly passes, false = any flaw at all):\n"
        f"{checklist_lines}\n\n"
        "Respond with STRICT JSON ONLY (no markdown fences):\n"
        "{\n"
        '  "checks": {"<key>": true/false, ...},\n'
        '  "issues": ["specific concrete pixel defect with location, e.g. Slide 4 diagram top arrow touches label", ...],\n'
        '  "exact_fix": "one concise CSS/Tailwind/layout edit to fix the worst defect, or empty string if flawless"\n'
        "}"
    )


def _encode_image_for_vlm(png_path: Path, max_w: int = 1024, quality: int = 80) -> str:
    """Downscale 2x retina PNGs to crisp 1024px JPEG so VLM calls stay fast & reliable."""
    with Image.open(png_path) as im:
        rgb = im.convert("RGB")
        if rgb.width > max_w:
            new_h = int(rgb.height * (max_w / float(rgb.width)))
            rgb = rgb.resize((max_w, new_h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=quality, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def call_vlm_checklist_judge(
    png_path: Path,
    *,
    slide_index: int,
    slide_count: int,
    domain_id: str = "keynote_obsidian",
    api_key: str,
    base_url: str = "https://ark.cn-beijing.volces.com/api/v3",
    model: str = "doubao-seed-2-1-pro-260915",
    timeout_s: int = 25,
    max_retries: int = 2,
) -> dict:
    """Evaluate a single rendered slide screenshot with a strict binary Yes/No VLM rubric."""
    b64 = _encode_image_for_vlm(png_path)
    prompt = _build_rubric_prompt(domain_id, slide_index, slide_count)
    payload = json.dumps({
        "model": model,
        "temperature": 0.1,
        "max_tokens": 500,
        "thinking": {"type": "disabled"},
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                ],
            }
        ],
    }).encode("utf-8")

    last_err: Optional[Exception] = None
    data = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(
            f"{base_url.rstrip('/')}/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except Exception as exc:
            last_err = exc
            if attempt < max_retries:
                time.sleep(1.0)
    if data is None:
        raise RuntimeError(f"VLM judge failed after {max_retries + 1} attempts: {last_err}")

    raw = data["choices"][0]["message"]["content"].strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    parsed = json.loads(raw)

    checks = {str(k): bool(v) for k, v in (parsed.get("checks") or {}).items()}
    total = max(1, len(checks))
    passed_count = sum(1 for v in checks.values() if v)
    score = round(10.0 * passed_count / total, 2)
    return {
        "checks": checks,
        "score": score,
        "issues": [str(x) for x in (parsed.get("issues") or []) if str(x).strip()],
        "exact_fix": str(parsed.get("exact_fix") or "").strip(),
    }


def apply_vlm_judge_to_report(
    report: DeckIterationReport,
    *,
    domain_id: str = "keynote_obsidian",
    api_key: Optional[str] = None,
    base_url: str = "https://ark.cn-beijing.volces.com/api/v3",
    model: str = "doubao-seed-2-1-pro-260915",
    log_path: Optional[Path] = None,
    pass_threshold: float = 8.5,
) -> DeckIterationReport:
    """Run VLM checklist judge over every already-rendered slide in `report`."""
    key = api_key or os.environ.get("ARK_API_KEY", "")
    if not key:
        raise RuntimeError("Missing ARK_API_KEY for VLM checklist judge.")

    for sa in report.slides:
        res = call_vlm_checklist_judge(
            Path(sa.screenshot_path),
            slide_index=sa.slide_index,
            slide_count=report.slide_count,
            domain_id=domain_id,
            api_key=key,
            base_url=base_url,
            model=model,
        )
        sa.vlm_checks = res["checks"]
        sa.vlm_score = res["score"]
        sa.vlm_issues = res["issues"]
        sa.vlm_exact_fix = res["exact_fix"]

    vlm_scores = [sa.vlm_score for sa in report.slides if sa.vlm_score is not None]
    if vlm_scores:
        report.avg_score = round(sum(vlm_scores) / len(vlm_scores), 2)
    total_vlm_issues = sum(len(sa.vlm_issues) for sa in report.slides)
    report.passed = (report.avg_score >= pass_threshold and total_vlm_issues == 0 and not report.monotony_warnings)

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(report), ensure_ascii=False) + "\n")
    return report


def call_vlm_pairwise_judge(
    path_a: Path,
    path_b: Path,
    *,
    slide_index: int = 1,
    deck_context: str = "executive presentation",
    api_key: Optional[str] = None,
    base_url: str = "https://ark.cn-beijing.volces.com/api/v3",
    model: str = "doubao-seed-2-1-pro-260915",
    timeout_s: int = 30,
    max_retries: int = 2,
    randomize_order: bool = True,
) -> dict:
    """Blind A/B pairwise VLM judge for hill-climbing slide polish (keep wins, revert regressions)."""
    import random

    key = api_key or os.environ.get("ARK_API_KEY", "")
    if not key:
        raise RuntimeError("Missing ARK_API_KEY for VLM pairwise judge.")

    swapped = bool(randomize_order and random.random() < 0.5)
    first_path, second_path = (path_b, path_a) if swapped else (path_a, path_b)

    b64_1 = _encode_image_for_vlm(first_path)
    b64_2 = _encode_image_for_vlm(second_path)
    prompt = (
        f"You are a ruthless senior creative director (Apple Keynote / Stripe Press / Monocle level). "
        f"Compare Option A and Option B for Slide {slide_index} of {deck_context}. "
        "Judge strictly on visual tension, anti-template editorial restraint, typography scale contrast, "
        "baseline alignment, copy conciseness, and hierarchy.\n"
        "Respond with STRICT JSON ONLY (no markdown fences):\n"
        "{\n"
        '  "winner": "A" or "B",\n'
        '  "score_A": 0-10,\n'
        '  "score_B": 0-10,\n'
        '  "why_winner_beats_loser": "1-2 concise sentences",\n'
        '  "push_winner_higher": ["concrete polish 1", "concrete polish 2"]\n'
        "}"
    )
    payload = json.dumps({
        "model": model,
        "temperature": 0.1,
        "max_tokens": 500,
        "thinking": {"type": "disabled"},
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "text", "text": "OPTION A:"},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_1}"}},
                {"type": "text", "text": "OPTION B:"},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_2}"}},
            ],
        }],
    }).encode("utf-8")

    last_err: Optional[Exception] = None
    data = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(
            f"{base_url.rstrip('/')}/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except Exception as exc:
            last_err = exc
            if attempt < max_retries:
                time.sleep(1.0)
    if data is None:
        raise RuntimeError(f"VLM pairwise judge failed after {max_retries + 1} attempts: {last_err}")

    raw = data["choices"][0]["message"]["content"].strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    parsed = json.loads(raw)

    raw_win = str(parsed.get("winner", "A")).strip().upper()
    s1 = float(parsed.get("score_A", 0))
    s2 = float(parsed.get("score_B", 0))
    if swapped:
        winner_logical = "B" if raw_win == "A" else "A"
        score_a, score_b = s2, s1
    else:
        winner_logical = "A" if raw_win == "A" else "B"
        score_a, score_b = s1, s2

    return {
        "winner": winner_logical,
        "winner_path": str(path_a if winner_logical == "A" else path_b),
        "score_a": round(score_a, 2),
        "score_b": round(score_b, 2),
        "swapped_for_blindness": swapped,
        "why": str(parsed.get("why_winner_beats_loser", "")).strip(),
        "polish": [str(x) for x in (parsed.get("push_winner_higher") or []) if str(x).strip()],
    }
