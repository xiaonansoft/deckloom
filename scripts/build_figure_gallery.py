"""Build the DeckLoom Editable Vector Figure Gallery for GitHub Pages (`site/figures/`).

Generates 6 iconic ML/AI paper architectures — each with:
- `preview.png` (2x Retina headless Chrome render)
- `editable_embedded.svg` (100% pure vector, editable in Illustrator/Figma/Overleaf)
- `editable.pptx` (100% native PowerPoint shapes, arrows & editable text boxes)
- `manifest.json` (deterministic source-of-truth blueprint)
- `editability_report.md` (journal preset + overlap/editability audit)
"""

from __future__ import annotations

import html
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ppt_engine.figure_manifest import export_figure_package
from ppt_engine.method_to_manifest import (
    LogicalEdge,
    LogicalFigureSpec,
    LogicalNode,
    export_method_figure,
    layout_logical_spec,
)
from scripts.demo_figure_manifest import build_transformer_manifest
from scripts.demo_lora_autolayout import build_lora_spec


@dataclass
class GalleryEntry:
    slug: str
    title: str
    venue: str
    year: int
    category: str  # "llm" | "core" | "vision"
    category_label: str
    theme: str
    journal_preset: str
    summary: str
    nodes: int = 0
    edges: int = 0
    svg_kb: float = 0.0
    pptx_kb: float = 0.0


def _deepseek_r1_spec() -> LogicalFigureSpec:
    return LogicalFigureSpec(
        title="DeepSeek-R1: Multi-Stage Reasoning RL Pipeline",
        subtitle="Cold-start SFT followed by Group Relative Policy Optimization (GRPO) yields emergent chain-of-thought",
        stages=["Cold-Start", "Reasoning RL", "Rejection SFT", "All-Scenario RL"],
        nodes=[
            LogicalNode("base_model", "DeepSeek-V3 Base", "Pretrained MoE backbone", stage=0),
            LogicalNode("cold_sft", "Cold-Start SFT", "Thousands of long CoT traces", stage=0),
            LogicalNode("grpo_rl", "GRPO Policy RL", "Rule-based accuracy + format reward", stage=1, highlight=True),
            LogicalNode("grpo_eq", "A_i = (r_i - mean(r)) / std(r)", stage=1, kind="formula"),
            LogicalNode("self_play", "Checkpoint Sampling", "Generate 600K reasoning traces", stage=2),
            LogicalNode("rej_filter", "Rejection Filtering", "Keep verified + readable CoT", stage=2, kind="pill"),
            LogicalNode("sft_stage2", "Full SFT (800K)", "Reasoning + general instruction", stage=2),
            LogicalNode("final_rl", "Helpfulness & Safety RL", "Preference + rule rewards", stage=3),
            LogicalNode("r1_release", "DeepSeek-R1", "Open-weight reasoning model", stage=3, highlight=True),
        ],
        edges=[
            LogicalEdge("base_model", "cold_sft"),
            LogicalEdge("cold_sft", "grpo_rl", label="pi_0"),
            LogicalEdge("grpo_eq", "grpo_rl", dashed=True),
            LogicalEdge("grpo_rl", "self_play", label="Sample"),
            LogicalEdge("self_play", "rej_filter"),
            LogicalEdge("rej_filter", "sft_stage2"),
            LogicalEdge("sft_stage2", "final_rl", label="SFT"),
            LogicalEdge("final_rl", "r1_release"),
        ],
        caption="Adapted from DeepSeek-AI (2025), DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via RL.",
        source_note="DeckLoom Swiss Cobalt Theme",
    )


def _flash_attention_spec() -> LogicalFigureSpec:
    return LogicalFigureSpec(
        title="FlashAttention: IO-Aware Tiled Exact Attention",
        subtitle="Fuses softmax + masking in fast on-chip SRAM to avoid materializing the O(N^2) matrix in HBM",
        stages=["Slow HBM Memory", "Fast On-Chip SRAM", "Online Softmax", "HBM Writeback"],
        nodes=[
            LogicalNode("hbm_q", "Q, K, V Blocks", "High-bandwidth memory (40 GB)", stage=0),
            LogicalNode("hbm_skip", "No N x N Matrix", "Eliminates O(N^2) HBM read/write", stage=0, kind="pill"),
            LogicalNode("sram_load", "Load Tiles Q_i, K_j, V_j", "Fast SRAM (20 MB, ~19 TB/s)", stage=1, highlight=True),
            LogicalNode("sram_qk", "Compute S_ij = Q_i K_j^T", "Tiled matmul in register file", stage=1),
            LogicalNode("online_max", "Running Row Max m_i", "Numerically stable rescaling", stage=2),
            LogicalNode("online_eq", "l_i = exp(m - m')*l + sum(P)", stage=2, kind="formula"),
            LogicalNode("accum_o", "Update Output Tile O_i", "Single fused CUDA kernel", stage=2),
            LogicalNode("write_o", "Final Output O & Stats", "Exact attention, 2-4x speedup", stage=3, highlight=True),
        ],
        edges=[
            LogicalEdge("hbm_q", "sram_load", label="Tile IO"),
            LogicalEdge("sram_load", "sram_qk"),
            LogicalEdge("sram_qk", "online_max", label="S_ij"),
            LogicalEdge("online_max", "online_eq", dashed=True),
            LogicalEdge("online_eq", "accum_o"),
            LogicalEdge("accum_o", "write_o", label="O_i"),
        ],
        caption="Adapted from Dao et al. (2022), FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness.",
        source_note="DeckLoom Midnight Arch Theme",
    )


def _resnet_spec() -> LogicalFigureSpec:
    return LogicalFigureSpec(
        title="ResNet: Deep Residual Learning Block",
        subtitle="Identity skip connections let gradients flow directly across hundreds of layers without vanishing",
        stages=["Input Feature", "Residual Branch F(x)", "Identity Fusion", "Stage Output"],
        nodes=[
            LogicalNode("res_in", "Input Tensor x", "Shape: [B, C, H, W]", stage=0),
            LogicalNode("conv1", "3 x 3 Conv + BatchNorm", "Stride 1, channel C", stage=1),
            LogicalNode("relu1", "ReLU Activation", "Non-linear mapping", stage=1, kind="pill"),
            LogicalNode("conv2", "3 x 3 Conv + BatchNorm", "Learns residual F(x)", stage=1),
            LogicalNode("res_eq", "dL/dx = dL/dy * (1 + dF/dx)", stage=2, kind="formula"),
            LogicalNode("res_add", "Element-wise Add", "y = F(x) + x", stage=2, highlight=True),
            LogicalNode("res_out", "Activated Output", "ReLU(F(x) + x)", stage=3),
            LogicalNode("next_block", "Next Residual Block", "Stacks to 50 / 101 / 152 layers", stage=3, kind="pill"),
        ],
        edges=[
            LogicalEdge("res_in", "conv1", label="x"),
            LogicalEdge("conv1", "relu1"),
            LogicalEdge("relu1", "conv2"),
            LogicalEdge("conv2", "res_add", label="F(x)"),
            LogicalEdge("res_in", "res_add", label="Identity x", dashed=True),
            LogicalEdge("res_eq", "res_add", dashed=True),
            LogicalEdge("res_add", "res_out"),
            LogicalEdge("res_out", "next_block"),
        ],
        caption="Adapted from He et al. (2016), Deep Residual Learning for Image Recognition (CVPR Best Paper).",
        source_note="DeckLoom Nature Light Theme",
    )


def _diffusion_spec() -> LogicalFigureSpec:
    return LogicalFigureSpec(
        title="Diffusion (DDPM): Forward Noising & Reverse Denoising",
        subtitle="Trains a U-Net to predict added Gaussian noise at timestep t, reversing corruption step by step",
        stages=["Clean Data x_0", "Forward Process q", "Noise Predictor", "Reverse Sampling p"],
        nodes=[
            LogicalNode("x0", "Clean Image x_0", "Target distribution q(x_0)", stage=0),
            LogicalNode("fwd_q", "Add Gaussian Noise", "Fixed schedule beta_1..beta_T", stage=1),
            LogicalNode("xt", "Noisy Latent x_t", "Pure noise as t -> T", stage=1, kind="pill"),
            LogicalNode("unet", "Time-Conditioned U-Net", "Predicts noise eps_theta(x_t, t)", stage=2, highlight=True),
            LogicalNode("loss_eq", "L = E[ || eps - eps_theta ||^2 ]", stage=2, kind="formula"),
            LogicalNode("rev_step", "Denoise Step x_{t-1}", "Subtract predicted noise", stage=3),
            LogicalNode("sample_out", "Generated Sample", "Coherent image at t = 0", stage=3, highlight=True),
        ],
        edges=[
            LogicalEdge("x0", "fwd_q", label="t steps"),
            LogicalEdge("fwd_q", "xt"),
            LogicalEdge("xt", "unet", label="x_t, t"),
            LogicalEdge("loss_eq", "unet", dashed=True),
            LogicalEdge("unet", "rev_step", label="eps_hat"),
            LogicalEdge("rev_step", "sample_out", label="t -> 0"),
        ],
        caption="Adapted from Ho et al. (2020), Denoising Diffusion Probabilistic Models (NeurIPS 2020).",
        source_note="DeckLoom Swiss Cobalt Theme",
    )


def _render_index_html(entries: list[GalleryEntry]) -> str:
    cards: list[str] = []
    for e in entries:
        cards.append(
            f'''<article class="fig-card group border border-white/15 bg-white/[0.03] overflow-hidden flex flex-col" data-cat="{e.category}">
  <div class="aspect-video bg-[#070B14] overflow-hidden border-b border-white/10">
    <img src="{e.slug}/preview.png" alt="{html.escape(e.title)}" class="w-full h-full object-cover group-hover:scale-[1.015] transition duration-300" loading="lazy" />
  </div>
  <div class="p-6 flex flex-col flex-1 justify-between gap-5">
    <div>
      <div class="flex items-center justify-between gap-2 mb-2">
        <span class="font-mono text-[10px] tracking-[0.14em] uppercase text-[#F7A078]">{html.escape(e.category_label)}</span>
        <span class="font-mono text-[10px] px-2 py-0.5 rounded-full border border-white/15 text-slate-300">{html.escape(e.venue)} · {e.year}</span>
      </div>
      <h2 class="font-serif text-2xl text-white leading-snug">{html.escape(e.title)}</h2>
      <p class="text-xs text-slate-400 mt-2 leading-relaxed">{html.escape(e.summary)}</p>
      <div class="mt-3 font-mono text-[10.5px] text-slate-500">
        {e.nodes} nodes · {e.edges} edges · 100% vector · Preset: {html.escape(e.journal_preset)}
      </div>
    </div>
    <div class="flex flex-wrap gap-2 pt-3 border-t border-white/10">
      <a href="{e.slug}/editable_embedded.svg" download class="px-3 py-1.5 rounded-full bg-[#E05219] text-white text-xs font-medium hover:bg-[#c84612] transition">SVG ({e.svg_kb:.0f} KB)</a>
      <a href="{e.slug}/editable.pptx" download class="px-3 py-1.5 rounded-full border border-white/25 text-white text-xs font-medium hover:bg-white/10 transition">PPTX ({e.pptx_kb:.0f} KB)</a>
      <a href="{e.slug}/manifest.json" download class="px-3 py-1.5 rounded-full border border-white/15 text-slate-300 text-xs hover:bg-white/10 transition">manifest.json</a>
      <a href="{e.slug}/editability_report.md" class="px-3 py-1.5 rounded-full border border-white/15 text-slate-300 text-xs hover:bg-white/10 transition">Report</a>
    </div>
  </div>
</article>'''
        )

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Editable Vector Figure Library — DeckLoom</title>
  <meta name="description" content="Free editable SVG and native PowerPoint (.pptx) scientific architecture figures for Transformer, LoRA, DeepSeek-R1, FlashAttention, ResNet, and Diffusion." />
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    * {{ box-sizing: border-box; -webkit-font-smoothing: antialiased; }}
    body {{ margin: 0; background: #090D16; color: #F4F2EC; font-family: Inter, system-ui, sans-serif; }}
    .font-serif {{ font-family: "Instrument Serif", Georgia, serif; }}
    .font-mono {{ font-family: "JetBrains Mono", ui-monospace, monospace; }}
    .filter-btn.active {{ background: #F4F2EC; color: #090D16; border-color: #F4F2EC; }}
  </style>
</head>
<body class="min-h-screen">
  <div class="max-w-6xl mx-auto px-6 py-14 md:py-20">
    <nav class="flex flex-wrap items-center justify-between gap-4 pb-8 mb-12 border-b border-white/10 text-sm">
      <a href="../index.html" class="font-mono text-xs tracking-[0.18em] uppercase text-[#F7A078] hover:text-white transition">← DeckLoom Home</a>
      <div class="flex flex-wrap gap-5 text-slate-300 text-xs font-mono">
        <a href="../papers/index.html" class="hover:text-white transition">Paper Decks</a>
        <a href="../vs-gamma/index.html" class="hover:text-white transition">vs Gamma</a>
        <a href="https://github.com/xiaonansoft/deckloom" class="hover:text-white transition">GitHub →</a>
      </div>
    </nav>

    <header class="mb-12 max-w-3xl">
      <div class="font-mono text-[11px] tracking-[0.22em] uppercase text-[#F7A078] mb-3">
        Open-Source · MIT License · Zero Login
      </div>
      <h1 class="font-serif text-5xl md:text-6xl leading-[0.98] text-[#FAF8F5]">
        Editable Vector <span class="italic text-[#F7A078]">Figure Library</span>
      </h1>
      <p class="mt-5 text-slate-300 text-base md:text-lg font-light leading-relaxed">
        Six landmark AI paper architectures rendered deterministically from <code class="font-mono text-sm text-[#F7A078]">manifest.json</code>. Download crisp self-contained SVG (for Overleaf / Illustrator / Figma) or native editable PowerPoint (.pptx) — zero OCR, zero watermarks, zero credits.
      </p>

      <div class="mt-7 flex flex-wrap gap-2">
        <button class="filter-btn active px-4 py-1.5 rounded-full border border-white/20 text-xs font-mono transition" data-filter="all">All (6)</button>
        <button class="filter-btn px-4 py-1.5 rounded-full border border-white/20 text-xs font-mono text-slate-300 hover:bg-white/10 transition" data-filter="llm">LLM &amp; Reasoning</button>
        <button class="filter-btn px-4 py-1.5 rounded-full border border-white/20 text-xs font-mono text-slate-300 hover:bg-white/10 transition" data-filter="core">Core Architecture</button>
        <button class="filter-btn px-4 py-1.5 rounded-full border border-white/20 text-xs font-mono text-slate-300 hover:bg-white/10 transition" data-filter="vision">Vision &amp; Gen</button>
      </div>
    </header>

    <section class="grid grid-cols-1 md:grid-cols-2 gap-8" id="gallery-grid">
      {"".join(cards)}
    </section>

    <footer class="mt-20 pt-8 border-t border-white/10 flex flex-col md:flex-row justify-between gap-4 text-xs text-slate-400">
      <span>Built with DeckLoom <code class="font-mono text-slate-300">figure_manifest.py</code> &amp; <code class="font-mono text-slate-300">method_to_manifest.py</code>.</span>
      <a href="https://github.com/xiaonansoft/deckloom" class="text-[#F7A078] hover:text-white transition">Star or fork on GitHub →</a>
    </footer>
  </div>

  <script>
    const buttons = document.querySelectorAll(".filter-btn");
    const cards = document.querySelectorAll(".fig-card");
    buttons.forEach(btn => {{
      btn.addEventListener("click", () => {{
        buttons.forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        const filter = btn.dataset.filter;
        cards.forEach(c => {{
          c.style.display = (filter === "all" || c.dataset.cat === filter) ? "flex" : "none";
        }});
      }});
    }});
  </script>
</body>
</html>
'''


def main() -> None:
    gallery_root = ROOT / "site" / "figures"
    gallery_root.mkdir(parents=True, exist_ok=True)

    jobs = [
        (
            GalleryEntry(
                slug="transformer",
                title="Transformer Architecture",
                venue="NeurIPS",
                year=2017,
                category="core",
                category_label="Core Architecture",
                theme="midnight_arch",
                journal_preset="nature_double",
                summary="Encoder-decoder self-attention stack with cross-attention memory export and scaled dot-product formula.",
            ),
            lambda out: export_figure_package(
                build_transformer_manifest(),
                out,
                render_preview=True,
                journal_preset="nature_double",
            ),
        ),
        (
            GalleryEntry(
                slug="lora",
                title="LoRA: Low-Rank Adaptation",
                venue="ICLR",
                year=2022,
                category="llm",
                category_label="LLM & Reasoning",
                theme="nature_light",
                journal_preset="nature_double",
                summary="Frozen pretrained weights merged with parallel low-rank B*A adapter matrices for zero extra inference latency.",
            ),
            lambda out: export_figure_package(
                layout_logical_spec(build_lora_spec(), theme="nature_light"),
                out,
                render_preview=True,
                journal_preset="nature_double",
            ),
        ),
        (
            GalleryEntry(
                slug="deepseek-r1",
                title="DeepSeek-R1 Reasoning RL",
                venue="arXiv",
                year=2025,
                category="llm",
                category_label="LLM & Reasoning",
                theme="swiss_cobalt",
                journal_preset="nature_double",
                summary="Multi-stage cold-start SFT, rule-based GRPO reinforcement learning, rejection sampling, and final alignment.",
            ),
            lambda out: export_figure_package(
                layout_logical_spec(_deepseek_r1_spec(), theme="swiss_cobalt"),
                out,
                render_preview=True,
                journal_preset="nature_double",
            ),
        ),
        (
            GalleryEntry(
                slug="flash-attention",
                title="FlashAttention (IO-Aware)",
                venue="NeurIPS",
                year=2022,
                category="core",
                category_label="Core Architecture",
                theme="midnight_arch",
                journal_preset="ieee_double",
                summary="Tiled SRAM computation with online softmax rescaling to avoid materializing the O(N^2) matrix in slow HBM.",
            ),
            lambda out: export_figure_package(
                layout_logical_spec(_flash_attention_spec(), theme="midnight_arch"),
                out,
                render_preview=True,
                journal_preset="ieee_double",
            ),
        ),
        (
            GalleryEntry(
                slug="resnet",
                title="ResNet Residual Block",
                venue="CVPR",
                year=2016,
                category="vision",
                category_label="Vision & Gen",
                theme="nature_light",
                journal_preset="cell_double",
                summary="Identity skip connection fusing F(x) + x so gradients propagate cleanly through very deep vision backbones.",
            ),
            lambda out: export_figure_package(
                layout_logical_spec(_resnet_spec(), theme="nature_light"),
                out,
                render_preview=True,
                journal_preset="cell_double",
            ),
        ),
        (
            GalleryEntry(
                slug="diffusion-ddpm",
                title="Diffusion Models (DDPM)",
                venue="NeurIPS",
                year=2020,
                category="vision",
                category_label="Vision & Gen",
                theme="swiss_cobalt",
                journal_preset="science_double",
                summary="Forward Gaussian noising schedule paired with a time-conditioned U-Net reverse denoiser.",
            ),
            lambda out: export_figure_package(
                layout_logical_spec(_diffusion_spec(), theme="swiss_cobalt"),
                out,
                render_preview=True,
                journal_preset="science_double",
            ),
        ),
    ]

    entries: list[GalleryEntry] = []
    for entry, builder in jobs:
        out_dir = gallery_root / entry.slug
        artifacts = builder(out_dir)
        manifest_text = (out_dir / "manifest.json").read_text(encoding="utf-8")
        import json

        data = json.loads(manifest_text)
        entry.nodes = len(data.get("nodes", []))
        entry.edges = len(data.get("edges", []))
        entry.svg_kb = round(artifacts["svg"].stat().st_size / 1024, 1)
        entry.pptx_kb = round(artifacts["pptx"].stat().st_size / 1024, 1)
        entries.append(entry)
        print(f"[OK] {entry.slug}: {entry.nodes} nodes, {entry.edges} edges, SVG {entry.svg_kb} KB, PPTX {entry.pptx_kb} KB")

    index_path = gallery_root / "index.html"
    index_path.write_text(_render_index_html(entries), encoding="utf-8")
    print(f"[OK] Gallery index written to {index_path}")


if __name__ == "__main__":
    main()
