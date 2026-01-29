import React, { useEffect, useMemo, useRef, useState } from "react";
import ResultViewer from "./ResultViewer";

export default function RunOutput({ out }) {
  // === Normalisation des sources de logs (LOGIQUE INCHANGÉE) ===
  const primaryLogs = useMemo(() => {
    const s = (out?.stdout ?? "");
    if (typeof s === "string" && s.length) return s;
    const l = (out?.logs ?? "");
    return typeof l === "string" ? l : "";
  }, [out?.stdout, out?.logs]);

  const stderr = String(out?.stderr || "");

  const hasStdout = primaryLogs.trim().length > 0;
  const hasStderr = stderr.trim().length > 0;

  const hasResult = out?.result !== undefined && out?.result !== null;
  const hasError = Boolean(out?.error) || hasStderr;
  const isCancelled = out?.status === "cancelled";

  const renderResult = () => {
    if (!hasResult) return "";
    try {
      return typeof out.result === "string"
        ? out.result
        : JSON.stringify(out.result, null, 2);
    } catch {
      return String(out.result);
    }
  };

  const renderError = () => String(out?.error || stderr || "");

  // === Sticky scroll pour le panneau "logs" (LOGIQUE INCHANGÉE) ===
  const logsRef = useRef(null);
  const [stickToBottom, setStickToBottom] = useState(true);

  useEffect(() => {
    const el = logsRef.current;
    if (!el) return;

    const onScroll = () => {
      const threshold = 8;
      const atBottom =
        el.scrollHeight - el.scrollTop - el.clientHeight <= threshold;
      setStickToBottom(atBottom);
    };

    el.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    return () => el.removeEventListener("scroll", onScroll);
  }, []);

  const logsLength = primaryLogs.length;
  useEffect(() => {
    if (!stickToBottom) return;
    const el = logsRef.current;
    if (!el) return;
    requestAnimationFrame(() => {
      el.scrollTop = el.scrollHeight;
    });
  }, [logsLength, stickToBottom]);

  // === RENDER (DESIGN UPDATED) ===
  return (
    <div className="mt-8 grid md:grid-cols-2 gap-6 font-sans">
      
      {/* === LOGS CARD (Style: Terminal Dark / Hacker) === */}
      <div className="group relative flex flex-col overflow-hidden rounded-[2rem] border border-slate-800 bg-slate-950 shadow-2xl transition-all duration-300 hover:shadow-slate-900/20 hover:border-slate-700">
        
        {/* Decorative Glow (Top) */}
        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-1/2 h-px bg-gradient-to-r from-transparent via-sky-500/50 to-transparent opacity-50" />

        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 bg-slate-950 px-6 py-4 z-10">
          <div className="flex items-center gap-3">
            {/* Fake Mac Buttons */}
            <div className="flex gap-1.5">
              <div className="w-2.5 h-2.5 rounded-full bg-slate-700" />
              <div className="w-2.5 h-2.5 rounded-full bg-slate-700" />
              <div className="w-2.5 h-2.5 rounded-full bg-slate-700" />
            </div>
            <h4 className="font-mono text-xs font-bold text-slate-400 uppercase tracking-widest ml-2">
              Console Output
            </h4>
          </div>

          <div className="flex items-center gap-2">
            {out?.streaming && (
              <div className="flex items-center gap-2 px-2 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/20">
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                </span>
                <span className="text-[10px] font-bold text-emerald-400 uppercase tracking-wider">Live</span>
              </div>
            )}

            {isCancelled && !out?.streaming && (
              <div className="flex items-center gap-2 px-2 py-1 rounded-full bg-amber-500/10 border border-amber-500/20">
                <svg className="w-3 h-3 text-amber-500" fill="currentColor" viewBox="0 0 16 16">
                  <rect width="10" height="10" x="3" y="3" rx="1" />
                </svg>
                <span className="text-[10px] font-bold text-amber-400 uppercase tracking-wider">Stopped</span>
              </div>
            )}
            
            {!stickToBottom && (
              <span
                className="text-[10px] px-2 py-1 rounded-full bg-slate-800 text-slate-400 border border-slate-700 animate-in fade-in zoom-in duration-300"
                title="Scroll disabled"
              >
                Scroll locked
              </span>
            )}
          </div>
        </div>

        {/* Log Content Area - Solid BG for Firefox Performance */}
        <div className="relative flex-1 bg-slate-950 min-h-[300px] flex flex-col">
          {hasStdout && (
            <pre
              ref={logsRef}
              className="flex-1 p-6 text-xs font-mono leading-relaxed overflow-auto max-h-[400px] whitespace-pre-wrap text-slate-300 scrollbar-thin scrollbar-track-transparent scrollbar-thumb-slate-700 hover:scrollbar-thumb-slate-600"
              style={{ contain: "content" }} // Optimization rendering
            >
              {primaryLogs}
              {/* Cursor animation only when streaming */}
              {out?.streaming && (
                 <span className="inline-block w-2 h-4 align-middle bg-slate-500 animate-pulse ml-1" />
              )}
            </pre>
          )}

          {hasStderr && (
            <div className={`p-6 border-t border-red-900/30 bg-red-950/10 ${hasStdout ? "" : "flex-1"}`}>
                <div className="text-[10px] font-bold text-red-500 uppercase tracking-widest mb-2">Stderr / Error</div>
                <pre className="text-xs font-mono text-red-400 whitespace-pre-wrap overflow-auto max-h-[150px] scrollbar-thin scrollbar-thumb-red-900/50">
                    {stderr}
                </pre>
            </div>
          )}

          {!hasStdout && !hasStderr && (
            <div className="flex-1 flex flex-col items-center justify-center text-slate-700 p-6 select-none">
               <div className="mb-2 opacity-50 text-4xl">⌨️</div>
               <div className="text-xs font-medium uppercase tracking-widest">Awaiting Logs...</div>
            </div>
          )}
        </div>
      </div>

      {/* === RESULT CARD (Style: Clean / Bento White) === */}
      <div className="group relative flex flex-col overflow-hidden rounded-[2rem] border border-slate-200 bg-white shadow-xl transition-all duration-500 hover:shadow-2xl hover:shadow-slate-200/50 hover:border-slate-300">
        
        {/* Background Pattern */}
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#8080800a_1px,transparent_1px),linear-gradient(to_bottom,#8080800a_1px,transparent_1px)] bg-[size:24px_24px] pointer-events-none" />

        <div className="flex items-center justify-between border-b border-slate-100 bg-white/80 backdrop-blur-sm px-6 py-4 z-10">
          <h4 className="font-bold text-sm text-black flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-black"></span>
            Execution Result
          </h4>
          {hasResult && (
              <span className="text-[10px] font-mono text-slate-400 bg-slate-50 px-2 py-0.5 rounded border border-slate-100">
                JSON / PREVIEW
              </span>
          )}
        </div>

        <div className="relative flex-1 p-6 flex flex-col min-h-[300px]">
          {hasResult ? (
            <div className="relative z-10 w-full h-full rounded-xl border border-slate-100 bg-slate-50/50 overflow-hidden">
              <ResultViewer
                value={out.result}
                mime={out?.result_mime || out?.content_type}
                height="100%"
                className="h-full w-full"
              />
            </div>
          ) : !hasError ? (
             <div className="flex-1 flex flex-col items-center justify-center text-slate-300 select-none">
                <div className="w-16 h-16 rounded-2xl bg-slate-50 border border-slate-100 flex items-center justify-center mb-4 shadow-sm transform group-hover:scale-110 transition-transform duration-500">
                   <span className="text-2xl">⚡️</span>
                </div>
                <p className="text-sm font-medium">Ready to execute</p>
             </div>
          ) : null}

          {/* Error Overlay / Section */}
          {hasError && (
            <div className={`mt-4 rounded-xl border border-red-100 bg-red-50 p-4 animate-in slide-in-from-bottom-2 duration-300`}>
              <div className="flex items-center gap-2 text-red-600 mb-2">
                 <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" /></svg>
                 <span className="text-xs font-bold uppercase">Execution Error</span>
              </div>
              <pre className="text-xs text-red-600 whitespace-pre-wrap font-mono overflow-auto max-h-32">
                {renderError()}
              </pre>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}