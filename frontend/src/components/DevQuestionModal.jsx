// src/components/DevQuestionModal.jsx
import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { motion, AnimatePresence } from "framer-motion";
import { X } from "lucide-react";
import { apiFetch, useAuth } from "@/App";

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

function DevQuestionModal({ open, onClose, onAnswer }) {
  const [canPortal, setCanPortal] = useState(false);
  const [saving, setSaving] = useState(false);
  const { jwt } = useAuth();

  useEffect(() => {
    if (typeof document !== "undefined") setCanPortal(true);
  }, []);

  const handleAnswer = async (isDev) => {
    if (saving) return;
    setSaving(true);

    try {
      await apiFetch("/me/settings", {
        method: "PATCH",
        jwt,
        json: { "ui.is_developer": isDev },
      });
      window.dispatchEvent(new CustomEvent("functory:settings:refresh"));
    } catch (err) {
      console.error("Failed to save preference:", err);
    }

    setSaving(false);
    onAnswer?.(isDev);
    onClose?.();
  };

  const handleClose = () => {
    onClose?.();
  };

  if (!canPortal) return null;

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.3 }}
          onClick={handleClose}
          className="fixed inset-0 z-[80] flex items-center justify-center bg-black/10 backdrop-blur-[2px]"
        >
          {/* Modal Card */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 20, filter: "blur(10px)" }}
            animate={{ opacity: 1, scale: 1, y: 0, filter: "blur(0px)" }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
            onClick={(e) => e.stopPropagation()}
            className="relative w-full max-w-xs mx-4 z-10"
          >
            <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl shadow-black/10">

              {/* Close Button */}
              <button
                onClick={handleClose}
                className="absolute top-3 right-3 p-1.5 text-slate-300 hover:text-slate-500 rounded-full transition-colors z-20"
              >
                <X size={16} />
              </button>

              <div className="p-8 flex flex-col items-center text-center">

                {/* Intro text */}
                <motion.p
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: 0.1, duration: 0.4 }}
                  className="text-slate-400 text-xs uppercase tracking-widest mb-4"
                >
                  A little question before beginning
                </motion.p>

                {/* Question */}
                <motion.h2
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.15, duration: 0.5, ease: EASE_OUT_EXPO }}
                  className="text-2xl font-semibold text-black tracking-tight mb-8"
                >
                  Do you code?
                </motion.h2>

                {/* Buttons - equal styling */}
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.25, duration: 0.5, ease: EASE_OUT_EXPO }}
                  className="w-full flex gap-3"
                >
                  <button
                    onClick={() => handleAnswer(false)}
                    disabled={saving}
                    className="flex-1 rounded-xl bg-slate-100 border border-slate-200 px-6 py-3.5 text-black font-medium transition-all hover:bg-slate-200 disabled:opacity-50"
                  >
                    No
                  </button>

                  <button
                    onClick={() => handleAnswer(true)}
                    disabled={saving}
                    className="flex-1 rounded-xl bg-slate-100 border border-slate-200 px-6 py-3.5 text-black font-medium transition-all hover:bg-slate-200 disabled:opacity-50"
                  >
                    Yes
                  </button>
                </motion.div>

              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}

export default DevQuestionModal;
