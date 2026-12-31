"""Fast, zero-dependency repository health gate (pstack-inspired ratchet).

Checks:
1. File-size ratchet: no Python file may cross 1,000 lines, and existing
   grandfathered files in scripts/file_size_baseline.json may not grow.
2. Skill manifest hygiene: every skills/*/SKILL.md has YAML frontmatter
   with `name` matching its directory and a non-empty `description`.
3. Basic secret hygiene: fails if a literal .env file is tracked by git.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE_PATH = ROOT / "scripts" / "file_size_baseline.json"
FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
HARDCODED_PATH_RE = re.compile(r"(/Users/[^/\"'\s]+/|C:\\\\Users\\\\[^\\\\\"'\s]+\\\\)")


def check_file_sizes() -> list[str]:
    errors: list[str] = []
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    max_lines = int(baseline["max_lines_default"])
    grandfathered: dict[str, int] = baseline["grandfathered"]

    web_src = ROOT / "web" / "src"
    web_candidates = [
        p for p in web_src.rglob("*") if p.is_file() and p.suffix in (".ts", ".tsx")
    ] if web_src.is_dir() else []
    candidates = [ROOT / "server.py", *(ROOT / "ppt_engine").glob("*.py"), *web_candidates]
    for path in sorted(candidates):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        lines = len(path.read_text(encoding="utf-8").splitlines())
        limit = grandfathered.get(rel, max_lines)
        if lines > limit:
            kind = "grandfathered ceiling" if rel in grandfathered else f"{max_lines}-line cap"
            errors.append(
                f"[size] {rel}: {lines} lines exceeds {kind} ({limit}). "
                "Extract a focused helper/module before adding more code."
            )
    return errors


def check_skills() -> list[str]:
    errors: list[str] = []
    skills_dir = ROOT / "skills"
    if not skills_dir.is_dir():
        return ["[skills] skills/ directory not found."]

    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        rel = skill_md.relative_to(ROOT).as_posix()
        text = skill_md.read_text(encoding="utf-8")
        match = FRONTMATTER_RE.match(text)
        if not match:
            errors.append(f"[skills] {rel}: missing YAML frontmatter.")
            continue
        fm = match.group(1)
        expected_name = skill_md.parent.name
        if not re.search(rf"^name:\s*{re.escape(expected_name)}\s*$", fm, re.MULTILINE):
            errors.append(f"[skills] {rel}: frontmatter 'name' must match '{expected_name}'.")
        desc = re.search(r"^description:\s*(.+)$", fm, re.MULTILINE)
        if not desc or not desc.group(1).strip():
            errors.append(f"[skills] {rel}: missing or empty 'description'.")
    return errors


def check_tracked_env_files() -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return []
    errors: list[str] = []
    for tracked in result.stdout.splitlines():
        name = Path(tracked).name
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            errors.append(f"[secrets] Tracked env file detected: {tracked}")
    return errors


def check_hardcoded_user_paths() -> list[str]:
    errors: list[str] = []
    self_path = Path(__file__).resolve()
    candidates = [
        ROOT / "server.py",
        *(ROOT / "ppt_engine").glob("*.py"),
        *(ROOT / "scripts").glob("*.py"),
    ]
    for path in sorted(candidates):
        if not path.is_file() or path.resolve() == self_path:
            continue
        rel = path.relative_to(ROOT).as_posix()
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if HARDCODED_PATH_RE.search(line):
                errors.append(
                    f"[portability] {rel}:{lineno}: hardcoded user home path detected. "
                    "Use Path.home(), env vars, or shutil.which() instead."
                )
    return errors


def main() -> int:
    errors = [
        *check_file_sizes(),
        *check_skills(),
        *check_tracked_env_files(),
        *check_hardcoded_user_paths(),
    ]
    if errors:
        print("Repo health check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("Repo health check OK (file-size ratchet, skill manifests, tracked .env, portable paths).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
