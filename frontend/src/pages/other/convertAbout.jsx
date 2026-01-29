// src/pages/AboutPage.jsx
import React, { useEffect, useState } from "react";
import { Page, Button } from "@/App";

const SUPPORT_EMAIL = "hello@functory.dev";

function AlphaModal({ open, onClose }) {
  useEffect(() => {
    function onKey(e) {
      if (e.key === "Escape") onClose();
    }
    if (open) window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Contact"
    >
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
      />
      <div className="relative w-full max-w-sm rounded-2xl border border-transparent bg-white p-6 shadow-xl">
        <button
          onClick={onClose}
          aria-label="Close"
          className="absolute right-2 top-2 rounded-full px-2 text-xl leading-none text-neutral-500 hover:bg-neutral-100"
        >
          ×
        </button>
        <h3 className="mb-2 text-lg font-semibold">We’re still in alpha</h3>
        <p className="text-sm text-neutral-700">
          Everything is free to use for now. Want higher limits or to partner up?
          Drop me a line — I read every email.
        </p>
        <div className="mt-4 flex items-center gap-2">
          <a
            href={`mailto:${SUPPORT_EMAIL}?subject=Hello%20from%20the%20About%20page&body=Hey%20Adrien%2C%20I%27m%20interested%20in%20Functory!`}
            className="inline-flex items-center justify-center rounded-xl px-4 py-2 text-sm font-medium bg-black text-white hover:bg-neutral-800 shadow-sm"
          >
            Email me
          </a>
          <button
            onClick={onClose}
            className="inline-flex items-center justify-center rounded-xl px-3 py-2 text-sm font-medium bg-white text-neutral-700 shadow-sm hover:shadow-md border border-transparent"
          >
            Okay
          </button>
        </div>
      </div>
    </div>
  );
}

export default function AboutPage() {
  const [showAlpha, setShowAlpha] = useState(false);

  return (
    <Page title="About" hideHeader>
      <AlphaModal open={showAlpha} onClose={() => setShowAlpha(false)} />

      <div className="text-black space-y-10">
        {/* Hero */}
        <header className="space-y-3">
          <h1 className="text-3xl md:text-5xl font-semibold tracking-tight">
            About Functory — and me 👋
          </h1>
          <p className="max-w-2xl text-sm md:text-base text-neutral-600">
            I’m Adrien. I’m building Functory: a developer-first “function social network”
            where you can ship logic, keep your IP private, and earn when it runs.
          </p>
        </header>

        {/* About blocks — keep same 3-card layout & styles */}
        <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* What I'm building */}
          <div className="rounded-2xl p-6 md:p-8 flex flex-col gap-4 bg-white border border-transparent shadow-sm hover:shadow-md transition-shadow">
            <div className="space-y-2">
              <h2 className="text-xl font-medium">What I’m building</h2>
              <p className="text-sm text-neutral-600">
                Think “rent-your-code” meets reproducible compute.
              </p>
              <ul className="text-sm space-y-1">
                <li>• Paste or upload scripts — Python (and friends).</li>
                <li>• I containerize & run them in golden, reproducible envs.</li>
                <li>• Your code stays private; only execution is exposed.</li>
                <li>• Creators set pricing: token/sec margin + optional fixed fee.</li>
                <li>• Viral waitlist & referrals to spark discovery.</li>
              </ul>
            </div>
            <Button
              onClick={() => setShowAlpha(true)}
              className="mt-auto border border-transparent text-black bg-white shadow-sm hover:bg-black hover:text-white transition-colors"
            >
              Get early access
            </Button>
          </div>

          {/* Under the hood */}
          <div className="rounded-2xl p-6 md:p-8 flex flex-col gap-4 bg-white border border-transparent shadow-sm hover:shadow-md transition-shadow">
            <div className="space-y-2">
              <h2 className="text-xl font-medium">Under the hood</h2>
              <p className="text-sm text-neutral-600">Clean infra, boringly reliable.</p>
              <ul className="text-sm space-y-1">
                <li>• FastAPI backend, SQLAlchemy + Alembic (Postgres).</li>
                <li>• Ray for distributed compute; micromamba golden envs.</li>
                <li>• MinIO for objects, Traefik reverse proxy + Let’s Encrypt.</li>
                <li>• Docker multi-stage builds; OVH VPS; blue-green deploys.</li>
                <li>• React app with an in-browser editor & SSE logs.</li>
              </ul>
            </div>
            <Button
              onClick={() => setShowAlpha(true)}
              className="mt-auto border border-transparent text-black bg-white shadow-sm hover:bg-neutral-100 transition-all"
            >
              Ask me anything
            </Button>
          </div>

          {/* Who I am */}
          <div className="rounded-2xl p-6 md:p-8 flex flex-col gap-4 bg-white border border-transparent shadow-sm hover:shadow-md transition-shadow">
            <div className="space-y-2">
              <h2 className="text-xl font-medium">Who I am</h2>
              <p className="text-sm text-neutral-600">
                France-based builder (Lille). Coffee-powered. Design-obsessed.
              </p>
              <ul className="text-sm space-y-1">
                <li>• I walk ~12km/day and love clean, minimal UIs.</li>
                <li>• Big on reproducibility, privacy, and fair pricing.</li>
                <li>• Enjoy turning scrappy scripts into sharp products.</li>
                <li>• If you’re into compilers, infra, or AI tooling — hi!</li>
              </ul>
            </div>
            <Button
              onClick={() => setShowAlpha(true)}
              className="mt-auto border border-transparent text-black bg-white shadow-sm hover:bg-black hover:text-white transition-colors"
            >
              Say hi
            </Button>
          </div>
        </section>

        {/* Footnote */}
        <p className="text-xs md:text-sm text-neutral-600">
          PS: If you’re in Europe and hacking on devtools or infra, I’d love to swap notes.
        </p>
      </div>
    </Page>
  );
}
