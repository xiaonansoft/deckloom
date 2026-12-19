import React from "react";
import {
  ArrowRight,
  Check,
  FileSpreadsheet,
  Layers,
  Palette,
  Sparkles,
  Wand2,
} from "lucide-react";

interface Props {
  onOpenAuth: (mode: "signin" | "signup", pendingPlan?: "pro_monthly" | "credits_pack") => void;
  onTryDemo: () => void;
  stripeEnabled?: boolean;
  isSignedIn?: boolean;
  onBackToWorkspace?: () => void;
}

export const LandingPage: React.FC<Props> = ({
  onOpenAuth,
  onTryDemo,
  stripeEnabled = false,
  isSignedIn = false,
  onBackToWorkspace,
}) => {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
              <Layers className="h-4.5 w-4.5" />
            </div>
            <span className="text-lg font-black tracking-tight text-slate-900">DeckLoom</span>
          </div>

          <nav className="hidden items-center gap-7 text-sm font-medium text-slate-600 md:flex">
            <a href="#features" className="transition hover:text-slate-900">
              Features
            </a>
            <a href="#how" className="transition hover:text-slate-900">
              Workflow
            </a>
            <a href="#pricing" className="transition hover:text-slate-900">
              Pricing
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            {isSignedIn && onBackToWorkspace ? (
              <button
                type="button"
                onClick={onBackToWorkspace}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-bold text-white transition hover:bg-indigo-700"
              >
                Open Workspace
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => onOpenAuth("signin")}
                  className="rounded-xl px-3.5 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100"
                >
                  Sign in
                </button>
                <button
                  type="button"
                  onClick={() => onOpenAuth("signup")}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-bold text-white transition hover:bg-slate-800"
                >
                  Get started
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-b from-slate-50 via-white to-white px-6 pb-20 pt-20">
        <div className="pointer-events-none absolute left-1/2 top-0 h-[420px] w-[820px] -translate-x-1/2 rounded-full bg-indigo-100/60 blur-3xl" />

        <div className="relative mx-auto max-w-4xl text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3.5 py-1 text-xs font-bold text-indigo-700">
            <Sparkles className="h-3.5 w-3.5" />
            AI slides that actually open & edit cleanly in PowerPoint
          </div>

          <h1 className="mt-6 text-4xl font-black leading-[1.08] tracking-tight text-slate-950 sm:text-6xl">
            Stop fighting ugly decks.
            <br />
            Export <span className="text-indigo-600">editable PPTX</span> in minutes.
          </h1>

          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
            DeckLoom turns rough notes, Markdown scripts, Word docs, or outdated PDFs into
            boardroom-ready slides — with native shapes, editable text boxes, crisp original
            photos, and speaker notes.
          </p>

          <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
            {isSignedIn && onBackToWorkspace ? (
              <button
                type="button"
                onClick={onBackToWorkspace}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3.5 text-sm font-bold text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-700"
              >
                Back to Workspace
                <ArrowRight className="h-4 w-4" />
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => onOpenAuth("signup")}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3.5 text-sm font-bold text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-700"
                >
                  Start free — 3 exports included
                  <ArrowRight className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={onTryDemo}
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-6 py-3.5 text-sm font-bold text-slate-700 transition hover:bg-slate-50"
                >
                  Open live demo workspace
                </button>
              </>
            )}
          </div>

          <p className="mt-4 text-xs text-slate-400">
            No credit card required · Works with PowerPoint, Keynote & Google Slides
          </p>
        </div>

        {/* Visual Mockup */}
        <div className="relative mx-auto mt-14 max-w-5xl rounded-2xl border border-slate-200/80 bg-white p-3 shadow-2xl shadow-slate-900/5">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <div className="rounded-xl bg-slate-950 p-7 text-white md:col-span-8">
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span className="font-mono">series-a-pitch.pptx</span>
                <span className="rounded-full bg-emerald-500/20 px-2.5 py-0.5 font-semibold text-emerald-300">
                  Native Editable Layers
                </span>
              </div>
              <div className="mt-6 h-1.5 w-14 rounded-full bg-indigo-500" />
              <h3 className="mt-4 text-2xl font-black tracking-tight sm:text-3xl">
                Q4 Growth Outpaced Plan by 42%
              </h3>
              <p className="mt-2 max-w-md text-xs text-slate-300">
                Net revenue retention reached 124% while enterprise sales cycle shrank by 18 days.
              </p>
              <div className="mt-7 grid grid-cols-3 gap-3">
                <div className="rounded-xl border border-white/10 bg-white/5 p-3.5">
                  <div className="text-[10px] text-slate-400">ARR</div>
                  <div className="mt-1 text-xl font-black text-white">$8.4M</div>
                </div>
                <div className="rounded-xl border border-white/10 bg-white/5 p-3.5">
                  <div className="text-[10px] text-slate-400">NRR</div>
                  <div className="mt-1 text-xl font-black text-emerald-400">124%</div>
                </div>
                <div className="rounded-xl border border-white/10 bg-white/5 p-3.5">
                  <div className="text-[10px] text-slate-400">Payback</div>
                  <div className="mt-1 text-xl font-black text-indigo-400">9 mo</div>
                </div>
              </div>
            </div>

            <div className="flex flex-col justify-between gap-3 md:col-span-4">
              <div className="flex-1 rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                  Before → After
                </div>
                <p className="mt-2 text-xs font-semibold text-slate-800">
                  Upload any messy PDF or screenshot deck.
                </p>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                  Real photos, charts, and logos are extracted and restored verbatim — never
                  hallucinated or flattened.
                </p>
              </div>
              <div className="flex-1 rounded-xl border border-indigo-200 bg-indigo-50/60 p-4">
                <div className="text-[11px] font-bold uppercase tracking-wider text-indigo-600">
                  Export Options
                </div>
                <ul className="mt-2 space-y-1.5 text-xs font-semibold text-slate-800">
                  <li className="flex items-center gap-1.5">
                    <Check className="h-3.5 w-3.5 text-emerald-600" /> Editable PowerPoint (.pptx)
                  </li>
                  <li className="flex items-center gap-1.5">
                    <Check className="h-3.5 w-3.5 text-emerald-600" /> Review PDF (HD)
                  </li>
                  <li className="flex items-center gap-1.5">
                    <Check className="h-3.5 w-3.5 text-emerald-600" /> Speaker Notes (.md)
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Core Differentiators */}
      <section id="features" className="mx-auto max-w-6xl px-6 py-20">
        <div className="max-w-xl">
          <h2 className="text-3xl font-black tracking-tight text-slate-950">
            Built for people who actually present.
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            Most AI slide makers trap your content inside static images or proprietary web views.
            DeckLoom ships clean PowerPoint files your team can finish editing in seconds.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-5 md:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
              <FileSpreadsheet className="h-5 w-5" />
            </div>
            <h3 className="mt-4 text-base font-extrabold text-slate-900">
              True Editable PPTX Export
            </h3>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
              Reverse-engineers layouts into native shapes, tables, and multi-color text boxes —
              no garbled screenshots when your boss asks for a last-minute tweak.
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
              <Wand2 className="h-5 w-5" />
            </div>
            <h3 className="mt-4 text-base font-extrabold text-slate-900">
              Two-Pass PDF Redesign
            </h3>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
              Drop in an old PDF deck or slide screenshots. We modernize the layout while cleanly
              restoring your original charts, product photos, and logos.
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
              <Palette className="h-5 w-5" />
            </div>
            <h3 className="mt-4 text-base font-extrabold text-slate-900">
              Brand Kits & Style Cloning
            </h3>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
              Upload a reference deck once to lock palette, typography, and slide rhythm across
              every new presentation your team creates.
            </p>
          </div>
        </div>
      </section>

      {/* Workflow */}
      <section id="how" className="border-y border-slate-200/70 bg-slate-50/70 px-6 py-16">
        <div className="mx-auto max-w-6xl">
          <h2 className="text-center text-2xl font-black tracking-tight text-slate-950">
            Three steps from raw notes to finished deck
          </h2>
          <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
            {[
              {
                num: "01",
                title: "Bring your source",
                desc: "Enter a topic, paste Markdown or Word notes, or upload an outdated PDF deck.",
              },
              {
                num: "02",
                title: "Pilot & lock your style",
                desc: "Preview 2 anchor slides first, tune palette or mask-edit details with zero drift.",
              },
              {
                num: "03",
                title: "Export native PPTX",
                desc: "Download editable PowerPoint with speaker notes, tables, and crisp visuals.",
              },
            ].map((s) => (
              <div key={s.num} className="rounded-2xl border border-slate-200 bg-white p-6">
                <div className="font-mono text-xs font-black text-indigo-600">{s.num}</div>
                <div className="mt-2 text-base font-extrabold text-slate-900">{s.title}</div>
                <p className="mt-1 text-sm text-slate-600">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing Section (Stripe-ready) */}
      <section id="pricing" className="mx-auto max-w-6xl px-6 py-20">
        <div className="text-center">
          <h2 className="text-3xl font-black tracking-tight text-slate-950">
            Simple, transparent pricing
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            Start free. Pay once when you need a single deck, or go Pro for unlimited exports.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-3">
          {/* Free */}
          <div className="flex flex-col rounded-2xl border border-slate-200 bg-white p-7">
            <div className="text-sm font-bold text-slate-600">Starter</div>
            <div className="mt-3 flex items-baseline gap-1">
              <span className="text-4xl font-black text-slate-950">$0</span>
              <span className="text-xs text-slate-400">forever</span>
            </div>
            <p className="mt-2 text-xs text-slate-500">Test every workflow with no card needed.</p>
            <ul className="mt-6 flex-1 space-y-2.5 text-sm text-slate-700">
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-emerald-600" /> 3 starter deck credits
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-emerald-600" /> Editable PPTX & PDF export
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-emerald-600" /> Topic, Markdown & PDF import
              </li>
            </ul>
            <button
              type="button"
              onClick={() => onOpenAuth("signup")}
              className="mt-7 w-full rounded-xl border border-slate-300 bg-white py-2.5 text-sm font-bold text-slate-800 transition hover:bg-slate-50"
            >
              Get started free
            </button>
          </div>

          {/* One-time Pack */}
          <div className="flex flex-col rounded-2xl border border-slate-200 bg-white p-7">
            <div className="text-sm font-bold text-slate-600">Deck Pack</div>
            <div className="mt-3 flex items-baseline gap-1">
              <span className="text-4xl font-black text-slate-950">$9</span>
              <span className="text-xs text-slate-400">one-time</span>
            </div>
            <p className="mt-2 text-xs text-slate-500">No subscription. Credits never expire.</p>
            <ul className="mt-6 flex-1 space-y-2.5 text-sm text-slate-700">
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-emerald-600" /> 10 HD editable deck credits
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-emerald-600" /> Two-pass PDF PhotoRestore
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-emerald-600" /> Speaker notes & brand kits
              </li>
            </ul>
            <button
              type="button"
              onClick={() => onOpenAuth("signup", "credits_pack")}
              className="mt-7 w-full rounded-xl bg-slate-900 py-2.5 text-sm font-bold text-white transition hover:bg-slate-800"
            >
              Buy 10 credits
            </button>
          </div>

          {/* Pro */}
          <div className="relative flex flex-col rounded-2xl border-2 border-indigo-600 bg-indigo-50/30 p-7 shadow-lg shadow-indigo-500/10">
            <span className="absolute -top-3 right-6 rounded-full bg-indigo-600 px-3 py-0.5 text-[11px] font-bold text-white">
              Most popular
            </span>
            <div className="text-sm font-bold text-indigo-700">Pro</div>
            <div className="mt-3 flex items-baseline gap-1">
              <span className="text-4xl font-black text-slate-950">$19</span>
              <span className="text-xs text-slate-500">/ month</span>
            </div>
            <p className="mt-2 text-xs text-slate-600">For founders, consultants & teams.</p>
            <ul className="mt-6 flex-1 space-y-2.5 text-sm text-slate-800">
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-indigo-600" /> Unlimited editable PPTX exports
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-indigo-600" /> 4K upscaling & Style Cloning
              </li>
              <li className="flex items-center gap-2">
                <Check className="h-4 w-4 text-indigo-600" /> Priority generation & Brand Kits
              </li>
            </ul>
            <button
              type="button"
              onClick={() => onOpenAuth("signup", "pro_monthly")}
              className="mt-7 w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-indigo-700"
            >
              Upgrade to Pro
            </button>
          </div>
        </div>

        <p className="mt-6 text-center text-xs text-slate-400">
          Secured by Stripe Checkout · Cancel anytime
          {!stripeEnabled && " · Configure STRIPE_SECRET_KEY in .env to enable live checkout"}
        </p>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 px-6 py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 text-xs text-slate-400 sm:flex-row">
          <span>© 2026 DeckLoom. Built for editable AI presentations.</span>
          <div className="flex items-center gap-5">
            <a href="#features" className="hover:text-slate-700">
              Features
            </a>
            <a href="#pricing" className="hover:text-slate-700">
              Pricing
            </a>
            <button
              type="button"
              onClick={() => onOpenAuth("signin")}
              className="hover:text-slate-700"
            >
              Sign in
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
};
