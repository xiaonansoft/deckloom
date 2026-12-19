import React, { useState } from "react";
import { ArrowRight, CheckCircle2, FileSpreadsheet, Layers, Loader2, Sparkles, Wand2 } from "lucide-react";
import { api } from "../api";
import type { AuthUser } from "../types";

interface Props {
  onAuthenticated: (user: AuthUser) => void;
  onNotify?: (msg: string, isError?: boolean) => void;
  googleEnabled?: boolean;
  initialMode?: "signin" | "signup";
  onBackToLanding?: () => void;
}

export const AuthScreen: React.FC<Props> = ({
  onAuthenticated,
  onNotify,
  googleEnabled = false,
  initialMode = "signin",
  onBackToLanding,
}) => {
  const [mode, setMode] = useState<"signin" | "signup">(initialMode);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (!email.trim()) {
      setError("Please enter your work email.");
      return;
    }
    if (password.length < (mode === "signup" ? 6 : 1)) {
      setError(mode === "signup" ? "Password must be at least 6 characters." : "Please enter your password.");
      return;
    }
    setBusy(true);
    try {
      const res =
        mode === "signup"
          ? await api.auth.register({ name: name.trim(), email: email.trim(), password })
          : await api.auth.login({ email: email.trim(), password });
      onAuthenticated(res.user);
    } catch (err: any) {
      setError(err.message || "Authentication failed. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const handleDemo = async () => {
    setError("");
    setDemoBusy(true);
    try {
      const res = await api.auth.demo();
      onAuthenticated(res.user);
    } catch (err: any) {
      setError(err.message || "Unable to start demo workspace.");
    } finally {
      setDemoBusy(false);
    }
  };

  const handleGoogleClick = () => {
    if (googleEnabled) {
      window.location.href = "/api/auth/google/login";
      return;
    }
    onNotify?.(
      "Google OAuth isn't configured yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env to enable real SSO.",
      true
    );
  };

  return (
    <div className="grid min-h-screen grid-cols-1 bg-white lg:grid-cols-12">
      {/* Left Brand & Value Panel (Western SaaS aesthetic) */}
      <div className="relative hidden flex-col justify-between overflow-hidden bg-slate-950 p-12 text-white lg:col-span-6 lg:flex">
        <div className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full bg-indigo-600/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 -left-16 h-80 w-80 rounded-full bg-sky-500/15 blur-3xl" />

        {/* Logo */}
        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 shadow-lg shadow-indigo-500/25">
            <Layers className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="text-lg font-black tracking-tight">DeckLoom</div>
            <div className="text-[11px] font-medium text-slate-400">Editable AI Presentations</div>
          </div>
        </div>

        {/* Hero Copy */}
        <div className="relative z-10 max-w-lg space-y-6">
          <h1 className="text-4xl font-black leading-[1.15] tracking-tight">
            Beautiful slides that stay{" "}
            <span className="text-indigo-400">100% editable</span> in PowerPoint.
          </h1>
          <p className="text-sm leading-relaxed text-slate-300">
            Turn rough notes, Word docs, or outdated PDF decks into crisp, presentation-ready
            slides — with native shapes, editable text boxes, and speaker notes built in.
          </p>

          <div className="space-y-3 pt-2 text-sm text-slate-200">
            <div className="flex items-start gap-3">
              <Wand2 className="mt-0.5 h-4 w-4 shrink-0 text-indigo-400" />
              <span>Redesign old PDFs while preserving original photos and charts</span>
            </div>
            <div className="flex items-start gap-3">
              <FileSpreadsheet className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              <span>Export real, editable <code className="rounded bg-white/10 px-1.5 py-0.5 text-xs">.pptx</code> files — never flat images</span>
            </div>
            <div className="flex items-start gap-3">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />
              <span>Clone any brand deck&apos;s palette, tone, and layout structure</span>
            </div>
          </div>

          {/* Mini Slide Mockup Card */}
          <div className="mt-6 rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur-sm">
            <div className="flex items-center justify-between text-[11px] text-slate-400">
              <span>Q4 Board Review.pptx</span>
              <span className="rounded-full bg-emerald-500/20 px-2 py-0.5 font-semibold text-emerald-300">
                Ready to export
              </span>
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2.5">
              <div className="rounded-lg bg-indigo-500/25 p-3">
                <div className="text-[10px] text-indigo-200">Revenue</div>
                <div className="mt-1 text-lg font-black text-white">+42%</div>
              </div>
              <div className="rounded-lg bg-white/10 p-3">
                <div className="text-[10px] text-slate-300">Retention</div>
                <div className="mt-1 text-lg font-black text-white">94.8%</div>
              </div>
              <div className="rounded-lg bg-white/10 p-3">
                <div className="text-[10px] text-slate-300">Slides</div>
                <div className="mt-1 text-lg font-black text-white">12</div>
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="relative z-10 text-xs text-slate-500">
          © 2026 DeckLoom · Local-first workspace with pluggable AI engines
        </div>
      </div>

      {/* Right Auth Form Panel */}
      <div className="flex flex-col items-center justify-center bg-[#F8FAFC] px-6 py-12 lg:col-span-6">
        <div className="w-full max-w-md space-y-6">
          {/* Mobile Brand Header */}
          <div className="flex items-center gap-2.5 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white">
              <Layers className="h-4 w-4" />
            </div>
            <span className="text-lg font-black tracking-tight text-slate-900">DeckLoom</span>
          </div>

          {onBackToLanding && (
            <button
              type="button"
              onClick={onBackToLanding}
              className="text-xs font-semibold text-slate-500 transition hover:text-slate-900"
            >
              ← Back to overview
            </button>
          )}

          <div>
            <h2 className="text-2xl font-black tracking-tight text-slate-900">
              {mode === "signin" ? "Welcome back" : "Create your account"}
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              {mode === "signin"
                ? "Sign in to access your presentations and brand kits."
                : "Start building editable AI slide decks in seconds."}
            </p>
          </div>

          {/* Mode Toggle */}
          <div className="grid grid-cols-2 rounded-xl bg-slate-200/70 p-1">
            <button
              type="button"
              onClick={() => {
                setMode("signin");
                setError("");
              }}
              className={`rounded-lg py-2 text-xs font-bold transition ${
                mode === "signin" ? "bg-white text-slate-900 shadow-xs" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("signup");
                setError("");
              }}
              className={`rounded-lg py-2 text-xs font-bold transition ${
                mode === "signup" ? "bg-white text-slate-900 shadow-xs" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Create account
            </button>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            {/* Google SSO Button */}
            <button
              type="button"
              onClick={handleGoogleClick}
              className="flex w-full items-center justify-center gap-2.5 rounded-xl border border-slate-300 bg-white py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
            >
              <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                <path
                  fill="#4285F4"
                  d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                />
                <path
                  fill="#34A853"
                  d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                />
                <path
                  fill="#FBBC05"
                  d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
                />
                <path
                  fill="#EA4335"
                  d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                />
              </svg>
              Continue with Google
            </button>

            <div className="relative flex items-center py-1">
              <div className="flex-grow border-t border-slate-200" />
              <span className="mx-3 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                or with email
              </span>
              <div className="flex-grow border-t border-slate-200" />
            </div>

            {mode === "signup" && (
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700">Full name</label>
                <input
                  type="text"
                  autoComplete="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Alex Rivera"
                  className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/15"
                />
              </div>
            )}

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">Work email</label>
              <input
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/15"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">Password</label>
              <input
                type="password"
                autoComplete={mode === "signup" ? "new-password" : "current-password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === "signup" ? "At least 6 characters" : "Enter your password"}
                className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/15"
              />
            </div>

            {error && (
              <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2 text-xs font-medium text-red-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50"
            >
              {busy ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <>
                  <span>{mode === "signin" ? "Sign in" : "Create account"}</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>

            <button
              type="button"
              disabled={demoBusy}
              onClick={handleDemo}
              className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-dashed border-slate-300 bg-slate-50 py-2 text-xs font-semibold text-slate-600 transition hover:border-indigo-300 hover:bg-indigo-50/40 hover:text-indigo-700 disabled:opacity-50"
            >
              {demoBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
              Try instantly with Demo Workspace
            </button>
          </form>

          <p className="text-center text-[11px] text-slate-400">
            By continuing, you agree to DeckLoom&apos;s Terms of Service and Privacy Policy.
          </p>
        </div>
      </div>
    </div>
  );
};
