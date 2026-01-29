// src/pages/editor/modelCaching/ModelCachingModal.jsx
// Modal for enabling/confirming Model Caching activation
// Design: Monochrome elegant dopamine style matching Functory's aesthetic

import React, { useState, useMemo, useEffect, useRef } from "react";
// eslint-disable-next-line no-unused-vars
import { motion, AnimatePresence } from "framer-motion";
import {
  Zap,
  X,
  Clock,
  Server,
  CheckCircle2,
  AlertCircle,
  ChevronDown,
  Sparkles,
  Download,
} from "lucide-react";
import { calculateCachingPrice } from "./detectModelUsage";

/**
 * ModelCachingModal - Confirmation modal for enabling model caching
 * Monochrome design with dopamine animations
 */
export default function ModelCachingModal({
  open,
  onClose,
  onConfirm,
  analysis,
}) {
  const [acknowledged, setAcknowledged] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [customSizeGb, setCustomSizeGb] = useState(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (open) {
      setAcknowledged(false);
      setShowAdvanced(false);
      setCustomSizeGb(null);
    }
  }, [open]);

  const pricing = useMemo(() => {
    const size = customSizeGb ?? analysis?.estimatedSizeGb ?? 0;
    return calculateCachingPrice(size);
  }, [customSizeGb, analysis?.estimatedSizeGb]);

  const handleConfirm = () => {
    if (!acknowledged) return;

    onConfirm({
      estimatedSizeGb: customSizeGb ?? analysis?.estimatedSizeGb ?? 0,
      detectedModels: analysis?.modelHints ?? [],
      userConfirmedPricing: true,
    });
  };

  if (!open) return null;

  const benefits = [
    {
      icon: Zap,
      title: "No cold starts",
      description: "Model stays warm in GPU memory, ready for instant inference",
    },
    {
      icon: Download,
      title: "Skip downloads",
      description: "No more waiting for multi-GB model downloads on each run",
    },
    {
      icon: Server,
      title: "GPU-optimized",
      description: "Stored on high-performance compute for fastest loading",
    },
  ];

  return (
    <div className="fixed inset-0 z-[999] flex items-center justify-center p-4">
      {/* Backdrop with subtle animation */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
        className="absolute inset-0 bg-black/50 backdrop-blur-sm"
      />

      {/* Modal */}
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.95, y: 20 }}
        transition={{ type: "spring", damping: 25, stiffness: 300 }}
        onClick={(e) => e.stopPropagation()}
        className="relative z-10 w-full max-w-lg bg-white rounded-2xl shadow-2xl border border-slate-200/60 overflow-hidden"
      >
        {/* Header */}
        <div className="px-6 py-5 border-b border-slate-100 bg-gradient-to-r from-slate-50 to-white">
          <div className="flex items-center gap-4">
            <motion.div
              initial={{ rotate: -180, scale: 0 }}
              animate={{ rotate: 0, scale: 1 }}
              transition={{ type: "spring", damping: 15, stiffness: 200, delay: 0.1 }}
              className="p-2.5 bg-slate-900 rounded-xl text-white shadow-lg shadow-slate-900/25"
            >
              <Zap size={20} fill="currentColor" />
            </motion.div>
            <div className="flex-1">
              <motion.h3
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.15 }}
                className="text-lg font-bold text-slate-900"
              >
                Enable Model Caching
              </motion.h3>
              <motion.p
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.2 }}
                className="text-xs text-slate-500"
              >
                Keep your ML models warm and ready
              </motion.p>
            </div>

            {/* Close button */}
            <button
              onClick={onClose}
              className="p-2 rounded-xl text-slate-400 hover:text-slate-900 hover:bg-slate-100 transition-all"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="px-6 py-6 space-y-6 max-h-[60vh] overflow-y-auto">
          {/* Benefits */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
          >
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
              What you get
            </label>
            <div className="space-y-3">
              {benefits.map((benefit, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.25 + i * 0.05 }}
                  className="flex items-start gap-3 p-3 bg-slate-50 rounded-xl border border-slate-100 hover:border-slate-200 transition-all"
                >
                  <div className="p-2 bg-white rounded-lg border border-slate-200 shadow-sm">
                    <benefit.icon size={16} className="text-slate-700" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      {benefit.title}
                    </p>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {benefit.description}
                    </p>
                  </div>
                </motion.div>
              ))}
            </div>
          </motion.div>

          {/* Detected models */}
          {analysis?.modelHints?.length > 0 && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.35 }}
            >
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
                Detected Models
              </label>
              <div className="flex flex-wrap gap-2">
                {analysis.modelHints.slice(0, 5).map((hint, i) => (
                  <motion.span
                    key={i}
                    initial={{ opacity: 0, scale: 0.8 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ delay: 0.4 + i * 0.03 }}
                    className="px-3 py-1.5 bg-slate-900 text-white text-xs font-mono rounded-lg"
                  >
                    {hint.length > 25 ? hint.slice(0, 25) + "..." : hint}
                  </motion.span>
                ))}
                {analysis.modelHints.length > 5 && (
                  <span className="px-3 py-1.5 bg-slate-100 text-slate-500 text-xs rounded-lg">
                    +{analysis.modelHints.length - 5} more
                  </span>
                )}
              </div>
            </motion.div>
          )}

          {/* Pricing Card */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.4 }}
          >
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
              Pricing
            </label>
            <div className="bg-slate-50 rounded-2xl border-2 border-slate-200 p-5">
              <div className="grid grid-cols-2 gap-4 mb-4">
                <div className="text-center p-3 bg-white rounded-xl border border-slate-100">
                  <div className="text-2xl font-bold text-slate-900 font-mono">
                    {(customSizeGb ?? analysis?.estimatedSizeGb ?? 0).toFixed(1)}
                  </div>
                  <div className="text-xs text-slate-500 uppercase tracking-wide font-medium mt-1">
                    GB Estimated
                  </div>
                </div>
                <div className="text-center p-3 bg-white rounded-xl border border-slate-100">
                  {pricing.isFree ? (
                    <>
                      <div className="text-2xl font-bold text-slate-900">
                        Free
                      </div>
                      <div className="text-xs text-slate-500 uppercase tracking-wide font-medium mt-1">
                        1GB Included
                      </div>
                    </>
                  ) : (
                    <>
                      <div className="text-2xl font-bold text-slate-900 font-mono">
                        ${pricing.monthlyCost}
                      </div>
                      <div className="text-xs text-slate-500 uppercase tracking-wide font-medium mt-1">
                        Per Month
                      </div>
                    </>
                  )}
                </div>
              </div>

              <div className="space-y-2 text-sm">
                <div className="flex items-center justify-between py-2 border-t border-slate-200">
                  <span className="text-slate-600">Free tier</span>
                  <span className="font-semibold text-slate-900">1 GB included</span>
                </div>
                <div className="flex items-center justify-between py-2 border-t border-slate-200">
                  <span className="text-slate-600">Additional storage</span>
                  <span className="font-mono text-slate-900">$0.20/GB/month</span>
                </div>
                {pricing.billableGb > 0 && (
                  <div className="flex items-center justify-between py-2 border-t border-slate-200">
                    <span className="text-slate-600">Billable storage</span>
                    <span className="font-mono text-slate-900">{pricing.billableGb.toFixed(1)} GB</span>
                  </div>
                )}
              </div>
            </div>
          </motion.div>

          {/* Advanced options */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.45 }}
          >
            <button
              onClick={() => setShowAdvanced(!showAdvanced)}
              className="w-full flex items-center justify-between px-4 py-2.5 text-sm text-slate-500 hover:text-slate-700 hover:bg-slate-50 rounded-xl transition-all"
            >
              <span className="font-medium">Advanced options</span>
              <motion.div
                animate={{ rotate: showAdvanced ? 180 : 0 }}
                transition={{ duration: 0.2 }}
              >
                <ChevronDown size={16} />
              </motion.div>
            </button>

            <AnimatePresence>
              {showAdvanced && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="overflow-hidden"
                >
                  <div className="pt-3 space-y-3">
                    <div className="flex items-center justify-between">
                      <label className="text-sm text-slate-600">
                        Custom size estimate (GB)
                      </label>
                      <input
                        ref={inputRef}
                        type="number"
                        min="0.1"
                        step="0.1"
                        value={customSizeGb ?? analysis?.estimatedSizeGb ?? 0}
                        onChange={(e) => setCustomSizeGb(parseFloat(e.target.value) || 0)}
                        className="w-24 px-3 py-2 text-sm font-mono bg-slate-50 border-2 border-slate-200 rounded-xl focus:outline-none focus:border-slate-900 transition-all"
                      />
                    </div>
                    <p className="text-xs text-slate-400">
                      Adjust if your actual model size differs from our estimate.
                    </p>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>

          {/* Acknowledgment checkbox */}
          <motion.label
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.5 }}
            className="flex items-start gap-3 cursor-pointer group p-3 rounded-xl hover:bg-slate-50 transition-all"
          >
            <div className="relative mt-0.5">
              <input
                type="checkbox"
                checked={acknowledged}
                onChange={(e) => setAcknowledged(e.target.checked)}
                className="peer sr-only"
              />
              <motion.div
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                className={`w-5 h-5 rounded-lg border-2 transition-all flex items-center justify-center ${
                  acknowledged
                    ? "border-slate-900 bg-slate-900"
                    : "border-slate-300 bg-white"
                }`}
              >
                {acknowledged && (
                  <motion.div
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    transition={{ type: "spring", stiffness: 500, damping: 25 }}
                  >
                    <CheckCircle2 size={14} className="text-white" />
                  </motion.div>
                )}
              </motion.div>
            </div>
            <span className="text-sm text-slate-600 group-hover:text-slate-800 transition-colors">
              I understand pricing. First 1 GB is free, then ${pricing.pricePerGbMonth}/GB/month.
            </span>
          </motion.label>

          {/* Status notice */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.55 }}
            className="flex items-start gap-3 px-4 py-3 bg-slate-100 border border-slate-200 rounded-xl"
          >
            <AlertCircle size={18} className="text-slate-600 mt-0.5 shrink-0" />
            <div className="text-xs text-slate-600">
              <strong className="text-slate-900">Status: Pending</strong>
              <p className="mt-0.5">
                Backend integration coming soon. Your settings will activate automatically.
              </p>
            </div>
          </motion.div>
        </div>

        {/* Footer */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.6 }}
          className="px-6 py-4 border-t border-slate-100 bg-slate-50/80 flex items-center justify-end gap-3"
        >
          <button
            onClick={onClose}
            className="px-5 py-2.5 text-sm font-semibold text-slate-600 hover:text-slate-900 hover:bg-slate-200/50 rounded-xl transition-all"
          >
            Cancel
          </button>

          <motion.button
            onClick={handleConfirm}
            disabled={!acknowledged}
            whileHover={acknowledged ? { scale: 1.03, y: -1 } : {}}
            whileTap={acknowledged ? { scale: 0.97 } : {}}
            className={`group relative inline-flex items-center gap-2 px-6 py-2.5 text-sm font-bold rounded-xl transition-all duration-300 overflow-hidden ${
              acknowledged
                ? "text-white bg-slate-900 shadow-lg shadow-slate-900/25 hover:shadow-xl hover:shadow-slate-900/30"
                : "text-slate-400 bg-slate-200 cursor-not-allowed"
            }`}
          >
            {acknowledged && (
              <span className="absolute inset-0 bg-gradient-to-r from-slate-800 via-slate-700 to-slate-800 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
            )}
            <motion.div
              className="relative"
              animate={acknowledged ? { rotate: [0, 15, -15, 0] } : {}}
              transition={{ duration: 0.5, repeat: Infinity, repeatDelay: 2 }}
            >
              <Zap size={16} fill={acknowledged ? "currentColor" : "none"} />
            </motion.div>
            <span className="relative">Enable Caching</span>
          </motion.button>
        </motion.div>
      </motion.div>
    </div>
  );
}

/**
 * Simpler confirmation modal for disabling caching
 */
export function DisableCachingModal({ open, onClose, onConfirm }) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[999] flex items-center justify-center p-4">
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
        className="absolute inset-0 bg-black/50"
      />

      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 10 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.95, y: 10 }}
        transition={{ type: "spring", stiffness: 350, damping: 25 }}
        onClick={(e) => e.stopPropagation()}
        className="relative z-10 w-full max-w-sm bg-white rounded-2xl shadow-2xl border border-slate-200/60 overflow-hidden"
      >
        <div className="px-6 py-5 border-b border-slate-100 bg-gradient-to-r from-slate-50 to-white">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-slate-100 rounded-xl">
              <Clock size={20} className="text-slate-600" />
            </div>
            <h3 className="text-lg font-bold text-slate-900">
              Disable Caching?
            </h3>
          </div>
        </div>

        <div className="px-6 py-5">
          <p className="text-sm text-slate-600">
            Your cached models will be removed. Future runs may experience cold starts again.
          </p>
        </div>

        <div className="px-6 py-4 border-t border-slate-100 bg-slate-50/80 flex justify-end gap-3">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-200/50 rounded-xl transition-all"
          >
            Keep Enabled
          </button>
          <motion.button
            onClick={onConfirm}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="px-4 py-2 text-sm font-bold text-slate-900 bg-slate-200 hover:bg-slate-300 rounded-xl transition-all"
          >
            Disable
          </motion.button>
        </div>
      </motion.div>
    </div>
  );
}
