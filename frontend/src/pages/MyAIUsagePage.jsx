// src/pages/MyAIUsagePage.jsx
// Modern AI Usage Dashboard with fluid animations - Monochrome & Dopamine UI
// Includes admin controls for modifying limits

import React, { useState, useRef, useMemo, useCallback } from "react";
import { motion, AnimatePresence, useInView } from "framer-motion";
import {
  Zap,
  Clock,
  TrendingUp,
  Activity,
  AlertTriangle,
  CheckCircle,
  XCircle,
  BarChart3,
  Layers,
  RefreshCw,
  Info,
  Sparkles,
  Shield,
  Plus,
  Pencil,
  Trash2,
  Save,
  X,
} from "lucide-react";

import { useAuth, useApi, apiFetch } from "@/app-ctx";
import { useSettings } from "@/settings";

// Animation constants
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

const STAGGER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.06 } }
};

// Animated background pattern
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 overflow-hidden">
    <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(0,0,0,0.03),transparent)]" />
    <div
      className="absolute h-full w-full"
      style={{
        backgroundImage: `
          linear-gradient(to right, rgba(0,0,0,0.02) 1px, transparent 1px),
          linear-gradient(to bottom, rgba(0,0,0,0.02) 1px, transparent 1px)
        `,
        backgroundSize: '40px 40px',
        maskImage: 'radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)'
      }}
    />
    <motion.div
      animate={{
        y: [0, -15, 0],
        opacity: [0.2, 0.4, 0.2],
      }}
      transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
      className="absolute top-[5%] left-[15%] w-[200px] h-[200px] rounded-full bg-gradient-to-br from-black/[0.02] to-transparent blur-3xl"
    />
    <motion.div
      animate={{
        y: [0, 12, 0],
        opacity: [0.15, 0.3, 0.15],
      }}
      transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
      className="absolute top-[20%] right-[10%] w-[180px] h-[180px] rounded-full bg-gradient-to-bl from-black/[0.02] to-transparent blur-3xl"
    />
  </div>
);

// Mini Progress Bar Component
function ProgressBar({ value, max, threshold = 80, className = "" }) {
  const pct = max > 0 ? Math.min((value / max) * 100, 100) : 0;
  const isNearLimit = pct >= threshold;
  const isOverLimit = pct >= 100;

  return (
    <div className={`relative h-2 bg-neutral-100 rounded-full overflow-hidden ${className}`}>
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${pct}%` }}
        transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
        className={`absolute inset-y-0 left-0 rounded-full ${
          isOverLimit
            ? "bg-red-500"
            : isNearLimit
            ? "bg-amber-500"
            : "bg-black"
        }`}
      />
      {threshold < 100 && (
        <div
          className="absolute top-0 bottom-0 w-0.5 bg-neutral-300"
          style={{ left: `${threshold}%` }}
        />
      )}
    </div>
  );
}

// Stat Card Component
function StatCard({ icon: Icon, label, value, subValue, delay = 0 }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-5%" });

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20, scale: 0.95 }}
      animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
      transition={{ duration: 0.5, delay, ease: EASE_OUT_EXPO }}
      whileHover={{ y: -2, scale: 1.01 }}
      className="group relative bg-white rounded-2xl border border-neutral-200 p-5 hover:border-neutral-300 hover:shadow-lg transition-all duration-300"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <div className="w-8 h-8 rounded-lg bg-neutral-100 flex items-center justify-center text-neutral-600 group-hover:bg-black group-hover:text-white transition-all duration-300">
              <Icon className="w-4 h-4" />
            </div>
            <span className="text-xs font-medium text-neutral-400 uppercase tracking-wider">{label}</span>
          </div>
          <div className="text-2xl font-bold text-black tracking-tight">{value}</div>
          {subValue && (
            <div className="text-xs text-neutral-400 mt-1">{subValue}</div>
          )}
        </div>
      </div>
    </motion.div>
  );
}

// Limit Card Component with Admin Edit
function LimitCard({ limit, index, isAdmin, onEdit, onDelete }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-5%" });

  const getStatusColor = () => {
    if (limit.over_limit) return "text-red-500 bg-red-50";
    if (limit.near_limit) return "text-amber-500 bg-amber-50";
    return "text-emerald-500 bg-emerald-50";
  };

  const getStatusIcon = () => {
    if (limit.over_limit) return XCircle;
    if (limit.near_limit) return AlertTriangle;
    return CheckCircle;
  };

  const StatusIcon = getStatusIcon();

  const formatValue = (val, type) => {
    if (type === "tokens") return val.toLocaleString();
    return val.toLocaleString();
  };

  const periodLabels = {
    minute: "/min",
    hour: "/hour",
    day: "/day",
    week: "/week",
    month: "/month",
    lifetime: "total",
  };

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, delay: index * 0.05, ease: EASE_OUT_EXPO }}
      className="group bg-white rounded-xl border border-neutral-200 p-4 hover:border-neutral-300 hover:shadow-md transition-all duration-300"
    >
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className="text-sm font-semibold text-black">
              {limit.feature_key || "All features"}
            </span>
            <span className="text-[10px] font-medium text-neutral-400 uppercase tracking-wider px-1.5 py-0.5 bg-neutral-100 rounded">
              {limit.limit_type}
            </span>
          </div>
          <p className="text-xs text-neutral-500">{limit.description || `${limit.limit_type} limit ${periodLabels[limit.period] || limit.period}`}</p>
        </div>
        <div className="flex items-center gap-2">
          {isAdmin && (
            <div className="opacity-0 group-hover:opacity-100 transition-opacity flex gap-1">
              <button
                onClick={() => onEdit(limit)}
                className="p-1.5 rounded-lg bg-neutral-100 hover:bg-neutral-200 text-neutral-600 transition-colors"
                title="Edit limit"
              >
                <Pencil className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => onDelete(limit)}
                className="p-1.5 rounded-lg bg-red-50 hover:bg-red-100 text-red-500 transition-colors"
                title="Delete limit"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
          <div className={`p-1.5 rounded-lg ${getStatusColor()}`}>
            <StatusIcon className="w-4 h-4" />
          </div>
        </div>
      </div>

      <div className="mb-2">
        <ProgressBar
          value={limit.current_value}
          max={limit.limit_value}
          threshold={limit.alert_threshold_pct}
        />
      </div>

      <div className="flex items-center justify-between text-xs">
        <span className="text-neutral-500">
          {formatValue(limit.current_value, limit.limit_type)} / {formatValue(limit.limit_value, limit.limit_type)}
        </span>
        <span className={`font-medium ${limit.over_limit ? "text-red-500" : limit.near_limit ? "text-amber-500" : "text-neutral-600"}`}>
          {limit.usage_pct.toFixed(1)}%
        </span>
      </div>

      {limit.remaining > 0 && !limit.over_limit && (
        <div className="mt-2 pt-2 border-t border-neutral-100">
          <span className="text-xs text-neutral-400">
            {formatValue(limit.remaining, limit.limit_type)} remaining {periodLabels[limit.period]}
          </span>
        </div>
      )}
    </motion.div>
  );
}

// Admin Edit/Create Limit Modal
function LimitModal({ limit, isOpen, onClose, onSave, isLoading, userId }) {
  const [formData, setFormData] = useState({
    limit_type: limit?.limit_type || "requests",
    period: limit?.period || "day",
    limit_value: limit?.limit_value || 100,
    alert_threshold_pct: limit?.alert_threshold_pct || 80,
    action_on_limit: limit?.action_on_limit || "block",
    description: limit?.description || "",
    feature_key: limit?.feature_key || "",
  });

  const isEditing = !!limit?.id;

  const handleSubmit = (e) => {
    e.preventDefault();
    onSave({
      ...formData,
      user_id: userId,
      id: limit?.id,
    });
  };

  if (!isOpen) return null;

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4"
        onClick={onClose}
      >
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 20 }}
          transition={{ duration: 0.2, ease: EASE_OUT_EXPO }}
          className="bg-white rounded-2xl shadow-2xl w-full max-w-md overflow-hidden"
          onClick={(e) => e.stopPropagation()}
        >
          {/* Header */}
          <div className="px-6 py-4 border-b border-neutral-100 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-black text-white flex items-center justify-center">
                <Shield className="w-5 h-5" />
              </div>
              <div>
                <h2 className="font-semibold text-black">
                  {isEditing ? "Edit Limit" : "Create New Limit"}
                </h2>
                <p className="text-xs text-neutral-400">Admin controls</p>
              </div>
            </div>
            <button
              onClick={onClose}
              className="p-2 rounded-lg hover:bg-neutral-100 transition-colors"
            >
              <X className="w-5 h-5 text-neutral-400" />
            </button>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="p-6 space-y-4">
            {/* Limit Type */}
            <div>
              <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wider mb-1.5">
                Limit Type
              </label>
              <select
                value={formData.limit_type}
                onChange={(e) => setFormData({ ...formData, limit_type: e.target.value })}
                className="w-full px-3 py-2.5 bg-neutral-50 border border-neutral-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-black focus:border-transparent transition"
              >
                <option value="requests">Requests</option>
                <option value="tokens">Tokens</option>
              </select>
            </div>

            {/* Period */}
            <div>
              <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wider mb-1.5">
                Period
              </label>
              <select
                value={formData.period}
                onChange={(e) => setFormData({ ...formData, period: e.target.value })}
                className="w-full px-3 py-2.5 bg-neutral-50 border border-neutral-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-black focus:border-transparent transition"
              >
                <option value="minute">Per Minute</option>
                <option value="hour">Per Hour</option>
                <option value="day">Per Day</option>
                <option value="week">Per Week</option>
                <option value="month">Per Month</option>
                <option value="lifetime">Lifetime</option>
              </select>
            </div>

            {/* Limit Value */}
            <div>
              <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wider mb-1.5">
                Limit Value
              </label>
              <input
                type="number"
                min="0"
                value={formData.limit_value}
                onChange={(e) => setFormData({ ...formData, limit_value: parseFloat(e.target.value) || 0 })}
                className="w-full px-3 py-2.5 bg-neutral-50 border border-neutral-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-black focus:border-transparent transition"
                placeholder="e.g., 1000"
              />
            </div>

            {/* Alert Threshold */}
            <div>
              <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wider mb-1.5">
                Alert Threshold (%)
              </label>
              <input
                type="number"
                min="0"
                max="100"
                value={formData.alert_threshold_pct}
                onChange={(e) => setFormData({ ...formData, alert_threshold_pct: parseInt(e.target.value) || 0 })}
                className="w-full px-3 py-2.5 bg-neutral-50 border border-neutral-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-black focus:border-transparent transition"
              />
            </div>

            {/* Action on Limit */}
            <div>
              <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wider mb-1.5">
                Action when limit reached
              </label>
              <select
                value={formData.action_on_limit}
                onChange={(e) => setFormData({ ...formData, action_on_limit: e.target.value })}
                className="w-full px-3 py-2.5 bg-neutral-50 border border-neutral-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-black focus:border-transparent transition"
              >
                <option value="block">Block requests</option>
                <option value="warn">Warn only</option>
                <option value="log">Log only</option>
              </select>
            </div>

            {/* Feature Key (optional) */}
            <div>
              <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wider mb-1.5">
                Feature Key (optional)
              </label>
              <input
                type="text"
                value={formData.feature_key}
                onChange={(e) => setFormData({ ...formData, feature_key: e.target.value })}
                className="w-full px-3 py-2.5 bg-neutral-50 border border-neutral-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-black focus:border-transparent transition"
                placeholder="Leave empty for all features"
              />
            </div>

            {/* Description */}
            <div>
              <label className="block text-xs font-medium text-neutral-500 uppercase tracking-wider mb-1.5">
                Description (optional)
              </label>
              <input
                type="text"
                value={formData.description}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                className="w-full px-3 py-2.5 bg-neutral-50 border border-neutral-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-black focus:border-transparent transition"
                placeholder="Custom description"
              />
            </div>

            {/* Actions */}
            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="flex-1 px-4 py-2.5 border border-neutral-200 rounded-lg text-sm font-medium text-neutral-600 hover:bg-neutral-50 transition"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isLoading}
                className="flex-1 px-4 py-2.5 bg-black text-white rounded-lg text-sm font-medium hover:bg-neutral-800 transition disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
              >
                {isLoading ? (
                  <motion.div
                    animate={{ rotate: 360 }}
                    transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                    className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full"
                  />
                ) : (
                  <>
                    <Save className="w-4 h-4" />
                    {isEditing ? "Update" : "Create"}
                  </>
                )}
              </button>
            </div>
          </form>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}

// Feature Usage Card
function FeatureUsageCard({ feature, index, maxRequests }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-5%" });
  const widthPct = maxRequests > 0 ? (feature.requests / maxRequests) * 100 : 0;

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, x: -10 }}
      animate={isInView ? { opacity: 1, x: 0 } : {}}
      transition={{ duration: 0.3, delay: index * 0.03, ease: EASE_OUT_EXPO }}
      className="group"
    >
      <div className="flex items-center justify-between mb-1.5">
        <span className="text-sm font-medium text-neutral-700 truncate">{feature.feature_key}</span>
        <span className="text-xs text-neutral-400 ml-2 shrink-0">{feature.requests.toLocaleString()} calls</span>
      </div>
      <div className="relative h-2 bg-neutral-100 rounded-full overflow-hidden">
        <motion.div
          initial={{ width: 0 }}
          animate={isInView ? { width: `${widthPct}%` } : {}}
          transition={{ duration: 0.6, delay: index * 0.03 + 0.1, ease: EASE_OUT_EXPO }}
          className="absolute inset-y-0 left-0 bg-black rounded-full group-hover:bg-neutral-700 transition-colors"
        />
      </div>
      <div className="flex items-center justify-between mt-1">
        <span className="text-[10px] text-neutral-400">{feature.tokens.toLocaleString()} tokens</span>
      </div>
    </motion.div>
  );
}

// Recent Log Row
function LogRow({ log, index }) {
  const statusColors = {
    success: "bg-emerald-100 text-emerald-700",
    error: "bg-red-100 text-red-700",
    rate_limited: "bg-amber-100 text-amber-700",
    timeout: "bg-orange-100 text-orange-700",
  };

  return (
    <motion.tr
      initial={{ opacity: 0, x: -10 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.2, delay: index * 0.02, ease: EASE_OUT_EXPO }}
      className="border-b border-neutral-100 last:border-0 hover:bg-neutral-50 transition-colors"
    >
      <td className="py-2.5 px-3">
        <span className="text-xs font-medium text-neutral-700">{log.feature_key}</span>
      </td>
      <td className="py-2.5 px-3 text-right">
        <span className="text-xs font-mono text-neutral-600">{(log.tokens_total || 0).toLocaleString()}</span>
      </td>
      <td className="py-2.5 px-3 text-right">
        <span className="text-xs text-neutral-400">{log.latency_ms ? `${log.latency_ms}ms` : "-"}</span>
      </td>
      <td className="py-2.5 px-3">
        <span className={`text-[10px] font-medium px-1.5 py-0.5 rounded ${statusColors[log.status] || "bg-neutral-100 text-neutral-600"}`}>
          {log.status}
        </span>
      </td>
      <td className="py-2.5 px-3 text-right">
        <span className="text-[10px] text-neutral-400">
          {log.created_at ? new Date(log.created_at).toLocaleString() : "-"}
        </span>
      </td>
    </motion.tr>
  );
}

// Simple Bar Chart for Daily Usage
function DailyUsageChart({ data }) {
  if (!data || data.length === 0) return null;

  const maxRequests = Math.max(...data.map(d => d.requests), 1);
  const count = data.length;

  const getBarWidth = () => {
    if (count <= 3) return "w-16";
    if (count <= 7) return "w-10";
    if (count <= 14) return "w-6";
    return "flex-1";
  };

  const barWidth = getBarWidth();
  const useFlexGrow = count > 14;

  return (
    <div className={`flex items-end gap-1 h-32 ${useFlexGrow ? "" : "justify-center"}`}>
      {data.map((day, i) => {
        const height = (day.requests / maxRequests) * 100;
        return (
          <motion.div
            key={day.date}
            initial={{ height: 0 }}
            animate={{ height: `${Math.max(height, 2)}%` }}
            transition={{ duration: 0.4, delay: i * 0.02, ease: EASE_OUT_EXPO }}
            className={`${useFlexGrow ? "flex-1" : barWidth} max-w-16 bg-black rounded-t hover:bg-neutral-700 transition-colors cursor-pointer group relative`}
            title={`${day.date}: ${day.requests} requests`}
          >
            <div className="absolute bottom-full mb-1 left-1/2 -translate-x-1/2 opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-10">
              <div className="bg-black text-white text-[10px] px-2 py-1 rounded whitespace-nowrap shadow-lg">
                <div className="font-medium">{day.requests} calls</div>
                <div className="text-neutral-400">{day.date}</div>
              </div>
            </div>
          </motion.div>
        );
      })}
    </div>
  );
}

// Alert Banner
function AlertBanner({ alerts }) {
  if (!alerts || alerts.length === 0) return null;

  return (
    <motion.div
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      className="mb-6 p-4 bg-amber-50 border border-amber-200 rounded-xl"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
        <div className="flex-1">
          <h3 className="font-semibold text-amber-800 mb-1">Active Alerts</h3>
          <ul className="space-y-1">
            {alerts.slice(0, 3).map((alert) => (
              <li key={alert.id} className="text-sm text-amber-700">
                {alert.message}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </motion.div>
  );
}

// Empty State
function EmptyState() {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      className="text-center py-16"
    >
      <motion.div
        initial={{ scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ delay: 0.1, type: "spring" }}
        className="w-20 h-20 mx-auto mb-6 rounded-2xl bg-neutral-100 flex items-center justify-center"
      >
        <Sparkles className="w-8 h-8 text-neutral-400" />
      </motion.div>
      <h2 className="text-xl font-semibold text-neutral-800 mb-2">No AI usage yet</h2>
      <p className="text-neutral-500 max-w-sm mx-auto">
        Start using AI-powered features to see your usage statistics here.
      </p>
    </motion.div>
  );
}

// Main Component
export default function MyAIUsagePage() {
  const { jwt, me, meLoading } = useAuth();
  const { settings } = useSettings() || {};

  const isDeveloper = !!settings?.["ui.is_developer"];
  const isBetaTester = !!settings?.["ui.is_beta_tester"];
  const hasAccess = isDeveloper || isBetaTester;
  const isAdmin = me?.is_admin === true;

  const { data, isLoading, error, refetch } = useApi(
    hasAccess ? "/me/ai-usage" : null,
    { jwt }
  );

  // Modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [editingLimit, setEditingLimit] = useState(null);
  const [isSaving, setIsSaving] = useState(false);
  const [toast, setToast] = useState(null);

  // Calculated values
  const summary = data?.summary || {};
  const limits = data?.limits || [];
  const usageByFeature = data?.usage_by_feature || [];
  const dailyUsage = data?.daily_usage || [];
  const recentLogs = data?.recent_logs || [];
  const alerts = data?.alerts || [];

  const maxFeatureRequests = useMemo(() => {
    return Math.max(...usageByFeature.map(f => f.requests), 1);
  }, [usageByFeature]);

  const hasData = (summary?.requests?.total || 0) > 0;

  // Show toast notification
  const showToast = useCallback((message, type = "success") => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 3000);
  }, []);

  // Admin actions
  const handleEditLimit = useCallback((limit) => {
    setEditingLimit(limit);
    setModalOpen(true);
  }, []);

  const handleCreateLimit = useCallback(() => {
    setEditingLimit(null);
    setModalOpen(true);
  }, []);

  const handleDeleteLimit = useCallback(async (limit) => {
    if (!confirm(`Delete this ${limit.limit_type} limit?`)) return;

    try {
      await apiFetch(`/admin/ai-limits/${limit.id}`, { method: "DELETE", jwt });
      showToast("Limit deleted successfully");
      refetch();
    } catch (err) {
      showToast(err.message, "error");
    }
  }, [jwt, refetch, showToast]);

  const handleSaveLimit = useCallback(async (formData) => {
    setIsSaving(true);

    try {
      const isEditing = !!formData.id;

      if (isEditing) {
        // Update existing limit
        await apiFetch(`/admin/ai-limits/${formData.id}`, {
          method: "PATCH",
          jwt,
          json: {
            limit_value: formData.limit_value,
            alert_threshold_pct: formData.alert_threshold_pct,
            action_on_limit: formData.action_on_limit,
            description: formData.description || null,
          },
        });
      } else {
        // Create new limit using set-user-limit shortcut
        await apiFetch(`/admin/ai-limits/set-user-limit`, {
          method: "POST",
          jwt,
          json: {
            user_id: me.id,
            feature_key: formData.feature_key || null,
            limit_type: formData.limit_type,
            period: formData.period,
            limit_value: formData.limit_value,
            description: formData.description || null,
          },
        });
      }

      showToast(isEditing ? "Limit updated successfully" : "Limit created successfully");
      setModalOpen(false);
      setEditingLimit(null);
      refetch();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setIsSaving(false);
    }
  }, [jwt, me, refetch, showToast]);

  // Loading state
  if (meLoading || isLoading) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <motion.div
            animate={{ rotate: 360 }}
            transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
            className="w-10 h-10 border-2 border-neutral-200 border-t-black rounded-full"
          />
          <span className="text-sm text-neutral-400">Loading AI usage data...</span>
        </motion.div>
      </div>
    );
  }

  // Not authenticated or no access
  if (!me || !hasAccess) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-center max-w-md p-8">
          <div className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-neutral-100 flex items-center justify-center">
            <Activity className="w-7 h-7 text-neutral-400" />
          </div>
          <h1 className="text-2xl font-bold text-neutral-800 mb-2">Developer Feature</h1>
          <p className="text-neutral-500 mb-6">
            Enable Developer Mode or Beta Tester in your settings to access AI usage analytics.
          </p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-center">
          <p className="text-red-600 mb-4">Error loading data: {error.message}</p>
          <button
            onClick={() => refetch()}
            className="px-4 py-2 bg-black text-white rounded-lg hover:bg-neutral-800 transition"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-neutral-50 relative">
      <GridPattern />

      {/* Toast Notification */}
      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            className={`fixed top-4 right-4 z-50 px-4 py-3 rounded-xl shadow-lg ${
              toast.type === "error" ? "bg-red-500" : "bg-black"
            } text-white text-sm font-medium`}
          >
            {toast.message}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Limit Modal */}
      <LimitModal
        limit={editingLimit}
        isOpen={modalOpen}
        onClose={() => {
          setModalOpen(false);
          setEditingLimit(null);
        }}
        onSave={handleSaveLimit}
        isLoading={isSaving}
        userId={me?.id}
      />

      {/* Header */}
      <div className="relative border-b border-neutral-200 bg-white/80 backdrop-blur-xl">
        <div className="max-w-6xl mx-auto px-6 py-8 md:py-10">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
            className="flex flex-col md:flex-row md:items-end justify-between gap-4"
          >
            <div>
              <div className="flex items-center gap-2 mb-3">
                <motion.div
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.1, duration: 0.4 }}
                  className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-neutral-200 bg-white text-xs font-medium text-neutral-500"
                >
                  <span className="relative flex h-2 w-2">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-black opacity-40"></span>
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-black"></span>
                  </span>
                  Developer Feature
                </motion.div>
                {isAdmin && (
                  <motion.div
                    initial={{ opacity: 0, x: -20 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: 0.15, duration: 0.4 }}
                    className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-black text-white text-xs font-medium"
                  >
                    <Shield className="w-3 h-3" />
                    Admin
                  </motion.div>
                )}
              </div>

              <h1 className="text-3xl md:text-4xl font-bold tracking-tight text-black">
                My AI Usage
              </h1>
              <p className="text-neutral-500 mt-2">
                Monitor your AI consumption and rate limits
              </p>
            </div>

            <div className="flex items-center gap-2">
              {isAdmin && (
                <motion.button
                  initial={{ opacity: 0, scale: 0.9 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: 0.15, duration: 0.4 }}
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={handleCreateLimit}
                  className="h-10 px-4 rounded-full font-medium bg-black text-white flex items-center gap-2 hover:bg-neutral-800 transition-all duration-300"
                >
                  <Plus className="w-4 h-4" />
                  Add Limit
                </motion.button>
              )}
              <motion.button
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: 0.2, duration: 0.4 }}
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => refetch()}
                className="h-10 px-4 rounded-full font-medium bg-neutral-100 text-neutral-700 flex items-center gap-2 hover:bg-neutral-200 transition-all duration-300 shrink-0"
              >
                <RefreshCw className="w-4 h-4" />
                Refresh
              </motion.button>
            </div>
          </motion.div>
        </div>
      </div>

      {/* Main content */}
      <div className="max-w-6xl mx-auto px-6 py-8">
        {/* Alerts */}
        <AlertBanner alerts={alerts} />

        {!hasData && limits.length === 0 ? (
          <EmptyState />
        ) : (
          <>
            {/* Summary Stats */}
            <motion.div
              initial="hidden"
              animate="visible"
              variants={STAGGER}
              className="grid grid-cols-2 md:grid-cols-3 gap-4 mb-8"
            >
              <StatCard
                icon={Zap}
                label="Requests (30d)"
                value={summary?.requests?.["30d"]?.toLocaleString() || "0"}
                subValue={`${summary?.requests?.total?.toLocaleString() || 0} total`}
                delay={0}
              />
              <StatCard
                icon={Layers}
                label="Tokens (30d)"
                value={`${((summary?.tokens?.["30d"] || 0) / 1000).toFixed(1)}k`}
                subValue={`${((summary?.tokens?.total || 0) / 1000).toFixed(1)}k total`}
                delay={0.06}
              />
              <StatCard
                icon={Clock}
                label="Today"
                value={summary?.requests?.["24h"]?.toLocaleString() || "0"}
                subValue={`${((summary?.tokens?.["24h"] || 0) / 1000).toFixed(1)}k tokens`}
                delay={0.12}
              />
            </motion.div>

            {/* Daily Usage Chart */}
            {dailyUsage.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.2, duration: 0.5 }}
                className="bg-white rounded-2xl border border-neutral-200 p-6 mb-8"
              >
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h2 className="text-lg font-semibold text-black">Daily Activity</h2>
                    <p className="text-xs text-neutral-400">Last 30 days</p>
                  </div>
                  <BarChart3 className="w-5 h-5 text-neutral-400" />
                </div>
                <DailyUsageChart data={dailyUsage} />
                <div className="flex justify-between mt-2 text-[10px] text-neutral-400">
                  <span>{dailyUsage[0]?.date}</span>
                  <span>{dailyUsage[dailyUsage.length - 1]?.date}</span>
                </div>
              </motion.div>
            )}

            {/* Limits Section */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.25, duration: 0.5 }}
              className="mb-8"
            >
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Activity className="w-5 h-5 text-neutral-600" />
                  <h2 className="text-lg font-semibold text-black">Rate Limits</h2>
                </div>
                {isAdmin && limits.length === 0 && (
                  <button
                    onClick={handleCreateLimit}
                    className="text-xs text-neutral-500 hover:text-black transition flex items-center gap-1"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Add your first limit
                  </button>
                )}
              </div>
              {limits.length > 0 ? (
                <div className="grid gap-4 md:grid-cols-2">
                  {limits.map((limit, i) => (
                    <LimitCard
                      key={limit.id}
                      limit={limit}
                      index={i}
                      isAdmin={isAdmin}
                      onEdit={handleEditLimit}
                      onDelete={handleDeleteLimit}
                    />
                  ))}
                </div>
              ) : (
                <div className="bg-white rounded-xl border border-neutral-200 border-dashed p-8 text-center">
                  <p className="text-neutral-400 text-sm">No rate limits configured</p>
                  {isAdmin && (
                    <button
                      onClick={handleCreateLimit}
                      className="mt-3 text-sm font-medium text-black hover:underline"
                    >
                      Create a limit
                    </button>
                  )}
                </div>
              )}
            </motion.div>

            {/* Usage by Feature */}
            {usageByFeature.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.3, duration: 0.5 }}
                className="bg-white rounded-2xl border border-neutral-200 p-6 mb-8"
              >
                <div className="flex items-center gap-2 mb-4">
                  <TrendingUp className="w-5 h-5 text-neutral-600" />
                  <h2 className="text-lg font-semibold text-black">Usage by Feature</h2>
                </div>
                <div className="space-y-4">
                  {usageByFeature.slice(0, 8).map((feature, i) => (
                    <FeatureUsageCard
                      key={feature.feature_key}
                      feature={feature}
                      index={i}
                      maxRequests={maxFeatureRequests}
                    />
                  ))}
                </div>
              </motion.div>
            )}

            {/* Recent Logs Table */}
            {recentLogs.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.4, duration: 0.5 }}
                className="bg-white rounded-2xl border border-neutral-200 overflow-hidden"
              >
                <div className="px-6 py-4 border-b border-neutral-100">
                  <div className="flex items-center gap-2">
                    <Clock className="w-5 h-5 text-neutral-600" />
                    <h2 className="text-lg font-semibold text-black">Recent Activity</h2>
                  </div>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left">
                    <thead className="bg-neutral-50 border-b border-neutral-100">
                      <tr>
                        <th className="py-2.5 px-3 text-[10px] font-semibold text-neutral-500 uppercase tracking-wider">Feature</th>
                        <th className="py-2.5 px-3 text-[10px] font-semibold text-neutral-500 uppercase tracking-wider text-right">Tokens</th>
                        <th className="py-2.5 px-3 text-[10px] font-semibold text-neutral-500 uppercase tracking-wider text-right">Latency</th>
                        <th className="py-2.5 px-3 text-[10px] font-semibold text-neutral-500 uppercase tracking-wider">Status</th>
                        <th className="py-2.5 px-3 text-[10px] font-semibold text-neutral-500 uppercase tracking-wider text-right">Time</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recentLogs.slice(0, 20).map((log, i) => (
                        <LogRow key={log.id} log={log} index={i} />
                      ))}
                    </tbody>
                  </table>
                </div>
              </motion.div>
            )}

            {/* Info Footer */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.5, duration: 0.5 }}
              className="mt-8 p-5 rounded-2xl bg-neutral-100 border border-neutral-200"
            >
              <div className="flex items-start gap-4">
                <div className="w-10 h-10 rounded-xl bg-white flex items-center justify-center shrink-0">
                  <Info className="w-5 h-5 text-neutral-500" />
                </div>
                <div>
                  <h3 className="font-semibold text-black mb-1">About Rate Limits</h3>
                  <p className="text-sm text-neutral-500 leading-relaxed">
                    Rate limits help ensure fair usage and service stability. When you reach a limit,
                    requests may be blocked until the period resets.
                    {isAdmin && " As an admin, you can create and modify limits for your account."}
                  </p>
                </div>
              </div>
            </motion.div>
          </>
        )}
      </div>
    </div>
  );
}
