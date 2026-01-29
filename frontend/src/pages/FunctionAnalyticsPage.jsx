// src/pages/FunctionAnalyticsPage.jsx
import * as React from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import { apiFetch, cls } from "@/App";
import { useAuth } from "@/app-ctx";
import { motion } from "framer-motion";

import {
  ArrowLeft, BarChart3, TrendingUp, TrendingDown, Clock, DollarSign,
  Play, CheckCircle, XCircle, Droplets, Shield, ShieldCheck,
  AlertTriangle, Loader2, Calendar, Activity
} from "lucide-react";

/* -------------------- Animations -------------------- */
const FADE_UP = {
  hidden: { opacity: 0, y: 20 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.4, ease: [0.22, 1, 0.36, 1] }
  }
};

const STAGGER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.05 } }
};

/* -------------------- Visual Atoms -------------------- */
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-white">
    <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
  </div>
);

const StatCard = ({ label, value, subValue, icon: Icon, color, trend }) => (
  <motion.div
    variants={FADE_UP}
    className="bg-white rounded-2xl border border-slate-200 p-5 hover:shadow-lg hover:border-slate-300 transition-all duration-300"
  >
    <div className="flex items-center justify-between mb-3">
      <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">{label}</span>
      <div className={cls("w-8 h-8 rounded-lg bg-gradient-to-br flex items-center justify-center text-white", color)}>
        <Icon size={14} />
      </div>
    </div>
    <div className="text-2xl font-bold text-black tracking-tight">{value}</div>
    {subValue && (
      <div className="mt-1 text-xs text-slate-500">{subValue}</div>
    )}
    {trend !== undefined && (
      <div className={cls(
        "mt-2 flex items-center gap-1 text-xs font-medium",
        trend >= 0 ? "text-emerald-600" : "text-rose-600"
      )}>
        {trend >= 0 ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
        {Math.abs(trend)}% vs last period
      </div>
    )}
  </motion.div>
);

const LiquidityCard = ({ balance, threshold, isSafe }) => {
  const ratio = threshold > 0 ? Math.min(balance / threshold, 1) : 0;
  const percentage = Math.round(ratio * 100);

  return (
    <motion.div
      variants={FADE_UP}
      className="bg-white rounded-2xl border border-slate-200 p-6 hover:shadow-lg hover:border-slate-300 transition-all duration-300"
    >
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Droplets size={18} className="text-sky-500" />
          <span className="font-bold text-slate-900">Liquidity Pool</span>
        </div>
        <div className={cls(
          "flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold",
          isSafe
            ? "bg-emerald-100 text-emerald-700"
            : "bg-amber-100 text-amber-700"
        )}>
          {isSafe ? <ShieldCheck size={12} /> : <AlertTriangle size={12} />}
          {isSafe ? "Safe" : "Building"}
        </div>
      </div>

      <div className="space-y-3">
        <div className="flex items-end justify-between">
          <span className="text-3xl font-bold text-black">{(balance / 1000).toFixed(2)}</span>
          <span className="text-sm text-slate-500">/ {(threshold / 1000).toFixed(2)} threshold</span>
        </div>
        <div className="h-3 bg-slate-100 rounded-full overflow-hidden">
          <div
            className={cls(
              "h-full rounded-full transition-all duration-500",
              isSafe ? "bg-emerald-500" : "bg-amber-500"
            )}
            style={{ width: `${percentage}%` }}
          />
        </div>
        <p className="text-xs text-slate-500">
          {isSafe
            ? "Your liquidity pool is fully funded. Users can be refunded if needed."
            : `You need ${((threshold - balance) / 1000).toFixed(2)} more tokens to reach the safety threshold.`
          }
        </p>
      </div>
    </motion.div>
  );
};

/* -------------------- Simple Chart -------------------- */
const SimpleBarChart = ({ data, dataKey, label, color = "bg-sky-500" }) => {
  if (!data || data.length === 0) {
    return (
      <div className="flex items-center justify-center h-48 text-slate-400 text-sm">
        No data available
      </div>
    );
  }

  const values = data.map(d => d[dataKey] || 0);
  const max = Math.max(...values, 1);

  return (
    <div className="space-y-2">
      <div className="flex items-end gap-1 h-48">
        {data.map((d, i) => {
          const val = d[dataKey] || 0;
          const height = (val / max) * 100;
          return (
            <div
              key={i}
              className="flex-1 flex flex-col items-center justify-end group"
            >
              <div className="relative w-full">
                <div
                  className={cls("w-full rounded-t transition-all duration-300 group-hover:opacity-80", color)}
                  style={{ height: `${Math.max(height, 2)}%`, minHeight: '2px' }}
                />
                <div className="absolute -top-8 left-1/2 -translate-x-1/2 opacity-0 group-hover:opacity-100 transition-opacity bg-black text-white text-xs px-2 py-1 rounded whitespace-nowrap">
                  {val}
                </div>
              </div>
            </div>
          );
        })}
      </div>
      <div className="flex justify-between text-[10px] text-slate-400">
        <span>{data[0]?.date?.slice(5) || ''}</span>
        <span>{data[data.length - 1]?.date?.slice(5) || ''}</span>
      </div>
    </div>
  );
};

/* -------------------- Loading State -------------------- */
const LoadingState = () => (
  <div className="flex flex-col items-center justify-center py-20">
    <Loader2 size={32} className="text-slate-400 animate-spin mb-4" />
    <p className="text-slate-500 text-sm">Loading analytics...</p>
  </div>
);

/* -------------------- Error State -------------------- */
const ErrorState = ({ error, onRetry }) => (
  <motion.div
    initial="hidden"
    animate="visible"
    variants={FADE_UP}
    className="flex flex-col items-center justify-center py-20 px-6"
  >
    <div className="w-20 h-20 rounded-3xl bg-rose-100 flex items-center justify-center mb-6">
      <XCircle size={32} className="text-rose-500" />
    </div>
    <h3 className="text-xl font-bold text-black mb-2">Failed to load analytics</h3>
    <p className="text-slate-500 text-center max-w-md mb-8">
      {error || "An error occurred while loading the analytics data."}
    </p>
    <button
      onClick={onRetry}
      className="px-6 py-3 rounded-xl bg-black text-white font-semibold hover:bg-slate-800 transition-colors"
    >
      Try Again
    </button>
  </motion.div>
);

/* -------------------- Main Page Component -------------------- */
export default function FunctionAnalyticsPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { me, jwt } = useAuth();

  const [data, setData] = React.useState(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState(null);
  const [days, setDays] = React.useState(30);

  // Redirect if not logged in
  React.useEffect(() => {
    if (!me) {
      navigate("/auth", { state: { from: `/my-functions/${id}/analytics` } });
    }
  }, [me, navigate, id]);

  // Fetch analytics
  const fetchAnalytics = React.useCallback(async () => {
    if (!me || !jwt || !id) return;

    setLoading(true);
    setError(null);

    try {
      const result = await apiFetch(`/me/functions/${id}/analytics?days=${days}`, { jwt });
      setData(result);
    } catch (err) {
      if (err?.status === 403) {
        setError("You don't have permission to view this function's analytics.");
      } else if (err?.status === 404) {
        setError("Function not found.");
      } else {
        setError(err?.message || "Failed to load analytics");
      }
    } finally {
      setLoading(false);
    }
  }, [me, jwt, id, days]);

  React.useEffect(() => {
    fetchAnalytics();
  }, [fetchAnalytics]);

  if (!me) return null;

  return (
    <div className="min-h-screen bg-slate-50">
      <GridPattern />

      {/* Header */}
      <div className="relative bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
          <motion.div
            initial="hidden"
            animate="visible"
            variants={STAGGER}
          >
            <motion.div variants={FADE_UP}>
              {/* Back link */}
              <Link
                to="/my-functions"
                className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-black mb-6 transition-colors"
              >
                <ArrowLeft size={16} />
                Back to My Functions
              </Link>

              <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
                <div>
                  <div className="flex items-center gap-3 mb-2">
                    <div className="p-2 bg-black rounded-xl text-white">
                      <BarChart3 size={20} />
                    </div>
                    <h1 className="text-3xl font-bold tracking-tight text-black">
                      {data?.function_name || "Function Analytics"}
                    </h1>
                  </div>
                  {data && (
                    <p className="text-slate-500">
                      {data.function_namespace}/{data.function_name}
                    </p>
                  )}
                </div>

                {/* Period selector */}
                <div className="flex items-center gap-2 p-1 bg-white rounded-xl border border-slate-200">
                  {[
                    { value: 7, label: "7 days" },
                    { value: 30, label: "30 days" },
                    { value: 90, label: "90 days" },
                  ].map((opt) => (
                    <button
                      key={opt.value}
                      onClick={() => setDays(opt.value)}
                      className={cls(
                        "px-4 py-2 rounded-lg text-sm font-medium transition-all",
                        days === opt.value
                          ? "bg-black text-white"
                          : "text-slate-500 hover:text-black hover:bg-slate-100"
                      )}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            </motion.div>
          </motion.div>
        </div>
      </div>

      {/* Content */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
        {loading ? (
          <LoadingState />
        ) : error ? (
          <ErrorState error={error} onRetry={fetchAnalytics} />
        ) : data ? (
          <motion.div
            initial="hidden"
            animate="visible"
            variants={STAGGER}
            className="space-y-8"
          >
            {/* Stats Grid */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <StatCard
                label="Total Runs"
                value={data.total_runs.toLocaleString()}
                icon={Play}
                color="from-slate-500 to-slate-600"
              />
              <StatCard
                label="Success Rate"
                value={`${data.success_rate}%`}
                subValue={`${data.total_succeeded} succeeded, ${data.total_failed} failed`}
                icon={CheckCircle}
                color="from-emerald-500 to-emerald-600"
              />
              <StatCard
                label="Time Billed"
                value={`${data.total_seconds_billed}s`}
                icon={Clock}
                color="from-sky-500 to-sky-600"
              />
              <StatCard
                label="Tokens Earned"
                value={(data.total_tokens_earned / 1000).toFixed(2)}
                icon={DollarSign}
                color="from-amber-500 to-amber-600"
              />
            </div>

            {/* Charts Section */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Runs Chart */}
              <motion.div
                variants={FADE_UP}
                className="bg-white rounded-2xl border border-slate-200 p-6"
              >
                <div className="flex items-center justify-between mb-6">
                  <div className="flex items-center gap-2">
                    <Activity size={18} className="text-slate-600" />
                    <span className="font-bold text-slate-900">Daily Runs</span>
                  </div>
                  <div className="flex items-center gap-4 text-xs">
                    <div className="flex items-center gap-1.5">
                      <div className="w-3 h-3 rounded bg-emerald-500" />
                      <span className="text-slate-500">Succeeded</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <div className="w-3 h-3 rounded bg-rose-500" />
                      <span className="text-slate-500">Failed</span>
                    </div>
                  </div>
                </div>
                <SimpleBarChart
                  data={data.daily_stats}
                  dataKey="runs_submitted"
                  color="bg-sky-500"
                />
              </motion.div>

              {/* Earnings Chart */}
              <motion.div
                variants={FADE_UP}
                className="bg-white rounded-2xl border border-slate-200 p-6"
              >
                <div className="flex items-center justify-between mb-6">
                  <div className="flex items-center gap-2">
                    <DollarSign size={18} className="text-amber-500" />
                    <span className="font-bold text-slate-900">Daily Earnings</span>
                  </div>
                </div>
                <SimpleBarChart
                  data={data.daily_stats}
                  dataKey="tokens_creator"
                  color="bg-amber-500"
                />
              </motion.div>
            </div>

            {/* Liquidity & Pricing */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <LiquidityCard
                balance={data.liquidity_balance}
                threshold={data.liquidity_threshold}
                isSafe={data.is_refund_safe}
              />

              <motion.div
                variants={FADE_UP}
                className="bg-white rounded-2xl border border-slate-200 p-6"
              >
                <div className="flex items-center gap-2 mb-4">
                  <DollarSign size={18} className="text-slate-600" />
                  <span className="font-bold text-slate-900">Pricing</span>
                </div>
                <div className="space-y-4">
                  <div className="flex items-center justify-between py-3 border-b border-slate-100">
                    <span className="text-slate-500">Fixed price</span>
                    <span className="font-bold text-black font-mono">
                      {(data.price_fixed_tokens / 1000).toFixed(3)} tokens
                    </span>
                  </div>
                  <div className="flex items-center justify-between py-3 border-b border-slate-100">
                    <span className="text-slate-500">Price per second</span>
                    <span className="font-bold text-black font-mono">
                      {(data.price_per_second_tokens / 1000).toFixed(3)} tokens/s
                    </span>
                  </div>
                  <div className="flex items-center justify-between py-3">
                    <span className="text-slate-500">Visibility</span>
                    <span className={cls(
                      "px-3 py-1 rounded-full text-xs font-bold uppercase",
                      data.visibility === "monetized" || data.visibility === "public"
                        ? "bg-emerald-100 text-emerald-700"
                        : "bg-slate-100 text-slate-600"
                    )}>
                      {data.visibility}
                    </span>
                  </div>
                </div>
              </motion.div>
            </div>

            {/* Daily Stats Table */}
            {data.daily_stats.length > 0 && (
              <motion.div
                variants={FADE_UP}
                className="bg-white rounded-2xl border border-slate-200 overflow-hidden"
              >
                <div className="px-6 py-4 border-b border-slate-200">
                  <div className="flex items-center gap-2">
                    <Calendar size={18} className="text-slate-600" />
                    <span className="font-bold text-slate-900">Daily Breakdown</span>
                  </div>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead>
                      <tr className="bg-slate-50 text-xs font-bold text-slate-500 uppercase tracking-wider">
                        <th className="px-6 py-3 text-left">Date</th>
                        <th className="px-6 py-3 text-right">Runs</th>
                        <th className="px-6 py-3 text-right">Succeeded</th>
                        <th className="px-6 py-3 text-right">Failed</th>
                        <th className="px-6 py-3 text-right">Time Billed</th>
                        <th className="px-6 py-3 text-right">Earned</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {[...data.daily_stats].reverse().slice(0, 10).map((day, i) => (
                        <tr key={i} className="hover:bg-slate-50 transition-colors">
                          <td className="px-6 py-4 text-sm font-medium text-slate-900">{day.date}</td>
                          <td className="px-6 py-4 text-sm text-right text-slate-600">{day.runs_submitted}</td>
                          <td className="px-6 py-4 text-sm text-right text-emerald-600 font-medium">{day.runs_succeeded}</td>
                          <td className="px-6 py-4 text-sm text-right text-rose-600 font-medium">{day.runs_failed}</td>
                          <td className="px-6 py-4 text-sm text-right text-slate-600">{day.seconds_billed}s</td>
                          <td className="px-6 py-4 text-sm text-right font-mono text-amber-600">{(day.tokens_creator / 1000).toFixed(3)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </motion.div>
            )}
          </motion.div>
        ) : null}
      </div>
    </div>
  );
}
