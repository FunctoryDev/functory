// src/pages/other/ChangelogPage.jsx
import React, { useMemo } from "react";
import { Link, useParams, useLocation } from "react-router-dom";
import { Page } from "@/App";
import { UPDATES } from "@/content/changelog";
import { SEO, DEFAULT_SEO, makeCanonical, computeRobotsFromPath } from "@/lib/seo";

/* -----------------------------------------------------------------------
   1. VISUAL PRIMITIVES & DESIGN TOKENS
   -----------------------------------------------------------------------
*/

const UI = {
  // Cinematic "Dot Matrix" Background
  Background: () => (
    <div className="fixed inset-0 z-0 pointer-events-none" aria-hidden="true">
      <div className="absolute inset-0 bg-[#fafafa]" />
      <div className="absolute inset-0 bg-[radial-gradient(#e5e5e5_1px,transparent_1px)] [background-size:20px_20px] [mask-image:radial-gradient(ellipse_at_center,black_50%,transparent_100%)] opacity-70" />
    </div>
  ),

  // Tech-style Badge
  Badge: ({ children, className = "" }) => (
    <span className={`inline-flex items-center justify-center px-2.5 py-1 text-[10px] font-mono font-bold uppercase tracking-widest rounded-md bg-neutral-100 text-neutral-600 border border-neutral-200 select-none ${className}`}>
      {children}
    </span>
  ),

  // Back Button
  BackLink: () => (
    <Link
      to="/changelog"
      className="group inline-flex items-center gap-3 text-sm font-semibold text-neutral-500 hover:text-black transition-all duration-300"
    >
      <span className="flex items-center justify-center w-8 h-8 rounded-full border border-neutral-200 bg-white group-hover:border-black group-hover:bg-black group-hover:text-white transition-all">
        ←
      </span>
      <span>Back to Timeline</span>
    </Link>
  ),
};

/* -----------------------------------------------------------------------
   2. DATA & SEO HELPERS
   -----------------------------------------------------------------------
*/

function hasDetails(entry) {
  return typeof entry?.details === "string" && entry.details.trim().length > 0;
}

function splitYMD(dateStr) {
  const [y, m, d] = String(dateStr).split("-");
  return { year: y, month: m, day: d };
}

function pathForEntry(entry) {
  const { year, month, day } = splitYMD(entry.date);
  return `/changelog/${year}/${month}/${day}`;
}

function entryDescription(entry, fallback = DEFAULT_SEO.description) {
  const stripMd = (s) => {
    return String(s || "")
      .replace(/```[\s\S]*?```/g, "")
      .replace(/^\s*#{1,6}\s+.*$/gm, "")
      .replace(/`([^`]+)`/g, "$1")
      .replace(/\*\*(.+?)\*\*/g, "$1")
      .replace(/\*(.+?)\*/g, "$1") // Strip single stars too
      .replace(/[_*~>#-]/g, "")
      .replace(/\s{2,}/g, " ")
      .trim();
  };

  if (hasDetails(entry)) return stripMd(entry.details).slice(0, 200);
  if (Array.isArray(entry.bullets) && entry.bullets.length)
    return stripMd(entry.bullets.join(" • ")).slice(0, 200);
  return fallback;
}

/* -----------------------------------------------------------------------
   3. "BADASS" MARKDOWN RENDERER
   -----------------------------------------------------------------------
*/

function mdToHtml(md, { isSingle = false } = {}) {
  if (!md || typeof md !== "string") return "";

  const escapeHtml = (s) =>
    s
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");

  let inFence = false;
  let listOpen = false;
  const out = [];
  const push = (html) => out.push(html);

  const closeList = () => {
    if (listOpen) {
      push("</ul>");
      listOpen = false;
    }
  };

  const lines = md.replace(/\r\n/g, "\n").split("\n");

  for (let raw of lines) {
    const line = raw;

    // Code Blocks (Mac window style)
    if (/^```/.test(line.trim())) {
      if (!inFence) {
        closeList();
        inFence = true;
        push(
          `<div class="my-8 overflow-hidden rounded-xl bg-[#111] shadow-2xl ring-1 ring-black/5">
             <div class="flex items-center gap-2 border-b border-white/10 bg-white/5 px-4 py-3">
               <div class="flex gap-1.5">
                 <span class="h-2.5 w-2.5 rounded-full bg-[#ff5f56]"></span>
                 <span class="h-2.5 w-2.5 rounded-full bg-[#ffbd2e]"></span>
                 <span class="h-2.5 w-2.5 rounded-full bg-[#27c93f]"></span>
               </div>
             </div>
             <pre class="overflow-x-auto p-5 text-[13px] md:text-[14px] leading-7 font-mono text-neutral-300"><code>`
        );
      } else {
        inFence = false;
        push(`</code></pre></div>`);
      }
      continue;
    }
    if (inFence) {
      push(escapeHtml(line) + "\n");
      continue;
    }

    // Headings
    if (/^\s*####\s+/.test(line)) {
      closeList();
      push(
        `<h4 class="mt-10 mb-3 text-sm font-bold uppercase tracking-widest text-neutral-500">${inlineMd(
          line.replace(/^\s*####\s+/, "")
        )}</h4>`
      );
      continue;
    }
    if (/^\s*###\s+/.test(line)) {
      closeList();
      push(
        `<h3 class="mt-12 mb-5 text-2xl font-bold text-black tracking-tight">${inlineMd(
          line.replace(/^\s*###\s+/, "")
        )}</h3>`
      );
      continue;
    }
    if (/^\s*##\s+/.test(line)) {
      closeList();
      push(
        `<h2 class="mt-16 mb-8 text-3xl md:text-4xl font-extrabold text-black tracking-tighter border-b border-neutral-200 pb-4">${inlineMd(
          line.replace(/^\s*##\s+/, "")
        )}</h2>`
      );
      continue;
    }

    // Lists
    if (/^\s*[-*]\s+/.test(line)) {
      if (!listOpen) {
        listOpen = true;
        push(`<ul class="space-y-4 mb-8 ml-2">`);
      }
      push(
        `<li class="relative pl-8 text-[17px] leading-8 text-neutral-700">
           <span class="absolute left-0 top-[0.8rem] h-1.5 w-1.5 rounded-full ring-1 ring-neutral-300 ring-offset-2 bg-neutral-900"></span>
           ${inlineMd(line.replace(/^\s*[-*]\s+/, ""))}
         </li>`
      );
      continue;
    } else {
      closeList();
    }

    // Blockquotes
    if (/^\s*>\s+/.test(line)) {
      push(
        `<blockquote class="my-8 pl-6 border-l-[3px] border-black text-xl italic text-neutral-800 leading-relaxed bg-neutral-50 py-4 rounded-r-xl">
           ${inlineMd(line.replace(/^\s*>\s+/, ""))}
         </blockquote>`
      );
      continue;
    }

    // Paragraphs
    if (/^\s*$/.test(line)) {
      push(`<div class="h-6"></div>`);
      continue;
    }
    push(
      `<p class="mb-6 text-[17px] md:text-[18px] text-neutral-700 leading-8 text-justify-w-balance">${inlineMd(
        line
      )}</p>`
    );
  }
  closeList();
  return out.join("\n");

  function inlineMd(txt) {
    let t = txt.replace(
      /`([^`]+)`/g,
      (_m, g1) =>
        `<code class="rounded bg-neutral-100 px-1.5 py-0.5 font-mono text-[0.9em] font-bold text-black ring-1 ring-neutral-200">${escapeHtml(
          g1
        )}</code>`
    );
    // Double stars **bold**
    t = t.replace(
      /\*\*(.+?)\*\*/g,
      "<strong class='font-bold text-black'>$1</strong>"
    );
    // Single stars *bold* (Requested feature)
    t = t.replace(
      /\*([^*]+)\*/g,
      "<strong class='font-bold text-black'>$1</strong>"
    );
    return t;
  }
}

/* -----------------------------------------------------------------------
   4. EPIC CARD COMPONENT (LISTING)
   -----------------------------------------------------------------------
*/

function EpicUpdateCard({ entry }) {
  const { year, month, day } = splitYMD(entry.date);
  const isLinkable = hasDetails(entry);
  const linkPath = pathForEntry(entry);

  return (
    <div className="relative grid grid-cols-1 md:grid-cols-[140px_1fr] gap-8 md:gap-16 group animate-in fade-in slide-in-from-bottom-8 duration-700 fill-mode-backwards">
      
      {/* 1. Sticky Date Column */}
      <div className="md:sticky md:top-32 h-fit flex flex-row md:flex-col items-center md:items-start gap-4 md:gap-1 z-10 pointer-events-none">
        <div className="flex flex-col text-right md:text-left">
          <span className="text-5xl md:text-6xl font-black tracking-tighter text-neutral-300 group-hover:text-black transition-colors duration-500">
            {day}
          </span>
          <span className="text-xs font-mono font-bold uppercase tracking-widest text-neutral-400">
            {year}.{month}
          </span>
        </div>
        <div className="h-px flex-grow bg-neutral-200 md:hidden" />
      </div>

      {/* 2. Content Card */}
      <article className="relative bg-white rounded-3xl p-6 md:p-10 shadow-[0_0_0_1px_rgba(0,0,0,0.04),0_2px_8px_rgba(0,0,0,0.04)] hover:shadow-[0_0_0_1px_rgba(0,0,0,0.1),0_20px_40px_-12px_rgba(0,0,0,0.1)] hover:-translate-y-1 transition-all duration-500 ease-out z-20">
        
        {/* SEO LINK OVERLAY */}
        {isLinkable && (
          <Link
            to={linkPath}
            className="absolute inset-0 z-0 focus:outline-none"
            aria-label={`Read full details about ${entry.title}`}
          />
        )}

        {/* Card Header */}
        <div className="relative z-10 flex flex-col gap-5 mb-8 pointer-events-none">
          <div className="flex flex-wrap gap-2">
            {entry.tags?.map((t, i) => (
              <UI.Badge key={i}>{t}</UI.Badge>
            ))}
          </div>
          
          <h2 className="text-3xl md:text-4xl font-bold tracking-tighter text-neutral-900 group-hover:text-black transition-colors">
            {isLinkable ? (
              <Link 
                to={linkPath} 
                className="pointer-events-auto text-inherit no-underline hover:text-inherit focus:text-inherit active:text-inherit"
                style={{ textDecoration: 'none', color: 'inherit' }}
              >
                {entry.title}
              </Link>
            ) : (
              entry.title
            )}
          </h2>
        </div>

        {/* Content Preview */}
        <div className="relative z-10 space-y-6 pointer-events-none">
          {entry.bullets?.length > 0 && (
            <ul className="space-y-3">
              {entry.bullets.map((b, i) => (
                <li
                  key={i}
                  className="flex items-start text-[15px] md:text-[16px] leading-7 text-neutral-600"
                >
                  <span className="mr-3 mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-neutral-300 group-hover:bg-neutral-800 transition-colors" />
                  <span
                    dangerouslySetInnerHTML={{
                      __html: b.replace(/\*(.*?)\*/g, "<strong>$1</strong>"), // Handle single stars here too
                    }}
                  />
                </li>
              ))}
            </ul>
          )}

          {/* Function Updates */}
          {entry.functions?.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-4">
              {entry.functions.map((f, i) => (
                <div
                  key={i}
                  className="bg-neutral-50 rounded-xl p-4 border border-neutral-100 group-hover:border-neutral-200 transition-colors"
                >
                  <div className="font-mono text-[10px] font-bold text-neutral-500 mb-2 uppercase tracking-wider">
                    fn: {f.name}
                  </div>
                  {f.changes?.map((c, j) => (
                    <div
                      key={j}
                      className="text-sm text-neutral-800 leading-snug"
                      dangerouslySetInnerHTML={{ __html: c }}
                    />
                  ))}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Action / Footer */}
        {isLinkable && (
          <div className="relative z-10 mt-8 pt-6 border-t border-neutral-100 flex justify-end pointer-events-none">
            <span className="inline-flex items-center gap-2 text-sm font-bold text-neutral-900 group-hover:gap-3 transition-all">
              Read full briefing <span aria-hidden>→</span>
            </span>
          </div>
        )}
      </article>
    </div>
  );
}

/* -----------------------------------------------------------------------
   5. PAGE: MAIN LISTING (INDEX) - UNCHANGED
   -----------------------------------------------------------------------
*/

export default function ChangelogPage() {
  const location = useLocation();
  const w = typeof window !== "undefined" ? window : null;
  const canonical = makeCanonical(
    w ? w.location.origin : "[https://functory.dev](https://functory.dev)",
    location.pathname,
    location.search
  );
  const robots = computeRobotsFromPath(location.pathname);

  return (
    <>
      <SEO
        title="Changelog — Functory"
        description="A running log of improvements, fixes, and function updates across Functory."
        canonical={canonical}
        robots={robots}
        openGraph={{
          type: "website",
          url: canonical,
          title: "Changelog — Functory",
          description: "All recent updates.",
        }}
      />

      <Page title="Changelog" hideHeader>
        <div className="relative w-full bg-[#fcfcfc] text-neutral-900">
          <UI.Background />

          <div className="relative z-10 w-full max-w-[1400px] mx-auto px-4 sm:px-6 md:px-12 py-16 md:py-24">
            
            {/* HERO SECTION */}
            <header className="mb-24 md:mb-32 max-w-5xl">
              <h1 className="text-6xl md:text-8xl lg:text-[10rem] font-black tracking-tighter text-black mb-8 leading-[0.85] select-none">
                Change<br className="hidden md:block" />log<span className="text-neutral-200">.</span>
              </h1>
              <p className="text-xl md:text-2xl text-neutral-500 font-medium max-w-2xl leading-relaxed">
                Evolution is constant. A definitive record of new capabilities, system refinements, and squashed bugs.
              </p>
            </header>

            {/* TIMELINE SECTION */}
            <section className="relative flex flex-col gap-20 md:gap-32 w-full max-w-6xl">
              <div className="absolute left-[70px] top-0 bottom-0 w-px bg-gradient-to-b from-transparent via-neutral-200 to-transparent hidden md:block" />
              {UPDATES.map((u, idx) => (
                <EpicUpdateCard entry={u} key={idx} />
              ))}
            </section>

            {/* FOOTER (comme avant) */}
            <footer className="mt-24 pt-12 border-t border-neutral-200">
              <p className="text-xs md:text-sm text-neutral-600 text-center">
                Want something shipped next? Ping me and I’ll try to slot it in.
              </p>
            </footer>
          </div>
        </div>
      </Page>
    </>
  );
}

/* -----------------------------------------------------------------------
   6. PAGE: SINGLE ENTRY DETAIL (FULL WIDTH & TOP META)
   -----------------------------------------------------------------------
*/

export function ChangelogEntryPage() {
  const { year, month, day } = useParams();
  const location = useLocation();
  const w = typeof window !== "undefined" ? window : null;
  const origin = w ? w.location.origin : "[https://functory.dev](https://functory.dev)";

  const entry = useMemo(() => {
    const target = `${year}-${month}-${day}`;
    return UPDATES.find((u) => String(u.date) === target);
  }, [year, month, day]);

  if (!entry) {
    return (
      <Page title="Not Found" hideHeader>
        <div className="min-h-screen flex flex-col items-center justify-center bg-white">
          <h1 className="text-4xl font-bold mb-4">404</h1>
          <p className="text-neutral-500 mb-6">Coordinate not found.</p>
          <UI.BackLink />
        </div>
      </Page>
    );
  }

  const desc = entryDescription(entry);
  const canon = makeCanonical(origin, location.pathname, location.search);

  return (
    <>
      <SEO
        title={`${entry.title} — Changelog`}
        description={desc}
        canonical={canon}
        openGraph={{
          type: "article",
          title: entry.title,
          description: desc,
          url: canon,
        }}
      />

      <Page title={entry.title} hideHeader>
        <div className="relative min-h-screen w-full bg-white text-neutral-900">
          <UI.Background />

          {/* MAIN CONTAINER: Full Width Layout */}
          <div className="relative z-10 w-full max-w-[1400px] mx-auto px-4 sm:px-6 md:px-12 py-12 md:py-20">
            
            {/* 1. TOP HEADER SECTION (META INFO) */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-6 mb-12 border-b border-neutral-200 pb-8 animate-in fade-in slide-in-from-top-4 duration-700">
              {/* Left: Back Link */}
              <div>
                <UI.BackLink />
              </div>

              {/* Right: Meta Data (Date & Tags) */}
              <div className="flex flex-col md:flex-row gap-4 md:gap-8 md:items-center">
                 <div className="flex items-center gap-3">
                    <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-neutral-400">Deployed On</span>
                    <span className="font-mono text-sm font-bold text-black bg-neutral-100 px-2 py-1 rounded">{entry.date}</span>
                 </div>
                 {entry.tags?.length > 0 && (
                    <div className="flex items-center gap-2">
                       <span className="hidden md:inline font-mono text-[10px] font-bold uppercase tracking-widest text-neutral-400">Tags</span>
                       <div className="flex flex-wrap gap-2">
                         {entry.tags.map((t, i) => (
                           <UI.Badge key={i} className="bg-white border-neutral-300">{t}</UI.Badge>
                         ))}
                       </div>
                    </div>
                 )}
              </div>
            </div>

            {/* 2. ARTICLE CONTENT */}
            <article className="min-w-0 animate-in fade-in slide-in-from-bottom-8 duration-1000">
              
              {/* Massive Title */}
              <h1 className="text-5xl md:text-7xl lg:text-8xl font-black tracking-tighter text-black leading-[1] mb-16 md:mb-24 max-w-5xl">
                {entry.title}
              </h1>

              {/* The "Paper" Body - Full length, centered reading width */}
              <div className="max-w-4xl mx-auto">
                {hasDetails(entry) ? (
                  <div
                    dangerouslySetInnerHTML={{
                      __html: mdToHtml(entry.details, { isSingle: true }),
                    }}
                  />
                ) : (
                  /* Fallback if no markdown */
                  <div className="space-y-12">
                    {entry.bullets?.length && (
                      <section>
                        <h3 className="text-2xl font-bold mb-6 tracking-tight">Overview</h3>
                        <ul className="space-y-4">
                          {entry.bullets.map((b, i) => (
                            <li
                              key={i}
                              className="flex items-start text-lg text-neutral-700 leading-8"
                            >
                              <span className="mr-4 mt-3 h-2 w-2 rounded-full bg-black shrink-0" />
                              <span dangerouslySetInnerHTML={{ __html: b.replace(/\*(.*?)\*/g, "<strong>$1</strong>") }} />
                            </li>
                          ))}
                        </ul>
                      </section>
                    )}
                    {entry.functions?.length && (
                      <section>
                        <h3 className="text-2xl font-bold mb-6 tracking-tight">
                          Technical Manifest
                        </h3>
                        <div className="grid gap-6">
                          {entry.functions.map((f, i) => (
                            <div
                              key={i}
                              className="bg-neutral-50 p-6 rounded-2xl border border-neutral-100"
                            >
                              <div className="font-mono font-bold text-sm mb-2 text-neutral-900">
                                {f.name}
                              </div>
                              <ul className="space-y-2">
                                {f.changes.map((c, j) => (
                                  <li
                                    key={j}
                                    dangerouslySetInnerHTML={{ __html: c }}
                                    className="text-neutral-700"
                                  />
                                ))}
                              </ul>
                            </div>
                          ))}
                        </div>
                      </section>
                    )}
                  </div>
                )}
              </div>

              {/* Footer */}
              <div className="mt-24 pt-12 border-t border-neutral-200">
                <UI.BackLink />
              </div>

            </article>
          </div>
        </div>
      </Page>
    </>
  );
}