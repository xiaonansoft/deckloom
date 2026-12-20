"""Paper Method Text -> Deterministic Auto-Layout FigureManifest Generator.

Follows the strict separation of concerns used by top research-diagram agents:
- The semantic extractor (LLM or deterministic parser) outputs ONLY logical
  topology: zones (columns/stages), nodes, edges, title, and caption.
- Deterministic Python owns ALL geometry: canvas sizing, column widths, node
  spacing, font auto-fit, color themes (dark deck vs. white Nature/NeurIPS
  journal submission), and connector placement — guaranteeing zero overlaps.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Optional

from .figure_manifest import (
    FigureCanvas,
    FigureEdge,
    FigureManifest,
    FigureNode,
    FigureZone,
    export_figure_package,
)


ThemeName = Literal["nature_light", "midnight_arch", "swiss_cobalt"]


@dataclass(frozen=True)
class FigureTheme:
    name: str
    canvas_bg: str
    title_color: str
    subtitle_color: str
    zone_fill: str
    zone_stroke: str
    zone_label: str
    node_fill: str
    node_stroke: str
    node_text: str
    node_muted: str
    highlight_fill: str
    highlight_stroke: str
    highlight_text: str
    highlight_muted: str
    accents: tuple[str, ...]
    edge_default: str
    edge_dashed: str


THEMES: dict[str, FigureTheme] = {
    "nature_light": FigureTheme(
        name="nature_light",
        canvas_bg="#FFFFFF",
        title_color="#0F172A",
        subtitle_color="#475569",
        zone_fill="#F8FAFC",
        zone_stroke="#CBD5E1",
        zone_label="#475569",
        node_fill="#FFFFFF",
        node_stroke="#94A3B8",
        node_text="#0F172A",
        node_muted="#475569",
        highlight_fill="#0F766E",
        highlight_stroke="#0D9488",
        highlight_text="#FFFFFF",
        highlight_muted="#CCFBF1",
        accents=("#0F766E", "#1D4ED8", "#7C3AED", "#B45309"),
        edge_default="#334155",
        edge_dashed="#0F766E",
    ),
    "midnight_arch": FigureTheme(
        name="midnight_arch",
        canvas_bg="#0B1120",
        title_color="#F8FAFC",
        subtitle_color="#94A3B8",
        zone_fill="#111C34",
        zone_stroke="#243452",
        zone_label="#94A3B8",
        node_fill="#162440",
        node_stroke="#334155",
        node_text="#F8FAFC",
        node_muted="#94A3B8",
        highlight_fill="#10B981",
        highlight_stroke="#34D399",
        highlight_text="#052E16",
        highlight_muted="#064E3B",
        accents=("#38BDF8", "#60A5FA", "#818CF8", "#34D399"),
        edge_default="#64748B",
        edge_dashed="#38BDF8",
    ),
    "swiss_cobalt": FigureTheme(
        name="swiss_cobalt",
        canvas_bg="#F8FAFC",
        title_color="#090D16",
        subtitle_color="#475569",
        zone_fill="#EFF6FF",
        zone_stroke="#93C5FD",
        zone_label="#1E40AF",
        node_fill="#FFFFFF",
        node_stroke="#3B82F6",
        node_text="#0F172A",
        node_muted="#475569",
        highlight_fill="#1D4ED8",
        highlight_stroke="#1E40AF",
        highlight_text="#FFFFFF",
        highlight_muted="#DBEAFE",
        accents=("#1D4ED8", "#0284C7", "#4F46E5", "#0F766E"),
        edge_default="#1E3A8A",
        edge_dashed="#0284C7",
    ),
}


@dataclass
class LogicalNode:
    id: str
    title: str
    subtitle: str = ""
    stage: int = 0
    kind: Literal["box", "pill", "callout", "formula"] = "box"
    highlight: bool = False
    image_path: Optional[str] = None


@dataclass
class LogicalEdge:
    source: str
    target: str
    label: str = ""
    dashed: bool = False


@dataclass
class LogicalFigureSpec:
    """Coordinate-free semantic blueprint (safe for LLMs to emit directly)."""

    title: str
    subtitle: str = ""
    stages: list[str] = field(default_factory=list)
    nodes: list[LogicalNode] = field(default_factory=list)
    edges: list[LogicalEdge] = field(default_factory=list)
    caption: str = ""
    source_note: str = "DeckLoom Auto-Layout v1"


def _fit_font_size(text: str, box_w: float, base: float = 14.0, minimum: float = 9.5) -> float:
    """Conservative width heuristic so labels never touch or overflow node borders."""
    if not text:
        return base
    usable_w = max(24.0, box_w - 28.0)
    est_char_factor = 0.56
    needed = len(text) * base * est_char_factor
    if needed <= usable_w:
        return base
    fitted = usable_w / max(1.0, len(text) * est_char_factor)
    return round(max(minimum, min(base, fitted)), 1)


def layout_logical_spec(
    spec: LogicalFigureSpec,
    *,
    theme: ThemeName = "nature_light",
    width: int = 1280,
    height: int = 720,
) -> FigureManifest:
    """Convert a coordinate-free LogicalFigureSpec into a zero-overlap FigureManifest."""
    th = THEMES.get(theme, THEMES["nature_light"])

    # Determine number of stages
    max_stage_idx = max((n.stage for n in spec.nodes), default=0)
    num_stages = max(1, len(spec.stages), max_stage_idx + 1)
    stage_labels = list(spec.stages) + [f"Stage {i + 1}" for i in range(len(spec.stages), num_stages)]

    # Group nodes by stage
    buckets: list[list[LogicalNode]] = [[] for _ in range(num_stages)]
    for n in spec.nodes:
        idx = max(0, min(num_stages - 1, n.stage))
        buckets[idx].append(n)

    # Outer margins & zone geometry
    margin_x = 56.0
    top_y = 118.0
    bottom_margin = 68.0
    zone_gap = 34.0
    zone_h = max(240.0, height - top_y - bottom_margin)
    total_zones_w = width - 2 * margin_x - zone_gap * (num_stages - 1)
    zone_w = total_zones_w / num_stages

    zones: list[FigureZone] = []
    nodes: list[FigureNode] = []
    node_stage_map: dict[str, int] = {}

    for s_idx in range(num_stages):
        zx = margin_x + s_idx * (zone_w + zone_gap)
        accent = th.accents[s_idx % len(th.accents)]
        zones.append(
            FigureZone(
                id=f"stage_{s_idx}",
                label=stage_labels[s_idx],
                x=round(zx, 1),
                y=round(top_y, 1),
                w=round(zone_w, 1),
                h=round(zone_h, 1),
                fill=th.zone_fill,
                stroke=th.zone_stroke,
                label_color=th.zone_label,
                dashed=True,
                radius=14.0,
            )
        )

        col_nodes = buckets[s_idx]
        if not col_nodes:
            continue

        pad_x = 20.0
        pad_top = 46.0
        pad_bot = 24.0
        avail_h = zone_h - pad_top - pad_bot
        n_count = len(col_nodes)
        v_gap = 36.0 if n_count <= 3 else (26.0 if n_count == 4 else 18.0)
        raw_h = (avail_h - v_gap * (n_count - 1)) / n_count
        node_h = max(46.0, min(86.0, raw_h))

        # Vertically center the stack inside the zone
        stack_h = n_count * node_h + v_gap * (n_count - 1)
        start_y = top_y + pad_top + max(0.0, (avail_h - stack_h) / 2.0)

        for r_idx, ln in enumerate(col_nodes):
            nw = zone_w - 2 * pad_x
            nx = zx + pad_x
            nh = min(node_h, 52.0) if ln.kind == "pill" else node_h
            ny = start_y + r_idx * (node_h + v_gap) + (node_h - nh) / 2.0

            if ln.highlight:
                fill, stroke = th.highlight_fill, th.highlight_stroke
                tcol, mcol = th.highlight_text, th.highlight_muted
                bar = None
            elif ln.kind == "formula":
                fill, stroke = th.zone_fill, accent
                tcol, mcol = accent, th.node_muted
                bar = None
            else:
                fill, stroke = th.node_fill, th.node_stroke
                tcol, mcol = th.node_text, th.node_muted
                bar = accent if ln.kind != "pill" else None

            base_fs = 10.8 if ln.kind == "formula" else (13.0 if ln.kind == "pill" else 14.5)
            fs = _fit_font_size(ln.title, nw, base=base_fs, minimum=9.2)
            sfs = _fit_font_size(ln.subtitle, nw, base=11.5, minimum=9.0)

            nodes.append(
                FigureNode(
                    id=ln.id,
                    title=ln.title,
                    subtitle=ln.subtitle,
                    x=round(nx, 1),
                    y=round(ny, 1),
                    w=round(nw, 1),
                    h=round(nh, 1),
                    fill=fill,
                    stroke=stroke,
                    text_color=tcol,
                    muted_color=mcol,
                    accent_bar=bar,
                    radius=10.0,
                    font_size=fs,
                    subtitle_size=sfs,
                    kind=ln.kind,
                    image_path=ln.image_path,
                )
            )
            node_stage_map[ln.id] = s_idx

    # Build edges with smart side selection & lane-staggered gutter routing
    node_pos = {n.id: n for n in nodes}
    edges: list[FigureEdge] = []
    skip_lane_idx = 0
    pair_edge_counts: dict[tuple[int, int], int] = {}
    for le in spec.edges:
        if le.source in node_pos and le.target in node_pos:
            pair = (node_stage_map[le.source], node_stage_map[le.target])
            if abs(pair[1] - pair[0]) == 1:
                pair_edge_counts[pair] = pair_edge_counts.get(pair, 0) + 1
    pair_edge_seen: dict[tuple[int, int], int] = {}

    for le in spec.edges:
        if le.source not in node_pos or le.target not in node_pos:
            continue
        s_stage = node_stage_map[le.source]
        t_stage = node_stage_map[le.target]
        src_n = node_pos[le.source]
        dst_n = node_pos[le.target]
        color = th.edge_dashed if le.dashed else th.edge_default

        waypoints: list[list[float]] = []
        if s_stage == t_stage:
            if src_n.y < dst_n.y:
                from_side, to_side = "bottom", "top"
            else:
                from_side, to_side = "top", "bottom"
        elif abs(t_stage - s_stage) == 1:
            if t_stage > s_stage:
                from_side, to_side = "right", "left"
                p0_x, p0_y = src_n.x + src_n.w, src_n.y + src_n.h / 2
                p3_x, p3_y = dst_n.x, dst_n.y + dst_n.h / 2
            else:
                from_side, to_side = "left", "right"
                p0_x, p0_y = src_n.x, src_n.y + src_n.h / 2
                p3_x, p3_y = dst_n.x + dst_n.w, dst_n.y + dst_n.h / 2
            pair = (s_stage, t_stage)
            total_in_pair = pair_edge_counts.get(pair, 1)
            seen_idx = pair_edge_seen.get(pair, 0)
            pair_edge_seen[pair] = seen_idx + 1
            if total_in_pair > 1 and abs(p0_y - p3_y) >= 1.5:
                # Stagger vertical rails inside the gutter so arrows never collide
                base_mx = (p0_x + p3_x) / 2
                spread = min(zone_gap * 0.65, 22.0)
                offset = ((seen_idx / max(1, total_in_pair - 1)) - 0.5) * spread
                mx = round(base_mx + offset, 1)
                waypoints = [[mx, round(p0_y, 1)], [mx, round(p3_y, 1)]]
        else:
            # Skip-stage arrow: route cleanly along the bottom gutter so it never slices through middle boxes
            gutter_y = round(top_y + zone_h + 18.0 + (skip_lane_idx % 2) * 14.0, 1)
            skip_lane_idx += 1
            from_side, to_side = "bottom", "bottom"
            waypoints = [
                [round(src_n.x + src_n.w / 2, 1), gutter_y],
                [round(dst_n.x + dst_n.w / 2, 1), gutter_y],
            ]

        edges.append(
            FigureEdge(
                source=le.source,
                target=le.target,
                label=le.label,
                color=color,
                width=1.8,
                dashed=le.dashed,
                from_side=from_side,
                to_side=to_side,
                route="ortho",
                label_bg=th.canvas_bg,
                label_color=th.title_color,
                waypoints=waypoints,
            )
        )

    return FigureManifest(
        canvas=FigureCanvas(
            width=width,
            height=height,
            bg=th.canvas_bg,
            title=spec.title,
            subtitle=spec.subtitle,
            title_color=th.title_color,
            subtitle_color=th.subtitle_color,
            accent=th.accents[0],
        ),
        zones=zones,
        nodes=nodes,
        edges=edges,
        caption=spec.caption,
        source_note=spec.source_note,
    )


def build_prompt_for_logical_spec(method_text: str, *, max_stages: int = 4) -> str:
    """Prompt that forces any LLM to return ONLY coordinate-free JSON topology."""
    return (
        "Extract a publication-quality scientific architecture diagram specification "
        "from the paper method text below. Return ONLY valid JSON with this exact schema "
        "(NO pixel coordinates, NO markdown fences):\n"
        "{\n"
        '  "title": "Concise figure title",\n'
        '  "subtitle": "One-line takeaway explaining the diagram",\n'
        f'  "stages": ["Stage 1", "Stage 2", "... (2 to {max_stages} stages)"],\n'
        '  "nodes": [\n'
        '    {"id": "snake_id", "title": "Short title", "subtitle": "Key dim/detail", '
        '"stage": 0, "kind": "box|pill|formula", "highlight": false}\n'
        "  ],\n"
        '  "edges": [\n'
        '    {"source": "id_a", "target": "id_b", "label": "optional tensor", "dashed": false}\n'
        "  ],\n"
        '  "caption": "Short figure caption citing the method."\n'
        "}\n\n"
        "Method text:\n"
        f"{method_text.strip()}\n"
    )


def parse_logical_spec_json(raw_text: str) -> LogicalFigureSpec:
    """Parse LLM JSON response (tolerating accidental ```json fences)."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    data: dict[str, Any] = json.loads(cleaned)
    nodes = [LogicalNode(**n) for n in data.get("nodes", [])]
    edges = [LogicalEdge(**e) for e in data.get("edges", [])]
    return LogicalFigureSpec(
        title=data.get("title", "Method Architecture"),
        subtitle=data.get("subtitle", ""),
        stages=list(data.get("stages", [])),
        nodes=nodes,
        edges=edges,
        caption=data.get("caption", ""),
        source_note=data.get("source_note", "DeckLoom Auto-Layout v1"),
    )


def export_method_figure(
    spec: LogicalFigureSpec,
    output_dir: Path,
    *,
    theme: ThemeName = "nature_light",
    render_preview: bool = True,
) -> dict[str, Path]:
    """One-call helper: LogicalFigureSpec -> Manifest -> SVG + PPTX + Preview + Report."""
    manifest = layout_logical_spec(spec, theme=theme)
    return export_figure_package(manifest, output_dir, render_preview=render_preview)
