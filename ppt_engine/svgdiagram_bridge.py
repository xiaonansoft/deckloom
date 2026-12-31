"""Optional local bridge to `svgdiagram-ai` (1,073 deterministic SVG diagram templates).

Zero API keys, zero browser, zero network calls once cached.
If Node.js / `npx` is unavailable on the host, helpers fail loudly with a clear
RuntimeError or return None when `optional=True`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Literal, Optional


DEFAULT_NODE_NPX_CANDIDATES = (
    str(Path.home() / ".local" / "node22" / "bin" / "npx"),
    "/opt/homebrew/bin/npx",
    "/usr/local/bin/npx",
)


def find_npx() -> Optional[str]:
    found = shutil.which("npx")
    if found:
        return found
    for c in DEFAULT_NODE_NPX_CANDIDATES:
        if Path(c).exists():
            return c
    return None


def render_svgdiagram(
    design_id: str,
    parameters: dict[str, Any],
    output_svg: Path,
    *,
    style: Literal["clean", "mono", "color"] = "clean",
    appearance: Literal["light", "dark"] = "dark",
    timeout_s: int = 90,
) -> Path:
    """Render any `svgdiagram` template locally from JSON parameters into a crisp SVG."""
    npx = find_npx()
    if not npx:
        raise RuntimeError("`npx` not found. Install Node.js 20+ to render local svgdiagram templates.")

    output_svg.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(parameters, tf, ensure_ascii=False)
        param_path = Path(tf.name)

    try:
        cmd = [
            npx,
            "-y",
            "svgdiagram-ai",
            "render",
            design_id,
            "--parameters",
            str(param_path),
            "--style",
            style,
            "--appearance",
            appearance,
            "--out",
            str(output_svg),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout_s)
    finally:
        param_path.unlink(missing_ok=True)

    return output_svg
