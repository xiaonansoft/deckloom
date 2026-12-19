import React, { useEffect, useState } from "react";
import { Check, Download, Palette, Plus, Sparkles, Trash2, Upload, X } from "lucide-react";
import { apiV2 } from "../api_v2";
import type { BrandKit } from "../types_v2";

interface Props {
  open: boolean;
  projectId?: string | null;
  activeBrandKitId?: string | null;
  onClose: () => void;
  onApplied?: (updatedProject: any) => void;
  onSelectForTrial?: (kitId: string) => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

const LOGO_POSITION_LABELS: Record<BrandKit["logo_position"], string> = {
  "top-right": "Top Right",
  "top-left": "Top Left",
  "bottom-right": "Bottom Right",
  "bottom-left": "Bottom Left",
  none: "No Logo",
};

const FONT_OPTIONS = ["Inter", "Arial", "Helvetica", "Calibri", "Segoe UI", "Roboto", "Georgia"];

export const BrandKitModal: React.FC<Props> = ({
  open,
  projectId,
  activeBrandKitId,
  onClose,
  onApplied,
  onSelectForTrial,
  onNotify,
}) => {
  const [kits, setKits] = useState<BrandKit[]>([]);
  const [name, setName] = useState("");
  const [mainColor, setMainColor] = useState("#1E3A8A");
  const [secondaryColor, setSecondaryColor] = useState("#0F172A");
  const [backgroundColor, setBackgroundColor] = useState("#FFFFFF");
  const [accentColor, setAccentColor] = useState("#0EA5E9");
  const [fontFamily, setFontFamily] = useState("Inter");
  const [logoPosition, setLogoPosition] = useState<BrandKit["logo_position"]>("top-right");
  const [stylePrompt, setStylePrompt] = useState("Minimal executive briefing style, generous whitespace, high-contrast info cards");
  const [forbidden, setForbidden] = useState("watermark, blurry tiny text, neon gradients");
  const [saving, setSaving] = useState(false);

  const load = () => {
    apiV2
      .listBrandKits()
      .then((res) => setKits(res.items))
      .catch((err) => onNotify(err.message, true));
  };

  useEffect(() => {
    if (open) load();
  }, [open]);

  if (!open) return null;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    try {
      await apiV2.upsertBrandKit({
        name: name.trim(),
        main_color: mainColor,
        secondary_color: secondaryColor,
        background_color: backgroundColor,
        accent_color: accentColor,
        font_family: fontFamily,
        logo_position: logoPosition,
        style_prompt: stylePrompt.trim(),
        forbidden_elements: forbidden
          .split(/[,，]/)
          .map((s) => s.trim())
          .filter(Boolean),
      });
      setName("");
      onNotify("Brand kit saved to your local library!");
      load();
    } catch (err: any) {
      onNotify(err.message, true);
    } finally {
      setSaving(false);
    }
  };

  const handleApply = async (kitId: string) => {
    if (!projectId) return;
    try {
      const updated = await apiV2.applyBrandKit(projectId, kitId);
      onApplied?.(updated);
      onNotify("Brand kit applied to current project!");
    } catch (err: any) {
      onNotify(err.message, true);
    }
  };

  const handleLogoUpload = async (kitId: string, file: File) => {
    try {
      await apiV2.uploadBrandKitLogo(kitId, file);
      onNotify("Brand logo uploaded");
      load();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  };

  const handleExtractFromProject = async () => {
    if (!projectId) return;
    setSaving(true);
    try {
      await apiV2.createBrandKitFromProject(projectId);
      onNotify("Extracted current project's palette, style prompt, reference visual & layout rules as a Brand Kit!");
      load();
    } catch (err: any) {
      onNotify(err.message || "Failed to extract style gene", true);
    } finally {
      setSaving(false);
    }
  };

  const handleImportPackage = async (file: File) => {
    setSaving(true);
    try {
      const kit = await apiV2.importBrandKitPackage(file);
      onNotify(`Imported style gene package: ${kit.name}`);
      load();
    } catch (err: any) {
      onNotify(err.message || "Failed to import style gene package", true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-xs">
      <div className="flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl bg-white shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-5 py-3.5">
          <div className="flex items-center gap-2 font-bold text-slate-800">
            <Palette className="h-4 w-4 text-indigo-600" />
            <span>Brand Kits & Style Genes</span>
          </div>
          <div className="flex items-center gap-2">
            {projectId && (
              <button
                type="button"
                disabled={saving}
                onClick={handleExtractFromProject}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-2.5 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Extract from Project
              </button>
            )}
            <label className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">
              <Upload className="h-3.5 w-3.5 text-slate-500" />
              Import Package
              <input
                type="file"
                accept=".json,.stylegene.json"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (f) handleImportPackage(f);
                }}
              />
            </label>
            <button type="button" onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100">
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="scrollbar-thin grid flex-1 grid-cols-1 gap-4 overflow-y-auto p-5 md:grid-cols-2">
          {/* Existing Kits */}
          <div className="space-y-2.5">
            <div className="text-xs font-bold text-slate-600">Saved Brand Kits ({kits.length})</div>
            {kits.length === 0 && (
              <div className="rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-400">
                No brand kits yet. Create one on the right to reuse across any presentation.
              </div>
            )}
            {kits.map((kit) => {
              const isApplied = kit.id === activeBrandKitId;
              return (
                <div
                  key={kit.id}
                  className={`rounded-xl border p-3 ${
                    isApplied ? "border-indigo-500 bg-indigo-50/40" : "border-slate-200 bg-white"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {kit.logo_url && (
                        <img src={kit.logo_url} alt="logo" className="h-6 w-6 rounded object-contain" />
                      )}
                      <span className="text-xs font-bold text-slate-800">{kit.name}</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <span className="h-4 w-4 rounded-full border" title="Primary" style={{ background: kit.main_color }} />
                      <span className="h-4 w-4 rounded-full border" title="Background" style={{ background: kit.background_color || "#FFFFFF" }} />
                      <span className="h-4 w-4 rounded-full border" title="Accent" style={{ background: kit.accent_color }} />
                    </div>
                  </div>
                  <p className="mt-1.5 line-clamp-2 text-[11px] text-slate-500">{kit.style_prompt}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[10px] text-slate-500">
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 font-semibold">
                      Font: {kit.font_family || "Inter"}
                    </span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 font-semibold">
                      Logo: {LOGO_POSITION_LABELS[kit.logo_position] || kit.logo_position}
                    </span>
                  </div>
                  {(kit.reference_image_url || (kit.page_prompts && Object.keys(kit.page_prompts).length > 0)) && (
                    <div className="mt-2 flex items-center gap-2 rounded-lg bg-slate-50 p-1.5">
                      {kit.reference_image_url && (
                        <img
                          src={kit.reference_image_url}
                          alt="Reference"
                          className="h-9 w-16 shrink-0 rounded border border-slate-200 object-cover"
                        />
                      )}
                      <div className="min-w-0 text-[10px] text-slate-500">
                        <div className="font-semibold text-slate-700">Unified Style Gene</div>
                        <div>
                          {kit.reference_image_url ? "Includes visual reference" : "Palette & prompt only"}
                          {kit.page_prompts && Object.keys(kit.page_prompts).length > 0
                            ? ` · ${Object.keys(kit.page_prompts).length} role prompts`
                            : ""}
                        </div>
                      </div>
                    </div>
                  )}
                  <div className="mt-2.5 flex items-center justify-between">
                    <div className="flex items-center gap-2.5">
                      <label className="inline-flex cursor-pointer items-center gap-1 text-[11px] font-semibold text-slate-600 hover:text-indigo-600">
                        <Upload className="h-3 w-3" /> Logo
                        <input
                          type="file"
                          accept="image/png,image/jpeg,image/webp,image/gif"
                          className="hidden"
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            e.target.value = "";
                            if (f) handleLogoUpload(kit.id, f);
                          }}
                        />
                      </label>
                      <a
                        href={apiV2.getBrandKitExportUrl(kit.id)}
                        download={`${kit.id}.stylegene.json`}
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-600 hover:text-indigo-600"
                        title="Export shareable .stylegene.json package"
                      >
                        <Download className="h-3 w-3" /> Export Gene
                      </a>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      {onSelectForTrial && (
                        <button
                          type="button"
                          onClick={() => {
                            onSelectForTrial(kit.id);
                            onNotify("Selected as trial candidate (unsaved). Run a preview in the workspace.");
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-bold text-indigo-700 hover:bg-indigo-100"
                        >
                          Use for Trial
                        </button>
                      )}
                      {projectId && (
                        <button
                          type="button"
                          onClick={() => handleApply(kit.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-indigo-700"
                        >
                          {isApplied && <Check className="h-3 w-3" />}
                          {isApplied ? "Applied" : "Apply to Project"}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            await apiV2.deleteBrandKit(kit.id);
                            onNotify(`Deleted brand kit: ${kit.name}`);
                            load();
                          } catch (err: any) {
                            onNotify(err.message || "Failed to delete brand kit", true);
                          }
                        }}
                        className="rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* New Brand Kit Form */}
          <form onSubmit={handleCreate} className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
            <div className="text-xs font-bold text-slate-700">Create Brand Kit</div>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Brand kit name (e.g., Acme Corp · Navy Tech)"
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              required
            />
            <div className="grid grid-cols-4 gap-2 text-[11px]">
              <label className="flex flex-col gap-1">
                <span>Primary</span>
                <input type="color" value={mainColor} onChange={(e) => setMainColor(e.target.value)} className="h-7 w-full" />
              </label>
              <label className="flex flex-col gap-1">
                <span>Canvas</span>
                <input type="color" value={backgroundColor} onChange={(e) => setBackgroundColor(e.target.value)} className="h-7 w-full" />
              </label>
              <label className="flex flex-col gap-1">
                <span>Body Text</span>
                <input type="color" value={secondaryColor} onChange={(e) => setSecondaryColor(e.target.value)} className="h-7 w-full" />
              </label>
              <label className="flex flex-col gap-1">
                <span>Accent</span>
                <input type="color" value={accentColor} onChange={(e) => setAccentColor(e.target.value)} className="h-7 w-full" />
              </label>
            </div>
            <div className="grid grid-cols-2 gap-2 text-[11px]">
              <label className="flex flex-col gap-1">
                <span className="font-semibold text-slate-600">Default Export Font</span>
                <select
                  value={fontFamily}
                  onChange={(e) => setFontFamily(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
                >
                  {FONT_OPTIONS.map((f) => (
                    <option key={f} value={f}>
                      {f}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex flex-col gap-1">
                <span className="font-semibold text-slate-600">Logo Placement</span>
                <select
                  value={logoPosition}
                  onChange={(e) => setLogoPosition(e.target.value as BrandKit["logo_position"])}
                  className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
                >
                  {(Object.keys(LOGO_POSITION_LABELS) as BrandKit["logo_position"][]).map((pos) => (
                    <option key={pos} value={pos}>
                      {LOGO_POSITION_LABELS[pos]}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <textarea
              value={stylePrompt}
              onChange={(e) => setStylePrompt(e.target.value)}
              rows={3}
              placeholder="Global visual style prompt"
              className="w-full rounded-lg border border-slate-300 bg-white p-2 text-xs"
            />
            <input
              value={forbidden}
              onChange={(e) => setForbidden(e.target.value)}
              placeholder="Forbidden elements (comma-separated)"
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            />
            <button
              type="submit"
              disabled={saving}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-slate-900 py-2 text-xs font-bold text-white hover:bg-slate-800"
            >
              <Plus className="h-3.5 w-3.5" /> Save Brand Kit
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
