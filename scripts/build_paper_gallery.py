#!/usr/bin/env python3
"""Programmatic SEO Paper Gallery generator for GitHub Pages (`site/papers/`).

Generates standalone, auto-matched HTML/Tailwind slide decks for iconic AI/ML
papers using DeckLoom's real `export_html_editorial_deck` engine, plus a clean
SEO-friendly index page at `site/papers/index.html`.
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ppt_engine.html_editorial_renderer import export_html_editorial_deck  # noqa: E402
from ppt_engine.schemas import SlideCard  # noqa: E402


PAPERS = [
    {
        "slug": "lora-2106-09685",
        "arxiv_id": "2106.09685",
        "title": "LoRA: Low-Rank Adaptation of Large Language Models",
        "venue": "ICLR 2022",
        "tagline": "Freeze pretrained weights; train tiny rank-decomposition matrices with 10,000× fewer parameters.",
        "pages": [
            SlideCard(
                page_role="封面页",
                title="LoRA: Low-Rank Adaptation of LLMs",
                content="Edward J. Hu, Yelong Shen, Phillip Wallis, Zeyuan Allen-Zhu, Yuanzhi Li, Shean Wang, Lu Wang, Weizhu Chen\nICLR 2022\narXiv:2106.09685",
                speaker_notes="LoRA shows you don't need to fine-tune all 175 billion parameters of GPT-3 to adapt it to downstream tasks.",
            ),
            SlideCard(
                page_role="正文页",
                title="Full Fine-Tuning Doesn't Scale to 175B-Parameter Checkpoints",
                content="- Storing one full GPT-3 175B checkpoint per task costs **~350 GB** of VRAM and disk\n- Adapters add sequential inference latency on every forward pass\n- Prompt-tuning is hard to optimize and eats into the finite context window\n- Goal: zero added inference latency while cutting trainable parameters by **10,000×**",
                speaker_notes="The problem isn't training once — it's deploying dozens of task-specific copies cheaply without slowing down inference.",
            ),
            SlideCard(
                page_role="正文页",
                title="Inject Trainable Rank-Decomposition Matrices ΔW = BA",
                content="- Freeze pretrained weight matrix **W₀ ∈ ℝ^(d×k)** completely\n- Learn low-rank update **ΔW = B · A** with rank **r ≪ min(d, k)** (often r = 4 or 8)\n- Initialize **A** with Gaussian noise and **B = 0** so training starts cleanly from the exact base model\n- At deployment, merge **W = W₀ + BA** for **zero extra inference latency**",
                speaker_notes="Merging BA into W₀ means LoRA disappears completely at inference time.",
            ),
            SlideCard(
                page_role="正文页",
                title="LoRA Matches or Beats Full Fine-Tuning at 0.01% Parameters",
                content="- GPT-3 175B trainable parameters drop by **10,000×** (4.7M vs 175B)\n- GPU training memory cut by **3×** with higher throughput\n- Zero additional inference latency when swapping merged weights\n\n| Method | Trainable Params | Added Latency | VRAM Reduction |\n|---|---|---|---|\n| **LoRA (ours)** | **0.01% (10,000× less)** | **0 ms** | **3× lower** |\n| Full Fine-Tuning | 100% | 0 ms | 1× (baseline) |\n| Adapter Layers | 0.5–3% | +20–30% | ~1.5× |\n| Prefix-Tuning | 0.1% | Shorter context | ~1.8× |",
                speaker_notes="Table summarizes why LoRA became the universal default for open-weights LLM adaptation.",
            ),
            SlideCard(
                page_role="结束页",
                title="Low Intrinsic Rank Unlocks Practical Model Adaptation",
                content="- Weight updates during adaptation lie in a remarkably low-rank subspace\n- **10,000×** fewer trainable parameters and **3×** less GPU memory\n- Exact weight merging keeps production latency at **0 ms**\n- Swap lightweight task adapters on top of a single shared base model",
                speaker_notes="Happy to take questions on rank selection, target modules (Wq, Wv), and QLoRA extensions.",
            ),
        ],
    },
    {
        "slug": "deepseek-r1-2501-12948",
        "arxiv_id": "2501.12948",
        "title": "DeepSeek-R1: Incentivizing Reasoning via Reinforcement Learning",
        "venue": "arXiv 2025",
        "tagline": "Pure large-scale RL triggers emergent chain-of-thought self-verification and o1-level math & code reasoning.",
        "pages": [
            SlideCard(
                page_role="封面页",
                title="DeepSeek-R1: Reasoning via RL",
                content="DeepSeek-AI\nJanuary 2025\narXiv:2501.12948",
                speaker_notes="DeepSeek-R1 demonstrates that high-level reasoning behaviors can emerge directly from pure reinforcement learning without massive human-labeled traces.",
            ),
            SlideCard(
                page_role="正文页",
                title="Can Frontier Reasoning Emerge Without Human-Labeled Traces?",
                content="- Standard post-training relies heavily on expensive supervised Chain-of-Thought data\n- **DeepSeek-R1-Zero** runs pure GRPO reinforcement learning straight on the base model\n- Simple rule-based rewards for accuracy + formatting prevent reward hacking\n- Self-verification, reflection, and longer thinking emerge organically — the **Aha Moment**",
                speaker_notes="The key breakthrough is replacing human process labels with verifiable outcome rewards.",
            ),
            SlideCard(
                page_role="正文页",
                title="R1 Matches OpenAI-o1 Across Math, Code, and Distilled Models",
                content="- AIME 2024: **79.8%** Pass@1 (matching o1-1217)\n- MATH-500: **97.3%** Pass@1 single-model accuracy\n- Codeforces: **2,029** Elo rating (96.3% percentile of human participants)\n\n| Benchmark | DeepSeek-R1 | OpenAI-o1-1217 | GPT-4o |\n|---|---|---|---|\n| **AIME 2024 (Pass@1)** | **79.8%** | 79.2% | 9.3% |\n| **MATH-500 (Pass@1)** | **97.3%** | 96.4% | 74.6% |\n| **Codeforces (Elo)** | **2,029** | 2,061 | 759 |\n| **MMLU (Pass@1)** | **90.8%** | 91.8% | 87.2% |",
                speaker_notes="DeepSeek-R1 reaches parity with proprietary frontier reasoning models while releasing open weights under MIT.",
            ),
            SlideCard(
                page_role="结束页",
                title="Open Reasoning Models Unlock Distillation Down to 1.5B–32B",
                content="- Pure RL unlocks emergent self-reflection and verification without SFT\n- Small dense models distilled from R1 outperform much larger RL-only baselines\n- Open weights and MIT license accelerate reproducible reasoning research\n- Verifiable rewards point toward scalable test-time compute",
                speaker_notes="Questions on GRPO, cold-start SFT data curation, or distillation recipes are welcome.",
            ),
        ],
    },
    {
        "slug": "flashattention-2205-14135",
        "arxiv_id": "2205.14135",
        "title": "FlashAttention: Fast and Memory-Efficient Exact Attention",
        "venue": "NeurIPS 2022",
        "tagline": "IO-aware tiling cuts HBM reads/writes dramatically, unlocking linear memory and 3× faster Transformers.",
        "pages": [
            SlideCard(
                page_role="封面页",
                title="FlashAttention: IO-Aware Exact Attention",
                content="Tri Dao, Daniel Y. Fu, Stefano Ermon, Atri Rudra, Christopher Ré\nNeurIPS 2022\narXiv:2205.14135",
                speaker_notes="FlashAttention speeds up Transformers dramatically not by reducing FLOPs, but by respecting the GPU memory hierarchy.",
            ),
            SlideCard(
                page_role="正文页",
                title="Standard Attention Is Memory-Bound, Not Compute-Bound",
                content="- Materializing the **N × N** attention matrix writes **O(N²)** bytes to slow GPU HBM\n- Modern GPUs compute matrix multiplies far faster than they move bytes from HBM\n- Prior approximations sacrifice exactness for sub-quadratic FLOPs\n- Goal: **exact** attention with **O(N)** memory via SRAM tiling",
                speaker_notes="GPU SRAM is ~20 MB but orders of magnitude faster than 40–80 GB HBM.",
            ),
            SlideCard(
                page_role="正文页",
                title="Exact Attention Runs Up to 3× Faster With Linear Memory",
                content="- BERT-large training: **15%** faster than MLPerf 1.1 record\n- GPT-2 (1K context): **3×** wall-clock speedup over PyTorch baseline\n- Unlocks **64K** sequence lengths cleanly without approximations\n\n| Method | Exact? | HBM Memory | Speed vs Standard |\n|---|---|---|---|\n| **FlashAttention** | **Yes** | **O(N)** | **Up to 3× faster** |\n| Standard Attention | Yes | O(N²) | 1.0× (baseline) |\n| Sparse / Linformer | No | O(N) | ~1.5× |",
                speaker_notes="Fusing softmax and tiling inside SRAM eliminates the quadratic HBM bottleneck completely.",
            ),
            SlideCard(
                page_role="结束页",
                title="IO-Awareness Matters More Than Raw FLOP Reduction",
                content="- Tiling keeps intermediate QKᵀ blocks inside fast on-chip SRAM\n- Recomputing attention during backward pass beats storing O(N²) in HBM\n- **Exact** mathematical equivalence with **O(N)** memory scaling\n- Foundation of modern long-context LLM training and serving",
                speaker_notes="Thanks — happy to discuss online softmax rescaling and FlashAttention-2/3 warp partitioning.",
            ),
        ],
    },
]


def main() -> None:
    out_dir = ROOT / "site" / "papers"
    out_dir.mkdir(parents=True, exist_ok=True)
    cards_html = [
        """
        <a href="../examples/html_tailwind_transformer/index.html" class="group block border border-white/15 bg-white/[0.03] p-6 hover:border-[#F7A078]/60 transition">
          <div class="font-mono text-[10.5px] tracking-[0.16em] uppercase text-[#F7A078]">arXiv:1706.03762 · NeurIPS 2017</div>
          <h2 class="font-serif text-3xl text-white mt-2">Attention Is All You Need</h2>
          <p class="text-sm text-slate-400 mt-3 leading-relaxed">6-slide flagship defense deck with untouched 200 DPI Figure 1 &amp; Figure 2, Seedream hero art, and blind A/B v1→v3 proof.</p>
          <div class="mt-5 font-mono text-xs text-slate-300 group-hover:text-[#F7A078]">Open interactive deck →</div>
        </a>"""
    ]

    for p in PAPERS:
        dest = out_dir / f"{p['slug']}.html"
        export_html_editorial_deck(p["pages"], dest, deck_title=p["title"])
        print(f"Generated {dest.relative_to(ROOT)} ({dest.stat().st_size // 1024} KB)")
        cards_html.append(f"""
        <a href="{p['slug']}.html" class="group block border border-white/15 bg-white/[0.03] p-6 hover:border-[#F7A078]/60 transition">
          <div class="font-mono text-[10.5px] tracking-[0.16em] uppercase text-[#F7A078]">arXiv:{html.escape(p['arxiv_id'])} · {html.escape(p['venue'])}</div>
          <h2 class="font-serif text-3xl text-white mt-2">{html.escape(p['title'])}</h2>
          <p class="text-sm text-slate-400 mt-3 leading-relaxed">{html.escape(p['tagline'])}</p>
          <div class="mt-5 font-mono text-xs text-slate-300 group-hover:text-[#F7A078]">Open interactive deck →</div>
        </a>""")

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Classic AI Paper Slide Gallery — DeckLoom</title>
  <meta name="description" content="Interactive, anti-AI-slop slide decks for landmark AI papers (Attention Is All You Need, LoRA, DeepSeek-R1, FlashAttention) generated by DeckLoom." />
  <script src="https://cdn.tailwindcss.com"></script>
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@300;400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet" />
  <style>
    body {{ margin: 0; background: #090D16; color: #F4F2EC; font-family: Inter, sans-serif; }}
    .font-serif {{ font-family: "Instrument Serif", Georgia, serif; }}
    .font-mono {{ font-family: "JetBrains Mono", ui-monospace, monospace; }}
  </style>
</head>
<body class="min-h-screen">
  <div class="max-w-6xl mx-auto px-6 py-16">
    <header class="border-b border-white/15 pb-10 mb-12 flex flex-col sm:flex-row sm:items-end justify-between gap-6">
      <div>
        <a href="../index.html" class="font-mono text-[11px] tracking-[0.18em] uppercase text-[#F7A078] hover:underline">← DeckLoom Live Gallery</a>
        <h1 class="font-serif text-5xl md:text-6xl text-white mt-3">Classic AI Paper <span class="italic text-[#F7A078]">Slide Library</span></h1>
        <p class="text-slate-300 mt-3 max-w-2xl font-light">Open-source interactive slide decks generated programmatically by DeckLoom’s Anti-AI-Slop engine. Press ← / → to navigate, G for grid, N/S for speaker notes, F for fullscreen, or PDF to print.</p>
      </div>
      <a href="https://github.com/xiaonansoft/deckloom" class="px-5 py-2.5 rounded-full bg-[#E05219] text-white text-sm font-medium hover:bg-[#c84612] transition shrink-0">Star on GitHub →</a>
    </header>
    <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
      {"".join(cards_html)}
    </div>
  </div>
</body>
</html>
"""
    index_path = out_dir / "index.html"
    index_path.write_text(index_html, encoding="utf-8")
    print(f"Generated {index_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
