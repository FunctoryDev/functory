// src/pages/IdeasPage/modals/CommunitySuggestionsModal.jsx
import React, { useEffect, useMemo, useState, useCallback } from "react";
import { SkeletonCard, useAuth, useToast, fmtDate, cls } from "@/App";
import { FunctionCard } from "../../CatalogPage";
import * as api from "../api";
import { motion, AnimatePresence } from "framer-motion";
import { X, Check, X as XIcon, RefreshCw, Layers } from "lucide-react";

/* ---------- UI helpers ---------- */
const focusModern =
  "focus:outline-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-neutral-300 focus-visible:ring-offset-2 ring-offset-white";

/* ---------- Animations ---------- */
const BACKDROP_VARIANTS = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { duration: 0.2 } },
  exit: { opacity: 0, transition: { duration: 0.2 } }
};

const MODAL_VARIANTS = {
  hidden: { opacity: 0, scale: 0.95, y: 10 },
  visible: { 
    opacity: 1, 
    scale: 1, 
    y: 0, 
    transition: { type: "spring", stiffness: 300, damping: 30 } 
  },
  exit: { opacity: 0, scale: 0.95, y: 10, transition: { duration: 0.15 } }
};

const CARD_VARIANTS = {
  hidden: { opacity: 0, y: 20 },
  visible: { 
    opacity: 1, 
    y: 0, 
    transition: { duration: 0.4, ease: "easeOut" } 
  }
};

const STAGGER_CONTAINER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.05 } }
};

/** Normalise une meta fonction (cand.function, cand._meta, etc.) pour FunctionCard */
function toFunctionCardItem(cand, meta) {
  const src = (cand && cand.function) || meta || {};
  const fn = src.function || src;

  const name =
    fn.name ||
    fn.title ||
    fn.display_name ||
    fn.slug ||
    fn.repo_name ||
    cand?.function_name ||
    cand?.function_slug ||
    "";

  const description = fn.description || fn.summary || "";
  const icon_url = fn.icon_url || fn.icon || undefined;
  const keywords =
    (Array.isArray(fn.keywords) && fn.keywords) ||
    (Array.isArray(fn.tags) && fn.tags) ||
    [];

  const rating_avg_all = Number(fn.rating_avg_all ?? fn.rating_avg ?? 0) || 0;
  const rating_count_all = Number(fn.rating_count_all ?? fn.rating_count ?? 0) || 0;
  const id = fn.id || cand?.function_id || fn.slug || name || "unknown";
  const monetization = fn.monetization || null;

  return {
    id,
    name,
    description,
    keywords,
    icon_url,
    monetization,
    rating_avg_all,
    rating_count_all,
  };
}

/* ---------- Badge status (Updated Design) ---------- */
function StatusBadge({ status }) {
  const map = {
    accepted: "bg-emerald-100 text-emerald-800 border-emerald-200 ring-emerald-500/20",
    suggested: "bg-slate-100 text-slate-700 border-slate-200 ring-slate-500/20",
    rejected: "bg-rose-100 text-rose-800 border-rose-200 ring-rose-500/20",
  };
  
  // Icone mapping
  const Icon = status === 'accepted' ? Check : status === 'rejected' ? XIcon : Layers;

  return (
    <div
      className={cls(
        "absolute top-4 right-4 z-30 rounded-full px-2.5 py-1 text-xs font-bold shadow-sm border ring-1 flex items-center gap-1.5 backdrop-blur-md",
        map[status] || map.suggested
      )}
    >
      <Icon size={12} strokeWidth={3} />
      <span className="uppercase tracking-wide text-[10px]">{status}</span>
    </div>
  );
}

function functionHref(cand, meta) {
  const src = (cand && cand.function) || meta || {};
  const fn = src.function || src;
  const key = fn?.slug || fn?.id || cand?.function_id;
  return key ? `/f/${encodeURIComponent(String(key))}` : null;
}

/* ---------- Suggestion card (Restyled like BentoItem) ---------- */
function SuggestionCard({ cand, f, isOwner, onAccept, onReject }) {
  const item = toFunctionCardItem(cand, f);
  const href = functionHref(cand, f);
  const proposerHandle =
    cand.proposed_by_username ||
    (cand.proposed_by_user_id ? cand.proposed_by_user_id.slice(0, 6) : null);

  return (
    <motion.div
      variants={CARD_VARIANTS}
      className={cls(
        "group relative flex flex-col justify-between overflow-hidden rounded-2xl bg-white",
        "border border-slate-200 transition-all duration-300",
        "hover:border-black/30 hover:shadow-xl hover:shadow-slate-200 hover:-translate-y-1",
        "will-change-transform" // Optimisation Firefox
      )}
    >
      {/* Function body (liens désactivés pour éviter conflit clic) */}
      <div className="[&_a]:pointer-events-none p-1">
        <FunctionCard showIcon item={item} />
      </div>

      <StatusBadge status={cand.status} />

      {href && (
        <a
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className="absolute inset-0 z-10 cursor-pointer"
          aria-label={`Open ${item?.name || "function"}`}
        />
      )}

      {/* Footer Meta & Actions */}
      <div className="relative z-20 px-5 pb-5 pt-2 bg-gradient-to-b from-transparent to-slate-50/50">
        <div className="flex items-end justify-between text-xs text-slate-500">
          <div className="flex flex-col gap-1 truncate max-w-[60%]">
            <span className="font-medium text-slate-400">Proposed {fmtDate(cand.created_at)}</span>
            {cand.proposed_by_user_id && (
              <span className="flex items-center gap-1">
                by <a
                  href={`/u/${encodeURIComponent(cand.proposed_by_username || cand.proposed_by_user_id)}`}
                  className="font-bold text-black hover:underline decoration-slate-300 underline-offset-2"
                >
                  @{proposerHandle}
                </a>
              </span>
            )}
          </div>

          {/* Actions Block */}
          {isOwner && cand.status === "suggested" && (
            <div className="shrink-0 flex gap-2">
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                type="button"
                className={cls(
                  "cursor-pointer inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-bold",
                  "bg-black text-white shadow-md shadow-black/10 border border-transparent",
                  "hover:bg-slate-800",
                  focusModern
                )}
                onClick={(e) => { e.stopPropagation(); onAccept?.(cand); }}
              >
                <Check size={12} strokeWidth={3} />
                Accept
              </motion.button>
              
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                type="button"
                className={cls(
                  "cursor-pointer inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-bold",
                  "bg-white text-rose-600 border border-slate-200 shadow-sm",
                  "hover:bg-rose-50 hover:border-rose-200",
                  focusModern
                )}
                onClick={(e) => { e.stopPropagation(); onReject?.(cand); }}
              >
                <XIcon size={12} strokeWidth={3} />
                Reject
              </motion.button>
            </div>
          )}
           
           {/* Link button only if not owner or not suggested (fallback display) */}
           {(!isOwner || cand.status !== 'suggested') && href && (
              <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className={cls(
                "cursor-pointer inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-bold",
                "bg-white text-slate-700 border border-slate-200 shadow-sm",
                "hover:bg-slate-50 hover:text-black",
                focusModern
              )}
            >
              Open
            </a>
           )}
        </div>

        {/* Notes / Reasons */}
        {(cand.note || (cand.reject_reason && cand.status === "rejected")) && (
             <div className="mt-3 pt-3 border-t border-slate-100">
                {cand.note && (
                  <div className="text-xs text-slate-600 leading-relaxed mb-1">
                    <span className="font-bold text-slate-800 uppercase tracking-wider text-[10px] mr-1">Note:</span> 
                    {cand.note}
                  </div>
                )}
                {cand.reject_reason && cand.status === "rejected" && (
                  <div className="text-xs text-rose-700 leading-relaxed bg-rose-50/50 p-2 rounded-lg border border-rose-100">
                    <span className="font-bold uppercase tracking-wider text-[10px] mr-1">Reason:</span> 
                    {cand.reject_reason}
                  </div>
                )}
             </div>
        )}
      </div>
    </motion.div>
  );
}

/* ---------- Decorative Grid Pattern (from Home) ---------- */
const GridPattern = () => {
    return (
      <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden opacity-[0.4]">
        <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px]"></div>
      </div>
    );
};

/* ---------- Main modal ---------- */
export default function CommunitySuggestionsModal({
  open,
  onClose,
  ideaId,
  tenantId,
  isOwner,
  onChanged,
}) {
  const { jwt } = useAuth() || {};
  const { push } = useToast();
  const [loading, setLoading] = useState(false);
  const [cands, setCands] = useState([]);
  const [refreshTick, setRefreshTick] = useState(0);
  const [errorMsg, setErrorMsg] = useState("");

  const resetState = useCallback(() => {
    setCands([]);
    setErrorMsg("");
    setLoading(false);
  }, []);

  useEffect(() => {
    if (!open) return;
    resetState();
  }, [open, resetState]);

  // ESC close
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === "Escape") onClose?.();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  // Data fetching
  useEffect(() => {
    let alive = true;
    (async () => {
      if (!open) return;
      setLoading(true);
      setErrorMsg("");
      try {
        const raw = await api.listCandidates(ideaId, { jwt, tenant_id: tenantId });
        const base = Array.isArray(raw) ? raw : raw?.items || [];
        const needsMeta = base.some((c) => !c.function);
        if (needsMeta) {
          const metas = await Promise.all(
            base.map(async (c) => {
              try {
                const f = await api.getFunctionMeta(c.function_id, { jwt });
                return f || null;
              } catch {
                return null;
              }
            })
          );
          const both = base.map((c, idx) => ({
            ...c,
            proposed_by_username: c.proposed_by_username || null,
            _meta: metas[idx],
          }));
          if (!alive) return;
          setCands(both);
        } else {
          if (!alive) return;
          setCands(base);
        }
      } catch (e) {
        if (!alive) return;
        const msg = e?.message || "Failed to load suggestions.";
        setErrorMsg(msg);
        push(msg, "error");
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, [open, refreshTick, ideaId, tenantId, jwt, push]);

  // Actions
  async function onAccept(cand) {
    try {
      await api.acceptCandidate(ideaId, cand.id, { jwt });
      push("Suggestion accepted ✔️", "success");
      onChanged?.();
      setRefreshTick((n) => n + 1);
    } catch (e) {
      push(`Accept failed: ${e?.message || e}`, "error");
    }
  }

  async function onReject(cand) {
    try {
      let reason = "";
      try {
        // eslint-disable-next-line no-alert
        reason = window.prompt("Reason for rejection? (optional)", "") || "";
      } catch {}
      await api.rejectCandidate(ideaId, cand.id, {
        reason: reason || undefined,
        jwt,
      });
      push("Suggestion rejected.", "info");
      onChanged?.();
      setRefreshTick((n) => n + 1);
    } catch (e) {
      push(`Reject failed: ${e?.message || e}`, "error");
    }
  }

  const ordered = useMemo(() => {
    const prio = { accepted: 0, suggested: 1, rejected: 2 };
    return [...cands].sort(
      (a, b) => (prio[a.status] ?? 9) - (prio[b.status] ?? 9)
    );
  }, [cands]);

  return (
    <AnimatePresence>
      {open && (
        <div
            className="fixed inset-0 z-[100] overflow-y-auto"
            role="dialog"
            aria-modal="true"
            style={{ scrollbarGutter: "stable" }}
        >
            {/* Optimisation Firefox : 
               Au lieu d'un simple backdrop-blur qui peut lagger sur FF avec Framer Motion,
               on utilise un bg blanc à haute opacité (95%) pour simuler l'effet "propre" sans le coût de rendu du blur.
               Si le navigateur est puissant, le blur s'applique.
            */}
            <motion.div 
                variants={BACKDROP_VARIANTS}
                initial="hidden"
                animate="visible"
                exit="exit"
                className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm z-0"
                onClick={onClose} 
            />

            <div className="relative z-10 flex min-h-screen items-center justify-center p-4">
                <motion.div
                    variants={MODAL_VARIANTS}
                    initial="hidden"
                    animate="visible"
                    exit="exit"
                    className={cls(
                        "w-full max-w-6xl rounded-[2rem] shadow-2xl overflow-hidden relative",
                        "bg-white border border-slate-200", // Style Bento Base
                        "selection:bg-black selection:text-white"
                    )}
                >
                    {/* Background Pattern */}
                    <GridPattern />
                    
                    {/* Header */}
                    <div className="px-8 py-6 border-b border-slate-100 bg-white/80 backdrop-blur-md sticky top-0 z-40 flex items-start justify-between">
                        <div>
                            <h3 className="text-2xl md:text-3xl font-bold tracking-tighter text-black">
                                Community suggestions
                            </h3>
                            <p className="text-slate-500 mt-2 text-base font-medium">
                                Review functionality proposed by the community. 
                            </p>
                        </div>
                        
                        <button
                            onClick={onClose}
                            className="p-2 rounded-full bg-slate-100 text-slate-500 hover:bg-black hover:text-white transition-colors duration-200"
                        >
                            <X size={20} />
                        </button>
                    </div>

                    {/* Error Banner */}
                    {errorMsg && (
                        <div className="bg-rose-50 px-8 py-3 border-b border-rose-100 text-sm text-rose-700 font-medium flex items-center gap-2">
                             <XIcon size={16} /> {errorMsg}
                        </div>
                    )}

                    {/* Content Body */}
                    <div className="px-8 py-8 bg-slate-50/50 min-h-[400px]">
                        {loading && !ordered.length ? (
                            <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
                                <SkeletonCard lines={5} />
                                <SkeletonCard lines={5} />
                                <SkeletonCard lines={5} />
                            </div>
                        ) : !ordered.length ? (
                            <motion.div 
                                initial={{ opacity: 0, scale: 0.9 }} 
                                animate={{ opacity: 1, scale: 1 }}
                                className="flex flex-col items-center justify-center py-20 text-center border-2 border-dashed border-slate-200 rounded-[2rem] bg-slate-50"
                            >
                                <div className="h-16 w-16 bg-white rounded-2xl flex items-center justify-center shadow-sm mb-4">
                                    <Layers size={32} className="text-slate-300" />
                                </div>
                                <h4 className="text-xl font-bold text-slate-800">No suggestions yet</h4>
                                <p className="text-slate-500 max-w-xs mt-2">
                                    When the community proposes functions, they will appear here nicely.
                                </p>
                            </motion.div>
                        ) : (
                            <motion.div 
                                variants={STAGGER_CONTAINER}
                                initial="hidden"
                                animate="visible"
                                className="grid gap-6 md:grid-cols-2 lg:grid-cols-3 max-h-[65vh] overflow-y-auto pr-2 pb-2"
                                style={{ scrollbarColor: "#cbd5e1 transparent" }} // Firefox Scrollbar color
                            >
                                {ordered.map((c) => (
                                    <SuggestionCard
                                        key={c.id}
                                        cand={c}
                                        f={c._meta}
                                        isOwner={isOwner}
                                        onAccept={onAccept}
                                        onReject={onReject}
                                    />
                                ))}
                            </motion.div>
                        )}
                    </div>

                    {/* Footer */}
                    <div className="px-8 py-5 border-t border-slate-100 bg-white relative z-20 flex items-center justify-between">
                         <div className="text-xs font-mono text-slate-400 uppercase tracking-widest">
                            {ordered.length} Item{ordered.length !== 1 && 's'}
                         </div>
                         <div className="flex gap-3">
                            <button
                                type="button"
                                className={cls(
                                    "inline-flex items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-bold",
                                    "bg-white text-slate-700 border border-slate-200 shadow-sm",
                                    "hover:bg-slate-50 hover:border-slate-300 hover:text-black transition-all hover:-translate-y-0.5",
                                    "disabled:opacity-50 disabled:hover:translate-y-0",
                                    focusModern
                                )}
                                onClick={() => setRefreshTick((n) => n + 1)}
                            >
                                <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
                                Reload
                            </button>
                            <button
                                type="button"
                                className={cls(
                                    "inline-flex items-center justify-center rounded-xl px-6 py-3 text-sm font-bold",
                                    "bg-black text-white shadow-lg shadow-black/20",
                                    "hover:bg-slate-800 transition-all hover:-translate-y-0.5",
                                    focusModern
                                )}
                                onClick={onClose}
                            >
                                Close
                            </button>
                         </div>
                    </div>
                </motion.div>
            </div>
        </div>
      )}
    </AnimatePresence>
  );
}