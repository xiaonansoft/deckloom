"""Unit tests for deterministic FigureManifest -> SVG + Native PPTX + Report pipeline."""

from pathlib import Path

from pptx import Presentation

from ppt_engine.figure_manifest import (
    FigureCanvas,
    FigureEdge,
    FigureManifest,
    FigureNode,
    FigureZone,
    export_figure_package,
    render_editable_svg,
    validate_manifest,
)


def _sample_manifest() -> FigureManifest:
    return FigureManifest(
        canvas=FigureCanvas(width=960, height=540, title="Sample Architecture"),
        zones=[FigureZone(id="z1", label="Core", x=40, y=90, w=880, h=380)],
        nodes=[
            FigureNode(id="a", title="Encoder", subtitle="6 layers", x=80, y=220, w=200, h=72),
            FigureNode(id="b", title="Decoder", subtitle="6 layers", x=420, y=220, w=200, h=72),
            FigureNode(id="c", title="Head", x=720, y=230, w=160, h=52, kind="pill"),
        ],
        edges=[
            FigureEdge(source="a", target="b", label="K, V", dashed=True),
            FigureEdge(
                source="b",
                target="c",
                waypoints=[[620, 256], [670, 256]],
            ),
        ],
        caption="Test caption",
        source_note="Unit test",
    )


def test_validate_manifest_clean_and_warnings():
    clean = _sample_manifest()
    assert validate_manifest(clean) == []

    bad = _sample_manifest()
    bad.nodes.append(FigureNode(id="a", title="Overlap", x=90, y=230, w=120, h=60))
    bad.edges.append(FigureEdge(source="a", target="missing"))
    warnings = validate_manifest(bad)
    assert any("Duplicate node id" in w for w in warnings)
    assert any("Overlapping nodes" in w for w in warnings)
    assert any("missing target node" in w for w in warnings)


def test_export_figure_package_roundtrip(tmp_path: Path):
    m = _sample_manifest()
    artifacts = export_figure_package(m, tmp_path / "pkg", render_preview=False)

    assert set(artifacts.keys()) == {"blueprint", "svg", "pptx", "report"}
    for p in artifacts.values():
        assert p.exists() and p.stat().st_size > 0

    reloaded = FigureManifest.load_json(artifacts["blueprint"])
    assert len(reloaded.nodes) == 3
    assert len(reloaded.edges) == 2

    svg_text = artifacts["svg"].read_text(encoding="utf-8")
    assert "<svg" in svg_text
    assert "<marker" in svg_text
    assert "Encoder" in svg_text
    assert "K, V" in svg_text

    prs = Presentation(str(artifacts["pptx"]))
    assert len(prs.slides) == 1
    all_text = "\n".join(
        sh.text_frame.text for sh in prs.slides[0].shapes if sh.has_text_frame
    )
    assert "Encoder" in all_text
    assert "Decoder" in all_text
    assert "Sample Architecture" in all_text

    report = artifacts["report"].read_text(encoding="utf-8")
    assert "[PASS]" in report
    assert "100.0%" in report


def test_render_editable_svg_escapes_xml():
    m = FigureManifest(
        canvas=FigureCanvas(title="A & B <test>"),
        nodes=[FigureNode(id="n1", title="x < y & z", x=50, y=100, w=200, h=60)],
    )
    svg = render_editable_svg(m)
    assert "A &amp; B &lt;test&gt;" in svg
    assert "x &lt; y &amp; z" in svg


def test_journal_presets_and_report(tmp_path: Path):
    from ppt_engine.figure_manifest import JOURNAL_PRESETS, resolve_journal_preset

    assert "nature_single" in JOURNAL_PRESETS
    assert "cell_double" in JOURNAL_PRESETS
    assert "science_double" in JOURNAL_PRESETS

    info = resolve_journal_preset("nature_double", aspect_ratio=16 / 9, dpi=300)
    assert info["width_mm"] == 183.0
    assert info["width_px"] > 2000

    artifacts = export_figure_package(
        _sample_manifest(),
        tmp_path / "journal_pkg",
        render_preview=False,
        journal_preset="nature_double",
    )
    report = artifacts["report"].read_text(encoding="utf-8")
    assert "Nature — Double Column (183 mm)" in report
    assert "300 DPI" in report
