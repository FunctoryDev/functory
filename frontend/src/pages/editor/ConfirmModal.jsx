import React from "react";
import { createPortal } from "react-dom";
import { motion, AnimatePresence } from "framer-motion";
import { AlertCircle, X } from "lucide-react";

export default function ConfirmModal({
  open,
  title = "Confirmation",
  message,
  confirmText = "Delete",
  cancelText = "Cancel",
  onConfirm,
  onCancel,
}) {
  // On utilise un Portal pour rendre le modal directement dans le body,
  // en dehors de tout container parent qui pourrait avoir overflow: hidden
  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4">
          {/* Overlay - Optimisé Firefox (pas de backdrop-blur lourd, juste opacité) */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            onClick={onCancel}
            className="absolute inset-0 bg-black/50 cursor-pointer"
          />

          {/* Modal Container */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            transition={{
              type: "spring",
              stiffness: 350,
              damping: 25,
              duration: 0.3,
            }}
            className="relative w-full max-w-sm overflow-hidden bg-white border border-slate-100 rounded-[2rem] shadow-2xl z-10"
          >
            {/* Header Décoratif */}
            <div className="relative bg-slate-50/50 px-6 py-6 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="flex items-center justify-center h-10 w-10 rounded-full bg-red-50 text-red-500 border border-red-100 shadow-sm">
                  <AlertCircle size={20} strokeWidth={2.5} />
                </div>
                <h3 className="text-lg font-bold text-slate-900 tracking-tight">
                  {title}
                </h3>
              </div>
              
              {/* Bouton croix discret pour fermer */}
              <button 
                onClick={onCancel}
                className="text-slate-400 hover:text-slate-900 transition-colors"
              >
                <X size={20} />
              </button>
            </div>

            {/* Corps du message */}
            <div className="px-6 py-6">
              <p className="text-slate-500 text-sm leading-relaxed font-medium">
                {message}
              </p>
            </div>

            {/* Footer avec Actions */}
            <div className="px-6 pb-6 flex items-center justify-end gap-3">
              <button
                onClick={onCancel}
                className="px-5 py-2.5 rounded-xl text-sm font-bold text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition-all duration-200"
                type="button"
              >
                {cancelText}
              </button>
              
              <button
                onClick={onConfirm}
                className="px-6 py-2.5 rounded-xl text-sm font-bold text-white bg-red-600 hover:bg-red-700 active:scale-95 transition-all duration-200 shadow-lg shadow-red-500/20 border border-red-500"
                type="button"
              >
                {confirmText}
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>,
    document.body
  );
}