"""Auto-layout demo: coordinate-free LoRA paper spec -> Nature-style SVG + PPTX + Preview."""

from pathlib import Path

from ppt_engine.method_to_manifest import (
    LogicalEdge,
    LogicalFigureSpec,
    LogicalNode,
    export_method_figure,
)


def build_lora_spec() -> LogicalFigureSpec:
    return LogicalFigureSpec(
        title="LoRA: Low-Rank Adaptation of Frozen Pretrained Weights",
        subtitle="Zero pixel coordinates supplied — deterministic Python auto-layout renders white-bg journal SVG + native PPTX",
        stages=[
            "Input Activation",
            "Parallel Branches",
            "Merge & Scaling",
            "Inference Export",
        ],
        nodes=[
            LogicalNode(
                id="hidden_x",
                title="Hidden State x",
                subtitle="Shape: [B, T, d]",
                stage=0,
            ),
            LogicalNode(
                id="frozen_w0",
                title="Frozen Weights W0",
                subtitle="Pretrained [d x k] (locked)",
                stage=1,
            ),
            LogicalNode(
                id="lora_a",
                title="Down-Projection A",
                subtitle="Gaussian init [r x d], r << d",
                stage=1,
            ),
            LogicalNode(
                id="lora_b",
                title="Up-Projection B",
                subtitle="Zero init [k x r]",
                stage=1,
            ),
            LogicalNode(
                id="delta_w",
                title="dW = (alpha / r) * B A",
                stage=2,
                kind="formula",
            ),
            LogicalNode(
                id="sum_node",
                title="Element-wise Sum",
                subtitle="h = W0 x + dW x",
                stage=2,
                kind="pill",
            ),
            LogicalNode(
                id="merged_w",
                title="Merged Matrix W*",
                subtitle="W* = W0 + (alpha/r) B A",
                stage=3,
                highlight=True,
            ),
            LogicalNode(
                id="zero_latency",
                title="Zero Extra Latency",
                subtitle="Drop-in checkpoint swap",
                stage=3,
                kind="pill",
            ),
        ],
        edges=[
            LogicalEdge(source="hidden_x", target="frozen_w0", label="x"),
            LogicalEdge(source="hidden_x", target="lora_a", label="x", dashed=True),
            LogicalEdge(source="lora_a", target="lora_b", label="r-dim"),
            LogicalEdge(source="lora_b", target="delta_w", label="B(Ax)", dashed=True),
            LogicalEdge(source="frozen_w0", target="sum_node", label="W0 x"),
            LogicalEdge(source="delta_w", target="sum_node"),
            LogicalEdge(source="sum_node", target="merged_w", label="Deploy"),
            LogicalEdge(source="merged_w", target="zero_latency"),
        ],
        caption="Adapted from Hu et al. (2021), LoRA: Low-Rank Adaptation of Large Language Models. 100% editable vector text and native shapes.",
        source_note="DeckLoom Nature Light Theme",
    )


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parents[1] / "examples" / "lora_autolayout_nature"
    artifacts = export_method_figure(build_lora_spec(), out_dir, theme="nature_light", render_preview=True)
    for k, v in artifacts.items():
        print(f"{k}: {v} ({v.stat().st_size} bytes)")
