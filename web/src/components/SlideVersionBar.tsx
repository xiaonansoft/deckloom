import React from "react";
import { History, RotateCcw } from "lucide-react";
import type { SlideVersion, VersionAction } from "../types_v2";

const ACTION_LABELS: Record<VersionAction, string> = {
  generate: "Initial Render",
  inpaint: "Inpaint Edit",
  upscale_4k: "4K Upscale",
  photo_restore: "Photo Restore",
  extract_bg: "Clean BG",
  svg_layer: "SVG Vector",
  hybrid_layer: "Hybrid Layer",
  reconstruct_layer: "Editable Rebuild",
  manual_upload: "Manual Upload",
  rollback: "Rollback",
};

interface Props {
  versions: SlideVersion[];
  activeVersionId?: string | null;
  resolveImageUrl: (path: string) => string;
  onRollback: (versionId: string) => void;
  busy?: boolean;
}

export const SlideVersionBar: React.FC<Props> = ({
  versions,
  activeVersionId,
  resolveImageUrl,
  onRollback,
  busy = false,
}) => {
  if (!versions || versions.length === 0) return null;

  return (
    <div className="mt-3 rounded-xl border border-slate-200 bg-white/90 px-3 py-2.5 shadow-xs">
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-1.5 text-xs font-bold text-slate-700">
          <History className="h-3.5 w-3.5 text-indigo-600" />
          <span>Version History ({versions.length})</span>
        </div>
        <span className="text-[11px] text-slate-400">Click any thumbnail to roll back non-destructively</span>
      </div>
      <div className="scrollbar-thin flex gap-2.5 overflow-x-auto pb-1">
        {versions.map((v, idx) => {
          const isActive = v.id === activeVersionId || (!activeVersionId && idx === versions.length - 1);
          const url = v.image_url || resolveImageUrl(v.image_path);
          return (
            <button
              key={v.id}
              type="button"
              disabled={busy || isActive}
              onClick={() => onRollback(v.id)}
              className={`group relative flex w-32 shrink-0 flex-col overflow-hidden rounded-lg border text-left transition ${
                isActive
                  ? "border-indigo-600 ring-2 ring-indigo-500/20"
                  : "border-slate-200 hover:border-indigo-400"
              }`}
            >
              <div className="relative aspect-video w-full bg-slate-100">
                <img src={url} alt={`v${idx + 1}`} className="h-full w-full object-cover" />
                <span className="absolute top-1 left-1 rounded bg-slate-900/75 px-1.5 py-0.5 text-[10px] font-bold text-white">
                  v{idx + 1} · {v.resolution}
                </span>
                {!isActive && (
                  <span className="absolute inset-0 flex items-center justify-center bg-slate-900/45 text-[11px] font-bold text-white opacity-0 transition group-hover:opacity-100">
                    <RotateCcw className="mr-1 h-3 w-3" /> Restore version
                  </span>
                )}
              </div>
              <div className="bg-white px-2 py-1">
                <div className="truncate text-[11px] font-semibold text-slate-700">
                  {ACTION_LABELS[v.action] || v.action}
                </div>
                {v.prompt_note && (
                  <div className="truncate text-[10px] text-slate-400" title={v.prompt_note}>
                    {v.prompt_note}
                  </div>
                )}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
