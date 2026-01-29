// src/pages/DetailFunction/RunOptionsControl.jsx
import React, { useState, useRef, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { SlidersHorizontal, Check, X, Zap, Coins } from "lucide-react";

import { cls } from "@/App";
import { usePriceDisplay } from "@/settings";
import { Field, NumberInputWithAddon } from "./PublicAtoms";

/**
 * RunOptionsControl
 * Contrôle flottant (Popover) pour définir les limites d'exécution (Tokens ou Fiat).
 * S'intègre au design "Bento / Epic Fluid".
 */
export default function RunOptionsControl({ runOptions, setRunOptions, className = "" }) {
  const { display } = usePriceDisplay();
  const displayCode = String(display || "").toUpperCase();

  const [open, setOpen] = useState(false);
  const popRef = useRef(null);

  // Détection du mode actif au chargement
  const [mode, setMode] = useState(
    Number(runOptions?.max_fiat) > 0 ? "fiat" : "tokens"
  );

  // États locaux pour les inputs
  const [capTokens, setCapTokens] = useState(
    Number.isFinite(Number(runOptions?.max_tokens)) ? Number(runOptions.max_tokens) : ""
  );
  const [capFiat, setCapFiat] = useState(
    Number.isFinite(Number(runOptions?.max_fiat)) ? Number(runOptions.max_fiat) : ""
  );

  // --- Gestion Fermeture (Click Outside / Escape) ---
  useEffect(() => {
    if (!open) return;
    const onDown = (e) => {
      if (!popRef.current) return;
      if (!popRef.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => { if (e.key === "Escape") setOpen(false); };
    
    window.addEventListener("mousedown", onDown);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("mousedown", onDown);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  // --- Actions ---

  const applyCap = useCallback(() => {
    if (mode === "tokens") {
      const v = Number(capTokens);
      setRunOptions?.({
        max_tokens: Number.isFinite(v) && v > 0 ? v : null,
        max_fiat: null,
        fiat_code: null,
      });
    } else {
      const v = Number(capFiat);
      setRunOptions?.({
        max_tokens: null,
        max_fiat: Number.isFinite(v) && v > 0 ? v : null,
        fiat_code: Number.isFinite(v) && v > 0 ? displayCode : null,
      });
    }
    setOpen(false);
  }, [mode, capTokens, capFiat, displayCode, setRunOptions]);

  const clearCap = useCallback(() => {
    setCapTokens("");
    setCapFiat("");
    setRunOptions?.({ max_tokens: null, max_fiat: null, fiat_code: null });
    setOpen(false);
  }, [setRunOptions]);

  const hasActiveCap =
    Number(runOptions?.max_tokens) > 0 ||
    (Number(runOptions?.max_fiat) > 0 && runOptions?.fiat_code);

  return (
    <div className={cls("relative flex items-center justify-end font-sans z-30", className)}>
      
      {/* --- Trigger Button --- */}
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className={cls(
          "group relative flex items-center gap-2 h-9 px-4 rounded-full border transition-all duration-300 outline-none select-none",
          open || hasActiveCap 
            ? "bg-slate-50 border-slate-300 text-slate-900 shadow-sm ring-2 ring-slate-100 ring-offset-1" 
            : "bg-white border-slate-200 text-slate-500 hover:border-slate-300 hover:text-slate-700 hover:shadow-sm"
        )}
        aria-haspopup="dialog"
        aria-expanded={open}
      >
        <SlidersHorizontal size={14} className={cls("transition-transform duration-500", open && "rotate-90")} />
        <span className="text-xs font-semibold tracking-wide">
          Options
        </span>
        
        {hasActiveCap && (
          <motion.div 
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            className="flex items-center gap-2 ml-1"
          >
            <div className="w-px h-3 bg-slate-300" />
            <span className="text-[10px] font-bold bg-slate-200/50 px-1.5 py-0.5 rounded-md text-slate-700 border border-slate-300/50">
                {Number(runOptions?.max_tokens) > 0
                  ? <>{Math.trunc(Number(runOptions.max_tokens))} tok</>
                  : <>{(Number(runOptions?.max_fiat) || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })} {String(runOptions?.fiat_code || "").toUpperCase()}</>}
            </span>
          </motion.div>
        )}
      </button>

      {/* --- Popover Panel --- */}
      <AnimatePresence>
        {open && (
          <motion.div
            ref={popRef}
            initial={{ opacity: 0, y: 8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.96 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            className="absolute right-0 top-full mt-3 w-[320px] rounded-[1.5rem] border border-slate-200 bg-white shadow-2xl shadow-slate-200/50 p-5 z-50 origin-top-right overflow-hidden"
            role="dialog"
          >
            {/* Header */}
            <div className="flex items-center justify-between mb-5">
                <div className="flex items-center gap-2 text-slate-900">
                    <div className="p-1.5 bg-slate-50 border border-slate-100 rounded-lg text-slate-900">
                        <Zap size={14} strokeWidth={2.5} className="fill-slate-900/10" />
                    </div>
                    <span className="text-sm font-bold tracking-tight">Execution Limits</span>
                </div>
                {hasActiveCap && (
                    <button 
                        onClick={clearCap} 
                        className="text-[10px] font-bold uppercase tracking-wider text-slate-400 hover:text-red-500 transition-colors flex items-center gap-1 px-2 py-1 rounded-md hover:bg-red-50"
                    >
                        <X size={10} strokeWidth={3} /> Clear
                    </button>
                )}
            </div>

            {/* Segmented Control (Tabs) */}
            <div className="relative flex p-1 bg-slate-100/80 rounded-xl mb-6 border border-slate-200/50">
                <button
                    type="button"
                    onClick={() => setMode("tokens")}
                    className={cls(
                        "relative flex-1 py-1.5 text-xs font-bold text-center z-10 transition-colors duration-200 rounded-lg select-none",
                        mode === "tokens" ? "text-slate-900" : "text-slate-500 hover:text-slate-700"
                    )}
                >
                    {mode === "tokens" && (
                        <motion.div 
                            layoutId="run-opt-pill"
                            className="absolute inset-0 bg-white rounded-[0.6rem] shadow-sm border border-slate-200/50"
                            transition={{ type: "spring", stiffness: 400, damping: 30 }}
                        />
                    )}
                    <span className="relative z-10">Tokens</span>
                </button>
                <button
                    type="button"
                    onClick={() => setMode("fiat")}
                    className={cls(
                        "relative flex-1 py-1.5 text-xs font-bold text-center z-10 transition-colors duration-200 rounded-lg select-none",
                        mode === "fiat" ? "text-slate-900" : "text-slate-500 hover:text-slate-700"
                    )}
                >
                    {mode === "fiat" && (
                        <motion.div 
                            layoutId="run-opt-pill"
                            className="absolute inset-0 bg-white rounded-[0.6rem] shadow-sm border border-slate-200/50"
                            transition={{ type: "spring", stiffness: 400, damping: 30 }}
                        />
                    )}
                    <span className="relative z-10">{displayCode === "TOKENS" ? "Currency" : displayCode}</span>
                </button>
            </div>

            {/* Main Input Area */}
            <div className="space-y-4">
              {mode === "tokens" ? (
                <div className="animate-in fade-in slide-in-from-left-2 duration-300">
                  <Field label="Maximum Limit" className="!mb-1">
                    <NumberInputWithAddon
                      value={capTokens}
                      onChange={(v) => setCapTokens(v)}
                      min={0}
                      step={1}
                      prefix={<Zap size={10} className="text-slate-400" />}
                      placeholder="No limit"
                      className="!bg-white" // Override atom default
                    />
                  </Field>
                  <p className="text-[10px] text-slate-400 mb-3 ml-1 leading-normal">
                      Stop execution if token usage exceeds this amount.
                  </p>
                  
                  {/* Quick Presets */}
                  <div className="flex flex-wrap gap-2">
                    {[50, 500, 2000].map((n) => (
                      <button
                        key={n}
                        type="button"
                        onClick={() => setCapTokens(n)}
                        className={cls(
                            "px-2.5 py-1 rounded-md text-[10px] font-bold border transition-all active:scale-95",
                            capTokens === n 
                                ? "bg-slate-900 text-white border-slate-900" 
                                : "bg-white text-slate-500 border-slate-200 hover:border-slate-300 hover:text-slate-900"
                        )}
                      >
                        {n} tks
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="animate-in fade-in slide-in-from-right-2 duration-300">
                  <Field label={`Maximum Limit (${displayCode})`} className="!mb-1">
                    <NumberInputWithAddon
                      value={capFiat}
                      onChange={(v) => setCapFiat(v)}
                      min={0}
                      step={0.01}
                      suffix={<span className="text-[10px] font-bold text-slate-400">{displayCode}</span>}
                      placeholder="0.00"
                      className="!bg-white"
                    />
                  </Field>
                   <p className="text-[10px] text-slate-400 mb-3 ml-1 leading-normal">
                      Stop execution if cost exceeds this amount.
                   </p>

                  <div className="flex flex-wrap gap-2">
                    {[0.10, 0.50, 2.00].map((n) => (
                      <button
                        key={n}
                        type="button"
                        onClick={() => setCapFiat(n)}
                         className={cls(
                            "px-2.5 py-1 rounded-md text-[10px] font-bold border transition-all active:scale-95",
                            capFiat === n 
                                ? "bg-slate-900 text-white border-slate-900" 
                                : "bg-white text-slate-500 border-slate-200 hover:border-slate-300 hover:text-slate-900"
                        )}
                      >
                        {n.toLocaleString(undefined, { maximumFractionDigits: 2 })} {displayCode}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Footer Actions */}
            <div className="mt-8 pt-4 border-t border-slate-100 flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="text-xs font-semibold text-slate-500 hover:text-slate-900 px-4 py-2 rounded-full hover:bg-slate-50 transition-colors"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={applyCap}
                className="flex items-center gap-2 bg-slate-900 text-white rounded-full px-5 py-2 text-xs font-bold shadow-lg shadow-slate-200 hover:bg-black hover:scale-[1.02] active:scale-[0.98] transition-all"
              >
                Apply <Check size={12} strokeWidth={3} />
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}