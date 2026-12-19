import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCopy,
  FileCode2,
  Loader2,
  Mic,
  Sparkles,
} from "lucide-react";
import { apiV2 } from "../api_v2";
import type { MarkdownPreviewResult, ResolvedRenderMode } from "../types_v2";

const PROMPT_TEMPLATE = `Rewrite the following notes into a structured DeckLoom Markdown deck script:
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
  vector_svg: { label: "Vector / Native Table", cls: "bg-violet-100 text-violet-800" },
  hybrid_layered: { label: "Hybrid Layered", cls: "bg-emerald-100 text-emerald-800" },
  raster_editable: { label: "Full-Slide + Rebuild", cls: "bg-amber-100 text-amber-800" },
};

interface Props {
  onCompileSubmit: (markdownText: string, presetStyle: string) => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
  defaultStyle?: string;
}

export const MarkdownCompilerTab: React.FC<Props> = ({
  onCompileSubmit,
  onNotify,
  defaultStyle = "Clean Business",
}) => {
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<MarkdownPreviewResult | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!text.trim()) {
      setPreview(null);
      return;
    }
    const timer = window.setTimeout(() => {
      setLoadingPreview(true);
      apiV2
        .previewMarkdown(text)
        .then(setPreview)
        .catch(() => {})
        .finally(() => setLoadingPreview(false));
    }, 350);
    return () => window.clearTimeout(timer);
  }, [text]);

  const copyPrompt = async () => {
    try {
      await navigator.clipboard.writeText(PROMPT_TEMPLATE);
      onNotify("Script template copied! Paste it into any LLM to generate a 1-to-1 lossless deck.");
    } catch {
      onNotify("Copy failed. Please copy manually.", true);
    }
  };

  const handleCompile = async () => {
    if (!text.trim()) {
      onNotify("Please paste a structured Markdown script first", true);
      return;
    }
    setSubmitting(true);
    try {
      await onCompileSubmit(text, preview?.meta?.preset_style || defaultStyle);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {/* Left: Editor */}
      <div className="flex flex-col rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileCode2 className="h-4 w-4 text-indigo-600" />
            <h3 className="text-sm font-bold text-slate-800">Markdown Deck Compiler (1-to-1 Zero Drift)</h3>
          </div>
          <button
            type="button"
            onClick={copyPrompt}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-bold text-indigo-700 hover:bg-indigo-100"
          >
            <ClipboardCopy className="h-3.5 w-3.5" /> Copy Script Prompt
          </button>
        </div>

        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={15}
          placeholder="Paste Markdown with YAML frontmatter and `## [P1 | Cover]` slide markers to preview pagination, render routing, and speaker notes live…"
          className="scrollbar-thin w-full flex-1 resize-none rounded-xl border border-slate-200 bg-slate-50 p-3 font-mono text-xs leading-relaxed text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
        />

        <div className="mt-3 flex items-center justify-between">
          <span className="text-[11px] text-slate-400">
            Auto-detects speaker notes, layout hints, native tables, and transparent illustration directives
          </span>
          <button
            type="button"
            disabled={submitting || !text.trim()}
            onClick={handleCompile}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
            Compile & Open Workspace
          </button>
        </div>
      </div>

      {/* Right: Real-time Compiler Diagnostics */}
      <div className="flex flex-col rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
        <div className="mb-3 flex items-center justify-between">
          <span className="text-xs font-bold text-slate-700">Live Compiler Diagnostics</span>
          {loadingPreview && <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-500" />}
        </div>

        {!preview ? (
          <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white/60 p-6 text-center text-xs text-slate-400">
            Paste a Markdown deck script to inspect slide count, assigned render engines, and speaker-note coverage.
          </div>
        ) : (
          <div className="flex flex-1 flex-col gap-3 overflow-hidden">
            {/* Summary strip */}
            <div className="grid grid-cols-3 gap-2">
              <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                <div className="text-[10px] text-slate-400">Slides</div>
                <div className="mt-0.5 text-lg font-extrabold text-slate-800">{preview.slide_count}</div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                <div className="text-[10px] text-slate-400">Speaker Notes</div>
                <div className="mt-0.5 flex items-center gap-1 text-lg font-extrabold text-emerald-700">
                  <Mic className="h-4 w-4" />
                  {preview.notes_coverage.with_notes}/{preview.notes_coverage.total}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                <div className="text-[10px] text-slate-400">Compile Mode</div>
                <div className="mt-1 flex items-center gap-1 text-xs font-bold text-indigo-700">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {preview.is_structured ? "1-to-1 Exact" : "Smart Split Fallback"}
                </div>
              </div>
            </div>

            {preview.warnings.length > 0 && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-800">
                {preview.warnings.map((w, i) => (
                  <div key={i} className="flex items-start gap-1.5">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span>{w}</span>
                  </div>
                ))}
              </div>
            )}

            {/* Slide list */}
            <div className="scrollbar-thin flex-1 space-y-2 overflow-y-auto pr-1">
              {preview.slides.map((s) => {
                const badge = MODE_BADGE[s.resolved_render_mode];
                return (
                  <div key={s.page_num} className="rounded-xl border border-slate-200 bg-white p-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <div className="truncate text-xs font-bold text-slate-800">
                        P{s.page_num} · {s.title}
                      </div>
                      <span className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold ${badge.cls}`}>
                        {badge.label}
                      </span>
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-[10px] text-slate-500">
                      <span>Role: {s.page_role}</span>
                      <span>Chars: {s.char_count}</span>
                      {s.has_table && <span className="font-bold text-violet-700">Table</span>}
                      {s.has_speaker_notes && <span className="font-bold text-emerald-700">Notes</span>}
                    </div>
                    <div className="mt-1 text-[10px] text-slate-400">{s.render_mode_reason}</div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
