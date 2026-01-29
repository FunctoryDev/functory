// src/pages/editor/modelCaching/ModelCachingCallout.jsx
// Non-intrusive callout suggesting model caching when ML patterns are detected
// Design: Monochrome elegant dopamine style matching Functory's aesthetic

import React, { useState, useMemo } from "react";
// eslint-disable-next-line no-unused-vars
import { motion, AnimatePresence } from "framer-motion";
import {
  Zap,
  X,
  ChevronRight,
  Sparkles,
} from "lucide-react";
import { calculateCachingPrice } from "./detectModelUsage";

/**
 * ModelCachingCallout - A suggestion callout that appears when ML model usage is detected
 * Monochrome design with dopamine animations
 */
export default function ModelCachingCallout({
  analysis,
  onEnable,
  onDismiss,
  onLearnMore,
  variant = "sidebar",
}) {
  const [isHovered, setIsHovered] = useState(false);
  const [showDetails, setShowDetails] = useState(false);

  const pricing = useMemo(() => {
    return calculateCachingPrice(analysis?.estimatedSizeGb || 0);
  }, [analysis?.estimatedSizeGb]);

  if (!analysis || !analysis.shouldSuggest) {
    return null;
  }

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0, y: 10, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: -10, scale: 0.98 }}
        transition={{ type: "spring", stiffness: 400, damping: 30 }}
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
        className="w-full"
      >
        {/* Main Card - Monochrome Style */}
        <div className="relative overflow-hidden rounded-2xl border-2 border-slate-200 bg-white shadow-lg shadow-slate-200/50 hover:shadow-xl hover:border-slate-300 transition-all duration-300">

          {/* Animated background gradient on hover */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: isHovered ? 0.03 : 0 }}
            className="absolute inset-0 bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 pointer-events-none"
          />

          {/* Close button */}
          <button
            onClick={onDismiss}
            className="absolute top-3 right-3 p-1.5 rounded-lg text-slate-400 hover:text-slate-900 hover:bg-slate-100 transition-all z-10"
            title="Dismiss"
          >
            <X size={14} />
          </button>

          {/* Content */}
          <div className="relative p-4">
            {/* Header with icon */}
            <div className="flex items-start gap-3 mb-4">
              <motion.div
                animate={isHovered ? { scale: [1, 1.1, 1], rotate: [0, 5, -5, 0] } : {}}
                transition={{ duration: 0.5 }}
                className="p-2.5 bg-slate-900 rounded-xl text-white shadow-lg shadow-slate-900/25"
              >
                <Zap size={18} fill="currentColor" />
              </motion.div>

              <div className="flex-1 min-w-0 pr-6">
                <h4 className="text-sm font-bold text-slate-900 tracking-tight">
                  Accelerate with Model Caching
                </h4>
                <p className="text-xs text-slate-500 mt-0.5">
                  ML model detected — eliminate cold starts
                </p>
              </div>
            </div>

            {/* Stats row */}
            <div className="grid grid-cols-3 gap-2 mb-4">
              <motion.div
                whileHover={{ scale: 1.02, y: -1 }}
                className="bg-slate-50 rounded-xl p-2.5 text-center border border-slate-100"
              >
                <div className="text-lg font-bold text-slate-900 font-mono">
                  {analysis.estimatedSizeGb.toFixed(1)}
                </div>
                <div className="text-[10px] text-slate-500 uppercase tracking-wide font-medium">
                  GB Model
                </div>
              </motion.div>

              <motion.div
                whileHover={{ scale: 1.02, y: -1 }}
                className="bg-slate-50 rounded-xl p-2.5 text-center border border-slate-100"
              >
                <div className="text-lg font-bold text-slate-900">
                  ~10x
                </div>
                <div className="text-[10px] text-slate-500 uppercase tracking-wide font-medium">
                  Faster
                </div>
              </motion.div>

              <motion.div
                whileHover={{ scale: 1.02, y: -1 }}
                className="bg-slate-50 rounded-xl p-2.5 text-center border border-slate-100"
              >
                {pricing.isFree ? (
                  <>
                    <div className="text-lg font-bold text-slate-900">
                      Free
                    </div>
                    <div className="text-[10px] text-slate-500 uppercase tracking-wide font-medium">
                      1GB incl.
                    </div>
                  </>
                ) : (
                  <>
                    <div className="text-lg font-bold text-slate-900 font-mono">
                      ${pricing.monthlyCost}
                    </div>
                    <div className="text-[10px] text-slate-500 uppercase tracking-wide font-medium">
                      /month
                    </div>
                  </>
                )}
              </motion.div>
            </div>

            {/* Detected models hint (collapsible) */}
            {analysis.modelHints.length > 0 && (
              <>
                <button
                  onClick={() => setShowDetails(!showDetails)}
                  className="w-full flex items-center justify-between text-xs text-slate-500 hover:text-slate-700 mb-3 py-1.5 px-2 rounded-lg hover:bg-slate-50 transition-all"
                >
                  <span className="flex items-center gap-1.5 font-medium">
                    <Sparkles size={12} />
                    {analysis.modelHints.length} model{analysis.modelHints.length > 1 ? "s" : ""} detected
                  </span>
                  <motion.div
                    animate={{ rotate: showDetails ? 90 : 0 }}
                    transition={{ duration: 0.2 }}
                  >
                    <ChevronRight size={14} />
                  </motion.div>
                </button>

                <AnimatePresence>
                  {showDetails && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.2 }}
                      className="overflow-hidden mb-3"
                    >
                      <div className="bg-slate-900 rounded-xl p-3 max-h-24 overflow-y-auto">
                        {analysis.modelHints.slice(0, 5).map((hint, i) => (
                          <div
                            key={i}
                            className="text-[11px] font-mono text-slate-300 truncate py-0.5"
                          >
                            {hint}
                          </div>
                        ))}
                        {analysis.modelHints.length > 5 && (
                          <div className="text-[11px] text-slate-500 mt-1">
                            +{analysis.modelHints.length - 5} more...
                          </div>
                        )}
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </>
            )}

            {/* Action button */}
            <motion.button
              onClick={onEnable}
              whileHover={{ scale: 1.02, y: -1 }}
              whileTap={{ scale: 0.98 }}
              className="group relative w-full flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-sm font-bold text-white bg-slate-900 shadow-lg shadow-slate-900/25 hover:shadow-xl hover:shadow-slate-900/30 transition-all duration-300 overflow-hidden"
            >
              {/* Hover gradient effect */}
              <span className="absolute inset-0 bg-gradient-to-r from-slate-800 via-slate-700 to-slate-800 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />

              <motion.div
                className="relative"
                animate={isHovered ? { rotate: [0, 15, -15, 0] } : {}}
                transition={{ duration: 0.5 }}
              >
                <Zap size={16} fill="currentColor" />
              </motion.div>
              <span className="relative">Enable Model Caching</span>
            </motion.button>

            {/* Learn more link */}
            {onLearnMore && (
              <button
                onClick={onLearnMore}
                className="w-full mt-2 py-2 text-xs font-medium text-slate-500 hover:text-slate-900 transition-colors"
              >
                Learn more about pricing
              </button>
            )}
          </div>
        </div>
      </motion.div>
    </AnimatePresence>
  );
}

/**
 * Compact version for inline display
 */
export function ModelCachingCalloutCompact({
  analysis,
  onEnable,
  onDismiss,
}) {
  if (!analysis || !analysis.shouldSuggest) return null;

  const pricing = calculateCachingPrice(analysis?.estimatedSizeGb || 0);

  return (
    <motion.div
      initial={{ opacity: 0, x: -10 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -10 }}
      className="flex items-center gap-3 px-3 py-2.5 bg-white border-2 border-slate-200 hover:border-slate-300 rounded-xl shadow-sm hover:shadow-md transition-all"
    >
      <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-slate-900 text-white shadow shadow-slate-900/25">
        <Zap size={14} fill="currentColor" />
      </div>

      <div className="flex-1 min-w-0">
        <p className="text-xs font-bold text-slate-900 truncate">
          Accelerate ML model loading
        </p>
        <p className="text-[10px] text-slate-500 font-medium">
          {pricing.isFree ? "Free for your model size" : `From $${pricing.monthlyCost}/mo`}
        </p>
      </div>

      <div className="flex items-center gap-1.5">
        <motion.button
          onClick={onEnable}
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          className="px-3 py-1.5 text-xs font-bold text-white bg-slate-900 hover:bg-slate-800 rounded-lg shadow shadow-slate-900/25 transition-all"
        >
          Enable
        </motion.button>
        <button
          onClick={onDismiss}
          className="p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition-all"
        >
          <X size={12} />
        </button>
      </div>
    </motion.div>
  );
}
