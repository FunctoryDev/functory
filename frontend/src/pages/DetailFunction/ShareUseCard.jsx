// src/pages/DetailFunction/ShareUseCard.jsx
// Optimized for Safari performance - CSS transitions only
import React from "react";
import { cls } from "@/App";
import ShareCard from "./ShareCard";
import UseCard from "./UseCard";
import ManifestCard from "./ManifestCard";
import { Share2, Terminal, FileJson, Sparkles } from "lucide-react";

const BASE_ORIGIN = "https://functory.dev";

function isUUID(str) {
  if (!str || typeof str !== "string") return false;
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(
    str.trim()
  );
}

/**
 * Wrapper Onglets "Share" / "Use" / "Manifest"
 * Optimized for Safari - CSS transitions only
 */
export default function ShareUseCard({
  slug,
  canonicalSlug = null,
  fnId = null,
  schema,
  inputs,
  functionName = null,
}) {
  const shareId = fnId || (isUUID(slug) ? slug : null) || canonicalSlug || slug || "";
  const sharePath = `/f/${encodeURIComponent(shareId)}`;
  const shareAbsolute = `${BASE_ORIGIN}${sharePath}`;
  const runRef = fnId || slug || "";

  const [tab, setTab] = React.useState("share");

  const tabs = [
    { id: "share", label: "Share", icon: Share2 },
    { id: "use", label: "Use API", icon: Terminal },
    { id: "manifest", label: "Manifest", icon: FileJson },
  ];

  const contextLabels = {
    share: "Public Links & QR",
    use: "Integration Snippets",
    manifest: "Raw Configuration"
  };

  return (
    <div className="w-full">
      {/* --- Header & Controls --- */}
      <div className="flex flex-col items-center justify-center mb-8 gap-4">

        {/* Segmented Control - CSS only */}
        <div className="p-1.5 bg-slate-100/80 rounded-full inline-flex relative border border-slate-200/50">
          {tabs.map((t) => {
            const isActive = tab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={cls(
                  "relative flex items-center gap-2 px-5 py-2 text-sm font-bold transition-all duration-200 rounded-full focus:outline-none select-none",
                  isActive
                    ? "text-white bg-slate-900 shadow-md shadow-slate-900/20"
                    : "text-slate-500 hover:text-slate-900"
                )}
              >
                <t.icon size={14} strokeWidth={2.5} className={isActive ? "opacity-100" : "opacity-70"} />
                {t.label}
              </button>
            );
          })}
        </div>

        {/* Context Tag */}
        <div className="hidden sm:block">
          <div className="text-[10px] font-bold uppercase tracking-widest text-slate-400 flex items-center gap-1.5">
            <Sparkles size={10} />
            {contextLabels[tab]}
          </div>
        </div>
      </div>

      {/* --- Content Area --- */}
      <div className="relative w-full">
        {tab === "share" && (
          <ShareCard
            shareAbsolute={shareAbsolute}
            shareId={shareId}
            functionName={functionName}
          />
        )}
        {tab === "use" && (
          <UseCard
            runRef={runRef}
            schema={schema}
            inputs={inputs}
          />
        )}
        {tab === "manifest" && (
          <ManifestCard
            slug={slug}
            fnId={fnId}
          />
        )}
      </div>
    </div>
  );
}
