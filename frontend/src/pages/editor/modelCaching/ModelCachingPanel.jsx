// src/pages/editor/modelCaching/ModelCachingPanel.jsx
// Settings panel for Model Caching in the editor sidebar
// Design: Monochrome elegant dopamine style matching Functory's aesthetic

import React, { useState, useMemo, useEffect } from "react";
// eslint-disable-next-line no-unused-vars
import { motion, AnimatePresence } from "framer-motion";
import {
  Zap,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  Clock,
  AlertCircle,
  HelpCircle,
} from "lucide-react";
import { calculateCachingPrice } from "./detectModelUsage";
import {
  getCachingSettings,
  getCachingStatusSummary,
  disableCaching,
} from "./modelCachingStore";
import { DisableCachingModal } from "./ModelCachingModal";

/**
 * ModelCachingPanel - Settings panel for managing model caching
 * Monochrome design with dopamine animations
 */
export default function ModelCachingPanel({
  projectId,
  // eslint-disable-next-line no-unused-vars
  analysis,
  onOpenEnableModal,
  compact = false,
}) {
  const [isExpanded, setIsExpanded] = useState(true);
  const [showDisableModal, setShowDisableModal] = useState(false);
  const [showTooltip, setShowTooltip] = useState(false);
  const [settings, setSettings] = useState(null);

  // Load settings
  useEffect(() => {
    if (projectId) {
      setSettings(getCachingSettings(projectId));
    }
  }, [projectId]);

  // Refresh settings periodically (for status updates)
  useEffect(() => {
    if (!projectId) return;

    const interval = setInterval(() => {
      setSettings(getCachingSettings(projectId));
    }, 5000);

    return () => clearInterval(interval);
  }, [projectId]);

  const status = useMemo(() => {
    if (!projectId) return null;
    return getCachingStatusSummary(projectId);
  }, [settings, projectId]);

  const pricing = useMemo(() => {
    return calculateCachingPrice(settings?.estimatedSizeGb || 0);
  }, [settings?.estimatedSizeGb]);

  const handleToggle = () => {
    if (settings?.enabled) {
      setShowDisableModal(true);
    } else {
      onOpenEnableModal?.();
    }
  };

  const handleDisableConfirm = () => {
    disableCaching(projectId);
    setSettings(getCachingSettings(projectId));
    setShowDisableModal(false);
  };

  if (!projectId) return null;

  const statusConfig = {
    inactive: {
      icon: Zap,
      bgClass: "bg-slate-100",
      textClass: "text-slate-600",
      dotClass: "bg-slate-400",
    },
    pending: {
      icon: Clock,
      bgClass: "bg-slate-900",
      textClass: "text-white",
      dotClass: "bg-white animate-pulse",
    },
    active: {
      icon: CheckCircle2,
      bgClass: "bg-slate-900",
      textClass: "text-white",
      dotClass: "bg-white",
    },
    error: {
      icon: AlertCircle,
      bgClass: "bg-slate-200",
      textClass: "text-slate-700",
      dotClass: "bg-red-500",
    },
  };

  const currentStatus = statusConfig[status?.status || "inactive"];
  const StatusIcon = currentStatus.icon;

  return (
    <>
      <div className={`
        w-full bg-white rounded-2xl border border-slate-200/60 shadow-lg shadow-slate-200/50 overflow-hidden
        ${compact ? "text-xs" : ""}
      `}>
        {/* Header */}
        <button
          onClick={() => setIsExpanded(!isExpanded)}
          className="w-full px-4 py-3 border-b border-slate-100 bg-gradient-to-r from-slate-50 to-white flex items-center justify-between hover:from-slate-100 hover:to-slate-50 transition-all"
        >
          <div className="flex items-center gap-3">
            <motion.div
              whileHover={{ scale: 1.05, rotate: 5 }}
              className="p-2 bg-slate-900 rounded-xl text-white shadow shadow-slate-900/25"
            >
              <Zap size={14} fill="currentColor" />
            </motion.div>
            <div className="text-left">
              <h3 className="text-xs font-bold text-slate-900 tracking-tight">
                Model Caching
              </h3>
              <p className="text-[10px] text-slate-500">
                {settings?.enabled ? "Enabled" : "Disabled"}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Status badge */}
            <div className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full ${currentStatus.bgClass}`}>
              <div className={`w-1.5 h-1.5 rounded-full ${currentStatus.dotClass}`} />
              <span className={`text-[10px] font-bold uppercase tracking-wide ${currentStatus.textClass}`}>
                {status?.status === "pending" ? "Pending" : status?.status === "active" ? "Active" : "Off"}
              </span>
            </div>

            <motion.div
              animate={{ rotate: isExpanded ? 180 : 0 }}
              transition={{ duration: 0.2 }}
              className="text-slate-400"
            >
              <ChevronDown size={16} />
            </motion.div>
          </div>
        </button>

        {/* Expandable content */}
        <AnimatePresence>
          {isExpanded && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="overflow-hidden"
            >
              <div className="p-4 space-y-4">
                {/* Toggle row */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">
                      Enable Caching
                    </span>
                    <button
                      onMouseEnter={() => setShowTooltip(true)}
                      onMouseLeave={() => setShowTooltip(false)}
                      className="relative text-slate-400 hover:text-slate-600 transition-colors"
                    >
                      <HelpCircle size={14} />

                      {/* Tooltip */}
                      <AnimatePresence>
                        {showTooltip && (
                          <motion.div
                            initial={{ opacity: 0, y: 5 }}
                            animate={{ opacity: 1, y: 0 }}
                            exit={{ opacity: 0, y: 5 }}
                            className="absolute left-0 top-full mt-2 w-56 p-3 bg-slate-900 text-white text-xs rounded-xl shadow-xl z-50"
                          >
                            <p className="font-semibold mb-1">About Model Caching</p>
                            <p className="text-slate-300 leading-relaxed">
                              Keeps models on GPU-ready infrastructure. No cold starts, no downloads. First 1 GB free.
                            </p>
                            <div className="absolute -top-1.5 left-3 w-3 h-3 bg-slate-900 rotate-45" />
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </button>
                  </div>

                  {/* Toggle switch */}
                  <motion.button
                    onClick={handleToggle}
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    className={`
                      relative w-12 h-6 rounded-full transition-all duration-300
                      ${settings?.enabled
                        ? "bg-slate-900"
                        : "bg-slate-200 hover:bg-slate-300"
                      }
                    `}
                  >
                    <motion.div
                      initial={false}
                      animate={{ x: settings?.enabled ? 24 : 2 }}
                      transition={{ type: "spring", stiffness: 500, damping: 30 }}
                      className="absolute top-1 w-4 h-4 bg-white rounded-full shadow-sm"
                    />
                  </motion.button>
                </div>

                {/* Stats when enabled */}
                {settings?.enabled && (
                  <motion.div
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="space-y-3"
                  >
                    {/* Size and pricing stats */}
                    <div className="grid grid-cols-2 gap-3">
                      <div className="bg-slate-50 rounded-xl p-3 text-center border border-slate-100">
                        <div className="text-lg font-bold text-slate-900 font-mono">
                          {(settings?.estimatedSizeGb || 0).toFixed(1)}
                        </div>
                        <div className="text-[10px] text-slate-500 uppercase tracking-wide font-medium">
                          GB Cached
                        </div>
                      </div>
                      <div className="bg-slate-50 rounded-xl p-3 text-center border border-slate-100">
                        {pricing.isFree ? (
                          <>
                            <div className="text-lg font-bold text-slate-900">
                              Free
                            </div>
                            <div className="text-[10px] text-slate-500 uppercase tracking-wide font-medium">
                              1GB Included
                            </div>
                          </>
                        ) : (
                          <>
                            <div className="text-lg font-bold text-slate-900 font-mono">
                              ${pricing.monthlyCost}
                            </div>
                            <div className="text-[10px] text-slate-500 uppercase tracking-wide font-medium">
                              Per Month
                            </div>
                          </>
                        )}
                      </div>
                    </div>

                    {/* Cached models */}
                    {settings?.detectedModels?.length > 0 && (
                      <div>
                        <label className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-2">
                          Cached Models
                        </label>
                        <div className="flex flex-wrap gap-1.5">
                          {settings.detectedModels.slice(0, 3).map((model, i) => (
                            <span
                              key={i}
                              className="px-2 py-1 bg-slate-900 text-white text-[10px] font-mono rounded-lg"
                            >
                              {model.length > 20 ? model.slice(0, 20) + "..." : model}
                            </span>
                          ))}
                          {settings.detectedModels.length > 3 && (
                            <span className="px-2 py-1 bg-slate-100 text-slate-500 text-[10px] rounded-lg">
                              +{settings.detectedModels.length - 3}
                            </span>
                          )}
                        </div>
                      </div>
                    )}

                    {/* Status message */}
                    <div className={`
                      flex items-start gap-2 px-3 py-2.5 rounded-xl text-xs
                      ${status?.status === "pending"
                        ? "bg-slate-900 text-white"
                        : status?.status === "active"
                          ? "bg-slate-100 text-slate-700"
                          : "bg-slate-50 text-slate-600"
                      }
                    `}>
                      <StatusIcon size={14} className="mt-0.5 shrink-0" />
                      <div>
                        {status?.status === "pending" && (
                          <>
                            <strong>Pending activation</strong>
                            <p className="opacity-70 mt-0.5 text-[11px]">
                              Backend coming soon. Settings saved.
                            </p>
                          </>
                        )}
                        {status?.status === "active" && (
                          <>
                            <strong>Caching active</strong>
                            <p className="opacity-70 mt-0.5 text-[11px]">
                              Models cached and ready.
                            </p>
                          </>
                        )}
                        {status?.status === "error" && (
                          <>
                            <strong>Error</strong>
                            <p className="opacity-70 mt-0.5 text-[11px]">
                              Please try again.
                            </p>
                          </>
                        )}
                      </div>
                    </div>
                  </motion.div>
                )}

                {/* Info when disabled */}
                {!settings?.enabled && (
                  <motion.div
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="bg-slate-50 rounded-xl border border-slate-100 p-4"
                  >
                    <div className="flex items-start gap-3">
                      <div className="p-2 bg-white rounded-lg border border-slate-200 shadow-sm">
                        <Zap size={16} className="text-slate-700" />
                      </div>
                      <div className="flex-1">
                        <p className="text-sm font-semibold text-slate-900">
                          Speed up ML functions
                        </p>
                        <p className="text-xs text-slate-500 mt-1">
                          Cache models for instant loading. First 1 GB free.
                        </p>
                        <button
                          onClick={onOpenEnableModal}
                          className="mt-2 text-xs font-bold text-slate-900 hover:underline"
                        >
                          Learn more →
                        </button>
                      </div>
                    </div>
                  </motion.div>
                )}
              </div>

              {/* Footer */}
              <div className="px-4 py-2 border-t border-slate-100 bg-slate-50/80 text-[10px] text-slate-400 text-center">
                {settings?.enabled
                  ? "Applies to all runs of this function"
                  : "Enable to reduce cold start times"}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Disable confirmation modal */}
      <DisableCachingModal
        open={showDisableModal}
        onClose={() => setShowDisableModal(false)}
        onConfirm={handleDisableConfirm}
      />
    </>
  );
}

/**
 * Compact status indicator for tight spaces
 */
export function ModelCachingStatusBadge({ projectId }) {
  const status = useMemo(() => {
    if (!projectId) return null;
    return getCachingStatusSummary(projectId);
  }, [projectId]);

  if (!status?.isEnabled) return null;

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      className="inline-flex items-center gap-1.5 px-2 py-1 rounded-full text-[10px] font-bold bg-slate-900 text-white shadow shadow-slate-900/25"
    >
      <Zap size={10} fill="currentColor" />
      <span>Cached</span>
    </motion.div>
  );
}
