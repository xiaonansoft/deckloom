import React, { useEffect, useRef, useState } from "react";
import {
  CreditCard,
  FolderKanban,
  Home,
  Layers,
  LogOut,
  Plus,
  Sparkles,
  Trash2,
} from "lucide-react";
import { api } from "./api";
import { AuthScreen } from "./components/AuthScreen";
import { CreationHub } from "./components/CreationHub";
import { DeckWorkspace } from "./components/DeckWorkspace";
import { LandingPage } from "./components/LandingPage";
import type { AuthUser, IntegrationsStatus, MetaPayload, Project } from "./types";

export const App: React.FC = () => {
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [unauthView, setUnauthView] = useState<"landing" | "auth">("landing");
  const [showLanding, setShowLanding] = useState(false);
  const [authMode, setAuthMode] = useState<"signin" | "signup">("signin");
  const [pendingPlan, setPendingPlan] = useState<"pro_monthly" | "credits_pack" | null>(null);
  const [integrations, setIntegrations] = useState<IntegrationsStatus | null>(null);
  const [billingBusy, setBillingBusy] = useState(false);
  const [meta, setMeta] = useState<MetaPayload | null>(null);
  const [initError, setInitError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [view, setView] = useState<"create" | "workspace">("create");
  const [toast, setToast] = useState<{ msg: string; isError: boolean } | null>(null);
  const toastTimerRef = useRef<number | null>(null);

  const notify = (msg: string, isError = false) => {
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    setToast({ msg, isError });
    toastTimerRef.current = window.setTimeout(() => {
      setToast(null);
      toastTimerRef.current = null;
    }, 4200);
  };

  useEffect(() => {
    return () => {
      if (toastTimerRef.current !== null) window.clearTimeout(toastTimerRef.current);
    };
  }, []);

  const loadInitial = () => {
    setInitError(null);
    Promise.all([
      api.auth.me(),
      api.getMeta(),
      api.listProjects(),
      api.integrations.status().catch(() => null),
    ])
      .then(([authRes, m, list, integ]) => {
        setAuthUser(authRes.user);
        setAuthChecked(true);
        setMeta(m);
        setProjects(list);
        if (integ) setIntegrations(integ);
        const params = new URLSearchParams(window.location.search);
        const reviewId = params.get("review");
        if (reviewId && list.some((p) => p.id === reviewId)) {
          setActiveProjectId(reviewId);
          setView("workspace");
        }
        const billing = params.get("billing");
        if (billing === "success") {
          notify("Payment successful! Your account has been updated.");
          window.history.replaceState({}, "", window.location.pathname);
        } else if (billing === "cancelled") {
          notify("Checkout cancelled — no charge was made.");
          window.history.replaceState({}, "", window.location.pathname);
        }
        const authErr = params.get("auth_error");
        if (authErr) {
          notify(`Google sign-in failed: ${authErr}`, true);
          window.history.replaceState({}, "", window.location.pathname);
        }
      })
      .catch((err) => {
        const msg = err.message || "Failed to initialize";
        setAuthChecked(true);
        setInitError(msg);
        notify(msg, true);
      });
  };

  const startCheckout = async (plan: "pro_monthly" | "credits_pack") => {
    setBillingBusy(true);
    try {
      const { url } = await api.billing.checkout(plan);
      if (url) {
        window.location.href = url;
      } else {
        notify("Stripe Checkout did not return a redirect URL.", true);
      }
    } catch (err: any) {
      notify(err.message || "Unable to start Stripe Checkout.", true);
    } finally {
      setBillingBusy(false);
    }
  };

  const openBillingPortal = async () => {
    setBillingBusy(true);
    try {
      const { url } = await api.billing.portal();
      if (url) window.location.href = url;
    } catch (err: any) {
      notify(err.message || "Unable to open Stripe billing portal.", true);
    } finally {
      setBillingBusy(false);
    }
  };

  const handleLogout = async () => {
    try {
      await api.auth.logout();
    } catch {
      // clear local session state regardless
    }
    setAuthUser(null);
    setUnauthView("landing");
    setView("create");
    notify("Signed out");
  };

  useEffect(() => {
    loadInitial();
  }, []);

  const activeProject = projects.find((p) => p.id === activeProjectId) || null;

  const handleProjectCreated = (proj: Project) => {
    setProjects((prev) => [proj, ...prev.filter((p) => p.id !== proj.id)]);
    setActiveProjectId(proj.id);
    setView("workspace");
  };

  const handleProjectUpdated = (proj: Project) => {
    setProjects((prev) =>
      prev.some((p) => p.id === proj.id) ? prev.map((p) => (p.id === proj.id ? proj : p)) : prev
    );
  };

  const handleProjectImported = (proj: Project) => {
    setProjects((prev) => [proj, ...prev.filter((p) => p.id !== proj.id)]);
    setActiveProjectId(proj.id);
    setView("workspace");
  };

  const handleDeleteProject = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    try {
      await api.deleteProject(id);
      setProjects((prev) => prev.filter((p) => p.id !== id));
      if (activeProjectId === id) {
        setActiveProjectId(null);
        setView("create");
      }
      notify("Project deleted");
    } catch (err: any) {
      notify(err.message || "Failed to delete project", true);
    }
  };

  if (!meta) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[#F6F8FC] p-6 text-center text-sm font-bold text-slate-500">
        {initError ? (
          <>
            <div className="text-red-600">Failed to connect to local engine: {initError}</div>
            <button
              type="button"
              onClick={loadInitial}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700"
            >
              Reconnect
            </button>
          </>
        ) : (
          <span>Connecting to DeckLoom engine…</span>
        )}
      </div>
    );
  }

  if (showLanding && authUser) {
    return (
      <>
        <LandingPage
          isSignedIn
          stripeEnabled={Boolean(integrations?.stripe_enabled)}
          onBackToWorkspace={() => setShowLanding(false)}
          onTryDemo={() => setShowLanding(false)}
          onOpenAuth={(_mode, plan) => {
            if (plan) {
              void startCheckout(plan);
            } else {
              setShowLanding(false);
            }
          }}
        />
        {toast && (
          <div
            className={`fixed bottom-5 right-5 z-50 rounded-xl border px-4 py-3 text-xs font-bold shadow-xl ${
              toast.isError
                ? "border-red-200 bg-red-50 text-red-700"
                : "border-emerald-200 bg-emerald-50 text-emerald-800"
            }`}
          >
            {toast.msg}
          </div>
        )}
      </>
    );
  }

  if (authChecked && !authUser) {
    return (
      <>
        {unauthView === "landing" ? (
          <LandingPage
            stripeEnabled={Boolean(integrations?.stripe_enabled)}
            onOpenAuth={(mode, plan) => {
              setAuthMode(mode);
              setPendingPlan(plan || null);
              setUnauthView("auth");
            }}
            onTryDemo={async () => {
              try {
                const res = await api.auth.demo();
                setAuthUser(res.user);
                notify("Opened Demo Workspace");
              } catch (err: any) {
                notify(err.message || "Failed to open demo workspace", true);
              }
            }}
          />
        ) : (
          <AuthScreen
            initialMode={authMode}
            googleEnabled={Boolean(integrations?.google_oauth_enabled)}
            onBackToLanding={() => setUnauthView("landing")}
            onAuthenticated={(user) => {
              setAuthUser(user);
              notify(`Welcome to DeckLoom, ${user.name}!`);
              if (pendingPlan) {
                const planToBuy = pendingPlan;
                setPendingPlan(null);
                void startCheckout(planToBuy);
              }
            }}
            onNotify={notify}
          />
        )}
        {toast && (
          <div
            className={`fixed bottom-5 right-5 z-50 rounded-xl border px-4 py-3 text-xs font-bold shadow-xl ${
              toast.isError
                ? "border-red-200 bg-red-50 text-red-700"
                : "border-emerald-200 bg-emerald-50 text-emerald-800"
            }`}
          >
            {toast.msg}
          </div>
        )}
      </>
    );
  }

  const userInitials = (authUser?.name || authUser?.email || "D")
    .split(/\s+/)
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="flex min-h-screen flex-col bg-[#F6F8FC] text-slate-900">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-slate-200/80 bg-white/90 px-5 backdrop-blur-md">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setView("create")}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
              <Layers className="h-4 w-4" />
            </div>
            <div>
              <div className="text-sm font-black tracking-tight text-slate-900">
                DeckLoom
              </div>
              <div className="text-[10px] font-medium text-slate-400">
                Editable AI Presentations
              </div>
            </div>
          </button>

          <button
            type="button"
            onClick={() => setShowLanding(true)}
            className="ml-2 inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
          >
            <Home className="h-3.5 w-3.5" />
            Home
          </button>
        </div>

        <div className="flex items-center gap-2.5">
          {authUser?.plan !== "pro" && (
            <span
              className={`rounded-xl border px-3 py-1.5 text-xs font-bold ${
                (authUser?.credits ?? 0) > 0
                  ? "border-slate-200 bg-slate-50 text-slate-700"
                  : "border-amber-300 bg-amber-50 text-amber-800"
              }`}
            >
              {authUser?.credits ?? 0} credit{(authUser?.credits ?? 0) === 1 ? "" : "s"} left
            </span>
          )}

          {authUser?.plan === "pro" ? (
            <button
              type="button"
              disabled={billingBusy}
              onClick={openBillingPortal}
              className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-700 hover:bg-emerald-100 disabled:opacity-50"
            >
              <CreditCard className="h-3.5 w-3.5" />
              Pro · Manage Billing
            </button>
          ) : (
            <button
              type="button"
              disabled={billingBusy}
              onClick={() => startCheckout("pro_monthly")}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Upgrade · $19/mo
            </button>
          )}
        </div>
      </header>

      {/* Main Layout: Sidebar + Content */}
      <div className="flex min-h-0 flex-1">
        <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200/80 bg-white p-3.5 md:flex">
          <button
            type="button"
            onClick={() => setView("create")}
            className={`mb-4 flex w-full items-center justify-center gap-2 rounded-xl py-2.5 text-xs font-bold transition ${
              view === "create"
                ? "bg-indigo-600 text-white shadow-sm"
                : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Plus className="h-4 w-4" />
            New Presentation
          </button>

          <div className="mb-2 flex items-center gap-1.5 px-2 text-[11px] font-bold uppercase tracking-wider text-slate-400">
            <FolderKanban className="h-3.5 w-3.5" />
            Projects ({projects.length})
          </div>

          <div className="flex-1 space-y-1.5 overflow-y-auto scrollbar-thin">
            {projects.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-xs text-slate-400">
                No projects yet. Choose a creation mode on the right to begin.
              </div>
            ) : (
              projects.map((p) => {
                const selected = view === "workspace" && activeProjectId === p.id;
                const done = p.pages.filter((s) => !!s.generated_image_url).length;
                return (
                  <div
                    key={p.id}
                    onClick={() => {
                      setActiveProjectId(p.id);
                      setView("workspace");
                    }}
                    className={`group flex cursor-pointer items-center justify-between gap-2 rounded-xl border p-2.5 transition ${
                      selected
                        ? "border-indigo-300 bg-indigo-50/70"
                        : "border-transparent hover:border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="truncate text-xs font-bold text-slate-800">{p.name}</div>
                      <div className="mt-0.5 text-[10px] text-slate-500">
                        {done}/{p.pages.length} rendered · {p.options.preset_style}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteProject(e, p.id)}
                      className="rounded p-1 text-slate-400 opacity-0 transition hover:bg-red-50 hover:text-red-600 group-hover:opacity-100"
                      title="Delete project"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              })
            )}
          </div>

          {authUser && (
            <div className="mt-3 flex items-center justify-between gap-2 border-t border-slate-200/80 pt-3">
              <div className="flex min-w-0 items-center gap-2.5">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-900 text-[11px] font-bold text-white">
                  {userInitials}
                </div>
                <div className="min-w-0">
                  <div className="truncate text-xs font-bold text-slate-800">{authUser.name}</div>
                  <div className="truncate text-[10px] text-slate-400">{authUser.email}</div>
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                title="Sign out"
                className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </aside>

        <main className="studio-grid-bg flex-1 overflow-y-auto">
          {view === "workspace" && activeProject ? (
            <DeckWorkspace
              key={activeProject.id}
              project={activeProject}
              meta={meta}
              onProjectUpdated={handleProjectUpdated}
              onProjectImported={handleProjectImported}
              onNotify={notify}
            />
          ) : (
            <CreationHub
              meta={meta}
              onProjectCreated={handleProjectCreated}
              onNotify={notify}
            />
          )}
        </main>
      </div>

      {/* Toast */}
      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 rounded-xl border px-4 py-3 text-xs font-bold shadow-xl ${
            toast.isError
              ? "border-red-200 bg-red-50 text-red-700"
              : "border-emerald-200 bg-emerald-50 text-emerald-800"
          }`}
        >
          {toast.msg}
        </div>
      )}
    </div>
  );
};
