// src/pages/IdeasPage/modals/CreateIdeaModal.jsx
import React, { useMemo, useState, useEffect, useCallback } from "react";
import { useAuth, useToast, apiFetch, cls } from "@/App";
import { motion, AnimatePresence } from "framer-motion"; // Pour la fluidité
import { X, Loader2, Sparkles, Tag, Type, AlignLeft } from "lucide-react"; // Icônes cohérentes avec Home

function TagPill({ t }) {
  return (
    <span
      className={cls(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors",
        "border-slate-200 bg-slate-50 text-slate-600",
        "group-hover:border-slate-300 group-hover:bg-white"
      )}
    >
      <Tag size={10} className="opacity-50" />
      {t}
    </span>
  );
}

export default function CreateIdeaModal({ open, onClose, onCreated }) {
  // --- LOGIC (UNCHANGED) -------------------------------------------
  const { jwt } = useAuth() || {};
  const { push } = useToast();

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [tagsText, setTagsText] = useState("");
  const [busy, setBusy] = useState(false);
  const [attempted, setAttempted] = useState(false);

  const tags = useMemo(
    () =>
      tagsText
        .split(/[,\s]+/)
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean)
        .slice(0, 20),
    [tagsText]
  );

  const canSubmit =
    title.trim().length >= 3 && description.trim().length >= 3 && !busy;

  const reset = useCallback(() => {
    setTitle("");
    setDescription("");
    setTagsText("");
    setBusy(false);
    setAttempted(false);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === "Escape" && !busy) onClose?.();
      if (
        e.key === "Enter" &&
        !busy &&
        canSubmit &&
        e.target?.tagName !== "TEXTAREA"
      ) {
        submit();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, busy, canSubmit, title, description, tagsText]);

  async function submit() {
    setAttempted(true);
    if (!canSubmit) return;

    setBusy(true);
    try {
      const payload = {
        title: title.trim(),
        description: description.trim(),
        tags,
      };
      const idea = await apiFetch("/v0/ideas", {
        method: "POST",
        json: payload,
        jwt,
      });
      push("Idea created ✔️", "success");
      reset();
      onCreated?.(idea);
      onClose?.();
    } catch (e) {
      push(`Create failed: ${e?.message || e}`, "error");
    } finally {
      setBusy(false);
    }
  }

  // --- DESIGN & RENDER -------------------------------------------

  if (!open) return null;

  const invalidTitle = attempted && title.trim().length < 3;
  const invalidDesc = attempted && description.trim().length < 3;

  // Styles input modernisés (inspirés de Home.jsx)
  const inputBaseClass = cls(
    "w-full rounded-xl border bg-slate-50 px-4 py-3 text-sm transition-all duration-200 outline-none",
    "placeholder:text-slate-400 text-slate-900",
    "focus:bg-white focus:ring-2 focus:ring-black/5 focus:border-slate-300",
    "hover:border-slate-300"
  );
  
  const errorInputClass = "border-red-300 bg-red-50/50 focus:border-red-400 focus:ring-red-100";

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center p-4 sm:p-6"
      role="dialog"
      aria-modal="true"
    >
      {/* Backdrop: Animated + Firefox Optimized (reduced blur) */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        transition={{ duration: 0.3 }}
        className="absolute inset-0 bg-white/60 backdrop-blur-sm" // blur-sm est mieux pour Firefox que md/lg
        onClick={busy ? undefined : onClose}
      />

      {/* Card Container */}
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 10 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.95, y: 10 }}
        transition={{ type: "spring", duration: 0.5, bounce: 0.3 }}
        className="relative z-10 w-full max-w-2xl overflow-hidden rounded-[2rem] border border-slate-200 bg-white shadow-2xl shadow-slate-200/50 will-change-transform"
      >
        {/* Header with decorative background */}
        <div className="relative border-b border-slate-100 px-8 py-6 bg-slate-50/50">
           {/* Close Button */}
           <button
            onClick={onClose}
            disabled={busy}
            className="absolute right-6 top-6 rounded-full p-2 text-slate-400 transition-colors hover:bg-slate-200 hover:text-black active:scale-95 outline-none"
          >
            <X size={20} />
          </button>

          <div className="flex items-center gap-3 mb-2">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-black text-white shadow-md shadow-black/20">
              <Sparkles size={18} />
            </div>
            <h3 className="text-xl font-bold tracking-tight text-slate-900">
              New Idea
            </h3>
          </div>
          <p className="text-sm text-slate-500 max-w-md leading-relaxed ml-1">
             Share a function idea you'd like to see implemented. 
          </p>
        </div>

        {/* Form Body */}
        <div className="px-8 py-8 space-y-6 bg-white">
          
          {/* Title Input */}
          <div className="space-y-1.5">
            <label htmlFor="idea-title" className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-400 ml-1">
              <Type size={12} /> Function Title
            </label>
            <input
              id="idea-title"
              className={cls(
                inputBaseClass,
                "text-base font-semibold tracking-tight h-12",
                invalidTitle ? errorInputClass : "border-slate-200"
              )}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. YouTube Summarizer Agent"
              autoFocus
              disabled={busy}
              spellCheck={false}
              autoComplete="off"
              maxLength={200}
            />
            {invalidTitle && (
              <motion.p initial={{opacity:0, y:-5}} animate={{opacity:1, y:0}} className="ml-1 text-[11px] font-medium text-red-500">
                Title is too short.
              </motion.p>
            )}
          </div>

          {/* Description Input */}
          <div className="space-y-1.5">
             <label htmlFor="idea-desc" className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-400 ml-1">
              <AlignLeft size={12} /> Details
            </label>
            <textarea
              id="idea-desc"
              className={cls(
                inputBaseClass,
                "min-h-[120px] resize-none leading-relaxed",
                invalidDesc ? errorInputClass : "border-slate-200"
              )}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="What inputs does it take? What should it return? Describe the expected behavior..."
              disabled={busy}
              maxLength={4000}
            />
             {invalidDesc && (
              <motion.p initial={{opacity:0, y:-5}} animate={{opacity:1, y:0}} className="ml-1 text-[11px] font-medium text-red-500">
                Description helps others understand your idea.
              </motion.p>
            )}
          </div>

          {/* Tags Input */}
          <div className="space-y-1.5">
            <label htmlFor="idea-tags" className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-400 ml-1">
              <Tag size={12} /> Tags
            </label>
            <input
              id="idea-tags"
              className={cls(inputBaseClass, "border-slate-200")}
              value={tagsText}
              onChange={(e) => setTagsText(e.target.value)}
              placeholder="pdf, image, ai..."
              disabled={busy}
            />
            
            {/* Tag Pills Display */}
            <div className="min-h-[24px] mt-2">
              {tags.length > 0 ? (
                <div className="flex flex-wrap gap-1.5 animate-in fade-in slide-in-from-top-1 duration-300">
                  {tags.map((t) => (
                    <TagPill key={t} t={t} />
                  ))}
                </div>
              ) : (
                <span className="text-xs text-slate-300 ml-1 italic">
                  Tags allow better discovery.
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-3 px-8 py-6 bg-slate-50 border-t border-slate-100">
          <button
            onClick={onClose}
            disabled={busy}
            type="button"
            className="px-5 py-2.5 rounded-full text-sm font-semibold text-slate-600 hover:text-black hover:bg-slate-200 transition-all active:scale-95 disabled:opacity-50"
          >
            Cancel
          </button>
          
          <button
            onClick={submit}
            disabled={!canSubmit}
            type="button"
            className={cls(
              "relative inline-flex items-center justify-center gap-2 px-8 py-2.5 rounded-full text-sm font-bold text-white shadow-lg shadow-black/20 transition-all",
              "bg-black hover:bg-slate-800 hover:-translate-y-0.5 active:translate-y-0",
              "disabled:opacity-50 disabled:shadow-none disabled:hover:translate-y-0 disabled:cursor-not-allowed"
            )}
          >
            {busy && <Loader2 size={16} className="animate-spin" />}
            {busy ? "Creating..." : "Submit Idea"}
          </button>
        </div>
      </motion.div>
    </div>
  );
}