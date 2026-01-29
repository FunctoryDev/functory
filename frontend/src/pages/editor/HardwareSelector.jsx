// src/pages/editor/HardwareSelector.jsx

import React, { useEffect, useMemo, useState } from "react";
import { apiFetch } from "@/App";
import { getProjectMeta, setProjectMeta } from "./projects/projectStore";
import { motion, AnimatePresence } from "framer-motion";
import {
  Cpu, Zap, Info, Microchip,
  Server, CheckCircle2, X, Box,
  ChevronRight, ChevronDown
} from "lucide-react";
import { usePriceDisplay } from "@/settings";

/* --- UTILS (Logique inchangée) --- */
function fmtCpu(cpu) {
  if (cpu == null) return "";
  return String(cpu).replace(/\.0+$/, "");
}

function fmtRamMb(mb) {
  if (!Number.isFinite(mb)) return "";
  if (mb >= 1024) {
    return `${(mb / 1024).toFixed(1).replace(/\.0$/, "")} GB`;
  }
  return `${mb} MB`;
}

// fmtPricePerSec formate le prix par seconde dans la devise choisie
// tokensPerSec = microtokens/sec en DB
// Conversion: microtokens / 1,000,000 = USD (car 1000 microtokens = 1 token, et 1000 tokens = 1 USD)
function fmtPricePerSec(tokensPerSec, priceDisplay) {
  if (!Number.isFinite(tokensPerSec)) return "";

  // microtokens -> tokens (diviser par 1000)
  const tokensNormalized = tokensPerSec / 1000;

  // Si affichage en tokens
  if (!priceDisplay || priceDisplay.display === "tokens") {
    if (tokensNormalized >= 1) {
      return `~◆${tokensNormalized.toFixed(2)}/s`;
    } else if (tokensNormalized >= 0.01) {
      return `~◆${tokensNormalized.toFixed(4)}/s`;
    } else {
      return `~◆${tokensNormalized.toFixed(6)}/s`;
    }
  }

  // Conversion vers devise:
  // microtokens / 1,000,000 = USD (microtokens/1000 = tokens, tokens/1000 = USD)
  const amountInUsd = tokensPerSec / 1_000_000;

  // Pour USD, on affiche directement
  // Pour autres devises, on utilise le taux de change via fx.convert
  let amountInDisplay = amountInUsd;
  if (priceDisplay.display !== "USD") {
    // Utiliser tokensAmountInDisplay qui fait: tokens * tokenPrice (0.001) puis convert vers display
    // Mais on va faire manuellement pour être sûr: convert USD -> display currency
    const converted = priceDisplay.tokensAmountInDisplay(tokensNormalized);
    if (Number.isFinite(converted)) {
      amountInDisplay = converted;
    } else {
      // Fallback: rester en USD si pas de taux
      amountInDisplay = amountInUsd;
    }
  }

  // Format intelligent selon la taille du montant
  const abs = Math.abs(amountInDisplay);
  let formatted;
  if (abs >= 1) {
    formatted = amountInDisplay.toFixed(2);
  } else if (abs >= 0.01) {
    formatted = amountInDisplay.toFixed(4);
  } else if (abs >= 0.0001) {
    formatted = amountInDisplay.toFixed(6);
  } else {
    formatted = amountInDisplay.toFixed(8);
  }

  // Symbole de devise
  const symbol = priceDisplay.display === "USD" ? "$"
    : priceDisplay.display === "EUR" ? "€"
    : priceDisplay.display === "GBP" ? "£"
    : priceDisplay.display === "JPY" ? "¥"
    : `${priceDisplay.display} `;

  return `~${symbol}${formatted}/s`;
}

/* --- COMPONENT --- */
export default function HardwareSelector({ projectId, compact = false, onChange }) {
  // ---------------------------------------------------------
  // 1. LOGIC & STATE (Strictement identique à l'original)
  // ---------------------------------------------------------
  const [tiers, setTiers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);
  const [infoTier, setInfoTier] = useState(null);
  const priceDisplay = usePriceDisplay();

  // État pour le panneau déroulant (persisté dans le meta du projet)
  const [isOpen, setIsOpen] = useState(() => {
    if (!projectId) return false;
    const meta = getProjectMeta(projectId) || {};
    return meta.hwPanelOpen ?? false;
  });

  const toggleOpen = () => {
    const next = !isOpen;
    setIsOpen(next);
    if (projectId) {
      setProjectMeta(projectId, { hwPanelOpen: next });
    }
  };

  const [selectedKey, setSelectedKey] = useState(() => {
    if (!projectId) return null;
    const meta = getProjectMeta(projectId) || {};
    const hwKey =
      (meta.hardware && meta.hardware.key) ||
      meta.computeTierKey ||
      meta.compute_tier_key ||
      null;
    return hwKey || null;
  });

  useEffect(() => {
    if (!projectId) {
      setSelectedKey(null);
      setIsOpen(false);
      return;
    }
    try {
      const meta = getProjectMeta(projectId) || {};
      const hwKey =
        (meta.hardware && meta.hardware.key) ||
        meta.computeTierKey ||
        meta.compute_tier_key ||
        null;
      setSelectedKey(hwKey || null);
      setIsOpen(meta.hwPanelOpen ?? false);
    } catch {
      setSelectedKey(null);
      setIsOpen(false);
    }
  }, [projectId]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setErr(null);

    apiFetch("/compute-tiers", { method: "GET" })
      .then((res) => {
        if (cancelled) return;
        const items = Array.isArray(res?.items) ? res.items : [];
        setTiers(items);

        if (!selectedKey && items.length > 0) {
          const sorted = [...items].sort((a, b) => {
            if (a.cpu !== b.cpu) return a.cpu - b.cpu;
            return a.memory_mb - b.memory_mb;
          });
          const smallest = sorted[0];
          if (smallest) {
            const hw = {
              id: smallest.id,
              key: smallest.key,
              cpu: smallest.cpu,
              memoryMb: smallest.memory_mb,
              gpuType: smallest.gpu_type,
              gpuMemGb: smallest.gpu_memory_gb,
              pricePerSecondTokens: smallest.price_per_second_tokens,
            };
            setSelectedKey(smallest.key);

            if (onChange) {
              onChange(hw);
            } else {
              setProjectMeta(projectId, {
                hardware: hw,
                computeTierKey: smallest.key,
                computeTierId: smallest.id,
                compute_tier_key: smallest.key,
                compute_tier_id: smallest.id,
              });
            }
          }
        }
      })
      .catch((e) => {
        if (cancelled) return;
        setErr(e?.message || "Failed to load compute tiers");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [projectId, selectedKey, onChange]);

  const groups = useMemo(() => {
    const g = { cpu: [], gpu: [], other: [] };
    const sortFn = (a, b) => {
      if (Number.isFinite(a.cpu) && Number.isFinite(b.cpu) && a.cpu !== b.cpu) {
        return a.cpu - b.cpu;
      }
      if (
        Number.isFinite(a.memory_mb) &&
        Number.isFinite(b.memory_mb) &&
        a.memory_mb !== b.memory_mb
      ) {
        return a.memory_mb - b.memory_mb;
      }
      return String(a.key || "").localeCompare(String(b.key || ""));
    };

    for (const t of tiers) {
      const kind = (t.kind || "").toLowerCase();
      if (kind === "cpu") g.cpu.push(t);
      else if (kind === "gpu") g.gpu.push(t);
      else g.other.push(t);
    }

    g.cpu.sort(sortFn);
    g.gpu.sort(sortFn);
    g.other.sort(sortFn);
    return g;
  }, [tiers]);

  const handleSelect = (tier) => {
    const hw = {
      id: tier.id,
      key: tier.key,
      cpu: tier.cpu,
      memoryMb: tier.memory_mb,
      gpuType: tier.gpu_type,
      gpuMemGb: tier.gpu_memory_gb,
      pricePerSecondTokens: tier.price_per_second_tokens, // prix en microtokens/sec
    };

    setSelectedKey(tier.key);

    if (onChange) {
      onChange(hw);
    } else {
      setProjectMeta(projectId, {
        hardware: hw,
        computeTierKey: tier.key,
        computeTierId: tier.id,
        compute_tier_key: tier.key,
        compute_tier_id: tier.id,
      });
    }
  };

  if (!projectId) return null;

  const selectedTier = selectedKey && tiers.find((t) => t.key === selectedKey);


  // ---------------------------------------------------------
  // 2. NEW DESIGN & RENDER
  // ---------------------------------------------------------

  const renderTierCard = (tier) => {
    const isSel = tier.key === selectedKey;
    const label = tier.public_label || tier.key;
    const isGpu = (tier.kind || "").toLowerCase() === "gpu";

    return (
      <div
        key={tier.id}
        onClick={() => handleSelect(tier)}
        className={`
          group relative flex items-center gap-3 p-3 rounded-xl border cursor-pointer transition-all duration-200 select-none
          ${isSel 
            ? "bg-slate-900 border-slate-900 shadow-md translate-x-1" // Léger décalage pour marquer la sélection
            : "bg-white border-slate-200 hover:border-slate-300 hover:bg-slate-50 hover:shadow-sm"
          }
        `}
      >
        {/* Hidden Input pour accessibilité technique */}
        <input
          type="radio"
          name={`hw-${projectId}`}
          value={tier.key}
          checked={isSel}
          onChange={() => {}}
          className="hidden"
        />

        {/* Icone : CPU ou GPU */}
        <div className={`
          shrink-0 flex items-center justify-center w-9 h-9 rounded-lg border transition-colors
          ${isSel 
            ? "bg-slate-800 border-slate-700 text-sky-400" 
            : "bg-slate-100 border-slate-200 text-slate-500 group-hover:bg-white group-hover:text-black"
          }
        `}>
          {isGpu ? <Zap size={16} fill={isSel ? "currentColor" : "none"} /> : <Microchip size={16} />}
        </div>

        {/* Contenu principal */}
        <div className="flex-1 min-w-0 flex flex-col justify-center">
          <div className="flex items-center gap-2">
            <span className={`text-xs font-bold truncate tracking-tight transition-colors ${isSel ? "text-white" : "text-slate-900"}`}>
              {label}
            </span>
            {isSel && (
              <CheckCircle2 size={12} className="text-emerald-400" />
            )}
          </div>
          
          <div className="flex items-center gap-2 mt-0.5 text-[10px] font-mono leading-none">
            {tier.cpu != null && (
               <span className={`transition-colors ${isSel ? "text-slate-400" : "text-slate-500"}`}>
                 {fmtCpu(tier.cpu)}vCPU
               </span>
            )}
            <span className="opacity-20 mx-px text-slate-500">|</span>
            {Number.isFinite(tier.memory_mb) && (
              <span className={`transition-colors ${isSel ? "text-slate-400" : "text-slate-500"}`}>
                {fmtRamMb(tier.memory_mb)}
              </span>
            )}
          </div>
        </div>

        {/* Prix et Bouton Info */}
        <div className="flex flex-col items-end gap-1.5 pl-2">
           {Number.isFinite(tier.price_per_second_tokens) && (
             <div className={`text-[10px] font-mono font-medium tracking-tight ${isSel ? "text-sky-300" : "text-slate-500"}`}>
               {fmtPricePerSec(tier.price_per_second_tokens, priceDisplay)}
             </div>
           )}
           
           <button
             type="button"
             onClick={(e) => {
               e.stopPropagation();
               e.preventDefault();
               setInfoTier(tier);
             }}
             className={`
                p-1 rounded-md transition-colors 
                ${isSel 
                  ? "text-slate-500 hover:text-white hover:bg-slate-800" 
                  : "text-slate-300 hover:text-slate-600 hover:bg-slate-200"
                }
             `}
           >
             <Info size={14} />
           </button>
        </div>
      </div>
    );
  };

  return (
    <div className={`flex flex-col w-full bg-white rounded-2xl border border-slate-200 overflow-hidden shadow-sm ${compact ? "text-xs" : ""}`}>

      {/* HEADER - Always visible */}
      <div
        className={`px-5 py-4 bg-white flex items-center justify-between cursor-pointer hover:bg-slate-50/50 transition-colors relative z-10 ${isOpen ? 'border-b border-slate-100' : ''}`}
        onClick={toggleOpen}
      >
        <div className="flex items-center gap-2 text-slate-900">
          <Server size={18} className="text-slate-900" />
          <h3 className="text-sm font-bold tracking-tight text-slate-900">Hardware</h3>
        </div>

        <div className="flex items-center gap-2">
          {/* Résumé compact quand fermé */}
          {!isOpen && selectedTier && (
            <div className="flex items-center gap-2 mr-2">
              {/* Badge type */}
              <div className={`flex items-center gap-1 px-2 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wide ${
                selectedTier.kind === 'gpu'
                  ? 'bg-amber-100 text-amber-700 border border-amber-200'
                  : 'bg-slate-100 text-slate-600 border border-slate-200'
              }`}>
                {selectedTier.kind === 'gpu' ? <Zap size={8} /> : <Microchip size={8} />}
                {selectedTier.kind?.toUpperCase() || 'CPU'}
              </div>

              {/* Specs compactes */}
              <div className="flex items-center gap-1.5 text-[10px] font-mono text-slate-500">
                {selectedTier.cpu != null && (
                  <span className="flex items-center gap-0.5">
                    <span className="text-slate-400">{fmtCpu(selectedTier.cpu)}</span>
                    <span className="text-slate-300">vCPU</span>
                  </span>
                )}
                <span className="text-slate-200">•</span>
                {Number.isFinite(selectedTier.memory_mb) && (
                  <span className="text-slate-400">{fmtRamMb(selectedTier.memory_mb)}</span>
                )}
                {selectedTier.gpu_type && (
                  <>
                    <span className="text-slate-200">•</span>
                    <span className="text-amber-600 font-medium">{selectedTier.gpu_type}</span>
                  </>
                )}
              </div>

              {/* Prix */}
              {Number.isFinite(selectedTier.price_per_second_tokens) && (
                <span className="text-[9px] font-mono font-medium text-emerald-600 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-100">
                  {fmtPricePerSec(selectedTier.price_per_second_tokens, priceDisplay)}
                </span>
              )}
            </div>
          )}

          {/* Bouton toggle */}
          <button
            type="button"
            className="p-1.5 rounded-full hover:bg-slate-100 text-slate-400 hover:text-black transition-colors"
            title={isOpen ? "Collapse" : "Expand"}
            onClick={(e) => {
              e.stopPropagation();
              toggleOpen();
            }}
          >
            {isOpen ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
          </button>
        </div>
      </div>

      {/* ERROR MSG - Always visible if error */}
      {err && (
        <div className="p-4 text-xs text-red-600 bg-red-50 border-b border-red-100">
          Error: {String(err)}
        </div>
      )}

      {/* CONTENU DÉROULANT */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
            className="overflow-hidden bg-slate-50/50"
          >
            {/* SCROLLABLE LIST AREA */}
            <div className="relative">
              {loading && (
                <div className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-white/80 backdrop-blur-[2px]">
                  <div className="w-5 h-5 border-2 border-slate-200 border-t-slate-900 rounded-full animate-spin"></div>
                </div>
              )}

              <div className="max-h-72 overflow-y-auto p-3 space-y-5 custom-scrollbar">

                {/* Tiers CPU */}
                {groups.cpu.length > 0 && (
                  <div>
                    <div className="sticky top-0 z-10 px-1 py-1 mb-2 text-[10px] font-bold uppercase tracking-widest text-slate-400 bg-slate-50/95 backdrop-blur-sm w-fit rounded">
                      Standard CPU
                    </div>
                    <div className="space-y-2 pl-1">
                      {groups.cpu.map(renderTierCard)}
                    </div>
                  </div>
                )}

                {/* Tiers GPU */}
                {groups.gpu.length > 0 && (
                  <div>
                    <div className="sticky top-0 z-10 px-1 py-1 mb-2 mt-2 text-[10px] font-bold uppercase tracking-widest text-sky-600 bg-slate-50/95 backdrop-blur-sm w-fit rounded flex items-center gap-1">
                      <Zap size={10} /> GPU Accelerated
                    </div>
                    <div className="space-y-2 pl-1">
                      {groups.gpu.map(renderTierCard)}
                    </div>
                  </div>
                )}

                {/* Tiers Autres */}
                {groups.other.length > 0 && (
                  <div>
                    <div className="sticky top-0 z-10 px-1 py-1 mb-2 mt-2 text-[10px] font-bold uppercase tracking-widest text-slate-400 bg-slate-50/95 backdrop-blur-sm w-fit rounded">
                      Custom / Other
                    </div>
                    <div className="space-y-2 pl-1">
                      {groups.other.map(renderTierCard)}
                    </div>
                  </div>
                )}

                {!loading && !err && tiers.length === 0 && (
                  <div className="py-8 text-center text-slate-400 text-xs">
                    No compute tiers available.
                  </div>
                )}
              </div>
            </div>

            {/* FOOTER NOTE */}
            {!loading && !err && tiers.length > 0 && (
              <div className="px-4 py-2 bg-white border-t border-slate-100 text-[10px] text-slate-400 flex justify-center">
                Changes apply instantly to next run.
              </div>
            )}

            {/* Footer gradient hint */}
            <div className="h-1.5 w-full bg-gradient-to-r from-slate-100 via-white to-slate-100" />
          </motion.div>
        )}
      </AnimatePresence>

      {/* --- INFO POPUP (Dark Theme Epique) --- */}
      <AnimatePresence>
        {infoTier && (
          <div className="fixed inset-0 z-[999] flex items-center justify-center p-4">
            
            {/* Backdrop simple (optimisé Firefox : pas de blur lourd animé) */}
            <motion.div 
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 bg-slate-900/60"
              onClick={() => setInfoTier(null)}
            />

            {/* Modal Content */}
            <motion.div 
              initial={{ scale: 0.95, opacity: 0, y: 10 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.95, opacity: 0, y: 10 }}
              transition={{ type: "spring", duration: 0.3, bounce: 0 }}
              className="relative z-10 w-full max-w-sm bg-black text-white rounded-2xl border border-slate-800 shadow-2xl overflow-hidden ring-1 ring-white/10"
              onClick={(e) => e.stopPropagation()}
            >
              {/* Header */}
              <div className="px-5 py-4 border-b border-white/10 flex items-start justify-between bg-gradient-to-r from-slate-900 to-black">
                <div>
                  <h4 className="text-base font-bold text-white tracking-tight flex items-center gap-2">
                    {infoTier.public_label || infoTier.key}
                  </h4>
                  <div className="mt-1 flex items-center gap-2">
                    <span className="inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-bold bg-white text-black uppercase tracking-wider">
                      {(infoTier.kind || "TIER").toUpperCase()}
                    </span>
                    <span className="font-mono text-[10px] text-slate-500">{infoTier.key}</span>
                  </div>
                </div>
                <button 
                  type="button"
                  onClick={() => setInfoTier(null)}
                  className="p-1 rounded-full text-slate-500 hover:bg-white/10 hover:text-white transition-colors"
                >
                  <X size={18} />
                </button>
              </div>

              {/* Body */}
              <div className="p-5 space-y-6">
                
                {/* Grid Specs */}
                <div className="grid grid-cols-2 gap-3">
                  <div className="bg-slate-900/80 p-3 rounded-xl border border-white/5">
                    <div className="flex items-center gap-1 text-[10px] uppercase text-slate-500 font-bold mb-1">
                        <Microchip size={10} /> vCPU
                    </div>
                    <div className="text-xl font-mono text-white tracking-tight">
                        {infoTier.cpu != null ? fmtCpu(infoTier.cpu) : "—"}
                    </div>
                  </div>
                  <div className="bg-slate-900/80 p-3 rounded-xl border border-white/5">
                    <div className="flex items-center gap-1 text-[10px] uppercase text-slate-500 font-bold mb-1">
                        <Box size={10} /> RAM
                    </div>
                    <div className="text-xl font-mono text-white tracking-tight">
                        {Number.isFinite(infoTier.memory_mb) ? fmtRamMb(infoTier.memory_mb) : "—"}
                    </div>
                  </div>
                  
                  {infoTier.gpu_type && (
                     <div className="col-span-2 bg-gradient-to-br from-slate-900 to-slate-900 border border-amber-500/20 p-3 rounded-xl relative overflow-hidden">
                       <div className="absolute top-0 right-0 p-2 opacity-10">
                           <Zap size={40} />
                       </div>
                       <div className="relative z-10 flex justify-between items-center">
                           <div>
                             <div className="text-[10px] uppercase text-amber-500 font-bold mb-1">GPU Model</div>
                             <div className="text-sm font-bold text-white">{infoTier.gpu_type}</div>
                           </div>
                           <div className="text-right">
                             <div className="text-[10px] uppercase text-slate-500 font-bold mb-1">VRAM</div>
                             <div className="text-sm font-mono text-white">
                               {Number.isFinite(infoTier.gpu_memory_gb) ? `${infoTier.gpu_memory_gb} GB` : "—"}
                             </div>
                           </div>
                       </div>
                     </div>
                  )}
                </div>

                {/* Description */}
                {infoTier.public_description && (
                  <div className="text-xs text-slate-400 leading-relaxed font-normal bg-white/5 p-3 rounded-lg border border-white/5">
                    {infoTier.public_description}
                  </div>
                )}

                {/* Price Footer */}
                <div className="pt-2 flex items-center justify-between">
                   <span className="text-xs text-slate-500 font-medium">Usage Cost</span>
                   <span className="font-mono text-lg text-emerald-400 font-bold tracking-tight">
                     {Number.isFinite(infoTier.price_per_second_tokens)
                        ? fmtPricePerSec(infoTier.price_per_second_tokens, priceDisplay)
                        : "—"}
                   </span>
                </div>

              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}