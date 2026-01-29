// src/pages/IdeasPage/modals/AttachFunctionModal.jsx
import React, { useEffect, useState, useCallback } from "react";
import { SkeletonCard, useAuth, useToast, cls } from "@/App";
import { FunctionCard } from "../../CatalogPage";
import * as api from "../api";

// Icons & Animation
import { motion, AnimatePresence } from "framer-motion";
import { X, Check, ChevronDown, Loader2, Sparkles, Box } from "lucide-react";

/* --- Animation Variants --- */
const overlayVariants = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { duration: 0.2 } },
  exit: { opacity: 0, transition: { duration: 0.2 } },
};

const modalVariants = {
  hidden: { opacity: 0, scale: 0.95, y: 10 },
  visible: { 
    opacity: 1, 
    scale: 1, 
    y: 0, 
    transition: { type: "spring", damping: 25, stiffness: 300 } 
  },
  exit: { opacity: 0, scale: 0.95, y: 10, transition: { duration: 0.2 } },
};

const itemVariants = {
  hidden: { opacity: 0, y: 10 },
  visible: { opacity: 1, y: 0 },
};

/** Carte sélectionnable : Style "Bento" moderne */
function SelectableFunctionCard({ f, selected, onPick }) {
  function handleClick(e) {
    if (e?.target && (e.target.tagName === "A" || e.target.closest?.("a"))) {
      e.preventDefault();
      e.stopPropagation();
    }
    onPick?.(f.id);
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onPick?.(f.id);
    }
  }

  return (
    <motion.div
      layoutId={`card-${f.id}`}
      variants={itemVariants}
      role="radio"
      aria-checked={selected}
      tabIndex={0}
      onClick={handleClick}
      onKeyDown={handleKeyDown}
      className={cls(
        "group relative cursor-pointer overflow-hidden rounded-2xl border transition-all duration-300",
        "bg-white",
        // Firefox fix: évitons les ombres trop complexes sur les items, on privilégie la border
        selected 
          ? "border-black ring-1 ring-black shadow-lg shadow-black/5" 
          : "border-slate-200 hover:border-slate-300 hover:shadow-md hover:-translate-y-1"
      )}
    >
      <div className="pointer-events-none">
        <FunctionCard
            showIcon
            item={{
            id: f.id,
            name: f.name,
            description: f.description,
            keywords: Array.isArray(f.keywords) ? f.keywords : [],
            icon_url: f.icon_url || f.icon || undefined,
            monetization: f.monetization || null,
            rating_avg_all: f.rating_avg_all || 0,
            rating_count_all: f.rating_count_all || 0,
            }}
        />
      </div>

      {/* Selection Overlay Indicator */}
      <div className={cls(
          "absolute top-3 right-3 z-30 transition-all duration-300",
          selected ? "scale-100 opacity-100" : "scale-90 opacity-0 group-hover:opacity-100"
      )}>
        <div className={cls(
            "flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider shadow-sm backdrop-blur-md",
            selected ? "bg-black text-white" : "bg-white/90 text-slate-600 border border-slate-200"
        )}>
            {selected ? (
                <><Check size={12} strokeWidth={3} /> Selected</>
            ) : (
                "Pick"
            )}
        </div>
      </div>
      
      {/* Click surface */}
      <span className="absolute inset-0 z-10" aria-hidden="true" />
    </motion.div>
  );
}

export default function AttachFunctionModal({ open, onClose, ideaId, onProposed }) {
  const PAGE_SIZE = 6;
  const { jwt, me } = useAuth() || {};
  const { push } = useToast();

  const [loading, setLoading] = useState(false);
  const [functions, setFunctions] = useState([]);
  const [nextOffset, setNextOffset] = useState(0);
  const [total, setTotal] = useState(0);

  const [fnId, setFnId] = useState("");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Panneau déroulant (ouvert par défaut)
  const [listOpen, setListOpen] = useState(true);

  const reset = useCallback(() => {
    setFunctions([]);
    setNextOffset(0);
    setTotal(0);
    setFnId("");
    setNote("");
    setLoading(false);
    setSubmitting(false);
    setListOpen(true);
  }, []);

  useEffect(() => {
    if (!open) return;
    reset();
  }, [open, reset]);

  // Load Initial Data
  useEffect(() => {
    let alive = true;
    (async () => {
      if (!open) return;
      setLoading(true);
      try {
        const handle = (me?.username || me?.user_id || "").trim();
        if (!handle) {
          if (alive) {
            setFunctions([]);
            setTotal(0);
            setNextOffset(null);
          }
          return;
        }
        const res = await api.listUserFunctionsByHandle(handle, {
          offset: 0,
          limit: PAGE_SIZE,
          jwt,
        });
        const items = Array.isArray(res?.items) ? res.items : [];
        if (!alive) return;
        setFunctions(items);
        setTotal(Number(res?.total || items.length || 0));
        setNextOffset(res?.next_offset ?? null);
      } catch {
        if (alive) {
          setFunctions([]);
          setTotal(0);
          setNextOffset(null);
        }
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, [open, jwt, me]);

  async function loadMore() {
    if (loading || nextOffset == null) return;
    setLoading(true);
    try {
      const handle = (me?.username || me?.user_id || "").trim();
      if (!handle) return;
      const res = await api.listUserFunctionsByHandle(handle, {
        offset: nextOffset,
        limit: PAGE_SIZE,
        jwt,
      });
      const items = Array.isArray(res?.items) ? res.items : [];
      setFunctions((prev) => [...prev, ...items]);
      setTotal((t) => Number(res?.total || t || 0));
      setNextOffset(res?.next_offset ?? null);
    } catch (e) {
      push(`Load more failed: ${e?.message || e}`, "error");
    } finally {
      setLoading(false);
    }
  }

  async function submit() {
    const picked = (fnId || "").trim();
    if (!picked) {
      push("Select a function.", "warning");
      return;
    }
    setSubmitting(true);
    try {
      await api.proposeCandidate(ideaId, {
        function_id: picked,
        note: note || undefined,
        jwt,
      });
      onProposed?.();
      onClose?.();
      push("Function suggested ✔️", "success");
    } catch (e) {
      push(`Suggestion failed: ${e?.message || e}`, "error");
    } finally {
      setSubmitting(false);
    }
  }

  // Auto-collapse list on pick
  const handlePick = (id) => {
    setFnId(id);
    setListOpen(false);
  };

  // Keyboard Shortcuts
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === "Escape" && !submitting) onClose?.();
      if (e.key === "Enter" && !submitting && fnId && e.target?.tagName !== "TEXTAREA") {
        submit();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, submitting, fnId, note]);

  const emptyList = !loading && functions.length === 0;
  const selectedFn = functions.find((x) => x.id === fnId) || null;

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center p-4 sm:p-6"
          role="dialog"
          aria-modal="true"
        >
          {/* Backdrop avec un léger blur seulement (optimisé) */}
          <motion.div
            variants={overlayVariants}
            initial="hidden"
            animate="visible"
            exit="exit"
            onClick={submitting ? undefined : onClose}
            className="absolute inset-0 bg-slate-900/40 backdrop-blur-sm"
          />

          {/* Modal Container */}
          <motion.div
            variants={modalVariants}
            initial="hidden"
            animate="visible"
            exit="exit"
            className="
              relative w-full max-w-5xl max-h-[90vh] flex flex-col
              bg-white rounded-[2rem] shadow-2xl shadow-slate-900/20
              overflow-hidden border border-slate-100
            "
          >
             {/* Decorative Top Gradient (Subtle) */}
             <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-slate-200 via-black to-slate-200 opacity-20" />

            {/* HEADER */}
            <div className="flex items-start justify-between px-8 py-6 border-b border-slate-100 bg-white z-20 shrink-0">
              <div>
                <h3 className="text-2xl font-bold tracking-tight text-black flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-slate-400" />
                  Attach Function
                </h3>
                <p className="text-sm text-slate-500 mt-1 font-medium">
                  Select a public function from your catalog to suggest.
                </p>
              </div>
              <button
                onClick={onClose}
                disabled={submitting}
                className="
                  rounded-full p-2 text-slate-400 transition-colors duration-200
                  hover:bg-slate-100 hover:text-black focus:outline-none
                "
              >
                <X size={24} />
              </button>
            </div>

            {/* BODY (Scrollable) */}
            <div className="flex-1 overflow-y-auto overscroll-contain bg-slate-50/50 relative">
               {/* Pattern Background subtil */}
               <div className="absolute inset-0 w-full h-full opacity-[0.03] pointer-events-none" 
                    style={{ backgroundImage: "radial-gradient(#000 1px, transparent 1px)", backgroundSize: "24px 24px" }} 
               />

              <div className="px-8 py-6 relative z-10 space-y-8">
                
                {/* Selection Summary Header */}
                <div className="flex items-center justify-between gap-4 min-h-[40px]">
                  <div className="flex-1 min-w-0">
                    <AnimatePresence mode="wait">
                      {!listOpen && selectedFn ? (
                         <motion.div 
                            initial={{ opacity: 0, y: 10 }} 
                            animate={{ opacity: 1, y: 0 }}
                            exit={{ opacity: 0, y: -10 }}
                            className="flex items-center gap-3"
                         >
                            <div className="h-10 w-10 bg-black rounded-xl flex items-center justify-center text-white shadow-lg shadow-black/20 shrink-0">
                                <Box size={18} />
                            </div>
                            <div className="overflow-hidden">
                                <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">Selected</div>
                                <div className="text-xl font-bold text-black truncate">{selectedFn.name}</div>
                            </div>
                         </motion.div>
                      ) : (
                        <motion.div 
                            initial={{ opacity: 0 }} 
                            animate={{ opacity: 1 }}
                            className="text-sm text-slate-500"
                        >
                            {functions.length} functions available
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>

                  <button
                    type="button"
                    onClick={() => setListOpen((v) => !v)}
                    className={cls(
                      "flex items-center gap-2 px-4 py-2 rounded-full text-xs font-bold uppercase tracking-wider transition-all",
                      listOpen 
                        ? "bg-slate-200 text-slate-600 hover:bg-slate-300" 
                        : "bg-black text-white hover:bg-slate-800 shadow-lg shadow-slate-200"
                    )}
                  >
                    {listOpen ? "Collapse List" : "Change Selection"}
                    <ChevronDown
                      size={14}
                      className={cls("transition-transform duration-300", listOpen && "rotate-180")}
                    />
                  </button>
                </div>

                {/* ANIMATED LIST SECTION */}
                <motion.div
                  initial={false}
                  animate={{ height: listOpen ? "auto" : 0, opacity: listOpen ? 1 : 0 }}
                  transition={{ duration: 0.4, ease: [0.04, 0.62, 0.23, 0.98] }}
                  className="overflow-hidden"
                >
                    <div className="pb-2">
                        {loading && !functions.length ? (
                            <div className="space-y-4">
                                <SkeletonCard lines={3} />
                                <SkeletonCard lines={3} />
                            </div>
                        ) : emptyList ? (
                            <div className="flex flex-col items-center justify-center py-12 text-center rounded-2xl border border-dashed border-slate-300 bg-white">
                                <div className="p-3 bg-slate-50 rounded-full mb-3 text-slate-400">
                                    <Box size={24} />
                                </div>
                                <h4 className="text-black font-semibold">No functions found</h4>
                                <p className="text-slate-500 text-sm mt-1 max-w-xs">
                                    You don't have any public functions yet. 
                                </p>
                            </div>
                        ) : (
                            <motion.div 
                                variants={{ visible: { transition: { staggerChildren: 0.05 } } }}
                                initial="hidden"
                                animate="visible"
                                className="grid gap-4 md:grid-cols-2 lg:grid-cols-3"
                            >
                                {functions.map((f) => (
                                    <SelectableFunctionCard
                                        key={f.id}
                                        f={f}
                                        selected={fnId === f.id}
                                        onPick={handlePick}
                                    />
                                ))}
                            </motion.div>
                        )}

                        {/* Load More Button */}
                        <div className="flex justify-center mt-6">
                            <button
                                type="button"
                                onClick={loadMore}
                                disabled={loading || nextOffset == null}
                                className={cls(
                                    "px-4 py-2 text-xs font-medium text-slate-500 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors",
                                    "disabled:opacity-50 disabled:cursor-not-allowed",
                                    nextOffset == null && "hidden"
                                )}
                            >
                                {loading ? "Loading..." : "Load More Results"}
                            </button>
                        </div>
                    </div>
                </motion.div>

                {/* NOTE INPUT */}
                <div className="space-y-3 pt-2">
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-400">
                        Add a note (Optional)
                    </label>
                    <textarea
                        value={note}
                        onChange={(e) => setNote(e.target.value)}
                        placeholder="Explain why this function is a good fit..."
                        className="
                            w-full min-h-[100px] rounded-xl border border-slate-200 bg-white p-4 text-sm
                            placeholder:text-slate-400
                            focus:border-black focus:ring-1 focus:ring-black focus:outline-none
                            transition-all resize-y
                        "
                        maxLength={600}
                    />
                </div>
              </div>
            </div>

            {/* FOOTER */}
            <div className="flex items-center justify-end gap-3 px-8 py-5 border-t border-slate-100 bg-white shrink-0">
              <button
                type="button"
                onClick={onClose}
                disabled={submitting}
                className="
                    px-6 py-3 rounded-full text-sm font-semibold text-slate-600 
                    hover:bg-slate-50 transition-colors disabled:opacity-50
                "
              >
                Cancel
              </button>
              
              <button
                type="button"
                onClick={submit}
                disabled={submitting || !fnId}
                className={cls(
                    "relative px-8 py-3 rounded-full text-sm font-bold text-white transition-all transform active:scale-95 disabled:active:scale-100",
                    "shadow-xl shadow-slate-300 hover:shadow-2xl hover:-translate-y-0.5",
                    "bg-black disabled:bg-slate-200 disabled:text-slate-400 disabled:shadow-none disabled:translate-y-0 disabled:cursor-not-allowed",
                    "flex items-center gap-2"
                )}
              >
                {submitting && <Loader2 size={16} className="animate-spin" />}
                {submitting ? "Sending..." : "Suggest Function"}
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}