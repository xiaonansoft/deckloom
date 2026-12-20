"""Unit tests for method_to_manifest auto-layout and raster_to_svg bridge."""

from pathlib import Path
import pytest

from ppt_engine.figure_manifest import validate_manifest
from ppt_engine.method_to_manifest import (
    LogicalEdge,
    LogicalFigureSpec,
    LogicalNode,
    build_prompt_for_logical_spec,
    export_method_figure,
    layout_logical_spec,
    parse_logical_spec_json,
)
from ppt_engine.raster_to_svg import raster_to_svg


def _spec_with_skip_and_parallel_edges() -> LogicalFigureSpec:
    return LogicalFigureSpec(
        title="Test Auto-Layout",
        stages=["Input", "Middle", "Output"],
        nodes=[
            LogicalNode(id="x", title="Input X", stage=0),
            LogicalNode(id="a", title="Branch A", stage=1),
            LogicalNode(id="b", title="Branch B", stage=1),
            LogicalNode(id="y", title="Output Y", stage=2, highlight=True),
        ],
        edges=[
            LogicalEdge(source="x", target="a"),
            LogicalEdge(source="x", target="b", dashed=True),
            LogicalEdge(source="a", target="y"),
            LogicalEdge(source="b", target="y"),
            LogicalEdge(source="x", target="y", label="skip", dashed=True),
        ],
    )


@pytest.mark.parametrize("theme", ["nature_light", "midnight_arch", "swiss_cobalt"])
def test_autolayout_zero_overlaps_all_themes(theme: str):
    manifest = layout_logical_spec(_spec_with_skip_and_parallel_edges(), theme=theme)
    assert validate_manifest(manifest) == []
    assert len(manifest.zones) == 3
    assert len(manifest.nodes) == 4
    assert len(manifest.edges) == 5

    # Skip-stage edge uses bottom gutter waypoints
    skip_edge = next(e for e in manifest.edges if e.label == "skip")
    assert len(skip_edge.waypoints) == 2

    # Parallel edges between adjacent stages are staggered onto distinct x rails
    out_edges = [e for e in manifest.edges if e.source == "x" and e.target in ("a", "b")]
    assert len(out_edges) == 2
    assert out_edges[0].waypoints[0][0] != out_edges[1].waypoints[0][0]


def test_parse_logical_spec_json_with_fences():
    raw = """```json
    {
      "title": "Demo",
      "stages": ["S1", "S2"],
      "nodes": [{"id": "n1", "title": "A", "stage": 0}, {"id": "n2", "title": "B", "stage": 1}],
      "edges": [{"source": "n1", "target": "n2"}]
    }
    ```"""
    spec = parse_logical_spec_json(raw)
    assert spec.title == "Demo"
    assert len(spec.nodes) == 2
    assert len(spec.edges) == 1


def test_build_prompt_contains_method_text():
    prompt = build_prompt_for_logical_spec("We apply low-rank decomposition B A.")
    assert "low-rank decomposition" in prompt
    assert "NO pixel coordinates" in prompt


def test_export_method_figure_no_preview(tmp_path: Path):
    artifacts = export_method_figure(
        _spec_with_skip_and_parallel_edges(),
        tmp_path / "lora_out",
        theme="nature_light",
        render_preview=False,
    )
    assert set(artifacts.keys()) == {"blueprint", "svg", "pptx", "report"}
    assert "[PASS]" in artifacts["report"].read_text(encoding="utf-8")


def test_raster_to_svg_missing_file(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        raster_to_svg(tmp_path / "missing.png", tmp_path / "out.svg")
