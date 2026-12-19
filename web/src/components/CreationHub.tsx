import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ClipboardCopy,
  FileCode2,
  FileSpreadsheet,
  FileText,
  FileUp,
  Globe,
  ImagePlus,
  Loader2,
  Mic,
  PlusSquare,
  Sparkles,
  Wand2,
} from "lucide-react";
import { api } from "../api";
import { apiV2 } from "../api_v2";
import type { MetaPayload, Project } from "../types";
import type { MarkdownPreviewResult, ResolvedRenderMode } from "../types_v2";

interface Props {
  meta: MetaPayload;
  onProjectCreated: (project: Project) => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

type CreateTab = "paper" | "topic" | "doc" | "pdf";

const TALK_FORMATS = [
  {
    id: "conference_oral" as const,
    label: "Conference Oral (12 min)",
    pages: 10,
    desc: "Motivation → Method Figure → Benchmark Table → Ablations → Takeaways",
  },
  {
    id: "group_meeting" as const,
    label: "Lab Seminar / Reading Group",
    pages: 8,
    desc: "Deep-dive equations, implementation details, failure cases & discussion",
  },
  {
    id: "lightning_pitch" as const,
    label: "Spotlight / Lightning (3 min)",
    pages: 6,
    desc: "Ultra-punchy bottleneck → architecture visual → headline SOTA table",
  },
];

const SCENARIO_PRESETS = [
  {
    id: "exec",
    label: "Executive Briefing",
    style: "Executive Briefing",
    pages: 10,
    hint: "For executives and decision-makers: conclusion-first pyramid structure highlighting key metrics, breakthroughs, and next-step approvals.",
  },
  {
    id: "proposal",
    label: "Solution Proposal",
    style: "Clean Business",
    pages: 12,
    hint: "For clients or review boards: problem statement, architecture, differentiators, rollout roadmap, and ROI.",
  },
  {
    id: "pitch",
    label: "Keynote / Pitch Deck",
    style: "Keynote Stage",
    pages: 8,
    hint: "Big-screen keynote visual pacing: one bold metric or takeaway per slide, minimal copy, strong visual contrast, market opportunity and business model.",
  },
  {
    id: "review",
    label: "Quarterly Review",
    style: "Infographic",
    pages: 8,
    hint: "Period retrospective using quantified comparison tables for targets vs actuals, key milestones, lessons learned, and next-quarter plan.",
  },
  {
    id: "course",
    label: "Training / Course",
    style: "Modern Classroom",
    pages: 10,
    hint: "Structured learning deck with crisp concepts, step-by-step breakdowns, vivid examples, and recap checkpoints.",
  },
];

const DELIVERY_MODES = [
  {
    id: "speech",
    label: "Presenter (Visual)",
    prompt: "Presenter layout: keep on-slide copy concise (<60 words), generous whitespace, spotlight hero numbers and visuals, put details in speaker notes.",
  },
  {
    id: "reading",
    label: "Reader (Detailed)",
    prompt: "Reader layout: self-explanatory deck suited for async sharing or PDF review, using structured cards and comparison tables to carry full arguments and metrics.",
  },
];

const SCRIPT_PROMPT_TEMPLATE = `Rewrite the following notes into a structured DeckLoom Markdown deck script:
---
title: Presentation Title
preset_style: Clean Business
main_color: "#1E3A8A"
accent_color: "#0EA5E9"
---

## [P1 | Cover] Main Headline
**Subtitle**: One-sentence core value proposition
> Speaker Notes: Opening hook (80-120 words) summarizing purpose and headline takeaway.

## [P2 | Comparison] Key Metrics & Milestones
| Phase | Goal | Deliverable |
| --- | --- | --- |
| Phase 1 | Foundation | Architecture Brief |
Layout: Clean 3-column comparison table with navy header.
> Speaker Notes: Walk through each phase and milestone cadence.
`;

const MODE_BADGE: Record<ResolvedRenderMode, { label: string; cls: string }> = {
  vector_svg: { label: "Vector / Native Table", cls: "bg-indigo-100 text-indigo-800" },
  hybrid_layered: { label: "Hybrid Layered", cls: "bg-emerald-100 text-emerald-800" },
  raster_editable: { label: "Poster + Rebuild", cls: "bg-amber-100 text-amber-800" },
};

function looksLikeStructuredScript(text: string): boolean {
  const s = text.trim();
  if (!s) return false;
  return /^---\s*\n/.test(s) || /^#{1,3}\s*[【\[]?\s*(?:P|Page\s*|Slide\s*|第\s*)\d+/im.test(s);
}

export const CreationHub: React.FC<Props> = ({ meta, onProjectCreated, onNotify }) => {
  const [tab, setTab] = useState<CreateTab>("paper");

  // Paper / ArXiv tab state
  const [arxivUrl, setArxivUrl] = useState("");
  const [paperFile, setPaperFile] = useState<File | null>(null);
  const [talkFormat, setTalkFormat] = useState<"conference_oral" | "group_meeting" | "lightning_pitch">("conference_oral");
  const [paperPages, setPaperPages] = useState(10);
  const paperRef = useRef<HTMLInputElement>(null);

  // Topic tab state
  const [theme, setTheme] = useState("");
  const [requirements, setRequirements] = useState("");
  const [pageCount, setPageCount] = useState(10);
  const [presetStyle, setPresetStyle] = useState("Swiss Editorial");
  const [useSearch, setUseSearch] = useState(true);
  const [activeScenario, setActiveScenario] = useState<string>("proposal");
  const [deliveryMode, setDeliveryMode] = useState<"speech" | "reading">("speech");

  // Doc / Script tab state (unified)
  const [rawText, setRawText] = useState("");
  const [mdPreview, setMdPreview] = useState<MarkdownPreviewResult | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);

  const [busyMode, setBusyMode] = useState<string | null>(null);
  const [busyHint, setBusyHint] = useState("");

  const wordRef = useRef<HTMLInputElement>(null);
  const pdfRef = useRef<HTMLInputElement>(null);

  const isScriptMode = looksLikeStructuredScript(rawText);

  useEffect(() => {
    if (tab !== "doc" || !rawText.trim() || !isScriptMode) {
      setMdPreview(null);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      setLoadingPreview(true);
      apiV2
        .previewMarkdown(rawText)
        .then((res) => {
          if (!cancelled) setMdPreview(res);
        })
        .catch(() => {})
        .finally(() => {
          if (!cancelled) setLoadingPreview(false);
        });
    }, 350);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [rawText, tab, isScriptMode]);

  const applyScenario = (sc: (typeof SCENARIO_PRESETS)[number]) => {
    setActiveScenario(sc.id);
    setPresetStyle(sc.style);
    setPageCount(sc.pages);
    if (!requirements.trim() || SCENARIO_PRESETS.some((x) => x.hint === requirements.trim())) {
      setRequirements(sc.hint);
    }
  };

  const handlePaperSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!paperFile && !arxivUrl.trim()) {
      onNotify("Upload a paper PDF or enter an ArXiv URL / ID (e.g., 1706.03762)", true);
      return;
    }
    setBusyMode("paper");
    setBusyHint(
      paperFile
        ? `Parsing "${paperFile.name}", extracting authentic figures & drafting defense script…`
        : `Fetching arXiv:${arxivUrl.trim()}, extracting authentic figures & drafting defense script…`
    );
    try {
      const proj = await api.createFromPaper({
        file: paperFile,
        arxivUrl: arxivUrl.trim() || undefined,
        talkFormat,
        pageCount: paperPages,
        presetStyle,
        language: "en",
      });
      const boundFigs = proj.pages.reduce((sum, p) => sum + (p.asset_paths?.length || 0), 0);
      onNotify(
        `Built ${proj.pages.length}-slide defense deck with ${boundFigs} authentic paper figure(s) & oral speaker notes!`
      );
      onProjectCreated(proj);
    } catch (err: any) {
      onNotify(err.message || "Paper conversion failed", true);
    } finally {
      setBusyMode(null);
      setBusyHint("");
    }
  };

  const handleOutline = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!theme.trim()) {
      onNotify("Please enter a presentation topic", true);
      return;
    }
    const modeSpec = DELIVERY_MODES.find((d) => d.id === deliveryMode)?.prompt || "";
    const mergedReq = [requirements.trim(), modeSpec].filter(Boolean).join("\n");
    setBusyMode("outline");
    setBusyHint("Gemini is drafting a pyramid outline, action titles, and proactive layer plan…");
    try {
      const proj = await api.createFromOutline({
        theme: theme.trim(),
        page_count: pageCount,
        requirements: mergedReq,
        options: {
          language: "en",
          preset_style: presetStyle,
          use_google_search: useSearch,
        },
      });
      onNotify(`Generated ${proj.pages.length}-slide structured outline with smart layer routing!`);
      onProjectCreated(proj);
    } catch (err: any) {
      onNotify(err.message || "Outline generation failed", true);
    } finally {
      setBusyMode(null);
      setBusyHint("");
    }
  };

  const handleSplitText = async () => {
    if (!rawText.trim()) {
      onNotify("Please paste a report, transcript, or Markdown script first", true);
      return;
    }
    setBusyMode("split");
    setBusyHint(isScriptMode ? "Compiling 1-to-1 structured script & speaker notes…" : "Splitting long document into slide cards without losing data…");
    try {
      const targetStyle = mdPreview?.meta?.preset_style || presetStyle;
      const proj = await api.createFromText({
        text: rawText,
        options: { language: "en", preset_style: targetStyle },
      });
      onNotify(
        isScriptMode
          ? `Compiled ${proj.pages.length}-slide script with speaker notes & smart layering!`
          : `Split document into ${proj.pages.length} slide cards!`
      );
      onProjectCreated(proj);
    } catch (err: any) {
      onNotify(err.message || "Import failed", true);
    } finally {
      setBusyMode(null);
      setBusyHint("");
    }
  };

  const handleWordUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    setBusyMode("word");
    setBusyHint(`Parsing "${f.name}" into lossless slide cards…`);
    try {
      const proj = await api.createFromWord(f, presetStyle);
      onNotify(`Converted Word document into ${proj.pages.length} slide cards!`);
      onProjectCreated(proj);
    } catch (err: any) {
      onNotify(err.message || "Word import failed", true);
    } finally {
      setBusyMode(null);
      setBusyHint("");
    }
  };

  const handlePdfUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    if (!files.length) return;
    setBusyMode("pdf");
    setBusyHint("Rendering source slides for two-pass PhotoRestore redesign…");
    try {
      const proj = await api.createFromPdfOrImages(
        files,
        files[0].name.replace(/\.[^.]+$/, ""),
        presetStyle
      );
      onNotify(`Imported ${proj.pages.length} source slides — ready to redesign in workspace!`);
      onProjectCreated(proj);
    } catch (err: any) {
      onNotify(err.message || "Source import failed", true);
    } finally {
      setBusyMode(null);
      setBusyHint("");
    }
  };

  const handleBlank = async () => {
    setBusyMode("blank");
    try {
      const proj = await api.createBlank("Untitled Presentation", { language: "en", preset_style: presetStyle });
      onProjectCreated(proj);
    } catch (err: any) {
      onNotify(err.message || "Failed to create project", true);
    } finally {
      setBusyMode(null);
    }
  };

  const copyPromptTemplate = async () => {
    try {
      await navigator.clipboard.writeText(SCRIPT_PROMPT_TEMPLATE);
      onNotify("Script prompt copied! Paste into any LLM for a zero-drift deck script.");
    } catch {
      onNotify("Copy failed. Please copy manually.", true);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-6 py-8">
      {/* Compact Hero Header */}
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs sm:flex-row sm:items-center">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-[11px] font-bold text-indigo-700">
            <Sparkles className="h-3.5 w-3.5" />
            Editable AI Slide Studio
          </div>
          <h1 className="mt-2 text-2xl font-black tracking-tight text-slate-900">
            Create a presentation
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Start from a topic, paste notes or a Markdown script, or redesign an existing PDF — export cleanly to editable PowerPoint.
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <select
            value={presetStyle}
            onChange={(e) => setPresetStyle(e.target.value)}
            title="Default visual style"
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800 outline-none focus:border-indigo-500"
          >
            {meta.preset_styles.map((s) => (
              <option key={s.name} value={s.name}>
                Style: {s.name}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={busyMode !== null}
            onClick={handleBlank}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-600 hover:bg-slate-50 disabled:opacity-50"
          >
            <PlusSquare className="h-3.5 w-3.5" />
            Blank Deck
          </button>
        </div>
      </div>

      {/* Unified 3-Tab Creation Card */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        {/* Tabs */}
        <div className="grid grid-cols-2 gap-1 border-b border-slate-200 bg-slate-50/70 p-1.5 sm:grid-cols-4">
          <button
            type="button"
            onClick={() => setTab("paper")}
            className={`flex items-center justify-center gap-2 rounded-xl py-2.5 text-xs font-extrabold transition ${
              tab === "paper"
                ? "bg-white text-violet-700 shadow-xs ring-1 ring-slate-200/80"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <BookOpen className="h-4 w-4" />
            Paper / ArXiv → Deck
          </button>
          <button
            type="button"
            onClick={() => setTab("topic")}
            className={`flex items-center justify-center gap-2 rounded-xl py-2.5 text-xs font-extrabold transition ${
              tab === "topic"
                ? "bg-white text-indigo-700 shadow-xs ring-1 ring-slate-200/80"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <Wand2 className="h-4 w-4" />
            Topic to Deck
          </button>
          <button
            type="button"
            onClick={() => setTab("doc")}
            className={`flex items-center justify-center gap-2 rounded-xl py-2.5 text-xs font-extrabold transition ${
              tab === "doc"
                ? "bg-white text-emerald-700 shadow-xs ring-1 ring-slate-200/80"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <FileText className="h-4 w-4" />
            Doc / Markdown
          </button>
          <button
            type="button"
            onClick={() => setTab("pdf")}
            className={`flex items-center justify-center gap-2 rounded-xl py-2.5 text-xs font-extrabold transition ${
              tab === "pdf"
                ? "bg-white text-amber-700 shadow-xs ring-1 ring-slate-200/80"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <ImagePlus className="h-4 w-4" />
            Redesign PDF
          </button>
        </div>

        {/* Busy Inline Banner */}
        {busyMode && busyHint && (
          <div className="flex items-center gap-2.5 border-b border-indigo-100 bg-indigo-50/80 px-6 py-3 text-xs font-bold text-indigo-800">
            <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
            <span>{busyHint}</span>
          </div>
        )}

        {/* Tab 0: Research Paper / ArXiv -> Editable Defense Deck */}
        {tab === "paper" && (
          <form onSubmit={handlePaperSubmit} className="space-y-5 p-6">
            <div className="rounded-xl border border-violet-200/80 bg-violet-50/50 p-3.5 text-xs text-violet-950">
              <span className="font-bold">Academic Defense Deck Engine: </span>
              Extracts authentic figures & benchmark tables verbatim from your paper PDF (zero fabricated numbers), structures a NeurIPS/ICML-grade oral narrative, binds real diagrams to the right slides, and writes 70–120 word spoken scripts per slide.
            </div>

            {/* Talk Format Presets */}
            <div>
              <div className="mb-2 text-[11px] font-bold text-slate-500">Presentation Format</div>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                {TALK_FORMATS.map((fmt) => (
                  <button
                    key={fmt.id}
                    type="button"
                    onClick={() => {
                      setTalkFormat(fmt.id);
                      setPaperPages(fmt.pages);
                    }}
                    className={`rounded-xl border p-3 text-left transition ${
                      talkFormat === fmt.id
                        ? "border-violet-500 bg-violet-50/60 ring-1 ring-violet-500/20"
                        : "border-slate-200 bg-white hover:border-violet-300"
                    }`}
                  >
                    <div className="text-xs font-extrabold text-slate-900">{fmt.label}</div>
                    <div className="mt-1 text-[11px] leading-snug text-slate-500">{fmt.desc}</div>
                  </button>
                ))}
              </div>
            </div>

            {/* ArXiv URL or PDF Upload */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-bold text-slate-700">
                  ArXiv URL or Paper ID
                </label>
                <input
                  type="text"
                  value={arxivUrl}
                  onChange={(e) => {
                    setArxivUrl(e.target.value);
                    if (e.target.value.trim()) setPaperFile(null);
                  }}
                  placeholder="e.g., 1706.03762 or https://arxiv.org/abs/2305.10601"
                  className="w-full rounded-xl border border-slate-300 bg-slate-50/50 px-3.5 py-3 text-sm font-medium outline-none focus:border-violet-500 focus:bg-white focus:ring-2 focus:ring-violet-500/15"
                />
                <div className="mt-1.5 flex flex-wrap gap-1.5 text-[11px] text-slate-400">
                  <span>Try:</span>
                  {["1706.03762", "2005.14165", "2305.10601"].map((ex) => (
                    <button
                      key={ex}
                      type="button"
                      onClick={() => {
                        setArxivUrl(ex);
                        setPaperFile(null);
                      }}
                      className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-600 hover:bg-violet-100 hover:text-violet-700"
                    >
                      {ex}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-bold text-slate-700">
                  Or Upload Paper PDF
                </label>
                <input
                  ref={paperRef}
                  type="file"
                  accept=".pdf,application/pdf"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null;
                    e.target.value = "";
                    if (f) {
                      setPaperFile(f);
                      setArxivUrl("");
                    }
                  }}
                />
                <button
                  type="button"
                  onClick={() => paperRef.current?.click()}
                  className={`flex w-full items-center justify-center gap-2 rounded-xl border-2 border-dashed px-4 py-3 text-xs font-bold transition ${
                    paperFile
                      ? "border-violet-400 bg-violet-50 text-violet-800"
                      : "border-slate-300 bg-slate-50/50 text-slate-600 hover:border-violet-400 hover:bg-violet-50/40"
                  }`}
                >
                  <FileUp className="h-4 w-4 text-violet-600" />
                  <span className="truncate">
                    {paperFile ? `Selected: ${paperFile.name}` : "Choose .pdf paper (NeurIPS, CVPR, thesis…)"}
                  </span>
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
              <div className="flex items-center gap-2">
                <select
                  value={paperPages}
                  onChange={(e) => setPaperPages(Number(e.target.value))}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800 outline-none"
                >
                  {[6, 8, 10, 12, 15].map((n) => (
                    <option key={n} value={n}>
                      {n} Slides
                    </option>
                  ))}
                </select>
                <span className="text-[11px] text-slate-400">
                  Includes authentic paper figures + oral speaker notes
                </span>
              </div>

              <button
                type="submit"
                disabled={busyMode !== null || (!paperFile && !arxivUrl.trim())}
                className="inline-flex items-center gap-2 rounded-xl bg-violet-600 px-6 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-violet-700 disabled:opacity-50"
              >
                {busyMode === "paper" ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <BookOpen className="h-4 w-4" />
                )}
                {busyMode === "paper" ? "Analyzing Paper…" : "Build Defense Deck"}
              </button>
            </div>
          </form>
        )}

        {/* Tab 1: Topic */}
        {tab === "topic" && (
          <form onSubmit={handleOutline} className="space-y-5 p-6">
            {/* Quick Scenario Chips */}
            <div>
              <div className="mb-2 text-[11px] font-bold text-slate-500">Scenario (auto-matches structure & slide count)</div>
              <div className="flex flex-wrap gap-2">
                {SCENARIO_PRESETS.map((sc) => (
                  <button
                    key={sc.id}
                    type="button"
                    onClick={() => applyScenario(sc)}
                    className={`rounded-full border px-3.5 py-1.5 text-xs font-bold transition ${
                      activeScenario === sc.id
                        ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                        : "border-slate-200 bg-white text-slate-600 hover:border-indigo-300"
                    }`}
                  >
                    {sc.label}
                  </button>
                ))}
                <div className="ml-auto flex items-center gap-1 rounded-full bg-slate-100 p-0.5">
                  {DELIVERY_MODES.map((dm) => (
                    <button
                      key={dm.id}
                      type="button"
                      onClick={() => setDeliveryMode(dm.id as "speech" | "reading")}
                      className={`rounded-full px-3 py-1 text-[11px] font-bold transition ${
                        deliveryMode === dm.id
                          ? "bg-white text-slate-900 shadow-2xs"
                          : "text-slate-500 hover:text-slate-800"
                      }`}
                    >
                      {dm.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-bold text-slate-700">Presentation Topic</label>
              <input
                type="text"
                value={theme}
                onChange={(e) => setTheme(e.target.value)}
                placeholder="e.g., 2026 Embodied AI Robotics Commercialization & Market Opportunity"
                className="w-full rounded-xl border border-slate-300 bg-slate-50/50 px-4 py-3 text-sm font-medium outline-none focus:border-indigo-500 focus:bg-white focus:ring-2 focus:ring-indigo-500/15"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-bold text-slate-700">
                Audience, key points, or custom outline (optional)
              </label>
              <textarea
                rows={3}
                value={requirements}
                onChange={(e) => setRequirements(e.target.value)}
                placeholder="e.g., Presenting to executive leadership; emphasize quantified traction, milestones, and next-step ask."
                className="w-full resize-none rounded-xl border border-slate-300 bg-slate-50/50 p-3.5 text-sm outline-none focus:border-indigo-500 focus:bg-white focus:ring-2 focus:ring-indigo-500/15"
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
              <div className="flex flex-wrap items-center gap-3">
                <select
                  value={pageCount}
                  onChange={(e) => setPageCount(Number(e.target.value))}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800 outline-none"
                >
                  {[4, 6, 8, 10, 12, 15, 20].map((n) => (
                    <option key={n} value={n}>
                      {n} Slides
                    </option>
                  ))}
                </select>

                <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-slate-600">
                  <input
                    type="checkbox"
                    checked={useSearch}
                    onChange={(e) => setUseSearch(e.target.checked)}
                    className="h-4 w-4 rounded accent-indigo-600"
                  />
                  <Globe className="h-3.5 w-3.5 text-indigo-600" />
                  Ground with Google Search
                </label>
              </div>

              <button
                type="submit"
                disabled={busyMode !== null}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50"
              >
                {busyMode === "outline" ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Sparkles className="h-4 w-4" />
                )}
                {busyMode === "outline" ? "Drafting Outline…" : "Generate Outline"}
              </button>
            </div>
          </form>
        )}

        {/* Tab 2: Unified Document / Word / Markdown Script */}
        {tab === "doc" && (
          <div className="space-y-4 p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs text-slate-500">
                Paste any report, notes, or structured Markdown script — the engine automatically detects
                <span className="font-bold text-emerald-700"> lossless splitting for prose</span> vs.
                <span className="font-bold text-indigo-700"> live diagnostics for structured scripts</span>.
              </div>
              <div className="flex items-center gap-2">
                <input ref={wordRef} type="file" accept=".docx" className="hidden" onChange={handleWordUpload} />
                <button
                  type="button"
                  disabled={busyMode !== null}
                  onClick={() => wordRef.current?.click()}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-bold text-emerald-700 hover:bg-emerald-100"
                >
                  {busyMode === "word" ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <FileSpreadsheet className="h-3.5 w-3.5" />
                  )}
                  Import Word (.docx)
                </button>
                <button
                  type="button"
                  onClick={copyPromptTemplate}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-100"
                >
                  <ClipboardCopy className="h-3.5 w-3.5" />
                  Copy Script Prompt
                </button>
              </div>
            </div>

            <div className={`grid grid-cols-1 gap-4 ${isScriptMode ? "lg:grid-cols-2" : ""}`}>
              <div className="flex flex-col">
                <textarea
                  rows={isScriptMode ? 14 : 9}
                  value={rawText}
                  onChange={(e) => setRawText(e.target.value)}
                  placeholder="Paste your full report, notes, or structured Markdown script (supports headings, lists, tables, > Speaker Notes: …)"
                  className="scrollbar-thin w-full rounded-xl border border-slate-300 bg-slate-50/50 p-3.5 font-mono text-xs leading-relaxed text-slate-800 outline-none focus:border-emerald-500 focus:bg-white focus:ring-2 focus:ring-emerald-500/15"
                />
                <div className="mt-3 flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <span>{rawText.length.toLocaleString()} chars</span>
                    {isScriptMode && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-bold text-indigo-700">
                        <FileCode2 className="h-3 w-3" />
                        Structured script detected (1-to-1)
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    disabled={busyMode !== null || !rawText.trim()}
                    onClick={handleSplitText}
                    className={`inline-flex items-center gap-1.5 rounded-xl px-5 py-2.5 text-xs font-bold text-white shadow-sm disabled:opacity-45 ${
                      isScriptMode ? "bg-indigo-600 hover:bg-indigo-700" : "bg-emerald-600 hover:bg-emerald-700"
                    }`}
                  >
                    {busyMode === "split" ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Sparkles className="h-3.5 w-3.5" />
                    )}
                    {isScriptMode ? "Compile & Open Workspace" : "Split & Open Workspace"}
                  </button>
                </div>
              </div>

              {/* Live Script Compiler Preview (auto-shown only when script syntax detected) */}
              {isScriptMode && (
                <div className="flex max-h-[380px] flex-col rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
                  <div className="mb-2.5 flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-700">Live Script Diagnostics</span>
                    {loadingPreview && <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-500" />}
                  </div>

                  {!mdPreview ? (
                    <div className="flex flex-1 items-center justify-center text-xs text-slate-400">
                      Parsing script structure…
                    </div>
                  ) : (
                    <div className="flex flex-1 flex-col gap-2.5 overflow-hidden">
                      <div className="grid grid-cols-3 gap-2">
                        <div className="rounded-lg border border-slate-200 bg-white p-2">
                          <div className="text-[10px] text-slate-400">Slides</div>
                          <div className="text-base font-extrabold text-slate-800">{mdPreview.slide_count}</div>
                        </div>
                        <div className="rounded-lg border border-slate-200 bg-white p-2">
                          <div className="text-[10px] text-slate-400">Notes</div>
                          <div className="flex items-center gap-1 text-base font-extrabold text-emerald-700">
                            <Mic className="h-3.5 w-3.5" />
                            {mdPreview.notes_coverage.with_notes}/{mdPreview.notes_coverage.total}
                          </div>
                        </div>
                        <div className="rounded-lg border border-slate-200 bg-white p-2">
                          <div className="text-[10px] text-slate-400">Mode</div>
                          <div className="mt-0.5 flex items-center gap-1 text-[11px] font-bold text-indigo-700">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            {mdPreview.is_structured ? "Deterministic" : "Smart Split"}
                          </div>
                        </div>
                      </div>

                      {mdPreview.warnings.length > 0 && (
                        <div className="rounded-lg border border-amber-200 bg-amber-50 p-2 text-[11px] text-amber-800">
                          {mdPreview.warnings.map((w, i) => (
                            <div key={i} className="flex items-start gap-1">
                              <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
                              <span>{w}</span>
                            </div>
                          ))}
                        </div>
                      )}

                      <div className="scrollbar-thin flex-1 space-y-1.5 overflow-y-auto pr-1">
                        {mdPreview.slides.map((s) => {
                          const badge = MODE_BADGE[s.resolved_render_mode];
                          return (
                            <div key={s.page_num} className="rounded-lg border border-slate-200 bg-white px-2.5 py-2">
                              <div className="flex items-center justify-between gap-2">
                                <span className="truncate text-xs font-bold text-slate-800">
                                  P{s.page_num} · {s.title}
                                </span>
                                <span className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold ${badge.cls}`}>
                                  {badge.label}
                                </span>
                              </div>
                              <div className="mt-0.5 text-[10px] text-slate-400">{s.render_mode_reason}</div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Tab 3: PDF / Original Screenshot Beautify */}
        {tab === "pdf" && (
          <div className="space-y-4 p-6">
            <div className="rounded-xl border border-amber-200/80 bg-amber-50/50 p-3.5 text-xs text-amber-900">
              <span className="font-bold">Two-Pass PhotoRestore Engine: </span>
              Separates copy from real photos, scientific charts, and product imagery, redesigns the layout with modern aesthetics, then restores the crisp original photos back into place.
            </div>

            <input
              ref={pdfRef}
              type="file"
              accept=".pdf,image/png,image/jpeg,image/webp,image/gif"
              multiple
              className="hidden"
              onChange={handlePdfUpload}
            />
            <button
              type="button"
              disabled={busyMode !== null}
              onClick={() => pdfRef.current?.click()}
              className="flex w-full flex-col items-center justify-center gap-2.5 rounded-2xl border-2 border-dashed border-amber-300 bg-amber-50/30 px-6 py-12 text-center transition hover:border-amber-400 hover:bg-amber-50/70"
            >
              {busyMode === "pdf" ? (
                <Loader2 className="h-8 w-8 animate-spin text-amber-600" />
              ) : (
                <FileUp className="h-8 w-8 text-amber-600" />
              )}
              <span className="text-sm font-extrabold text-slate-800">
                {busyMode === "pdf" ? "Rendering source slides…" : "Upload a PDF deck or slide screenshots"}
              </span>
              <span className="text-xs text-slate-500">Supports .pdf / .png / .jpg / .webp · Batch multi-select enabled</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
