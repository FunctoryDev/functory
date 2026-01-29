// src/components/SEOInspector.jsx
import React, { useEffect, useMemo, useState, useCallback } from "react";
import { collectSeoSnapshot } from "@/lib/seo";
import { Copy as IconCopy, Bug as IconBug, ExternalLink as IconExt } from "lucide-react";

function Row({ label, value }) {
  return (
    <div className="flex items-start gap-2 text-sm">
      <div className="w-28 shrink-0 text-slate-500">{label}</div>
      <div className="flex-1 break-words">{String(value || "")}</div>
    </div>
  );
}

function KVList({ obj }) {
  const entries = Object.entries(obj || {});
  if (!entries.length) return <div className="text-sm text-slate-500">—</div>;
  return (
    <div className="space-y-1 text-sm">
      {entries.map(([k, v]) => (
        <div key={k} className="flex items-start gap-2">
          <div className="w-40 shrink-0 text-slate-500">{k}</div>
          <div className="flex-1 break-words">{String(v || "")}</div>
        </div>
      ))}
    </div>
  );
}

export default function SEOInspector() {
  const [open, setOpen] = useState(false);
  const [snap, setSnap] = useState(() => {
    try { return window.__SEO_SNAPSHOT__ || collectSeoSnapshot(); } catch { return null; }
  });

  // Écoute les updates envoyées par <SEO/>
  useEffect(() => {
    const onSnap = (e) => setSnap(e.detail || collectSeoSnapshot());
    window.addEventListener("seo:snapshot", onSnap);
    return () => window.removeEventListener("seo:snapshot", onSnap);
  }, []);

  // Secours: mutation observer si des tags changent en dehors de <SEO/>
  useEffect(() => {
    const obs = new MutationObserver(() => {
      try { setSnap(collectSeoSnapshot()); } catch {}
    });
    obs.observe(document.head, { childList: true, subtree: true, attributes: true });
    return () => obs.disconnect();
  }, []);

  const copyJson = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(snap, null, 2));
    } catch {}
  }, [snap]);

  const canon = snap?.canonical || snap?.url || "";
  const tools = useMemo(() => ([
    { name: "Twitter Card Validator", href: "https://cards-dev.twitter.com/validator" },
    { name: "Facebook Sharing Debugger", href: `https://www.facebook.com/sharing/debug/?q=${encodeURIComponent(canon)}` },
    { name: "LinkedIn Post Inspector", href: `https://www.linkedin.com/post-inspector/inspect/${encodeURIComponent(canon)}` },
    { name: "opengraph.xyz", href: `https://www.opengraph.xyz/url/${encodeURIComponent(canon)}` },
  ]), [canon]);

  return (
    <>
      {/* Floating button */}
      <button
        type="button"
        onClick={() => setOpen(v => !v)}
        className="fixed z-[9999] bottom-4 right-40 rounded-full shadow-md border border-slate-200 bg-white hover:bg-slate-50 px-3 py-2 inline-flex items-center gap-2 text-sm"
        title="SEO Inspector"
      >
        <IconBug className="h-4 w-4" aria-hidden />
        <span>SEO</span>
      </button>

      {/* Panel */}
      {open && (
        <div className="fixed z-[10000] top-20 left-4 w-[min(90vw,720px)] max-h-[70vh] overflow-auto rounded-xl border border-slate-200 bg-white shadow-xl">
          <div className="p-3 border-b border-slate-200 flex items-center justify-between">
            <div className="font-medium">SEO Inspector</div>
            <div className="flex items-center gap-2">
              <button
                onClick={copyJson}
                className="text-xs inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-300 hover:bg-slate-50"
                title="Copy JSON"
              >
                <IconCopy className="h-3.5 w-3.5" /> Copy
              </button>
              <button
                onClick={() => setOpen(false)}
                className="text-xs px-2 py-1 rounded border border-slate-300 hover:bg-slate-50"
              >
                Close
              </button>
            </div>
          </div>

          <div className="p-4 space-y-4">
            <div className="space-y-2">
              <Row label="URL" value={snap?.url} />
              <Row label="Canonical" value={snap?.canonical} />
              <Row label="Robots" value={snap?.robots} />
              <Row label="Title" value={snap?.title} />
              <div className="text-xs text-slate-500">Updated: {snap?.updatedAt}</div>
            </div>

            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">Open Graph</div>
              <KVList obj={snap?.og} />
            </div>

            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">Twitter</div>
              <KVList obj={snap?.twitter} />
            </div>

            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">JSON-LD</div>
              {snap?.jsonLd?.length ? (
                <div className="space-y-2">
                  {snap.jsonLd.map((b, i) => (
                    <details key={i} className="rounded border border-slate-200">
                      <summary className="cursor-pointer px-3 py-1.5 text-sm text-slate-700">
                        {b.id || `block #${i+1}`} {b.parsed ? "(parsed)" : "(raw)"}
                      </summary>
                      <pre className="text-xs p-3 overflow-auto">
                        {b.parsed ? JSON.stringify(b.parsed, null, 2) : (b.raw || "")}
                      </pre>
                    </details>
                  ))}
                </div>
              ) : (
                <div className="text-sm text-slate-500">—</div>
              )}
            </div>

            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">Validators</div>
              <div className="flex flex-wrap gap-2">
                {tools.map(t => (
                  <a
                    key={t.name}
                    href={t.href}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded border border-slate-300 hover:bg-slate-50"
                  >
                    <IconExt className="h-3.5 w-3.5" /> {t.name}
                  </a>
                ))}
              </div>
              <p className="mt-2 text-[11px] text-slate-500">
                (Rappel: les crawlers des réseaux ne comptent généralement pas sur le JS client. Pour la preview réelle,
                utilise ces outils et/ou pré-rends tes balises côté serveur.)
              </p>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
