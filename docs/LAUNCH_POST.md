# DeckLoom Launch Post Drafts

> Record a short **20–30 second GIF / screen recording** before posting:
> Left side: messy PDF or static AI slide image → Right side: opening the exported `.pptx` in PowerPoint and double-clicking text/tables/cards to edit them live.

---

## 1. Hacker News (`Show HN`)

**Title:**
`Show HN: DeckLoom – Open-source tool to turn PDFs & AI slides into editable PPTX`

**Body:**
Hi HN,

I kept running into the same frustration with AI presentation tools: they generate nice-looking slides, but when you export to PowerPoint you get flat images or broken layouts that you can't actually edit before a meeting.

I built **DeckLoom** (MIT, self-hostable, BYOK) to bridge that last mile:

- **Editable PPTX reconstruction**: uses OCR + pixel geometry analysis + seamless text erasure to rebuild slides with native `python-pptx` AutoShapes, tables, and multi-color text boxes.
- **Two-pass PDF redesign (`PhotoRestore`)**: extracts real photos, charts, and logos from outdated PDF decks, redesigns the layout, and restores the crisp original assets verbatim.
- **1-to-1 Markdown compiler**: paste structured Markdown with tables and speaker notes to generate predictable decks.
- **Pluggable BYOK engines**: works with Volcengine Ark / BytePlus ModelArk (OpenAI-compatible, very cheap per deck) or Google Gemini.

Repo: `https://github.com/xiaonansoft/deckloom`

Would love feedback on the `.pptx` reconstruction quality, edge cases with complex tables, and which source formats (`NotebookLM`, `HTML`, `Notion`, etc.) would be most useful next.

---

## 2. Reddit (`r/powerpoint`, `r/OpenSource`, `r/selfhosted`)

**Title:**
`I open-sourced a local-first tool that turns old PDFs and AI slide images into editable PowerPoint (.pptx)`

**Body:**
Like a lot of people here, I've tried generating decks with AI tools, only to spend an hour fixing uneditable images or misaligned exports in PowerPoint.

I just open-sourced **DeckLoom** (MIT license, runs locally with your own API key):
- Converts PDFs, Word docs, Markdown, or topics into native editable `.pptx` (shapes, tables, text boxes, speaker notes)
- Redesigns ugly PDFs while preserving original photos/charts/logos instead of hallucinating new ones
- Includes a React web UI + CLI (`deckloom pipeline ...`)

GitHub: `https://github.com/xiaonansoft/deckloom`

Happy to hear any brutal feedback—especially if you throw messy real-world PDFs at it.

---

## 3. X / Twitter Thread

**Tweet 1:**
Most AI slide tools trap you in flat images you can't edit in PowerPoint.

So I open-sourced **DeckLoom** — turn PDFs, Markdown, or AI slide images into *truly editable* `.pptx` decks with native shapes, tables & speaker notes.

MIT license. Self-hostable. BYOK.

[Attach 25s before/after screen recording]

**Tweet 2:**
What's inside:
• Reverse-engineered native PowerPoint reconstruction (`python-pptx`)
• Two-pass PDF redesign that restores real photos & charts verbatim
• Brand Kits & Style Cloning from a reference deck
• CLI + React Web UI
• Works with BytePlus/Volcengine Ark or Google Gemini

Repo: `https://github.com/xiaonansoft/deckloom`
