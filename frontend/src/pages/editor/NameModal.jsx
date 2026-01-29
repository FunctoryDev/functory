import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion"; // Assure-toi d'avoir framer-motion installé (comme dans ta Home)
import { X, Check, Sparkles } from "lucide-react"; // J'ajoute quelques icônes pour le style

export default function NameModal({
  open,
  title = "New item",
  label = "Name",
  placeholder = "",
  initialValue = "",
  confirmText = "Create",
  cancelText = "Cancel",
  onSubmit,
  onCancel,
}) {
  const [value, setValue] = useState(initialValue || "");

  useEffect(() => {
    if (open) setValue(initialValue || "");
  }, [open, initialValue]);

  const submit = () => onSubmit?.(value);

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 sm:p-6">
          {/* OPTIMISATION FIREFOX : 
            J'utilise bg-slate-900/60 au lieu d'un gros backdrop-blur sur tout l'écran.
            Cela garde le côté sombre/focus sans tuer le GPU sur Firefox.
          */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="absolute inset-0 bg-slate-900/60 transition-colors"
            onClick={onCancel}
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            transition={{ 
              type: "spring", 
              damping: 25, 
              stiffness: 350,
              duration: 0.4
            }}
            className="relative w-full max-w-md overflow-hidden rounded-2xl bg-white shadow-2xl shadow-slate-900/20 ring-1 ring-slate-900/5"
          >
            {/* Header avec un léger dégradé décoratif subtil */}
            <div className="relative px-6 py-5 border-b border-slate-100 flex items-center justify-between bg-gradient-to-r from-white to-slate-50/50">
              <div className="flex items-center gap-2">
                <div className="flex items-center justify-center w-8 h-8 rounded-full bg-slate-100 border border-slate-200 text-slate-600">
                    <Sparkles size={14} className="text-black" />
                </div>
                <h3 className="text-lg font-bold tracking-tight text-slate-900">
                  {title}
                </h3>
              </div>
              <button 
                onClick={onCancel} 
                className="text-slate-400 hover:text-slate-600 hover:bg-slate-100 p-1 rounded-full transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            {/* Content Area */}
            <div className="px-6 py-8">
              <label className="block text-xs font-bold uppercase tracking-widest text-slate-500 mb-2.5 ml-1">
                {label}
              </label>
              <div className="relative group">
                <input
                  autoFocus
                  value={value}
                  onChange={(e) => setValue(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") submit();
                    if (e.key === "Escape") onCancel?.();
                  }}
                  placeholder={placeholder}
                  className="w-full bg-slate-50 text-slate-900 font-medium placeholder:text-slate-400 border border-slate-200 rounded-xl px-4 py-3.5 outline-none focus:ring-2 focus:ring-black/5 focus:border-black transition-all duration-300 shadow-sm group-hover:bg-white"
                />
              </div>
            </div>

            {/* Footer Actions */}
            <div className="px-6 py-5 bg-slate-50/80 border-t border-slate-100 flex items-center justify-end gap-3 backdrop-blur-sm">
              <button
                onClick={onCancel}
                type="button"
                className="px-4 py-2.5 text-sm font-semibold text-slate-600 hover:text-slate-900 hover:bg-white rounded-lg border border-transparent hover:border-slate-200 hover:shadow-sm transition-all duration-200"
              >
                {cancelText}
              </button>
              <button
                onClick={submit}
                type="button"
                className="inline-flex items-center gap-2 px-6 py-2.5 text-sm font-bold text-white bg-black rounded-lg hover:bg-slate-800 focus:ring-2 focus:ring-slate-400 focus:ring-offset-2 transition-all duration-200 shadow-lg shadow-slate-900/10 active:scale-95"
              >
                <span>{confirmText}</span>
                <Check size={14} strokeWidth={3} />
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}