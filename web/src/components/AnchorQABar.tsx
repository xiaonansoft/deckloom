import React, { useEffect, useState } from "react";
import {
  Anchor,
  Archive,
  Calculator,
  FileText,
  Palette,
  RefreshCw,
  ShieldCheck,
  Upload,
} from "lucide-react";
import { apiV2 } from "../api_v2";
import type { CostEstimate, DeckQAReport, JobProgressEvent } from "../types_v2";

interface Props {
  projectId: string;
  anchorLocked?: boolean;
  activeJob?: JobProgressEvent | null;
  stageLabel?: string;
  onRunAnchorPilot: () => void;
  onLockAnchors: () => void;
  onRetryFailed: (jobId?: string) => void;
  onOpenBrandKit: () => void;
  onProjectImported: (proj: any) => void;
  onSelectPageById?: (pageId: string) => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

export const AnchorQABar: React.FC<Props> = ({
  projectId,
  anchorLocked = false,
  activeJob,
  stageLabel,
  onRunAnchorPilot,
  onLockAnchors,
  onRetryFailed,
  onOpenBrandKit,
  onProjectImported,
  onSelectPageById,
  onNotify,
}) => {
  const [estimate, setEstimate] = useState<CostEstimate | null>(null);
  const [qaResult, setQaResult] = useState<{ report: DeckQAReport; contact_sheet_url: string | null } | null>(null);
  const [qaLoading, setQaLoading] = useState(false);

  const loadEstimate = async (stage: "draft" | "final_4k" = "draft") => {
    try {
      const res = await apiV2.estimateCost(projectId, [], stage);
      setEstimate(res);
    } catch (err: any) {
      onNotify(err.message, true);
    }
  };

  const handleRunQA = async () => {
    setQaLoading(true);
    try {
      const res = await apiV2.runDeckQA(projectId);
      setQaResult(res);
      onNotify(`Deck visual QA finished — overall score: ${res.report.overall_score}/100`);
    } catch (err: any) {
      onNotify(err.message, true);
    } finally {
      setQaLoading(false);
    }
  };

  const handleImportBundle = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    try {
      const proj = await apiV2.importProjectBundle(f);
      onProjectImported(proj);
      onNotify(`Imported project bundle: ${proj.name || proj.title || proj.id}`);
    } catch (err: any) {
      onNotify(err.message, true);
    }
  };

  return (
    <div className="space-y-2">
      {/* Main action strip */}
      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 shadow-xs">
        <button
          type="button"
          onClick={onRunAnchorPilot}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-50 px-2.5 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100"
        >
          <Anchor className="h-3.5 w-3.5" /> 1. Pilot 2 Anchor Slides
        </button>

        <button
          type="button"
          onClick={onLockAnchors}
          className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-bold transition ${
            anchorLocked
              ? "bg-emerald-600 text-white"
              : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          {anchorLocked ? "✓ Visual DNA Locked" : "2. Lock Visual DNA"}
        </button>

        <button
          type="button"
          onClick={() => loadEstimate("draft")}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <Calculator className="h-3.5 w-3.5 text-slate-500" /> Cost Estimate
        </button>

        <button
          type="button"
          disabled={qaLoading}
          onClick={handleRunQA}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
          {qaLoading ? "Auditing…" : "Deck QA Audit"}
        </button>

        <button
          type="button"
          onClick={onOpenBrandKit}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <Palette className="h-3.5 w-3.5 text-indigo-500" /> Brand Kits
        </button>

        <div className="ml-auto flex items-center gap-1.5">
          <a
            href={apiV2.getTeleprompterDownloadUrl(projectId)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <FileText className="h-3.5 w-3.5" /> Speaker Notes
          </a>
          <a
            href={apiV2.getBundleDownloadUrl(projectId)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <Archive className="h-3.5 w-3.5" /> Export Bundle
          </a>
          <label className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100">
            <Upload className="h-3.5 w-3.5" /> Import Bundle
            <input type="file" accept=".zip" className="hidden" onChange={handleImportBundle} />
          </label>
        </div>
      </div>

      {/* Live SSE Progress Banner */}
      {activeJob && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-3.5 py-2 text-xs">
          <div className="flex items-center gap-2 font-semibold text-indigo-900">
            <span className="rounded bg-indigo-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
              {stageLabel || activeJob.stage}
            </span>
            <span>{activeJob.message}</span>
            {activeJob.total > 0 && (
              <span className="font-mono text-indigo-700">
                ({activeJob.done}/{activeJob.total})
              </span>
            )}
          </div>
          {activeJob.failed_page_ids.length > 0 && (
            <button
              type="button"
              onClick={() => onRetryFailed(activeJob.job_id)}
              className="inline-flex items-center gap-1 rounded-lg bg-amber-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-amber-700"
            >
              <RefreshCw className="h-3 w-3" /> Retry Failed ({activeJob.failed_page_ids.length})
            </button>
          )}
        </div>
      )}

      {/* Pre-flight Estimate Box */}
      {estimate && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
          <div className="flex items-center justify-between font-bold text-slate-700">
            <span>
              Estimate: {estimate.page_count} slides · {estimate.image_calls} image calls · {estimate.vision_calls} vision calls · ~{estimate.estimated_seconds}s
            </span>
            <button type="button" onClick={() => setEstimate(null)} className="text-[11px] text-slate-400">
              Dismiss
            </button>
          </div>
          <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-[11px] text-slate-500">
            {estimate.tips.map((t, i) => (
              <li key={i}>{t}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Deck QA Report Box */}
      {qaResult && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-bold text-emerald-900">
              Deck QA Score: {qaResult.report.overall_score}/100 — {qaResult.report.summary}
            </span>
            <button type="button" onClick={() => setQaResult(null)} className="text-[11px] text-slate-500">
              Close
            </button>
          </div>
          {qaResult.report.issues.length > 0 && (
            <div className="mt-2 space-y-1.5">
              {qaResult.report.issues.map((iss, idx) => (
                <div key={idx} className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5">
                  <div>
                    <span className="mr-1.5 font-bold text-amber-700">P{iss.page_num} [{iss.category}]</span>
                    <span className="text-slate-700">{iss.summary}</span>
                  </div>
                  {iss.page_id && onSelectPageById && (
                    <button
                      type="button"
                      onClick={() => onSelectPageById(iss.page_id!)}
                      className="rounded bg-indigo-50 px-2 py-0.5 text-[11px] font-bold text-indigo-700 hover:bg-indigo-100"
                    >
                      Jump & Fix
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

/** Keyboard shortcuts for DeckWorkspace: ArrowLeft/ArrowRight, Space (hold compare), Cmd/Ctrl+Z (rollback). */
export function useWorkspaceShortcuts(handlers: {
  onPrevPage: () => void;
  onNextPage: () => void;
  onUndo?: () => void;
  onHoldCompare?: (holding: boolean) => void;
}) {
  useEffect(() => {
    const isTyping = (target: EventTarget | null) =>
      target instanceof HTMLElement &&
      (target.tagName === "INPUT" ||
        target.tagName === "TEXTAREA" ||
        target.tagName === "SELECT" ||
        target.isContentEditable);
    const isInteractiveControl = (target: EventTarget | null) =>
      target instanceof HTMLElement &&
      (target.tagName === "BUTTON" || target.tagName === "SELECT" || target.tagName === "A");

    const onKeyDown = (e: KeyboardEvent) => {
      if (isTyping(e.target)) return;
      if (e.key === "ArrowLeft" && !e.shiftKey && !e.altKey && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        handlers.onPrevPage();
      } else if (e.key === "ArrowRight" && !e.shiftKey && !e.altKey && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        handlers.onNextPage();
      } else if (
        e.code === "Space" &&
        !e.shiftKey &&
        !e.altKey &&
        !isInteractiveControl(e.target) &&
        handlers.onHoldCompare
      ) {
        e.preventDefault();
        handlers.onHoldCompare(true);
      } else if (
        (e.metaKey || e.ctrlKey) &&
        !e.shiftKey &&
        !e.altKey &&
        e.key.toLowerCase() === "z" &&
        handlers.onUndo
      ) {
        e.preventDefault();
        handlers.onUndo();
      }
    };

    const onKeyUp = (e: KeyboardEvent) => {
      if (e.code === "Space" && handlers.onHoldCompare) {
        handlers.onHoldCompare(false);
      }
    };

    const onWindowBlur = () => {
      if (handlers.onHoldCompare) handlers.onHoldCompare(false);
    };

    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", onWindowBlur);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", onWindowBlur);
    };
  }, [handlers]);
}
