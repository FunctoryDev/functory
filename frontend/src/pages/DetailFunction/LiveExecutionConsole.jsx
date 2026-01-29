// src/pages/DetailFunction/LiveExecutionConsole.jsx
// Optimized for Safari performance - removed Framer Motion animations
import React, { useState, useEffect, useRef, useLayoutEffect } from "react";
import { createPortal } from "react-dom";
import {
  Terminal,
  FileJson,
  Loader2,
  Activity,
  Copy,
  Maximize2,
  Minimize2,
  ChevronUp,
  X,
  ArrowDown,
  Square,
  AlertTriangle
} from "lucide-react";
import { cls } from "@/App";
import ResultViewer from "../editor/ResultViewer";

/**
 * Console d'exécution "Seamless" & "Cinéma"
 * Optimized for Safari - CSS transitions only
 */
export default function LiveExecutionConsole({ runRes, liveLogs, running, onClose, onStop, stopping }) {
  const [activeTab, setActiveTab] = useState("logs");
  const [viewMode, setViewMode] = useState("normal"); // 'normal' | 'fullscreen' | 'minimized'
  const [autoScroll, setAutoScroll] = useState(true);

  const logsRef = useRef(null);
  const lastScrollTopRef = useRef(0);
  const isAutoScrollingRef = useRef(false);

  // Auto-switch vers Output quand c'est fini
  useEffect(() => {
    if (runRes?.status === "completed" && !running) {
        const t = setTimeout(() => setActiveTab("output"), 800);
        return () => clearTimeout(t);
    } else if (running) {
        setActiveTab("logs");
        if (viewMode === "minimized") setViewMode("normal");
    }
  }, [runRes?.status, running, viewMode]);

  // Gestion du Scroll "Sticky"
  useLayoutEffect(() => {
    const el = logsRef.current;
    if (!el || activeTab !== "logs" || viewMode === "minimized") return;

    if (autoScroll) {
      isAutoScrollingRef.current = true;
      el.style.scrollBehavior = "auto";
      el.scrollTop = el.scrollHeight;
      lastScrollTopRef.current = el.scrollTop;
      requestAnimationFrame(() => {
        isAutoScrollingRef.current = false;
        el.style.scrollBehavior = "";
      });
    } else {
      const maxScrollTop = el.scrollHeight - el.clientHeight;
      const target = Math.min(lastScrollTopRef.current, maxScrollTop);
      if (!Number.isNaN(target)) {
        el.scrollTop = target;
      }
    }
  }, [liveLogs, activeTab, autoScroll, viewMode]);

  // Détection du scroll MANUEL
  const handleScroll = (e) => {
    if (isAutoScrollingRef.current) return;
    const el = e.target;
    lastScrollTopRef.current = el.scrollTop;
    if (autoScroll) setAutoScroll(false);
  };

  // Bloquer le scroll body en plein écran
  useEffect(() => {
    document.body.style.overflow = viewMode === "fullscreen" ? "hidden" : "";
    return () => { document.body.style.overflow = ""; };
  }, [viewMode]);

  const handleRed = (e) => { e?.stopPropagation(); onClose && onClose(); };
  const handleOrange = (e) => { e?.stopPropagation(); setViewMode("minimized"); };
  const handleGreen = (e) => { e?.stopPropagation(); setViewMode(prev => prev === "fullscreen" ? "normal" : "fullscreen"); };

  const forceScrollDown = () => {
      setAutoScroll(true);
      if(logsRef.current) {
          isAutoScrollingRef.current = true;
          logsRef.current.scrollTop = logsRef.current.scrollHeight;
          lastScrollTopRef.current = logsRef.current.scrollTop;
          requestAnimationFrame(() => {
             isAutoScrollingRef.current = false;
          });
      }
  };

  const copyResult = () => {
     const txt = runRes?.result_display ?? (typeof runRes?.result === 'string' ? runRes.result : JSON.stringify(runRes?.result, null, 2));
     if(txt) navigator.clipboard.writeText(txt);
  };

  const status = runRes?.status || (running ? "running" : "idle");
  const isError = status === "failed" || !!runRes?.error || !!runRes?.stderr;
  const isCancelled = status === "cancelled" || runRes?.cancel_reason;
  const isInsufficientBalance = runRes?.cancel_reason === "insufficient_balance";

  // Composant Fenêtre (sans animations)
  const WindowFrame = ({ isFullscreen }) => (
    <div
        className={cls(
            "flex flex-col overflow-hidden shadow-2xl shadow-black/50 bg-[#0F172A] text-white transition-all duration-300",
            isFullscreen
                ? "h-full w-full max-w-[90vw] max-h-[90vh] rounded-2xl border border-slate-600 ring-1 ring-white/10"
                : "h-[500px] min-h-[400px] rounded-[2rem] border border-slate-800 ring-4 ring-slate-100"
        )}
    >
        {/* === HEADER === */}
        <div
            className="flex items-center justify-between px-4 py-3 bg-slate-900/90 border-b border-white/5 shrink-0 select-none z-20"
            onDoubleClick={handleGreen}
        >
            {/* Traffic Lights */}
            <div className="flex items-center gap-2 w-24 group/lights">
                <button onClick={handleRed} className="w-3 h-3 rounded-full bg-[#FF5F56] flex items-center justify-center hover:brightness-90 transition-all shadow-sm active:scale-90">
                   <X size={8} className="opacity-0 group-hover/lights:opacity-100 text-black/60 font-bold" />
                </button>
                <button onClick={handleOrange} className="w-3 h-3 rounded-full bg-[#FFBD2E] flex items-center justify-center hover:brightness-90 transition-all shadow-sm active:scale-90">
                   <Minimize2 size={8} className="opacity-0 group-hover/lights:opacity-100 text-black/60 font-bold" />
                </button>
                <button onClick={handleGreen} className="w-3 h-3 rounded-full bg-[#27C93F] flex items-center justify-center hover:brightness-90 transition-all shadow-sm active:scale-90">
                   {isFullscreen
                     ? <Minimize2 size={8} className="opacity-0 group-hover/lights:opacity-100 text-black/60 font-bold" />
                     : <Maximize2 size={8} className="opacity-0 group-hover/lights:opacity-100 text-black/60 font-bold" />
                   }
                </button>
            </div>

            {/* Tabs - simple CSS transitions */}
            <div className="flex p-1 bg-slate-950/50 rounded-lg border border-white/5">
                <button
                    onClick={() => setActiveTab("logs")}
                    className={cls(
                        "relative px-4 py-1 text-[10px] font-bold uppercase tracking-wider rounded-md transition-all duration-200",
                        activeTab === "logs"
                            ? "text-white bg-slate-800 shadow-sm border border-white/10"
                            : "text-slate-500 hover:text-slate-300"
                    )}
                >
                    <span className="flex items-center gap-2"><Terminal size={12} /> Logs</span>
                </button>
                <button
                    onClick={() => setActiveTab("output")}
                    className={cls(
                        "relative px-4 py-1 text-[10px] font-bold uppercase tracking-wider rounded-md transition-all duration-200",
                        activeTab === "output"
                            ? "text-white bg-slate-800 shadow-sm border border-white/10"
                            : "text-slate-500 hover:text-slate-300"
                    )}
                >
                    <span className="flex items-center gap-2"><FileJson size={12} /> Output</span>
                </button>
            </div>

            {/* Status + Stop Button */}
            <div className="flex items-center gap-3 justify-end">
                {running && onStop && (
                    <button
                        onClick={(e) => { e.stopPropagation(); onStop(); }}
                        disabled={stopping}
                        className={cls(
                            "flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-bold uppercase tracking-wider transition-all",
                            stopping
                                ? "bg-slate-700 text-slate-400 cursor-not-allowed"
                                : "bg-red-600/20 text-red-400 hover:bg-red-600/30 hover:text-red-300 border border-red-500/30"
                        )}
                    >
                        <Square size={10} fill="currentColor" />
                        {stopping ? "Stopping..." : "Stop"}
                    </button>
                )}

                <div className="w-20 flex justify-end">
                    {running ? (
                        <div className="flex items-center gap-2 text-[10px] font-bold text-emerald-400 uppercase tracking-widest">
                            <Loader2 size={12} className="animate-spin" /> Live
                        </div>
                    ) : isCancelled ? (
                        <span className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-widest text-amber-400">
                            <AlertTriangle size={10} /> Stopped
                        </span>
                    ) : (
                        <span className={cls("text-[10px] font-bold uppercase tracking-widest opacity-60", isError ? "text-red-400" : "text-slate-400")}>
                            {status}
                        </span>
                    )}
                </div>
            </div>
        </div>

        {/* === INSUFFICIENT BALANCE ALERT === */}
        {isInsufficientBalance && (
            <div className="shrink-0 px-4 py-3 bg-amber-950/50 border-b border-amber-500/30 flex items-center gap-3">
                <div className="p-2 rounded-lg bg-amber-500/20">
                    <AlertTriangle size={16} className="text-amber-400" />
                </div>
                <div className="flex-1">
                    <div className="text-amber-200 font-bold text-sm">Run stopped - Insufficient balance</div>
                    <div className="text-amber-300/70 text-xs mt-0.5">
                        Your token balance became negative. Add more tokens to continue running functions.
                    </div>
                </div>
            </div>
        )}

        {/* === BODY === */}
        <div className="flex-1 relative bg-[#0F172A] min-h-0">

            {/* --- ONGLET LOGS --- */}
            <div className={cls("absolute inset-0 flex flex-col transition-opacity duration-200", activeTab === "logs" ? "z-10 opacity-100" : "z-0 opacity-0 pointer-events-none")}>
                <div
                    className="flex-1 overflow-auto p-6 custom-scrollbar font-mono text-xs leading-relaxed"
                    ref={logsRef}
                    onScroll={handleScroll}
                >
                    <pre className="whitespace-pre-wrap break-all text-slate-300 selection:bg-emerald-500/30 selection:text-emerald-100 pb-10">
                        {liveLogs || <span className="text-slate-600 italic">// Initializing environment...</span>}

                        {/* Cursor clignotant simple CSS */}
                        {running && (
                            <span className="inline-block w-2.5 h-4 align-middle bg-slate-400 ml-1 animate-pulse" />
                        )}
                    </pre>

                    {!running && liveLogs && (
                        <div className="mt-4 border-t border-slate-800 pt-2 text-slate-600 italic text-[10px] text-center mb-4">
                            End of logs
                        </div>
                    )}
                </div>

                {/* Bouton Resume Scroll */}
                <div
                    className={cls(
                        "absolute bottom-6 left-1/2 -translate-x-1/2 z-20 transition-opacity duration-150",
                        autoScroll ? "opacity-0 pointer-events-none" : "opacity-100"
                    )}
                >
                    <button
                        onClick={forceScrollDown}
                        className="bg-slate-800/90 text-white text-[10px] px-4 py-2 rounded-full shadow-xl border border-slate-600 hover:bg-slate-700 flex items-center gap-2 cursor-pointer active:scale-95"
                    >
                        <ArrowDown size={12} className="animate-bounce" /> Resume Auto-scroll
                    </button>
                </div>
            </div>

            {/* --- ONGLET OUTPUT --- */}
            <div className={cls("absolute inset-0 flex flex-col bg-[#0B1120] transition-opacity duration-200", activeTab === "output" ? "z-10 opacity-100" : "z-0 opacity-0 pointer-events-none")}>
                {runRes ? (
                    <>
                        <div className="flex-1 overflow-hidden relative">
                            <ResultViewer
                                value={runRes.result ?? runRes.result_display}
                                mime={runRes.result_mime}
                                theme="dark"
                                height="100%"
                            />
                            <div className="absolute top-4 right-4 flex gap-2 z-20">
                                <button onClick={copyResult} className="p-2 bg-slate-800/50 hover:bg-slate-700 text-slate-400 hover:text-white rounded-lg border border-white/5 hover:border-white/10 transition-all">
                                    <Copy size={14} />
                                </button>
                            </div>
                        </div>
                        {(runRes.error || runRes.stderr) && (
                            <div className="shrink-0 max-h-[30%] bg-red-950/20 border-t border-red-500/20 overflow-auto p-4">
                                <div className="flex items-center gap-2 text-red-400 font-bold text-[10px] uppercase tracking-wider mb-2">
                                    <Activity size={12} /> Standard Error
                                </div>
                                <pre className="text-red-200/80 font-mono text-[11px] whitespace-pre-wrap">
                                    {runRes.error || runRes.stderr}
                                </pre>
                            </div>
                        )}
                    </>
                ) : (
                    <div className="flex flex-col items-center justify-center h-full text-slate-600 gap-4">
                        <div className="p-4 rounded-full bg-slate-900 border border-slate-800 shadow-inner">
                            <FileJson size={24} className="opacity-50" />
                        </div>
                        <span className="text-sm font-medium">No output generated yet.</span>
                    </div>
                )}
            </div>
        </div>
    </div>
  );

  // MODE MINIMISÉ (Widget Portal)
  if (viewMode === "minimized") {
    return createPortal(
      <div
          className="fixed bottom-6 right-6 z-[9999] cursor-pointer"
          onClick={() => setViewMode("normal")}
      >
          <div className={cls(
              "flex items-center gap-4 pl-4 pr-6 py-3 rounded-full shadow-2xl border transition-all duration-200 hover:scale-105",
              isError ? "bg-red-950 border-red-800 text-red-100" :
              running ? "bg-slate-900 border-emerald-500/50 text-white" :
              "bg-slate-900 border-slate-700 text-slate-300"
          )}>
              <div className="relative flex h-3 w-3">
                {running && <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>}
                <span className={cls("relative inline-flex rounded-full h-3 w-3",
                  running ? "bg-emerald-500" : isError ? "bg-red-500" : "bg-emerald-500"
                )}></span>
              </div>
              <div className="flex flex-col">
                  <span className="text-xs font-bold uppercase tracking-wider">Console Output</span>
                  <span className="text-[10px] opacity-70 leading-none mt-0.5">{running ? "Executing..." : status}</span>
              </div>
              <ChevronUp size={18} className="opacity-50" />
          </div>
      </div>,
      document.body
    );
  }

  // MODE FULLSCREEN (Modal Portal)
  if (viewMode === "fullscreen") {
    return createPortal(
      <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 md:p-10">
         {/* Backdrop - no blur for performance */}
         <div
            onClick={() => setViewMode("normal")}
            className="absolute inset-0 bg-black/80 cursor-pointer"
         />

         <div className="relative z-10 w-full h-full flex items-center justify-center pointer-events-none">
             <div className="w-full h-full flex items-center justify-center pointer-events-auto">
                <WindowFrame isFullscreen={true} />
             </div>
         </div>
      </div>,
      document.body
    );
  }

  // MODE NORMAL (Inline)
  return (
    <div className="sticky top-24 z-10 w-full">
        <WindowFrame isFullscreen={false} />
    </div>
  );
}
