import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Anchor,
  Archive,
  ArrowDown,
  ArrowUp,
  Boxes,
  Calculator,
  Check,
  ChevronDown,
  ChevronRight,
  Clock,
  Copy,
  Download,
  Eye,
  FileDown,
  FileText,
  GripVertical,
  Image as ImageIcon,
  ImagePlus,
  Layers,
  Loader2,
  MessageSquare,
  Mic,
  Package,
  Palette,
  Play,
  Plus,
  RefreshCw,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Upload,
  Wand2,
  X,
} from "lucide-react";
import { api } from "../api";
import { apiV2 } from "../api_v2";
import { useJobStream } from "../hooks/useJobStream";
import type {
  ColorPalette,
  ConcreteRenderMode,
  DeckOptions,
  ExportHistoryItem,
  JobState,
  MetaPayload,
  PageRole,
  Project,
  RenderMode,
  SlideCard,
  TrialDraft,
} from "../types";
import type { CostEstimate, DeckQAReport } from "../types_v2";
import { BrandKitModal } from "./BrandKitModal";
import { ColorStudioModal } from "./ColorStudioModal";
import { ReviewShareModal } from "./ReviewShareModal";
import { SlideStudioModal } from "./SlideStudioModal";

const RENDER_MODE_LABELS: Record<RenderMode, string> = {
  auto: "Smart Routing (Recommended · Auto Layered)",
  vector_svg: "🔷 100% Native Vector Shapes (SVG)",
  hybrid_layered: "🧩 Native Cards + Transparent Illustration",
  raster_editable: "🖼️ Visual Poster + Seamless Erase",
};

const REC_BADGE_META: Record<ConcreteRenderMode, { label: string; cls: string }> = {
  vector_svg: {
    label: "Auto: Native Vector / Table",
    cls: "bg-indigo-50 text-indigo-700 border-indigo-200",
  },
  hybrid_layered: {
    label: "Auto: Layered Card + Illustration",
    cls: "bg-violet-50 text-violet-700 border-violet-200",
  },
  raster_editable: {
    label: "Auto: Visual Poster + Erase",
    cls: "bg-amber-50 text-amber-700 border-amber-200",
  },
};

const ROLE_LABELS: Record<PageRole, string> = {
  封面页: "Cover",
  目录页: "Agenda",
  章节过渡页: "Section",
  正文页: "Content",
  结束页: "Closing",
};

const ROLE_COLORS: Record<PageRole, string> = {
  封面页: "bg-indigo-50 text-indigo-700 border-indigo-200",
  目录页: "bg-sky-50 text-sky-700 border-sky-200",
  章节过渡页: "bg-amber-50 text-amber-700 border-amber-200",
  正文页: "bg-slate-100 text-slate-700 border-slate-200",
  结束页: "bg-emerald-50 text-emerald-700 border-emerald-200",
};

interface Props {
  project: Project;
  meta: MetaPayload;
  onProjectUpdated: (proj: Project) => void;
  onProjectImported?: (proj: Project) => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

export const DeckWorkspace: React.FC<Props> = ({
  project,
  meta,
  onProjectUpdated,
  onProjectImported,
  onNotify,
}) => {
  // Legacy poll fallback + SSE stream unified state
  const [fallbackJob, setFallbackJob] = useState<JobState | null>(null);
  const [appearanceOpen, setAppearanceOpen] = useState(false);
  // Non-destructive trial draft state (test style/aspect/brand on 2 pages before saving)
  const [trialDraftOptions, setTrialDraftOptions] = useState<Partial<DeckOptions>>({});
  const [trialBrandKitId, setTrialBrandKitId] = useState<string | null | undefined>(undefined);
  const [trialColorPalette, setTrialColorPalette] = useState<ColorPalette | null>(null);
  const [trialUseSmartColor, setTrialUseSmartColor] = useState<boolean | null>(null);
  const [trialPageIds, setTrialPageIds] = useState<string[]>([]);
  const [trialRunning, setTrialRunning] = useState(false);
  const [trialApplyingId, setTrialApplyingId] = useState<string | null>(null);
  const [trialColorModalOpen, setTrialColorModalOpen] = useState(false);
  const [trialPreviewDraft, setTrialPreviewDraft] = useState<TrialDraft | null>(null);
  const [trialComparePageId, setTrialComparePageId] = useState<string | null>(null);
  const [brandKitOpen, setBrandKitOpen] = useState(false);
  const [studioPageId, setStudioPageId] = useState<string | null>(null);
  const [studioSeedInstruction, setStudioSeedInstruction] = useState<string>("");
  const [reviewOpen, setReviewOpen] = useState(false);
  const [reviewInitialPageId, setReviewInitialPageId] = useState<string | null>(null);

  const [styleUploading, setStyleUploading] = useState(false);
  const [bgUploading, setBgUploading] = useState(false);
  const [exportDrawerOpen, setExportDrawerOpen] = useState(false);
  const [exportHistory, setExportHistory] = useState<ExportHistoryItem[]>([]);
  const [useAiInpaint, setUseAiInpaint] = useState(false);
  const [moreToolsOpen, setMoreToolsOpen] = useState(false);

  const [estimate, setEstimate] = useState<CostEstimate | null>(null);
  const [qaResult, setQaResult] = useState<{ report: DeckQAReport; contact_sheet_url: string | null } | null>(null);
  const [qaLoading, setQaLoading] = useState(false);
  const [draggedPageId, setDraggedPageId] = useState<string | null>(null);
  const [dragOverPageId, setDragOverPageId] = useState<string | null>(null);

  const styleRef = useRef<HTMLInputElement>(null);
  const bgRef = useRef<HTMLInputElement>(null);

  const loadExportHistory = () => {
    api
      .listExports(project.id)
      .then((res) => setExportHistory(res.items || []))
      .catch(() => {});
  };

  // Auto-open review modal if URL has ?review=<project.id>
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("review") === project.id) {
      setReviewOpen(true);
    }
  }, [project.id]);

  // SSE Job Stream (v0.4 native real-time progress + refresh recovery + failed-page retry)
  const {
    activeJob: sseJob,
    stageLabel,
    subscribe: subscribeJobStream,
    clearJob: clearSseJob,
  } = useJobStream({
    projectId: project.id,
    onProgress: (evt) => {
      if (evt.kind === "generate") {
        api.getProject(project.id).then(onProjectUpdated).catch(() => {});
      }
    },
    onFinished: (evt) => {
      setFallbackJob(null);
      api.getProject(project.id).then(onProjectUpdated).catch(() => {});
      if (evt.status === "completed") {
        if (evt.kind === "export" && evt.result?.download_url) {
          onNotify(`Export complete: ${evt.result.filename}`);
          loadExportHistory();
          const a = document.createElement("a");
          a.href = evt.result.download_url;
          a.download = evt.result.filename || "export.pptx";
          document.body.appendChild(a);
          a.click();
          a.remove();
        } else if (evt.kind === "generate") {
          onNotify("Slide generation complete!");
        }
      } else if (evt.status === "partial") {
        onNotify(`${evt.failed_page_ids.length} slide(s) failed — click Retry Failed`, true);
      } else if (evt.status === "failed") {
        onNotify(evt.error || evt.message || "Job failed", true);
      }
    },
  });

  // Fallback polling only if SSE isn't connected yet
  useEffect(() => {
    if (!fallbackJob || sseJob) return;
    if (fallbackJob.status === "completed" || fallbackJob.status === "failed") return;
    const timer = window.setInterval(async () => {
      try {
        const latest = await api.getJob(fallbackJob.id);
        setFallbackJob(latest);
        if (latest.kind === "generate") {
          const fresh = await api.getProject(project.id);
          onProjectUpdated(fresh);
        }
        if (latest.status === "completed") {
          window.clearInterval(timer);
          if (latest.kind === "export" && latest.result?.download_url) {
            onNotify(`Export complete: ${latest.result.filename}`);
            loadExportHistory();
            const a = document.createElement("a");
            a.href = latest.result.download_url;
            a.download = latest.result.filename || "export.pptx";
            document.body.appendChild(a);
            a.click();
            a.remove();
          } else if (latest.kind === "generate") {
            onNotify("Slide generation complete!");
          }
        } else if (latest.status === "failed") {
          window.clearInterval(timer);
          onNotify(latest.error || "Job failed", true);
        }
      } catch {
        // transient
      }
    }, 1800);
    return () => window.clearInterval(timer);
  }, [fallbackJob, sseJob, project.id]);

  useEffect(() => {
    if (exportDrawerOpen) loadExportHistory();
  }, [exportDrawerOpen, project.id]);

  const runningJobId = sseJob?.status === "running" || sseJob?.status === "queued"
    ? sseJob.job_id
    : fallbackJob?.status === "running" || fallbackJob?.status === "queued"
      ? fallbackJob.id
      : null;
  const isJobRunning = Boolean(runningJobId);
  const displayJobKind = sseJob?.kind || fallbackJob?.kind || "";
  const displayJobMsg = sseJob?.message || fallbackJob?.message || "";
  const displayJobDone = sseJob ? sseJob.done : fallbackJob?.done || 0;
  const displayJobTotal = sseJob ? sseJob.total : fallbackJob?.total || 1;
  const errorPageIdSet = new Set(
    project.pages.filter((p) => p.status === "error" || !!p.error).map((p) => p.id)
  );
  const failedPageIds = sseJob?.failed_page_ids?.length
    ? sseJob.failed_page_ids.filter((id) => errorPageIdSet.has(id))
    : Array.from(errorPageIdSet);

  const attachJob = (job: JobState) => {
    clearSseJob();
    setFallbackJob(job);
    subscribeJobStream(job.id);
  };

  const handleStyleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    setStyleUploading(true);
    try {
      const updated = await api.uploadStyleReference(project.id, f);
      onProjectUpdated(updated);
      const count = updated.style_gene?.regions?.length || 0;
      onNotify(`Style clone enabled! Detected ${count} role regions & 3-color palette`);
    } catch (err: any) {
      onNotify(err.message || "Failed to parse reference style", true);
    } finally {
      setStyleUploading(false);
    }
  };

  const handleClearStyle = async () => {
    try {
      const updated = await api.clearStyleReference(project.id);
      onProjectUpdated(updated);
      onNotify("Reference style clone cleared");
    } catch (err: any) {
      onNotify(err.message || "Failed to clear", true);
    }
  };

  const handleBgUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    setBgUploading(true);
    try {
      const updated = await api.uploadGlobalBg(project.id, f);
      onProjectUpdated(updated);
      onNotify("Global background canvas set");
    } catch (err: any) {
      onNotify(err.message || "Background upload failed", true);
    } finally {
      setBgUploading(false);
    }
  };

  // Effective candidate options assembled from local trial overrides + saved project options
  const candidateTrialOptions = (): DeckOptions => ({
    ...project.options,
    ...trialDraftOptions,
    ...(trialColorPalette
      ? { color_palette: trialColorPalette, use_smart_color: trialUseSmartColor ?? false }
      : trialUseSmartColor !== null
        ? { use_smart_color: trialUseSmartColor }
        : {}),
  });
  const candidateBrandKitId =
    trialBrandKitId !== undefined ? (trialBrandKitId || null) : (project.brand_kit_id || null);
  const hasUnsavedStyleChanges =
    Object.keys(trialDraftOptions).filter((k) => k !== "color_palette" && k !== "use_smart_color").length > 0 ||
    trialColorPalette !== null ||
    trialUseSmartColor !== null ||
    trialBrandKitId !== undefined;

  const persistCurrentAppearance = async (): Promise<boolean> => {
    if (!hasUnsavedStyleChanges) return true;
    try {
      const opts = candidateTrialOptions();
      // Apply BrandKit first (when newly bound), then patch explicit option overrides so overrides win!
      if (trialBrandKitId !== undefined) {
        if (candidateBrandKitId && candidateBrandKitId !== project.brand_kit_id) {
          const withBrand = await apiV2.applyBrandKit(project.id, candidateBrandKitId);
          onProjectUpdated(withBrand);
        } else if (!candidateBrandKitId && project.brand_kit_id) {
          const unbound = await api.patchProject(project.id, { brand_kit_id: null });
          onProjectUpdated(unbound);
        }
      }
      const updated = await api.patchProject(project.id, { options: opts });
      onProjectUpdated(updated);
      setTrialDraftOptions({});
      setTrialBrandKitId(undefined);
      setTrialColorPalette(null);
      setTrialUseSmartColor(null);
      return true;
    } catch (err: any) {
      onNotify(err.message || "Failed to save appearance settings", true);
      return false;
    }
  };

  const handleRunTrialDraft = async () => {
    if (trialRunning) return;
    setTrialRunning(true);
    try {
      const opts = candidateTrialOptions();
      const res = await api.createTrialDraft(project.id, {
        page_ids: trialPageIds.length > 0 ? trialPageIds : undefined,
        options: opts,
        brand_kit_id: candidateBrandKitId,
      });
      onProjectUpdated(res.project);
      setTrialPreviewDraft(res.draft);
      const firstDraftPage = (res.draft?.page_ids || [])[0] || null;
      setTrialComparePageId(firstDraftPage);
      const imgCount = Object.keys(res.draft?.images || {}).length;
      if (imgCount === 0) {
        const firstErr = (res.draft?.summary?.pages || []).find((p: any) => p.error)?.error;
        onNotify(firstErr ? `Trial failed: ${firstErr}` : "Trial produced no preview image. Check settings and retry.", true);
      } else {
        onNotify(`Trial draft generated ${imgCount} preview(s) (unsaved). Compare before applying.`);
      }
    } catch (err: any) {
      onNotify(err.message || "Trial draft failed", true);
    } finally {
      setTrialRunning(false);
    }
  };

  const handleApplyTrialDraft = async (draft: TrialDraft) => {
    setTrialApplyingId(draft.id);
    try {
      const updated = await api.applyTrialDraft(project.id, draft.id, draft.page_ids);
      onProjectUpdated(updated);
      // Clear local overrides because they are now saved into project options
      setTrialDraftOptions({});
      setTrialBrandKitId(undefined);
      setTrialColorPalette(null);
      setTrialUseSmartColor(null);
      setTrialPreviewDraft(null);
      setTrialComparePageId(null);
      onNotify("Applied trial preview & updated project appearance! Click Regenerate All to apply across the deck.");
    } catch (err: any) {
      onNotify(err.message || "Failed to apply trial draft", true);
    } finally {
      setTrialApplyingId(null);
    }
  };

  const handleDiscardAllOverrides = () => {
    setTrialDraftOptions({});
    setTrialBrandKitId(undefined);
    setTrialColorPalette(null);
    setTrialUseSmartColor(null);
    setTrialPreviewDraft(null);
    setTrialComparePageId(null);
    onNotify("Discarded unsaved appearance changes");
  };

  const handleRevertSavedOptions = async () => {
    try {
      const updated = await api.revertSavedOptions(project.id);
      onProjectUpdated(updated);
      onNotify("Reverted to previous appearance settings");
    } catch (err: any) {
      onNotify(err.message || "Revert failed", true);
    }
  };

  const handleGenerate = async (pageIds?: string[], regenerateExisting = false) => {
    try {
      const job = await api.startGenerate(project.id, {
        page_ids: pageIds,
        regenerate_existing: regenerateExisting,
      });
      attachJob(job);
    } catch (err: any) {
      onNotify(err.message || "Failed to start generation", true);
    }
  };

  const handleGenerateAllWithCurrent = async () => {
    const ok = await persistCurrentAppearance();
    if (!ok) return;
    setTrialPreviewDraft(null);
    setTrialComparePageId(null);
    setAppearanceOpen(false);
    await handleGenerate(undefined, true);
  };

  const handleRunAnchorPilot = async () => {
    if (!project.pages.length) return;
    const cover = project.pages[0]?.id;
    const body =
      project.pages.find((p, i) => i > 0 && p.page_role !== "目录页" && p.page_role !== "章节过渡页")?.id ||
      project.pages[1]?.id;
    const pilotIds = [cover, body].filter(Boolean) as string[];
    onNotify(`Generating ${pilotIds.length} anchor pilot slide(s)… lock visual DNA once satisfied.`);
    await handleGenerate(pilotIds, true);
  };

  const handleToggleAnchorLock = async () => {
    try {
      const nextLocked = !project.anchor_locked;
      // Pass empty array when locking so backend auto-picks valid generated anchor pages (filtering out deleted IDs)
      const updated = await apiV2.setAnchorLock(project.id, [], nextLocked);
      onProjectUpdated(updated);
      onNotify(
        nextLocked
          ? "Visual anchor locked! Subsequent slides will match the anchor grid and style."
          : "Visual anchor unlocked"
      );
    } catch (err: any) {
      onNotify(err.message || "Failed to update anchor lock", true);
    }
  };

  const handleRetryFailed = async () => {
    try {
      const job = await apiV2.retryFailedPages(project.id, {
        job_id: sseJob?.job_id,
        page_ids: failedPageIds,
      });
      attachJob(job);
      onNotify(`Retrying ${failedPageIds.length} failed slide(s)…`);
    } catch (err: any) {
      onNotify(err.message || "Retry failed", true);
    }
  };

  const handleRunQA = async () => {
    setQaLoading(true);
    try {
      const res = await apiV2.runDeckQA(project.id);
      setQaResult(res);
      const fresh = await api.getProject(project.id);
      onProjectUpdated(fresh);
      onNotify(`Deck QA finished: ${res.report.overall_score}/100 (${res.report.issues.length} suggestion(s))`);
    } catch (err: any) {
      onNotify(err.message || "QA audit failed", true);
    } finally {
      setQaLoading(false);
    }
  };

  const handleLoadEstimate = async () => {
    try {
      const res = await apiV2.estimateCost(project.id, [], "draft");
      setEstimate(res);
    } catch (err: any) {
      onNotify(err.message || "Estimate failed", true);
    }
  };

  const handleExport = async (
    mode: "html_editorial" | "native_editorial_pptx" | "native_layered_pptx" | "editable_pptx" | "native_restyle_pptx" | "poster_layer_pptx" | "reconstruct_pptx" | "template_pptx" | "image_pptx" | "pdf" | "delivery_pack",
    pageIds?: string[]
  ) => {
    setExportDrawerOpen(false);
    try {
      const job = await api.startExport(project.id, {
        mode,
        page_ids: pageIds,
        use_ai_inpaint: useAiInpaint,
      });
      attachJob(job);
    } catch (err: any) {
      onNotify(err.message || "Failed to start export", true);
    }
  };

  const handleImportBundle = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    try {
      const proj = await apiV2.importProjectBundle(f);
      if (onProjectImported) {
        onProjectImported(proj);
      } else {
        onProjectUpdated(proj);
      }
      onNotify(`Imported bundle: ${proj.name || proj.id}`);
    } catch (err: any) {
      onNotify(err.message || "Bundle import failed", true);
    }
  };

  const handlePatchPage = async (
    pageId: string,
    patch: {
      page_role?: PageRole;
      render_mode?: RenderMode;
      title?: string;
      content?: string;
      custom_prompt?: string;
      speaker_notes?: string;
      transparent_asset_prompt?: string;
      clear_generated?: boolean;
    }
  ) => {
    try {
      const updated = await api.patchPage(project.id, pageId, patch);
      onProjectUpdated(updated);
    } catch (err: any) {
      onNotify(err.message || "Failed to save slide", true);
    }
  };

  const handleMovePage = async (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= project.pages.length) return;
    const ids = project.pages.map((p) => p.id);
    [ids[idx], ids[target]] = [ids[target], ids[idx]];
    try {
      const updated = await api.reorderPages(project.id, ids);
      onProjectUpdated(updated);
    } catch (err: any) {
      onNotify(err.message || "Failed to reorder slides", true);
    }
  };

  const handleDropReorder = async (sourceId: string, targetId: string) => {
    if (!sourceId || !targetId || sourceId === targetId) return;
    const ids = project.pages.map((p) => p.id);
    const fromIdx = ids.indexOf(sourceId);
    const toIdx = ids.indexOf(targetId);
    if (fromIdx < 0 || toIdx < 0) return;
    ids.splice(fromIdx, 1);
    ids.splice(toIdx, 0, sourceId);
    try {
      const updated = await api.reorderPages(project.id, ids);
      onProjectUpdated(updated);
    } catch (err: any) {
      onNotify(err.message || "Failed to reorder slides", true);
    }
  };

  const handleDuplicatePage = async (pageId: string) => {
    try {
      const updated = await apiV2.duplicatePage(project.id, pageId);
      onProjectUpdated(updated);
      onNotify("Slide duplicated below");
    } catch (err: any) {
      onNotify(err.message || "Duplicate failed", true);
    }
  };

  const handleInsertPageAfter = async (afterPageId: string) => {
    try {
      const updated = await apiV2.insertPage(project.id, {
        after_page_id: afterPageId,
        page_role: "正文页",
        title: "New Slide",
        content: "",
      });
      onProjectUpdated(updated);
      onNotify("Inserted blank slide below");
    } catch (err: any) {
      onNotify(err.message || "Failed to insert slide", true);
    }
  };

  const handleDeletePage = async (pageId: string) => {
    try {
      const updated = await api.deletePage(project.id, pageId);
      onProjectUpdated(updated);
    } catch (err: any) {
      onNotify(err.message || "Failed to delete slide", true);
    }
  };

  const handleAddPage = async () => {
    try {
      const updated = await api.addPage(project.id, {
        type: "text",
        page_role: "正文页",
        title: `Slide ${project.pages.length + 1}`,
        content: "",
      });
      onProjectUpdated(updated);
    } catch (err: any) {
      onNotify(err.message || "Failed to add slide", true);
    }
  };

  const generatedCount = project.pages.filter((p) => !!p.generated_image_url).length;
  const dirtyCount = project.pages.filter((p) => p.content_dirty && !!p.generated_image_url).length;
  const exportableCount = project.pages.filter(
    (p) => !!p.generated_image_url || !!p.svg_url || !!p.hybrid_spec
  ).length;
  const reconstructReadyCount = project.pages.filter(
    (p) => !!p.generated_image_url || !!p.reconstruct_spec
  ).length;
  const hasTextPages = project.pages.some(
    (p) => Boolean(p.title?.trim() || p.content?.trim() || p.generated_image_url)
  );
  const canOpenExport = exportableCount > 0 || reconstructReadyCount > 0 || hasTextPages;
  const pendingCount = project.pages.length - generatedCount;
  const totalQaIssues = project.pages.reduce((acc, p) => acc + (p.qa_warnings?.length || 0), 0);
  const unresolvedComments = project.pages.reduce(
    (acc, p) => acc + (p.comments?.filter((c) => !c.resolved).length || 0),
    0
  );

  const studioSlideIndex = studioPageId ? project.pages.findIndex((p) => p.id === studioPageId) : -1;
  const studioSlide = studioSlideIndex >= 0 ? project.pages[studioSlideIndex] : null;

  return (
    <div className="mx-auto max-w-7xl space-y-4 px-5 py-5">
      {/* Slim Top Command Bar (3 Primary Actions + Appearance Summary) */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* Left: Editable Title + Single-Line Status */}
          <div className="min-w-0 flex-1">
            <input
              key={project.id}
              type="text"
              defaultValue={project.name}
              onBlur={(e) => {
                const v = e.target.value.trim();
                if (v && v !== project.name) {
                  api
                    .patchProject(project.id, { name: v })
                    .then(onProjectUpdated)
                    .catch((err: any) => onNotify(err.message || "Failed to rename project", true));
                }
              }}
              className="w-full max-w-xl bg-transparent text-lg font-black tracking-tight text-slate-900 outline-none focus:underline"
            />
            <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
              <span>{project.pages.length} slides</span>
              <span>·</span>
              <span className="font-bold text-emerald-700">Rendered {generatedCount}/{project.pages.length}</span>
              {dirtyCount > 0 && (
                <button
                  type="button"
                  onClick={() =>
                    handleGenerate(
                      project.pages.filter((p) => p.content_dirty).map((p) => p.id),
                      true
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 font-bold text-amber-800 hover:bg-amber-200"
                >
                  {dirtyCount} edited · click to refresh
                </button>
              )}
              {hasUnsavedStyleChanges && (
                <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-700">
                  Unsaved appearance changes
                </span>
              )}
              <span>·</span>
              <button
                type="button"
                onClick={() => setAppearanceOpen(true)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-semibold transition ${
                  hasUnsavedStyleChanges
                    ? "border-indigo-400 bg-indigo-50 text-indigo-800"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/60"
                }`}
              >
                {!(candidateTrialOptions().use_smart_color) && (
                  <span className="flex -space-x-1">
                    <span className="h-2.5 w-2.5 rounded-full border border-white" style={{ background: candidateTrialOptions().color_palette.main }} />
                    <span className="h-2.5 w-2.5 rounded-full border border-white" style={{ background: candidateTrialOptions().color_palette.secondary }} />
                    <span className="h-2.5 w-2.5 rounded-full border border-white" style={{ background: candidateTrialOptions().color_palette.accent }} />
                  </span>
                )}
                <span>
                  {candidateTrialOptions().preset_style} · {candidateTrialOptions().aspect_ratio} {candidateTrialOptions().image_size}
                  {candidateBrandKitId ? " · Brand Kit" : ""}
                  {project.style_gene ? " · Style Clone" : ""}
                </span>
                <SlidersHorizontal className="h-3 w-3 text-indigo-600" />
              </button>
            </div>
          </div>

          {/* Right: 3 Primary Actions + Compact Overflow */}
          <div className="flex flex-wrap items-center gap-2">
            {/* Step 1: Pilot 2 Anchor Pages or Lock Anchors (only relevant when deck has > 2 pages, or lock once >=1 generated) */}
            {project.pages.length > 2 && generatedCount === 0 ? (
              <button
                type="button"
                disabled={isJobRunning}
                onClick={handleRunAnchorPilot}
                title="Pilot Cover + 1 Content slide first, then lock Visual DNA for the full deck"
                className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-bold text-indigo-700 transition hover:bg-indigo-100 disabled:opacity-50"
              >
                <Anchor className="h-3.5 w-3.5" />
                Pilot 2 Slides
              </button>
            ) : generatedCount >= 1 && project.pages.length > 1 ? (
              <button
                type="button"
                onClick={handleToggleAnchorLock}
                title="Once locked, remaining slides match these anchors for consistent style"
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                  project.anchor_locked
                    ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-300"
                    : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                <Anchor className="h-3.5 w-3.5" />
                {project.anchor_locked ? "✓ Style Locked" : "Lock Anchor Style"}
              </button>
            ) : null}

            {/* Step 2: Primary Generate CTA */}
            <button
              type="button"
              disabled={isJobRunning || project.pages.length === 0}
              onClick={() => (pendingCount > 0 ? handleGenerate(undefined, false) : handleGenerateAllWithCurrent())}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-50"
            >
              {isJobRunning && displayJobKind === "generate" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5 fill-current" />
              )}
              {pendingCount > 0 ? `Generate All (${pendingCount})` : "Regenerate Deck"}
            </button>

            {/* Only show explicit "Regenerate All" secondary button once partial pilot pages exist */}
            {generatedCount > 0 && pendingCount > 0 && (
              <button
                type="button"
                disabled={isJobRunning}
                onClick={handleGenerateAllWithCurrent}
                title="Regenerate every slide using current appearance settings"
                className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-300 bg-white px-3 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-50 disabled:opacity-45"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Regenerate All
              </button>
            )}

            {/* Step 3: Primary Export Modal Button */}
            <button
              type="button"
              disabled={isJobRunning || !canOpenExport}
              onClick={() => setExportDrawerOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-xs transition hover:bg-emerald-700 disabled:opacity-45"
            >
              <Download className="h-3.5 w-3.5" />
              Export / Deliver
            </button>

            {/* Secondary: Review & Share */}
            <button
              type="button"
              disabled={project.pages.length === 0}
              onClick={() => {
                setReviewInitialPageId(null);
                setReviewOpen(true);
              }}
              className="relative inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-45"
            >
              <Eye className="h-3.5 w-3.5 text-slate-500" />
              Review
              {unresolvedComments > 0 && (
                <span className="rounded-full bg-amber-500 px-1.5 text-[10px] font-bold text-white">
                  {unresolvedComments}
                </span>
              )}
            </button>

            {/* Compact More Tools Popover */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setMoreToolsOpen((v) => !v)}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                More
                <ChevronDown className="h-3.5 w-3.5" />
              </button>

              {moreToolsOpen && (
                <div
                  className="absolute right-0 top-full z-30 mt-2 w-60 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl"
                  onMouseLeave={() => setMoreToolsOpen(false)}
                >
                  <button
                    type="button"
                    onClick={() => {
                      setMoreToolsOpen(false);
                      setAppearanceOpen(true);
                    }}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Palette className="h-3.5 w-3.5 text-indigo-600" />
                    Appearance, Palette & Brand Kit
                  </button>
                  <button
                    type="button"
                    disabled={qaLoading || generatedCount === 0}
                    onClick={() => {
                      setMoreToolsOpen(false);
                      handleRunQA();
                    }}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                  >
                    <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
                    Deck Visual QA Audit
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setMoreToolsOpen(false);
                      handleLoadEstimate();
                    }}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Calculator className="h-3.5 w-3.5 text-slate-500" />
                    Cost & Time Estimate
                  </button>
                  <div className="my-1 border-t border-slate-100" />
                  <a
                    href={apiV2.getTeleprompterDownloadUrl(project.id)}
                    onClick={() => setMoreToolsOpen(false)}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <FileText className="h-3.5 w-3.5 text-slate-500" />
                    Download Speaker Notes (.md)
                  </a>
                  <a
                    href={apiV2.getBundleDownloadUrl(project.id)}
                    onClick={() => setMoreToolsOpen(false)}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Archive className="h-3.5 w-3.5 text-slate-500" />
                    Export Project Bundle (.zip)
                  </a>
                  <label className="flex w-full cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50">
                    <Upload className="h-3.5 w-3.5 text-slate-500" />
                    Import Project Bundle (.zip)
                    <input type="file" accept=".zip" className="hidden" onChange={handleImportBundle} />
                  </label>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Live SSE / Job Progress Bar */}
        {isJobRunning && (
          <div className="mt-3 rounded-xl border border-indigo-200 bg-indigo-50/75 p-3">
            <div className="mb-1.5 flex items-center justify-between gap-2 text-xs font-bold text-indigo-900">
              <span className="flex items-center gap-2">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
                {stageLabel && (
                  <span className="rounded bg-indigo-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
                    {stageLabel}
                  </span>
                )}
                <span>{displayJobMsg || "Running task…"}</span>
              </span>
              <span className="flex items-center gap-2.5">
                <span className="font-mono text-indigo-700">
                  {displayJobDone} / {displayJobTotal}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    if (!runningJobId) return;
                    api
                      .cancelJob(runningJobId)
                      .then(() => {
                        setFallbackJob(null);
                        clearSseJob();
                        onNotify("Cancelled background task (completed slides kept).");
                        api.getProject(project.id).then(onProjectUpdated).catch(() => {});
                      })
                      .catch((e: any) => onNotify(e.message || "Cancel failed", true));
                  }}
                  className="rounded-lg border border-red-200 bg-white px-2.5 py-0.5 text-[11px] font-bold text-red-600 hover:bg-red-50"
                >
                  Stop Task
                </button>
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-indigo-200/70">
              <div
                className="h-full rounded-full bg-indigo-600 transition-all duration-300"
                style={{
                  width: `${Math.max(8, Math.round((displayJobDone / Math.max(1, displayJobTotal)) * 100))}%`,
                }}
              />
            </div>
          </div>
        )}

        {/* Partial Failure Quick-Retry Banner */}
        {!isJobRunning && failedPageIds.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs">
            <div className="flex items-center gap-2 font-bold text-amber-900">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              <span>{failedPageIds.length} slide(s) failed; completed slides are safely saved.</span>
            </div>
            <button
              type="button"
              onClick={handleRetryFailed}
              className="inline-flex items-center gap-1 rounded-lg bg-amber-600 px-3 py-1 text-[11px] font-bold text-white hover:bg-amber-700"
            >
              <RefreshCw className="h-3 w-3" />
              Retry Failed ({failedPageIds.length})
            </button>
          </div>
        )}

        {/* Optional Estimate Box */}
        {estimate && (
          <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
            <div className="flex items-center justify-between font-bold text-slate-700">
              <span>
                Estimate: {estimate.page_count} slides · {estimate.image_calls} image calls · {estimate.vision_calls} vision calls · ~{estimate.estimated_seconds}s
              </span>
              <button type="button" onClick={() => setEstimate(null)} className="text-[11px] text-slate-400 hover:text-slate-600">
                Dismiss
              </button>
            </div>
            <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[11px] text-slate-500">
              {estimate.tips.map((t, i) => (
                <li key={i}>{t}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Optional Deck QA Report Summary */}
        {qaResult && (
          <div className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50/50 p-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-bold text-emerald-900">
                QA Score: {qaResult.report.overall_score}/100 — {qaResult.report.summary}
              </span>
              <div className="flex items-center gap-2">
                {qaResult.report.issues.some((x) => x.page_id) && (
                  <button
                    type="button"
                    onClick={() => {
                      const ids = Array.from(
                        new Set(qaResult.report.issues.map((x) => x.page_id).filter(Boolean) as string[])
                      );
                      handleGenerate(ids, true);
                    }}
                    className="rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-emerald-700"
                  >
                    Regenerate All Flagged Slides
                  </button>
                )}
                <button type="button" onClick={() => setQaResult(null)} className="text-[11px] text-slate-500">
                  Close
                </button>
              </div>
            </div>
            {qaResult.report.issues.length > 0 && (
              <div className="mt-2 space-y-1">
                {qaResult.report.issues.map((iss, idx) => (
                  <div key={idx} className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5">
                    <div>
                      <span className="mr-1.5 font-bold text-amber-700">P{iss.page_num} [{iss.category}]</span>
                      <span className="text-slate-700">{iss.summary}</span>
                    </div>
                    {iss.page_id && (
                      <button
                        type="button"
                        onClick={() => {
                          setStudioSeedInstruction(iss.suggested_action || iss.summary);
                          setStudioPageId(iss.page_id!);
                        }}
                        className="rounded bg-indigo-50 px-2 py-0.5 text-[11px] font-bold text-indigo-700 hover:bg-indigo-100"
                      >
                        Fix with Suggestion
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Slide Cards Storyboard (Handle-only Drag-and-drop so text selection in inputs/textareas works cleanly) */}
      <div className="space-y-3">
        {project.pages.map((page, idx) => (
          <div
            key={page.id}
            onDragOver={(e) => {
              if (!draggedPageId) return;
              e.preventDefault();
              if (dragOverPageId !== page.id) setDragOverPageId(page.id);
            }}
            onDragLeave={() => {
              if (dragOverPageId === page.id) setDragOverPageId(null);
            }}
            onDrop={(e) => {
              e.preventDefault();
              if (draggedPageId) handleDropReorder(draggedPageId, page.id);
              setDraggedPageId(null);
              setDragOverPageId(null);
            }}
            className={`transition ${
              dragOverPageId === page.id && draggedPageId !== page.id
                ? "ring-2 ring-indigo-500 ring-offset-2 rounded-2xl"
                : ""
            }`}
          >
            <SlideRowCard
              projectId={project.id}
              page={page}
              index={idx}
              total={project.pages.length}
              roles={meta.page_roles}
              disabled={isJobRunning}
              onDragHandleStart={() => setDraggedPageId(page.id)}
              onDragHandleEnd={() => {
                setDraggedPageId(null);
                setDragOverPageId(null);
              }}
              onPatch={(patch) => handlePatchPage(page.id, patch)}
              onMove={(dir) => handleMovePage(idx, dir)}
              onDuplicate={() => handleDuplicatePage(page.id)}
              onInsertAfter={() => handleInsertPageAfter(page.id)}
              onDelete={() => handleDeletePage(page.id)}
              onGenerateSingle={() => handleGenerate([page.id], true)}
              onOpenStudio={() => {
                setStudioSeedInstruction("");
                setStudioPageId(page.id);
              }}
              onOpenReview={() => {
                setReviewInitialPageId(page.id);
                setReviewOpen(true);
              }}
              onUploadAsset={async (file) => {
                try {
                  const updated = await api.uploadPageAsset(project.id, page.id, file);
                  onProjectUpdated(updated);
                  onNotify("Asset added to slide");
                } catch (err: any) {
                  onNotify(err.message || "Asset upload failed", true);
                }
              }}
              onDeleteAsset={async (assetIdx) => {
                try {
                  const updated = await api.deletePageAsset(project.id, page.id, assetIdx);
                  onProjectUpdated(updated);
                  onNotify("Asset removed");
                } catch (err: any) {
                  onNotify(err.message || "Failed to remove asset", true);
                }
              }}
              onToggleExtractedAsset={async (assetIdx, enabled) => {
                try {
                  const updated = await api.toggleExtractedAsset(project.id, page.id, assetIdx, enabled);
                  onProjectUpdated(updated);
                } catch (err: any) {
                  onNotify(err.message || "Failed to toggle asset", true);
                }
              }}
              onAiRewrite={async (action) => {
                try {
                  const updated = await api.aiRewritePage(project.id, page.id, { action });
                  onProjectUpdated(updated);
                  const labels = {
                    concise: "Copy tightened with action title",
                    executive: "Upgraded to executive tone",
                    to_table: "Converted to comparison table",
                    add_notes: "Speaker notes generated",
                    custom: "Rewrite complete",
                  };
                  onNotify(labels[action]);
                } catch (err: any) {
                  onNotify(err.message || "AI rewrite failed", true);
                }
              }}
            />
          </div>
        ))}

        <button
          type="button"
          onClick={handleAddPage}
          className="flex w-full items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-slate-300 bg-white/60 py-3.5 text-xs font-bold text-slate-600 transition hover:border-indigo-400 hover:bg-indigo-50/40 hover:text-indigo-700"
        >
          <Plus className="h-4 w-4" />
          Add Slide at End
        </button>
      </div>

      {/* Unified Appearance & Brand Drawer (replaces 5 scattered panels) */}
      {appearanceOpen && (
        <div
          className="fixed inset-0 z-40 flex justify-end bg-slate-950/40 backdrop-blur-xs"
          onClick={() => setAppearanceOpen(false)}
        >
          <div
            className="flex h-full w-full max-w-md flex-col bg-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <div className="flex items-center gap-2 font-bold text-slate-900">
                <Palette className="h-4 w-4 text-indigo-600" />
                Appearance, Aspect Ratio & Brand Kit
              </div>
              <button
                type="button"
                onClick={() => setAppearanceOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {hasUnsavedStyleChanges && (
              <div className="flex items-center justify-between gap-2 border-b border-indigo-100 bg-indigo-50/80 px-5 py-2 text-[11px] text-indigo-800">
                <span className="font-bold">Trial preview mode: changes are not yet saved to the project</span>
                <button
                  type="button"
                  onClick={handleDiscardAllOverrides}
                  className="shrink-0 rounded-md bg-white px-2 py-0.5 text-[10px] font-bold text-indigo-700 ring-1 ring-indigo-200 hover:bg-indigo-100"
                >
                  Discard Unsaved Changes
                </button>
              </div>
            )}

            <div className="scrollbar-thin flex-1 space-y-5 overflow-y-auto p-5 text-xs">
              {/* 1. Brand Kit */}
              <div className="rounded-xl border border-indigo-200/80 bg-indigo-50/40 p-3.5">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="font-bold text-indigo-950">Brand Kit Library</div>
                    <p className="mt-0.5 text-[11px] text-indigo-800/75">
                      Lock brand colors, font family, and corner logo placement
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setBrandKitOpen(true)}
                    className="rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-indigo-700"
                  >
                    {candidateBrandKitId ? "Switch Kit" : "Select / Create"}
                  </button>
                </div>
                {candidateBrandKitId && (
                  <div className="mt-2 flex items-center justify-between rounded-lg bg-white/70 px-2.5 py-1 text-[10px] text-indigo-800 ring-1 ring-indigo-100">
                    <span className="truncate">Candidate Brand Kit ID: {candidateBrandKitId}</span>
                    <button
                      type="button"
                      onClick={() => setTrialBrandKitId("")}
                      className="ml-2 shrink-0 font-bold text-indigo-600 hover:underline"
                    >
                      Unbind Trial
                    </button>
                  </div>
                )}
              </div>

              {/* 2. Style & Color */}
              <div className="space-y-3">
                <div>
                  <label className="mb-1 block font-bold text-slate-700">Visual Style Preset</label>
                  <select
                    value={candidateTrialOptions().preset_style}
                    onChange={(e) => setTrialDraftOptions((prev) => ({ ...prev, preset_style: e.target.value }))}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800 outline-none focus:border-indigo-500"
                  >
                    {meta.preset_styles.map((s) => (
                      <option key={s.name} value={s.name}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1 block font-bold text-slate-700">Global Color Palette</label>
                  <button
                    type="button"
                    onClick={() => setTrialColorModalOpen(true)}
                    className="flex w-full items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs font-bold text-slate-800 hover:border-indigo-300"
                  >
                    <span className="flex items-center gap-2">
                      {candidateTrialOptions().use_smart_color ? (
                        <>
                          <span className="h-3.5 w-3.5 rounded-full bg-gradient-to-br from-indigo-500 to-pink-500" />
                          AI Auto-Matched Palette
                        </>
                      ) : (
                        <>
                          <span className="flex -space-x-1">
                            <span className="h-3.5 w-3.5 rounded-full border border-white" style={{ background: candidateTrialOptions().color_palette.main }} />
                            <span className="h-3.5 w-3.5 rounded-full border border-white" style={{ background: candidateTrialOptions().color_palette.secondary }} />
                            <span className="h-3.5 w-3.5 rounded-full border border-white" style={{ background: candidateTrialOptions().color_palette.accent }} />
                          </span>
                          Locked Palette ({candidateTrialOptions().color_palette.main})
                        </>
                      )}
                    </span>
                    <span className="text-indigo-600">Open Color Studio</span>
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block font-bold text-slate-700">Aspect Ratio</label>
                    <select
                      value={candidateTrialOptions().aspect_ratio}
                      onChange={(e) => setTrialDraftOptions((prev) => ({ ...prev, aspect_ratio: e.target.value as any }))}
                      className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800"
                    >
                      {["16:9", "4:3", "1:1", "9:16", "21:9"].map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block font-bold text-slate-700">Resolution</label>
                    <select
                      value={candidateTrialOptions().image_size}
                      onChange={(e) => setTrialDraftOptions((prev) => ({ ...prev, image_size: e.target.value as any }))}
                      className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800"
                    >
                      <option value="1K">1K (Fast Draft)</option>
                      <option value="2K">2K (Default HD)</option>
                      <option value="4K">4K (Print / Stage)</option>
                    </select>
                  </div>
                </div>
              </div>

              {/* 3. Style Reference Clone */}
              <div className="rounded-xl border border-slate-200 p-3.5">
                <div className="mb-1.5 flex items-center gap-1.5 font-bold text-slate-800">
                  <Wand2 className="h-3.5 w-3.5 text-indigo-600" />
                  Reference Image / PDF Style Clone
                </div>
                <p className="mb-2.5 text-[11px] text-slate-500">
                  Upload a reference PDF deck or image to inherit its visual DNA by slide role without copying text.
                </p>
                <input ref={styleRef} type="file" accept="image/png,image/jpeg,image/webp,image/gif,.pdf" className="hidden" onChange={handleStyleUpload} />
                {project.style_gene ? (
                  <div className="flex items-center justify-between rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2">
                    <div className="min-w-0">
                      <div className="truncate font-bold text-indigo-900">{project.style_gene.name}</div>
                      <div className="text-[10px] text-indigo-700">
                        Detected {project.style_gene.regions.length} role regions
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={handleClearStyle}
                      className="rounded-lg p-1 text-indigo-500 hover:bg-indigo-100"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    disabled={styleUploading}
                    onClick={() => styleRef.current?.click()}
                    className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-dashed border-indigo-300 bg-indigo-50/40 py-2.5 font-bold text-indigo-700 hover:bg-indigo-50"
                  >
                    {styleUploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
                    {styleUploading ? "Extracting Visual DNA…" : "Upload Reference Image or PDF"}
                  </button>
                )}
              </div>

              {/* 4. Fixed Background Canvas */}
              <div className="rounded-xl border border-slate-200 p-3.5">
                <div className="mb-1.5 flex items-center gap-1.5 font-bold text-slate-800">
                  <ImageIcon className="h-3.5 w-3.5 text-slate-600" />
                  Global Background Canvas (Optional)
                </div>
                <p className="mb-2.5 text-[11px] text-slate-500">
                  Upload a corporate blank slide background to keep content inside safe zones.
                </p>
                <input ref={bgRef} type="file" accept="image/png,image/jpeg,image/webp,image/gif" className="hidden" onChange={handleBgUpload} />
                {project.options.bg_image_url ? (
                  <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2">
                    <div className="flex items-center gap-2">
                      <img src={project.options.bg_image_url} alt="" className="h-8 w-14 rounded object-cover" />
                      <span className="font-bold text-emerald-800">Background locked</span>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        api
                          .clearGlobalBg(project.id)
                          .then(onProjectUpdated)
                          .catch((err: any) => onNotify(err.message || "Failed to clear background", true))
                      }
                      className="rounded-lg p-1 text-emerald-700 hover:bg-emerald-100"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    disabled={bgUploading}
                    onClick={() => bgRef.current?.click()}
                    className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-dashed border-slate-300 bg-slate-50 py-2.5 font-semibold text-slate-600 hover:bg-slate-100"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    {bgUploading ? "Uploading…" : "Upload Background Image"}
                  </button>
                )}
              </div>

              {/* 5. Non-Destructive Trial Draft Sandbox (Test 2 pages BEFORE saving!) */}
              <div className="rounded-xl border-2 border-indigo-200 bg-indigo-50/40 p-3.5">
                <div className="mb-1.5 flex items-center justify-between">
                  <div className="flex items-center gap-1.5 font-bold text-indigo-950">
                    <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
                    Sandbox Trial Preview (unsaved, compare freely)
                  </div>
                  <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-700">
                    Sandbox
                  </span>
                </div>
                <p className="mb-2.5 text-[11px] leading-relaxed text-indigo-800/80">
                  Pick 1–2 slides to test the new style, ratio, or brand kit before saving over your existing slides.
                </p>

                {/* Select candidate pages to trial */}
                <div className="mb-2.5">
                  <div className="mb-1 text-[11px] font-bold text-slate-700">Select slides to preview (defaults to first 2)</div>
                  <div className="flex max-h-24 flex-wrap gap-1.5 overflow-y-auto">
                    {project.pages.map((p, i) => {
                      const checked = trialPageIds.includes(p.id);
                      return (
                        <button
                          key={p.id}
                          type="button"
                          onClick={() =>
                            setTrialPageIds((prev) =>
                              prev.includes(p.id)
                                ? prev.filter((x) => x !== p.id)
                                : prev.length >= 2
                                  ? [prev[1], p.id]
                                  : [...prev, p.id]
                            )
                          }
                          className={`rounded-lg border px-2 py-0.5 text-[11px] font-bold transition ${
                            checked
                              ? "border-indigo-500 bg-indigo-600 text-white"
                              : "border-slate-200 bg-white text-slate-600 hover:border-indigo-300"
                          }`}
                        >
                          P{i + 1}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <button
                  type="button"
                  disabled={trialRunning || isJobRunning}
                  onClick={handleRunTrialDraft}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-indigo-600 py-2.5 text-xs font-bold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-50"
                >
                  {trialRunning ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5" />
                  )}
                  {trialRunning
                    ? "Generating trial preview…"
                    : `Preview ${trialPageIds.length > 0 ? `${trialPageIds.length} Selected` : "First 2"} Slide(s)`}
                </button>

                {/* Trial Draft Inline Preview Result */}
                {trialPreviewDraft && (
                  <div className="mt-3 rounded-xl border border-indigo-200 bg-white p-2.5">
                    <div className="mb-1.5 flex items-center justify-between text-[11px] font-bold text-indigo-900">
                      <span>Trial Preview (Unsaved)</span>
                      <span className="text-[10px] font-normal text-slate-500">
                        {trialPreviewDraft.summary?.preset_style} · {trialPreviewDraft.summary?.aspect_ratio}
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      {(trialPreviewDraft.page_ids || []).map((pid) => {
                        const pg = project.pages.find((x) => x.id === pid);
                        const trialUrl = trialPreviewDraft.image_urls?.[pid];
                        const pageErr = trialPreviewDraft.summary?.pages?.find((p) => p.page_id === pid)?.error;
                        return (
                          <div key={pid} className="overflow-hidden rounded-lg border border-indigo-200 bg-slate-100">
                            {trialUrl ? (
                              <img src={trialUrl} alt={pg?.title || "Trial preview"} className="aspect-video w-full object-cover" />
                            ) : (
                              <div className="flex aspect-video flex-col items-center justify-center p-2 text-center text-[10px] text-rose-500">
                                <span>Failed to generate</span>
                                {pageErr && <span className="mt-0.5 line-clamp-2 text-[9px] text-slate-400">{pageErr}</span>}
                              </div>
                            )}
                            <div className="truncate bg-white px-2 py-1 text-[10px] font-bold text-slate-700">
                              {pg?.title || pid}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                    {/* Side-by-side Current vs Trial comparison for selected trial page */}
                    {trialComparePageId && (
                      (() => {
                        const curPg = project.pages.find((x) => x.id === trialComparePageId);
                        const newUrl = trialPreviewDraft.image_urls?.[trialComparePageId];
                        const curUrl = curPg?.generated_image_url;
                        return (
                          <div className="mt-2.5 border-t border-slate-100 pt-2">
                            <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
                              <span className="text-[10px] font-bold text-slate-500">Compare:</span>
                              {(trialPreviewDraft.page_ids || []).map((pid) => {
                                const idx = project.pages.findIndex((x) => x.id === pid);
                                return (
                                  <button
                                    key={pid}
                                    type="button"
                                    onClick={() => setTrialComparePageId(pid)}
                                    className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                                      trialComparePageId === pid
                                        ? "bg-indigo-600 text-white"
                                        : "bg-slate-100 text-slate-600 hover:bg-indigo-50"
                                    }`}
                                  >
                                    P{idx + 1}
                                  </button>
                                );
                              })}
                            </div>
                            <div className="grid grid-cols-2 gap-1.5">
                              <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
                                {curUrl ? (
                                  <img src={curUrl} alt="Current saved slide" className="aspect-video w-full object-cover" />
                                ) : (
                                  <div className="flex aspect-video items-center justify-center text-[10px] text-slate-400">
                                    No saved slide yet
                                  </div>
                                )}
                                <div className="bg-white px-1.5 py-0.5 text-center text-[9px] font-bold text-slate-500">
                                  Current Saved Slide
                                </div>
                              </div>
                              <div className="overflow-hidden rounded-lg border-2 border-indigo-400 bg-indigo-50">
                                {newUrl ? (
                                  <img src={newUrl} alt="New trial draft" className="aspect-video w-full object-cover" />
                                ) : (
                                  <div className="flex aspect-video items-center justify-center text-[10px] text-rose-500">
                                    Not generated
                                  </div>
                                )}
                                <div className="bg-indigo-600 px-1.5 py-0.5 text-center text-[9px] font-bold text-white">
                                  New Trial Draft (Unsaved)
                                </div>
                              </div>
                            </div>
                          </div>
                        );
                      })()
                    )}
                    <div className="mt-2.5 flex gap-2">
                      <button
                        type="button"
                        disabled={
                          trialApplyingId === trialPreviewDraft.id ||
                          Object.keys(trialPreviewDraft.image_urls || {}).length === 0
                        }
                        onClick={() => handleApplyTrialDraft(trialPreviewDraft)}
                        className="flex-1 rounded-lg bg-emerald-600 py-1.5 text-[11px] font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
                      >
                        {trialApplyingId === trialPreviewDraft.id ? "Saving…" : "✓ Apply as Official"}
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            const updated = await api.deleteTrialDraft(project.id, trialPreviewDraft.id);
                            onProjectUpdated(updated);
                            setTrialPreviewDraft(null);
                            setTrialComparePageId(null);
                          } catch (err: any) {
                            onNotify(err.message || "Failed to discard trial draft", true);
                          }
                        }}
                        className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-[11px] font-bold text-slate-600 hover:bg-slate-50"
                      >
                        Discard
                      </button>
                    </div>
                  </div>
                )}

                {/* Historical trial drafts */}
                {(project.trial_drafts || []).length > 0 && !trialPreviewDraft && (
                  <div className="mt-2.5 space-y-1.5">
                    <div className="text-[10px] font-bold text-slate-500">
                      Past Trial Drafts ({project.trial_drafts?.length})
                    </div>
                    {project.trial_drafts?.slice(0, 3).map((d) => (
                      <button
                        key={d.id}
                        type="button"
                        onClick={() => {
                          setTrialPreviewDraft(d);
                          setTrialComparePageId((d.page_ids || [])[0] || null);
                        }}
                        className="flex w-full items-center justify-between rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-left text-[10px] hover:border-indigo-300"
                      >
                        <span className="truncate font-bold text-slate-700">
                          {d.summary?.preset_style} · {d.summary?.aspect_ratio} ({d.page_ids?.length} slides)
                        </span>
                        <span className="ml-2 shrink-0 text-indigo-600">Compare</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="space-y-2 border-t border-slate-200 p-4">
              {project.previous_saved_snapshot && (
                <button
                  type="button"
                  onClick={handleRevertSavedOptions}
                  className="w-full rounded-xl border border-amber-200 bg-amber-50 py-2 text-[11px] font-bold text-amber-800 hover:bg-amber-100"
                >
                  Revert Last Appearance Save
                </button>
              )}
              <button
                type="button"
                disabled={isJobRunning || trialRunning}
                onClick={handleGenerateAllWithCurrent}
                className="w-full rounded-xl bg-indigo-600 py-2.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                Save Appearance & Regenerate All ({project.pages.length})
              </button>
              <div className="flex gap-2">
                {hasUnsavedStyleChanges && (
                  <button
                    type="button"
                    onClick={handleDiscardAllOverrides}
                    className="w-1/2 rounded-xl border border-slate-300 bg-white py-2.5 text-xs font-bold text-slate-600 hover:bg-slate-50"
                  >
                    Discard Trial Changes
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setAppearanceOpen(false)}
                  className={`${hasUnsavedStyleChanges ? "w-1/2" : "w-full"} rounded-xl bg-slate-900 py-2.5 text-xs font-bold text-white hover:bg-slate-800`}
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Human-Friendly Export & Delivery Modal + Pre-flight Check + Export History */}
      {exportDrawerOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-xs"
          onClick={() => setExportDrawerOpen(false)}
        >
          <div
            className="flex max-h-[88vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
              <div>
                <h3 className="text-base font-extrabold text-slate-900">Export & Delivery</h3>
                <p className="text-xs text-slate-500">
                  Ready: {exportableCount}/{project.pages.length} slides · auto-includes speaker notes{project.brand_kit_id ? " & brand logo" : ""}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setExportDrawerOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="scrollbar-thin flex-1 space-y-4 overflow-y-auto p-6">
              {/* Pre-flight Check Strip */}
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                <div className="mb-1.5 font-bold text-slate-700">Pre-flight Checklist</div>
                <div className="flex flex-wrap gap-3 text-[11px]">
                  <span className={pendingCount === 0 ? "font-bold text-emerald-700" : "font-bold text-amber-700"}>
                    {pendingCount === 0 ? "✓ All slides rendered" : `⚠ ${pendingCount} unrendered slide(s) will be skipped`}
                  </span>
                  <span className={dirtyCount === 0 ? "text-emerald-700" : "font-bold text-amber-700"}>
                    {dirtyCount === 0 ? "✓ Visuals match copy" : `⚠ ${dirtyCount} slide(s) edited since last render`}
                  </span>
                  <span className={totalQaIssues === 0 ? "text-emerald-700" : "font-bold text-amber-700"}>
                    {totalQaIssues === 0 ? "✓ No QA warnings" : `⚠ ${totalQaIssues} QA warning(s)`}
                  </span>
                </div>
              </div>

              {/* 3 Clear Delivery Options */}
              <div className="space-y-2.5">
                <button
                  type="button"
                  disabled={!hasTextPages}
                  onClick={() => handleExport("template_pptx")}
                  className="flex w-full items-start gap-3.5 rounded-xl border-2 border-violet-500/80 bg-violet-50/70 p-4 text-left transition hover:bg-violet-100/70 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <Layers className="mt-0.5 h-5 w-5 shrink-0 text-violet-700" />
                  <div>
                    <div className="flex items-center gap-2 text-sm font-extrabold text-violet-950">
                      Template Native PPTX (Fast MVP)
                      <span className="rounded-full bg-violet-600 px-2 py-0.5 text-[10px] text-white">0 Tokens · Instant</span>
                    </div>
                    <div className="mt-1 text-xs text-violet-900/80">
                      Exports 100% native PPT shapes, tables, and text boxes across 8 business layouts in milliseconds.
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={!hasTextPages}
                  onClick={() => handleExport("html_editorial")}
                  className="flex w-full items-start gap-3.5 rounded-xl border-2 border-orange-500/90 bg-orange-50/80 p-4 text-left transition hover:bg-orange-100/80 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-orange-700" />
                  <div>
                    <div className="flex items-center gap-2 text-sm font-extrabold text-orange-950">
                      HTML Editorial Deck (Anti-Slop)
                      <span className="rounded-full bg-orange-600 px-2 py-0.5 text-[10px] text-white">Recommended · Instant</span>
                    </div>
                    <div className="mt-1 text-xs text-orange-900/85">
                      Auto-matches art direction &amp; polarity rhythm, embeds untouched paper figures, includes keyboard navigation, speaker notes &amp; 16:9 PDF print.
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={!hasTextPages}
                  onClick={() => handleExport("native_editorial_pptx")}
                  className="flex w-full items-start gap-3.5 rounded-xl border-2 border-slate-500/80 bg-slate-50 p-4 text-left transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <Layers className="mt-0.5 h-5 w-5 shrink-0 text-slate-700" />
                  <div>
                    <div className="flex items-center gap-2 text-sm font-extrabold text-slate-950">
                      Pure Native Editorial PPTX
                      <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] text-white">0 OCR · Editable</span>
                    </div>
                    <div className="mt-1 text-xs text-slate-700">
                      100% native PowerPoint text, KPI cards, tables &amp; speaker notes — tiny file size, zero spelling artifacts.
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={!hasTextPages}
                  onClick={() => handleExport("native_restyle_pptx")}
                  className="flex w-full items-start gap-3.5 rounded-xl border-2 border-indigo-500/80 bg-indigo-50/70 p-4 text-left transition hover:bg-indigo-100/70 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-indigo-700" />
                  <div>
                    <div className="flex items-center gap-2 text-sm font-extrabold text-indigo-950">
                      Native Editable Rebuild PPTX
                      <span className="rounded-full bg-indigo-600 px-2 py-0.5 text-[10px] text-white">100% Native</span>
                    </div>
                    <div className="mt-1 text-xs text-indigo-900/80">
                      Rebuilds every slide from copy into native shapes, cards, arrows, and text boxes — tiny file size, zero raster artifacts.
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={generatedCount === 0}
                  onClick={() => handleExport("poster_layer_pptx")}
                  className="flex w-full items-start gap-3.5 rounded-xl border-2 border-sky-500/80 bg-sky-50/70 p-4 text-left transition hover:bg-sky-100/70 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-sky-700" />
                  <div>
                    <div className="flex items-center gap-2 text-sm font-extrabold text-sky-950">
                      Poster Layered PPTX
                      <span className="rounded-full bg-sky-600 px-2 py-0.5 text-[10px] text-white">Visual + Editable</span>
                    </div>
                    <div className="mt-1 text-xs text-sky-900/80">
                      Keeps 2K visual artwork intact while replacing text regions with editable native text boxes.
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={exportableCount === 0}
                  onClick={() => handleExport("native_layered_pptx")}
                  className="flex w-full items-start gap-3.5 rounded-xl border-2 border-emerald-500/80 bg-emerald-50/70 p-4 text-left transition hover:bg-emerald-100/70 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" />
                  <div>
                    <div className="flex items-center gap-2 text-sm font-extrabold text-emerald-950">
                      Standard Editable PPTX
                      <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] text-white">Recommended</span>
                    </div>
                    <div className="mt-1 text-xs text-emerald-900/80">
                      Structured slides export as native vectors/tables; poster slides erase text seamlessly and overlay editable boxes.
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={reconstructReadyCount === 0}
                  onClick={() => handleExport("reconstruct_pptx")}
                  className="flex w-full items-start gap-3.5 rounded-xl border border-sky-200 bg-sky-50/60 p-3.5 text-left transition hover:bg-sky-100/60 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <Boxes className="mt-0.5 h-5 w-5 shrink-0 text-sky-700" />
                  <div>
                    <div className="text-sm font-bold text-sky-950">Deep Full-Element Editable PPTX</div>
                    <div className="mt-0.5 text-xs text-sky-900/75">
                      Reverse-engineers even poster slides into independent native cards, shapes, tables, and text boxes.
                    </div>
                  </div>
                </button>

                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                  <button
                    type="button"
                    disabled={exportableCount === 0}
                    onClick={() => handleExport("delivery_pack")}
                    className="flex flex-col items-start gap-1 rounded-xl border border-indigo-200 bg-indigo-50/60 p-3 text-left transition hover:bg-indigo-100/60 disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    <div className="flex items-center gap-1.5 text-xs font-extrabold text-indigo-900">
                      <Package className="h-4 w-4 text-indigo-600" />
                      Full Delivery Bundle (.zip)
                    </div>
                    <div className="text-[11px] text-indigo-800/75">
                      Includes Editable PPTX + Review PDF + Speaker Notes
                    </div>
                  </button>

                  <button
                    type="button"
                    disabled={generatedCount === 0}
                    onClick={() => handleExport("image_pptx")}
                    className="flex flex-col items-start gap-1 rounded-xl border border-slate-200 bg-white p-3 text-left transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
                      <FileDown className="h-4 w-4 text-slate-600" />
                      Locked Visual PPTX
                    </div>
                    <div className="text-[11px] text-slate-500">
                      High-res flat slides — 100% layout fidelity on any screen
                    </div>
                  </button>

                  <button
                    type="button"
                    disabled={generatedCount === 0}
                    onClick={() => handleExport("pdf")}
                    className="flex flex-col items-start gap-1 rounded-xl border border-slate-200 bg-white p-3 text-left transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
                      <FileDown className="h-4 w-4 text-slate-600" />
                      Review PDF (HD)
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Ready for email sharing, review, or print
                    </div>
                  </button>
                </div>

                <label className="flex cursor-pointer items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-[11px] text-slate-500">
                  <input
                    type="checkbox"
                    checked={useAiInpaint}
                    onChange={(e) => setUseAiInpaint(e.target.checked)}
                    className="accent-emerald-600"
                  />
                  <span>Advanced: enable AI inpainting over complex photo textures when erasing text (slower)</span>
                </label>
              </div>

              {/* Recent Export History (Avoid Redundant Re-exports!) */}
              {exportHistory.length > 0 && (
                <div className="rounded-xl border border-slate-200 p-3.5">
                  <div className="mb-2 flex items-center gap-1.5 text-xs font-bold text-slate-700">
                    <Clock className="h-3.5 w-3.5 text-slate-400" />
                    Previous Exports (download without re-running)
                  </div>
                  <div className="max-h-36 space-y-1.5 overflow-y-auto scrollbar-thin">
                    {exportHistory.slice(0, 6).map((item) => (
                      <a
                        key={item.filename}
                        href={item.download_url}
                        download={item.filename}
                        className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-1.5 text-xs hover:border-indigo-200 hover:bg-indigo-50/40"
                      >
                        <span className="truncate font-semibold text-slate-800">{item.filename}</span>
                        <span className="ml-2 shrink-0 text-[10px] text-slate-400">
                          {formatBytes(item.size_bytes)} · Download
                        </span>
                      </a>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Brand Kit Modal */}
      <BrandKitModal
        open={brandKitOpen}
        projectId={project.id}
        activeBrandKitId={candidateBrandKitId}
        onClose={() => setBrandKitOpen(false)}
        onApplied={(updated) => {
          onProjectUpdated(updated);
          setTrialDraftOptions({});
          setTrialBrandKitId(undefined);
          setTrialColorPalette(null);
          setTrialUseSmartColor(null);
          setTrialPreviewDraft(null);
          setTrialComparePageId(null);
        }}
        onSelectForTrial={(kitId) => {
          setTrialBrandKitId(kitId);
          setBrandKitOpen(false);
        }}
        onNotify={onNotify}
      />

      {/* Single Slide Studio Modal (with Prev/Next navigation & shortcuts) */}
      {studioSlide && (
        <SlideStudioModal
          key={studioSlide.id}
          project={project}
          slide={studioSlide}
          slideIndex={studioSlideIndex}
          totalSlides={project.pages.length}
          initialInstruction={studioSeedInstruction}
          curatedPalettes={meta.curated_palettes}
          onNavigateSlide={(nextIdx) => {
            if (nextIdx >= 0 && nextIdx < project.pages.length) {
              setStudioSeedInstruction("");
              setStudioPageId(project.pages[nextIdx].id);
            }
          }}
          onClose={() => {
            setStudioPageId(null);
            setStudioSeedInstruction("");
          }}
          onProjectUpdated={onProjectUpdated}
          onNotify={onNotify}
          onExportSingleEditable={(pid) => handleExport("editable_pptx", [pid])}
          onExportSingleNativeLayered={(pid) => handleExport("native_layered_pptx", [pid])}
        />
      )}

      {/* Review & Comment Share Modal */}
      {reviewOpen && (
        <ReviewShareModal
          project={project}
          initialPageId={reviewInitialPageId}
          onClose={() => {
            setReviewOpen(false);
            const url = new URL(window.location.href);
            if (url.searchParams.has("review")) {
              url.searchParams.delete("review");
              window.history.replaceState({}, "", url.pathname + url.search + url.hash);
            }
          }}
          onProjectUpdated={onProjectUpdated}
          onApplyCommentToStudio={(pageId, instruction) => {
            setReviewOpen(false);
            setStudioSeedInstruction(instruction);
            setStudioPageId(pageId);
          }}
          onNotify={onNotify}
        />
      )}

      {/* Color Studio Modal for Trial Draft (does not save until user applies) */}
      <ColorStudioModal
        open={trialColorModalOpen}
        curated={meta.curated_palettes}
        useSmartColor={candidateTrialOptions().use_smart_color}
        palette={candidateTrialOptions().color_palette}
        onClose={() => setTrialColorModalOpen(false)}
        onApply={async (smart, palette) => {
          setTrialUseSmartColor(smart);
          setTrialColorPalette(palette);
          setTrialColorModalOpen(false);
          onNotify("Preview palette staged (unsaved) — click Run Trial to preview");
        }}
      />
    </div>
  );
};

// ---------------------------------------------------------------------------
// Streamlined Slide Card Row (Clean primary view + collapsible advanced drawer)
// ---------------------------------------------------------------------------

interface RowProps {
  projectId: string;
  page: SlideCard;
  index: number;
  total: number;
  roles: PageRole[];
  disabled: boolean;
  onDragHandleStart: () => void;
  onDragHandleEnd: () => void;
  onPatch: (patch: {
    page_role?: PageRole;
    render_mode?: RenderMode;
    title?: string;
    content?: string;
    custom_prompt?: string;
    speaker_notes?: string;
    transparent_asset_prompt?: string;
  }) => Promise<void> | void;
  onMove: (dir: -1 | 1) => void;
  onDuplicate: () => void;
  onInsertAfter: () => void;
  onDelete: () => void;
  onGenerateSingle: () => void;
  onOpenStudio: () => void;
  onOpenReview: () => void;
  onUploadAsset: (file: File) => void;
  onDeleteAsset: (assetIndex: number) => void;
  onToggleExtractedAsset: (assetIndex: number, enabled: boolean) => void;
  onAiRewrite: (action: "concise" | "executive" | "to_table" | "add_notes") => Promise<void>;
}

const SlideRowCard: React.FC<RowProps> = ({
  page,
  index,
  total,
  roles,
  disabled,
  onDragHandleStart,
  onDragHandleEnd,
  onPatch,
  onMove,
  onDuplicate,
  onInsertAfter,
  onDelete,
  onGenerateSingle,
  onOpenStudio,
  onOpenReview,
  onUploadAsset,
  onDeleteAsset,
  onToggleExtractedAsset,
  onAiRewrite,
}) => {
  const [title, setTitle] = useState(page.title);
  const [content, setContent] = useState(page.content);
  const [customPrompt, setCustomPrompt] = useState(page.custom_prompt);
  const [speakerNotes, setSpeakerNotes] = useState(page.speaker_notes || "");
  const [transparentPrompt, setTransparentPrompt] = useState(
    page.layer_plan?.transparent_asset_prompt || ""
  );
  const [notesOpen, setNotesOpen] = useState(false);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [rewriting, setRewriting] = useState<string | null>(null);
  const assetRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setTitle(page.title);
    setContent(page.content);
    setCustomPrompt(page.custom_prompt);
    setSpeakerNotes(page.speaker_notes || "");
    setTransparentPrompt(page.layer_plan?.transparent_asset_prompt || "");
  }, [
    page.id,
    page.title,
    page.content,
    page.custom_prompt,
    page.speaker_notes,
    page.layer_plan?.transparent_asset_prompt,
  ]);

  const role: PageRole = page.page_role || "正文页";
  const renderMode: RenderMode = page.render_mode || "auto";
  const plan = page.layer_plan;
  const effectiveRec = (page.resolved_render_mode as ConcreteRenderMode | undefined) || plan?.recommended_mode;
  const recMeta = effectiveRec ? REC_BADGE_META[effectiveRec] : null;
  const qaWarnings = page.qa_warnings || [];
  const unresolvedComments = (page.comments || []).filter((c) => !c.resolved).length;

  const triggerRewrite = async (action: "concise" | "executive" | "to_table" | "add_notes") => {
    setRewriting(action);
    try {
      // Flush any unsaved local text edits before invoking AI rewrite
      const pendingPatch: { title?: string; content?: string; custom_prompt?: string; speaker_notes?: string } = {};
      if (title !== page.title) pendingPatch.title = title;
      if (content !== page.content) pendingPatch.content = content;
      if (customPrompt !== page.custom_prompt) pendingPatch.custom_prompt = customPrompt;
      if (speakerNotes !== (page.speaker_notes || "")) pendingPatch.speaker_notes = speakerNotes;
      if (Object.keys(pendingPatch).length > 0) {
        await onPatch(pendingPatch);
      }
      await onAiRewrite(action);
      if (action === "add_notes") setNotesOpen(true);
    } finally {
      setRewriting(null);
    }
  };

  return (
    <div className="flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs transition hover:border-indigo-300/80 md:flex-row">
      {/* Left: Drag Handle + Page Index + Move */}
      <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/80 px-3 py-2 md:w-14 md:flex-col md:justify-center md:gap-1.5 md:border-b-0 md:border-r">
        <div
          draggable
          onDragStart={(e) => {
            e.dataTransfer.effectAllowed = "move";
            e.dataTransfer.setData("text/plain", page.id);
            onDragHandleStart();
          }}
          onDragEnd={onDragHandleEnd}
          className="cursor-grab rounded p-1 text-slate-400 hover:bg-white hover:text-indigo-600 active:cursor-grabbing"
          title="Drag to reorder slide"
        >
          <GripVertical className="h-4 w-4" />
        </div>
        <button
          type="button"
          disabled={index === 0}
          onClick={() => onMove(-1)}
          title="Move up"
          className="rounded p-1 text-slate-400 hover:bg-white hover:text-indigo-600 disabled:opacity-25"
        >
          <ArrowUp className="h-3.5 w-3.5" />
        </button>
        <div className="text-center">
          <div className="text-[9px] font-bold uppercase text-slate-400">P</div>
          <div className="text-sm font-black text-slate-700">{index + 1}</div>
        </div>
        <button
          type="button"
          disabled={index === total - 1}
          onClick={() => onMove(1)}
          title="Move down"
          className="rounded p-1 text-slate-400 hover:bg-white hover:text-indigo-600 disabled:opacity-25"
        >
          <ArrowDown className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Center: Clean Title + Content + Quick AI Actions + Collapsible Notes/Advanced */}
      <div className="flex flex-1 flex-col space-y-2.5 p-4">
        {/* Top Row: Role + Title + Page Actions */}
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={role}
            onChange={(e) => onPatch({ page_role: e.target.value as PageRole })}
            className={`rounded-lg border px-2 py-1 text-[11px] font-bold outline-none ${ROLE_COLORS[role]}`}
          >
            {roles.map((r) => (
              <option key={r} value={r}>
                {ROLE_LABELS[r] || r}
              </option>
            ))}
          </select>

          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            onBlur={() => title !== page.title && onPatch({ title })}
            placeholder="Enter action title…"
            className="min-w-0 flex-1 border-b border-slate-200 pb-1 text-sm font-bold text-slate-900 outline-none focus:border-indigo-500"
          />

          <div className="flex items-center gap-0.5">
            <button
              type="button"
              onClick={onDuplicate}
              title="Duplicate slide"
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <Copy className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={onInsertAfter}
              title="Insert blank slide below"
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-indigo-600"
            >
              <Plus className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={onOpenReview}
              title="View or add comments"
              className="relative rounded-lg p-1.5 text-slate-400 hover:bg-amber-50 hover:text-amber-600"
            >
              <MessageSquare className="h-3.5 w-3.5" />
              {unresolvedComments > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-3.5 w-3.5 items-center justify-center rounded-full bg-amber-500 text-[9px] font-bold text-white">
                  {unresolvedComments}
                </span>
              )}
            </button>
            <button
              type="button"
              onClick={onDelete}
              title="Delete slide"
              className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* QA Warnings Banner (Surfaced directly on the card!) */}
        {qaWarnings.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-[11px] text-amber-900">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600" />
            <span className="font-bold">QA Note: </span>
            <span>{qaWarnings.join("; ")}</span>
          </div>
        )}

        {/* Content Body or Original PDF Image Mode */}
        {page.type === "image" && page.source_image_url ? (
          <div className="space-y-2 rounded-xl border border-amber-200 bg-amber-50/40 p-3">
            <div className="flex items-center gap-3">
              <img
                src={page.source_image_url}
                alt="Original slide"
                className="h-20 w-36 shrink-0 rounded-lg border border-amber-200 object-cover"
              />
              <div className="text-xs text-amber-900">
                <div className="font-bold">Two-Pass PhotoRestore Redesign</div>
                <p className="mt-1 text-[11px] text-amber-800/80">
                  Extracts copy and restores checked original photos & charts cleanly.
                </p>
              </div>
            </div>
            {page.extracted_assets.length > 0 && (
              <div>
                <div className="mb-1.5 text-[11px] font-bold text-slate-700">
                  Extracted assets (checked items are restored verbatim)
                </div>
                <div className="flex flex-wrap gap-2">
                  {page.extracted_assets.map((asset, ai) => {
                    const enabled = asset.enabled !== false;
                    return (
                      <button
                        key={ai}
                        type="button"
                        onClick={() => onToggleExtractedAsset(ai, !enabled)}
                        className={`flex items-center gap-2 rounded-lg border px-2 py-1 text-[11px] transition ${
                          enabled
                            ? "border-emerald-300 bg-white text-slate-800"
                            : "border-slate-200 bg-slate-100 text-slate-400 line-through opacity-60"
                        }`}
                      >
                        {asset.cropped_url && (
                          <img src={asset.cropped_url} alt="" className="h-7 w-10 rounded object-cover" />
                        )}
                        <span className="max-w-[110px] truncate font-semibold">{asset.label || asset.type_label}</span>
                        {enabled && <Check className="h-3 w-3 text-emerald-600" />}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        ) : (
          <textarea
            rows={4}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            onBlur={() => content !== page.content && onPatch({ content })}
            placeholder="Enter slide content (supports Markdown lists & tables)…"
            className="w-full resize-none rounded-xl border border-slate-200 bg-slate-50/50 p-2.5 text-xs leading-relaxed text-slate-700 outline-none focus:border-indigo-400 focus:bg-white"
          />
        )}

        {/* Inline AI Quick Actions + Per-page Assets + Collapsible Toggles */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5">
          <div className="flex flex-wrap items-center gap-1.5">
            {page.type === "text" && (
              <>
                <button
                  type="button"
                  disabled={rewriting !== null}
                  onClick={() => triggerRewrite("concise")}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-slate-600 hover:border-indigo-300 hover:text-indigo-700 disabled:opacity-45"
                >
                  {rewriting === "concise" ? <Loader2 className="h-3 w-3 animate-spin" /> : <Sparkles className="h-3 w-3 text-indigo-500" />}
                  Tighten
                </button>
                <button
                  type="button"
                  disabled={rewriting !== null}
                  onClick={() => triggerRewrite("executive")}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-slate-600 hover:border-indigo-300 hover:text-indigo-700 disabled:opacity-45"
                >
                  {rewriting === "executive" && <Loader2 className="h-3 w-3 animate-spin" />}
                  Executive
                </button>
                <button
                  type="button"
                  disabled={rewriting !== null}
                  onClick={() => triggerRewrite("to_table")}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-slate-600 hover:border-indigo-300 hover:text-indigo-700 disabled:opacity-45"
                >
                  {rewriting === "to_table" && <Loader2 className="h-3 w-3 animate-spin" />}
                  To Table
                </button>
                <button
                  type="button"
                  disabled={rewriting !== null}
                  onClick={() => triggerRewrite("add_notes")}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-slate-600 hover:border-emerald-300 hover:text-emerald-700 disabled:opacity-45"
                >
                  {rewriting === "add_notes" ? <Loader2 className="h-3 w-3 animate-spin" /> : <Mic className="h-3 w-3 text-emerald-600" />}
                  AI Notes
                </button>
              </>
            )}

            <input
              ref={assetRef}
              type="file"
              accept="image/png,image/jpeg,image/webp,image/gif"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                e.target.value = "";
                if (f) onUploadAsset(f);
              }}
            />
            <button
              type="button"
              disabled={(page.asset_paths?.length || 0) >= 5}
              onClick={() => assetRef.current?.click()}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-slate-600 hover:border-indigo-300 hover:text-indigo-700 disabled:cursor-not-allowed disabled:opacity-45"
            >
              <ImagePlus className="h-3 w-3 text-indigo-500" />
              Assets ({page.asset_paths?.length || 0}/5)
            </button>
          </div>

          <div className="flex items-center gap-2 text-[11px]">
            <button
              type="button"
              onClick={() => setNotesOpen((v) => !v)}
              className={`inline-flex items-center gap-1 font-semibold ${
                speakerNotes ? "text-emerald-700" : "text-slate-500 hover:text-slate-700"
              }`}
            >
              <Mic className="h-3 w-3" />
              Speaker Notes{speakerNotes ? ` (${speakerNotes.length})` : ""}
            </button>

            <button
              type="button"
              onClick={() => setAdvancedOpen((v) => !v)}
              className="inline-flex items-center gap-0.5 font-semibold text-slate-500 hover:text-slate-800"
            >
              <ChevronRight className={`h-3.5 w-3.5 transition ${advancedOpen ? "rotate-90" : ""}`} />
              Layout
            </button>
          </div>
        </div>

        {/* Uploaded Per-Page Assets with Delete Button! */}
        {page.asset_urls && page.asset_urls.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {page.asset_urls.map((u, i) => (
              <div key={i} className="group relative h-12 w-16 overflow-hidden rounded-lg border border-slate-200">
                <img src={u} alt="" className="h-full w-full object-cover" />
                <button
                  type="button"
                  onClick={() => onDeleteAsset(i)}
                  title="Remove asset"
                  className="absolute right-0.5 top-0.5 rounded bg-slate-900/75 p-0.5 text-white opacity-0 transition group-hover:opacity-100 hover:bg-red-600"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            ))}
          </div>
        )}

        {/* Collapsible Speaker Notes Editor */}
        {notesOpen && (
          <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/35 p-2.5">
            <div className="mb-1 flex items-center justify-between text-[11px] font-bold text-emerald-800">
              <span>Speaker Notes (auto-exported to PPTX notes & teleprompter)</span>
            </div>
            <textarea
              rows={2}
              value={speakerNotes}
              onChange={(e) => setSpeakerNotes(e.target.value)}
              onBlur={() => speakerNotes !== (page.speaker_notes || "") && onPatch({ speaker_notes: speakerNotes })}
              placeholder="Type talking points or click AI Notes above…"
              className="w-full resize-none rounded-lg border border-emerald-200 bg-white p-2 text-xs text-slate-700 outline-none focus:border-emerald-500"
            />
          </div>
        )}

        {/* Collapsible Advanced Layout & Render Mode Drawer (Hidden by default to reduce clutter!) */}
        {advancedOpen && (
          <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-[11px] font-bold text-slate-600">Render Mode</span>
                {page.type === "text" && (
                  <select
                    value={renderMode}
                    onChange={(e) => onPatch({ render_mode: e.target.value as RenderMode })}
                    className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-bold text-slate-700 outline-none focus:border-indigo-500"
                  >
                    {(Object.keys(RENDER_MODE_LABELS) as RenderMode[]).map((m) => (
                      <option key={m} value={m}>
                        {RENDER_MODE_LABELS[m]}
                      </option>
                    ))}
                  </select>
                )}
              </div>
              {recMeta && (
                <span className={`rounded-md border px-2 py-0.5 text-[10px] font-bold ${recMeta.cls}`}>
                  {recMeta.label}
                </span>
              )}
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-bold text-amber-700">
                Layout & visual prompt (optional, omit colors)
              </label>
              <textarea
                rows={2}
                value={customPrompt}
                onChange={(e) => setCustomPrompt(e.target.value)}
                onBlur={() => customPrompt !== page.custom_prompt && onPatch({ custom_prompt: customPrompt })}
                placeholder="e.g., Text left, 3-phase milestone roadmap diagram right"
                className="w-full resize-none rounded-lg border border-amber-200 bg-white p-2 text-xs text-slate-700 outline-none focus:border-amber-400"
              />
            </div>

            {page.type === "text" &&
              (renderMode === "hybrid_layered" ||
                (renderMode === "auto" && plan?.recommended_mode === "hybrid_layered")) && (
                <div>
                  <label className="mb-1 block text-[11px] font-bold text-violet-800">
                    Transparent illustration prompt (RGBA cutout)
                  </label>
                  <input
                    type="text"
                    value={transparentPrompt}
                    onChange={(e) => setTransparentPrompt(e.target.value)}
                    onBlur={() =>
                      transparentPrompt !== (page.layer_plan?.transparent_asset_prompt || "") &&
                      onPatch({ transparent_asset_prompt: transparentPrompt })
                    }
                    placeholder="e.g., 2.5D isometric smart factory illustration, pure transparent background"
                    className="w-full rounded-lg border border-violet-200 bg-white px-2.5 py-1.5 text-[11px] text-violet-950 outline-none focus:border-violet-500"
                  />
                </div>
              )}
          </div>
        )}
      </div>

      {/* Right: 16:9 Generated Slide Preview */}
      <div className="relative flex w-full shrink-0 flex-col items-center justify-center border-t border-slate-100 bg-slate-950/5 p-3 md:w-80 md:border-l md:border-t-0">
        <div className="group relative aspect-video w-full overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
          {/* Status / Layer Badges */}
          <div className="pointer-events-none absolute left-2 top-2 z-10 flex flex-wrap gap-1">
            {page.content_dirty && page.generated_image_url && (
              <span className="rounded-md bg-amber-500 px-2 py-0.5 text-[10px] font-bold text-white shadow-xs">
                Copy edited · stale
              </span>
            )}
            {page.hybrid_spec && (
              <span className="rounded-md bg-violet-600/90 px-2 py-0.5 text-[10px] font-bold text-white shadow-xs">
                🧩 Hybrid Layered
              </span>
            )}
            {!page.hybrid_spec && page.svg_url && (
              <span className="rounded-md bg-indigo-600/90 px-2 py-0.5 text-[10px] font-bold text-white shadow-xs">
                🔷 Native Vector
              </span>
            )}
          </div>

          {page.generated_image_url ? (
            <>
              <img
                src={page.generated_image_url}
                alt={page.title}
                onClick={onOpenStudio}
                className="h-full w-full cursor-pointer object-cover transition group-hover:scale-[1.02]"
              />
              <div className="absolute inset-x-0 bottom-0 flex items-center justify-between gap-1.5 bg-gradient-to-t from-slate-950/85 via-slate-950/50 to-transparent p-2 opacity-0 transition group-hover:opacity-100">
                <button
                  type="button"
                  onClick={onOpenStudio}
                  className="flex-1 rounded-lg bg-indigo-600 py-1.5 text-[11px] font-bold text-white hover:bg-indigo-500"
                >
                  Refine Slide
                </button>
                <button
                  type="button"
                  disabled={disabled}
                  onClick={onGenerateSingle}
                  title="Regenerate slide"
                  className="rounded-lg bg-white/20 p-1.5 text-white backdrop-blur-xs hover:bg-white/30"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                </button>
              </div>
            </>
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-2 p-4 text-center">
              <ImageIcon className="h-7 w-7 text-slate-300" />
              <button
                type="button"
                disabled={disabled}
                onClick={onGenerateSingle}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-bold text-white shadow-xs hover:bg-indigo-700 disabled:opacity-45"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Generate Slide
              </button>
            </div>
          )}

          {page.status === "generating" && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-white/90 backdrop-blur-xs">
              <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
              <span className="text-xs font-bold text-indigo-700">Rendering…</span>
            </div>
          )}
        </div>

        {page.status === "error" && page.error && (
          <div className="mt-2 w-full rounded-lg bg-red-50 px-2.5 py-1.5 text-[10px] font-medium text-red-700">
            {page.error}
          </div>
        )}
      </div>
    </div>
  );
};
