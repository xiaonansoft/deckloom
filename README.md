# DeckLoom

**Turn ArXiv papers, PDFs, Markdown scripts, and AI slide images into truly editable PowerPoint (`.pptx`) decks.**

Most AI presentation tools trap your slides inside static images or proprietary web views. **DeckLoom** is an open-source, self-hostable presentation engine and web workbench built around a single promise: *AI visual quality on the outside, native editable PowerPoint shapes, tables, and text boxes on the inside.*

---

## ArXiv Paper → Defense Deck Showcase (`arXiv:1706.03762` · *Attention Is All You Need*)

Generated automatically from a single ArXiv ID (`deckloom paper 1706.03762`) — authentic paper figures extracted at 200 DPI, Swiss Editorial styling, native vector SVG tables, and zero dummy QR boxes.

| Cover | Transformer Architecture (Real Figure 1) |
| :---: | :---: |
| ![Cover](docs/assets/arxiv_transformer_cover.jpg) | ![Architecture](docs/assets/arxiv_transformer_architecture.jpg) |

| Multi-Head Attention (Real Figure 2) | Headline Results & Table 1 (100% Vector SVG) |
| :---: | :---: |
| ![Multi-Head](docs/assets/arxiv_transformer_multihead.jpg) | ![Results SVG](docs/assets/arxiv_transformer_results_svg.jpg) |

![Closing & Q&A (100% Vector SVG)](docs/assets/arxiv_transformer_qa_svg.jpg)

---

## Before → After Showcase (Legacy English PDF Redesign)

| Cover Redesign | Two-Pass Chart PhotoRestore | Executive Roadmap Table |
| :---: | :---: | :---: |
| ![Cover Before/After](docs/assets/showcase_slide_1.png) | ![Data Chart Before/After](docs/assets/showcase_slide_2.png) | ![Table Before/After](docs/assets/showcase_slide_3.png) |

*Generated with **DeckLoom `Swiss Editorial`** preset + Volcengine Ark (`Seedream 5.5`) — exported directly to native editable `.pptx` with original charts preserved untouched.*

---

## Why DeckLoom?

- **Research Paper / ArXiv → Defense Deck** — Drop an ArXiv ID (`1706.03762`) or upload any two-column paper PDF. DeckLoom extracts authentic figures (via caption-anchored high-DPI crops) and exact benchmark tables (zero fabricated numbers), binds diagrams to the right slides, writes 70–120 word oral speaker notes per slide, and exports editable `.pptx`.
- **Truly Editable `.pptx` Reconstruction** — Reverse-engineers rendered slide visuals into native `python-pptx` AutoShapes, `<a:tbl>` tables, multi-color text runs, and clean text-free backgrounds anchored to OCR truth.
- **Two-Pass PDF Redesign (`PhotoRestore`)** — Upload an outdated PDF deck or screenshot slides. DeckLoom separates copy from real photos, charts, and logos, redesigns the layout, and restores the crisp original images verbatim.
- **Brand Kits & Reference Style Cloning** — Upload a reference PDF deck once to extract luminance tone, 3-color palette, Visual DNA, and per-role layout cues across every new presentation.
- **1-to-1 Markdown Deck Compiler** — Paste structured Markdown with YAML frontmatter, tables, and speaker notes (`> Speaker Notes:`) to compile predictable, zero-drift decks.
- **Pluggable, Bring-Your-Own-Key (BYOK) AI Backends** — Supports **Volcengine Ark / BytePlus ModelArk** (DeepSeek + Doubao-Seed + Seedream, default best value) and **Google Gemini** (`gemini-4-hydrogen` + `gemini-nano-banana-3`).
- **Self-Hostable Auth & Optional Stripe Billing** — Built-in local auth (`PBKDF2-HMAC-SHA256` + HTTP-only sessions), optional Google OAuth 2.0, starter credit metering, and Stripe Checkout/Webhook endpoints ready for Open-Core hosting.

---

## Architecture

```text
Topic / Markdown / Word (.docx) / PDF / Slide Images
                         │
                         ▼
   ┌──────────────────────────────────────────┐
   │         DeckLoom Engine (Python)         │
   │  • Outline & Lossless Chunking           │
   │  • Two-Pass Asset Extraction (PyMuPDF)   │
   │  • Layered Visual Generation (Ark/Gemini)│
   │  • OCR + Anti-Hallucination Text Erase   │
   │  • Reverse-Engineered PPTX Assembly      │
   └──────────────────────────────────────────┘
                         │
          ┌──────────────┴──────────────┐
          ▼                             ▼
  Editable .pptx / .pdf        FastAPI + React 19
  + Speaker Notes (.md)        Web Studio & Auth/Billing
```

---

## Quick Start (60 seconds)

### 1. Configure Environment

```bash
git clone https://github.com/xiaonansoft/deckloom.git
cd deckloom
cp .env.example .env
```

Edit `.env` and add your preferred API key:

```bash
# Option A: Volcengine Ark / BytePlus ModelArk (Default, cost-effective)
LLM_PROVIDER=volcengine
ARK_API_KEY=your_ark_api_key
# For international/Singapore routing (BytePlus ModelArk), override ARK_BASE_URL:
# ARK_BASE_URL=https://ark.ap-southeast.bytepluses.com/api/v3

# Option B: Google Gemini
# LLM_PROVIDER=gemini
# GEMINI_API_KEY=AIza...
```

### 2. Install & Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
deckloom serve --port 8766
```

Open **http://127.0.0.1:8766**. You can create a local account or click **Open live demo workspace** to explore right away.

> **Frontend development:** The production build is pre-compiled in `web/dist`. To develop with hot reload, run `npm install && npm run dev` inside `web/`.

---

## CLI Usage

```bash
# Research Paper / ArXiv -> Editable Oral Defense Deck (extracts real figures + speaker notes)
deckloom paper 1706.03762 --format conference_oral --pages 10
deckloom paper ./my_paper.pdf --format group_meeting --pages 8

# End-to-end: Topic -> Outline -> 2K Slides -> Editable PPTX
deckloom pipeline "2026 Embodied AI Market Outlook" --pages 8 --style "Clean Business" --mode editable_pptx

# Convert a Word document or Markdown file
deckloom split ./report.docx --style "Executive Briefing"

# Redesign an existing PDF deck while keeping real photos/charts
deckloom import-pdf ./old_slides.pdf --style "Future Tech"

# Clone visual style from a reference deck
deckloom clone-style <PROJECT_ID> ./reference_deck.pdf
deckloom generate <PROJECT_ID>
deckloom export <PROJECT_ID> --mode editable_pptx
```

---

## Optional: Google OAuth & Stripe Billing (For Hosted Deployments)

DeckLoom includes optional, zero-extra-dependency integrations using `httpx`:

```bash
APP_BASE_URL=https://your-domain.com

# Google OAuth 2.0 (Redirect URI: ${APP_BASE_URL}/api/auth/google/callback)
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=

# Stripe Billing (Webhook URI: ${APP_BASE_URL}/api/billing/webhook)
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
STRIPE_PRICE_PRO_MONTHLY=
STRIPE_PRICE_CREDITS_PACK=
```

When omitted, local email/password authentication and Demo Workspace continue to work normally without errors.

---

## Project Structure

```text
deckloom/
├── ppt_engine/
│   ├── auth.py             # Salted PBKDF2 local auth, sessions & credit metering
│   ├── integrations.py     # Optional Google OAuth 2.0 & Stripe Billing/Webhooks
│   ├── config.py           # Environment & runtime settings
│   ├── schemas.py          # Pydantic v2 domain models & structured output schemas
│   ├── prompts.py          # Prompt library (12 presets, 5 slide roles, PhotoRestore)
│   ├── ark_client.py       # Volcengine Ark / BytePlus OpenAI-compatible client
│   ├── gemini_client.py    # Google Gemini Interactions API client
│   ├── image_ops.py        # Palette extraction, PhotoRestore & text erasure
│   ├── reconstruct.py      # Reverse-engineered native PPTX shape reconstruction
│   ├── hybrid_composer.py  # Native cards/tables + transparent illustration layer
│   ├── export_pptx.py      # Editable PPTX / Image PPTX / PDF exporters
│   ├── workflow.py         # End-to-end orchestration engine
│   └── cli.py              # Typer + Rich CLI (`deckloom`)
├── server.py               # FastAPI REST + SSE backend & static frontend host
├── web/                    # React 19 + Vite + Tailwind v4 web UI
├── docs/                   # Launch notes & guides
└── tests/                  # pytest test suite
```

---

## Running Tests

```bash
.venv/bin/python -m pytest tests -q
```

---

## Contributing

Issues, PRs, layout templates, and export quality benchmarks are very welcome!

## License

Released under the [MIT License](LICENSE).
