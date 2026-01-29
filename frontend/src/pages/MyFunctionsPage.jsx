// src/pages/MyFunctionsPage.jsx
import * as React from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiFetch, Button, cls } from "@/App";
import { useAuth } from "@/app-ctx";
import { motion, AnimatePresence, useMotionValue, animate, useInView } from "framer-motion";

import {
  Box, Code2, Layers, TrendingUp, Clock, DollarSign,
  Search, Plus, Settings, Eye,
  EyeOff, Play, BarChart3, Droplets, ShieldCheck,
  AlertTriangle, Loader2, RefreshCw, ExternalLink,
  ArrowRight, Rocket
} from "lucide-react";

/* -------------------- Animations Constants -------------------- */
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

const FADE_UP_SIMPLE = {
  hidden: { opacity: 0, y: 30 },
  visible: (i = 0) => ({
    opacity: 1,
    y: 0,
    transition: {
      duration: 0.5,
      delay: i * 0.1,
      ease: EASE_OUT_EXPO
    }
  })
};

const STAGGER_CONTAINER = {
  hidden: { opacity: 1 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.1, delayChildren: 0.1 }
  }
};

const CARD_VARIANT = {
  hidden: { opacity: 0, y: 20 },
  visible: (i = 0) => ({
    opacity: 1,
    y: 0,
    transition: {
      duration: 0.4,
      delay: i * 0.05,
      ease: EASE_OUT_EXPO
    }
  })
};

/* -------------------- Visual Atoms -------------------- */

// Modern grid pattern with floating orbs
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden pointer-events-none">
    <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(0,0,0,0.03),transparent)]" />
    <div
      className="absolute h-full w-full"
      style={{
        backgroundImage: `
          linear-gradient(to right, rgba(0,0,0,0.04) 1px, transparent 1px),
          linear-gradient(to bottom, rgba(0,0,0,0.04) 1px, transparent 1px)
        `,
        backgroundSize: '40px 40px',
        maskImage: 'radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)'
      }}
    />
    {/* Static orbs - no animation to prevent flicker */}
    <div className="absolute top-[5%] left-[10%] w-[300px] h-[300px] rounded-full bg-gradient-to-br from-black/[0.03] to-transparent blur-3xl opacity-40" />
    <div className="absolute top-[30%] right-[5%] w-[250px] h-[250px] rounded-full bg-gradient-to-bl from-black/[0.03] to-transparent blur-3xl opacity-30" />
  </div>
);

// Animated counter component
const AnimatedCounter = ({ value, duration = 2, decimals = 0, prefix = "" }) => {
  const ref = React.useRef(null);
  const motionValue = useMotionValue(0);
  const [displayValue, setDisplayValue] = React.useState(decimals > 0 ? "0.00" : "0");
  const isInView = useInView(ref, { once: true, amount: 0.5 });
  const hasAnimated = React.useRef(false);

  React.useEffect(() => {
    if (isInView && !hasAnimated.current) {
      hasAnimated.current = true;
      const controls = animate(motionValue, value, {
        duration,
        ease: EASE_OUT_EXPO,
        onUpdate: (latest) => {
          setDisplayValue(decimals > 0 ? latest.toFixed(decimals) : Math.round(latest).toLocaleString());
        }
      });
      return controls.stop;
    }
  }, [isInView, value, duration, decimals, motionValue]);

  return <span ref={ref}>{prefix}{displayValue}</span>;
};

const VisibilityBadge = ({ visibility }) => {
  const isPublic = visibility === "monetized" || visibility === "public";
  return (
    <div className={cls(
      "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[10px] font-bold uppercase tracking-wider",
      isPublic
        ? "bg-gradient-to-r from-emerald-50 to-emerald-100 text-emerald-700 border border-emerald-200/50"
        : "bg-gradient-to-r from-neutral-50 to-neutral-100 text-neutral-500 border border-neutral-200/50"
    )}>
      {isPublic ? <Eye size={10} /> : <EyeOff size={10} />}
      {isPublic ? "Published" : "Unlisted"}
    </div>
  );
};

const LiquidityIndicator = ({ balance, threshold, isSafe }) => {
  const ratio = threshold > 0 ? Math.min(balance / threshold, 1) : 0;
  const percentage = Math.round(ratio * 100);

  return (
    <div className="flex items-center gap-3">
      <div className="flex items-center gap-1.5">
        {isSafe ? (
          <ShieldCheck size={14} className="text-emerald-500" />
        ) : (
          <AlertTriangle size={14} className="text-amber-500" />
        )}
        <span className={cls(
          "text-xs font-semibold",
          isSafe ? "text-emerald-600" : "text-amber-600"
        )}>
          {isSafe ? "Safe" : "Building"}
        </span>
      </div>
      <div className="w-20 h-2 bg-neutral-100 rounded-full overflow-hidden">
        <div
          className={cls(
            "h-full rounded-full transition-all duration-1000 ease-out",
            isSafe
              ? "bg-gradient-to-r from-emerald-400 to-emerald-500"
              : "bg-gradient-to-r from-amber-400 to-amber-500"
          )}
          style={{ width: `${percentage}%` }}
        />
      </div>
      <span className="text-[10px] text-neutral-400 font-mono font-medium">{percentage}%</span>
    </div>
  );
};

/* -------------------- Function Card -------------------- */
const FunctionCard = ({ fn, index }) => {
  return (
    <motion.article
      custom={index}
      variants={CARD_VARIANT}
      initial="hidden"
      animate="visible"
      whileHover={{ y: -6, transition: { duration: 0.2 } }}
      className="group relative bg-white rounded-3xl border border-neutral-200 overflow-hidden transition-shadow duration-300 hover:border-neutral-300 hover:shadow-[0_20px_60px_-15px_rgba(0,0,0,0.1)]"
    >
      {/* Subtle gradient on hover */}
      <div className="absolute inset-0 bg-gradient-to-br from-neutral-50 to-white opacity-0 group-hover:opacity-100 transition-opacity duration-300" />

      {/* Large background icon */}
      <div className="absolute right-4 top-4 opacity-[0.02] group-hover:opacity-[0.04] transition-opacity duration-500 pointer-events-none">
        <Code2 size={120} strokeWidth={1} />
      </div>

      {/* Header */}
      <div className="relative z-10 p-6 pb-5">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-4 min-w-0">
            <div className="shrink-0 w-12 h-12 rounded-2xl bg-neutral-100 border border-neutral-200/50 flex items-center justify-center text-neutral-600 group-hover:bg-black group-hover:text-white group-hover:border-transparent transition-all duration-300 shadow-sm">
              <Code2 size={20} strokeWidth={1.5} />
            </div>
            <div className="min-w-0 pt-0.5">
              <h3 className="font-bold text-lg text-black truncate tracking-tight">
                {fn.name}
              </h3>
              <p className="text-xs text-neutral-400 font-mono truncate mt-0.5">
                {fn.namespace}/{fn.name}
              </p>
            </div>
          </div>
          <VisibilityBadge visibility={fn.visibility} />
        </div>

        {fn.description && (
          <p className="mt-4 text-sm text-neutral-500 line-clamp-2 leading-relaxed">
            {fn.description}
          </p>
        )}
      </div>

      {/* Stats */}
      <div className="relative z-10 px-6 py-5 bg-gradient-to-b from-neutral-50/50 to-neutral-50">
        <div className="grid grid-cols-2 gap-3 mb-4">
          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-white border border-neutral-100 shadow-sm">
            <div className="w-8 h-8 rounded-lg bg-neutral-100 flex items-center justify-center">
              <Play size={14} className="text-neutral-600" />
            </div>
            <div>
              <div className="text-[10px] text-neutral-400 uppercase tracking-wider font-medium">Runs</div>
              <div className="font-bold text-neutral-800">{(fn.stats?.total_runs || 0).toLocaleString()}</div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-white border border-neutral-100 shadow-sm">
            <div className="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center">
              <TrendingUp size={14} className="text-emerald-600" />
            </div>
            <div>
              <div className="text-[10px] text-neutral-400 uppercase tracking-wider font-medium">Success</div>
              <div className="font-bold text-emerald-600">
                {fn.stats?.total_runs > 0
                  ? Math.round((fn.stats.total_succeeded / fn.stats.total_runs) * 100)
                  : 0}%
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-gradient-to-br from-black to-neutral-800 text-white shadow-lg">
            <div className="w-8 h-8 rounded-lg bg-white/10 flex items-center justify-center">
              <DollarSign size={14} className="text-white" />
            </div>
            <div>
              <div className="text-[10px] text-white/60 uppercase tracking-wider font-medium">Earned</div>
              <div className="font-bold font-mono text-white">
                ${((fn.stats?.total_tokens_earned || 0) / 1_000_000).toFixed(2)}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-white border border-neutral-100 shadow-sm">
            <div className="w-8 h-8 rounded-lg bg-neutral-100 flex items-center justify-center">
              <Clock size={14} className="text-neutral-600" />
            </div>
            <div>
              <div className="text-[10px] text-neutral-400 uppercase tracking-wider font-medium">Billed</div>
              <div className="font-bold text-neutral-800">{fn.stats?.total_seconds_billed || 0}s</div>
            </div>
          </div>
        </div>

        {/* Liquidity */}
        {fn.visibility === "monetized" && (
          <div className="pt-4 border-t border-neutral-200/50">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs text-neutral-400">
                <Droplets size={12} />
                <span className="font-medium">Liquidity Pool</span>
              </div>
              <LiquidityIndicator
                balance={fn.liquidity?.balance || 0}
                threshold={fn.liquidity?.threshold || 1000}
                isSafe={fn.liquidity?.is_safe || false}
              />
            </div>
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="relative z-10 px-6 py-4 border-t border-neutral-100 flex items-center justify-between bg-white">
        <div className="flex items-center gap-3">
          <span className="text-[11px] text-neutral-400 font-mono bg-neutral-100 px-2 py-1 rounded-md">
            v{fn.latest_version || "1.0.0"}
          </span>
          <span className="text-neutral-200">|</span>
          <span className="text-[11px] text-neutral-400">
            {fn.versions_count} version{fn.versions_count !== 1 ? "s" : ""}
          </span>
        </div>

        <div className="flex items-center gap-1">
          <Link
            to={`/f/${fn.id}`}
            target="_blank"
            rel="noopener noreferrer"
            className="p-2.5 rounded-xl text-neutral-400 hover:text-black hover:bg-neutral-100 transition-colors duration-200"
            title="View public page"
          >
            <ExternalLink size={16} />
          </Link>
          <Link
            to={`/f/${fn.id}?edit=true`}
            target="_blank"
            rel="noopener noreferrer"
            className="p-2.5 rounded-xl text-neutral-400 hover:text-black hover:bg-neutral-100 transition-colors duration-200"
            title="Edit function"
          >
            <Settings size={16} />
          </Link>
          <Link
            to={`/my-functions/${fn.id}/analytics`}
            className="p-2.5 rounded-xl text-neutral-400 hover:text-black hover:bg-neutral-100 transition-colors duration-200"
            title="Analytics"
          >
            <BarChart3 size={16} />
          </Link>
        </div>
      </div>
    </motion.article>
  );
};

/* -------------------- Empty State -------------------- */
const EmptyState = () => (
  <motion.div
    initial={{ opacity: 0, y: 20 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
    className="flex flex-col items-center justify-center py-24 px-6"
  >
    <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-neutral-100 to-neutral-50 border border-neutral-200 flex items-center justify-center mb-8 shadow-xl shadow-neutral-200/50">
      <Box size={40} className="text-neutral-400" strokeWidth={1.5} />
    </div>

    <h3 className="text-2xl md:text-3xl font-bold text-black mb-3 tracking-tight">
      No functions yet
    </h3>

    <p className="text-neutral-500 text-center max-w-md mb-10 text-lg leading-relaxed">
      You haven't created any functions. Start building your first tool and monetize your code.
    </p>

    <Link to="/editor">
      <motion.button
        whileHover={{ scale: 1.02, y: -2 }}
        whileTap={{ scale: 0.98 }}
        className="h-14 px-8 rounded-2xl bg-black text-white font-semibold flex items-center gap-3 shadow-[0_10px_40px_-10px_rgba(0,0,0,0.4)] transition-shadow duration-300"
      >
        <Rocket size={18} />
        Create your first function
        <ArrowRight size={18} />
      </motion.button>
    </Link>
  </motion.div>
);

/* -------------------- Loading State -------------------- */
const LoadingState = () => (
  <div className="flex flex-col items-center justify-center py-24">
    <div className="w-16 h-16 rounded-2xl bg-black flex items-center justify-center mb-6 shadow-xl">
      <Loader2 size={28} className="text-white animate-spin" />
    </div>
    <p className="text-neutral-500 text-base font-medium">
      Loading your functions...
    </p>
  </div>
);

/* -------------------- Stats Summary -------------------- */
const StatsSummary = ({ globalStats }) => {
  const stats = [
    {
      label: "Total Functions",
      value: globalStats.total_functions,
      icon: Layers,
      gradient: "from-neutral-900 to-neutral-700",
      iconBg: "bg-white/10"
    },
    {
      label: "Published",
      value: globalStats.published_functions,
      icon: Eye,
      gradient: "from-emerald-500 to-emerald-600",
      iconBg: "bg-white/20"
    },
    {
      label: "Total Runs",
      value: globalStats.total_runs || 0,
      icon: Play,
      gradient: "from-sky-500 to-sky-600",
      iconBg: "bg-white/20"
    },
    {
      label: "Total Earned",
      value: ((globalStats.total_tokens_earned || 0) / 1_000_000),
      icon: DollarSign,
      gradient: "from-amber-500 to-amber-600",
      iconBg: "bg-white/20",
      prefix: "$",
      decimals: 2
    },
  ];

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 md:gap-5 mb-10">
      {stats.map((stat, i) => (
        <motion.div
          key={stat.label}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: i * 0.08, ease: EASE_OUT_EXPO }}
          whileHover={{ y: -4, transition: { duration: 0.2 } }}
          className={cls(
            "relative overflow-hidden rounded-2xl md:rounded-3xl p-5 md:p-6 text-white shadow-xl transition-shadow duration-300",
            `bg-gradient-to-br ${stat.gradient}`
          )}
        >
          {/* Background decoration */}
          <div className="absolute right-0 top-0 opacity-10 transform translate-x-4 -translate-y-4 pointer-events-none">
            <stat.icon size={80} strokeWidth={1} />
          </div>

          <div className="relative z-10">
            <div className="flex items-center justify-between mb-4">
              <span className="text-[10px] md:text-xs font-bold text-white/70 uppercase tracking-widest">{stat.label}</span>
              <div className={cls("w-10 h-10 rounded-xl flex items-center justify-center", stat.iconBg)}>
                <stat.icon size={18} />
              </div>
            </div>
            <div className="text-2xl md:text-3xl font-bold tracking-tight">
              <AnimatedCounter
                value={stat.value}
                duration={1.5}
                prefix={stat.prefix || ""}
                decimals={stat.decimals || 0}
              />
            </div>
          </div>
        </motion.div>
      ))}
    </div>
  );
};

/* -------------------- Main Page Component -------------------- */
export default function MyFunctionsPage() {
  const { me, jwt } = useAuth();
  const navigate = useNavigate();

  const [functions, setFunctions] = React.useState([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState(null);
  const [search, setSearch] = React.useState("");
  const [visibility, setVisibility] = React.useState("all");
  const [page, setPage] = React.useState(1);
  const [total, setTotal] = React.useState(0);
  const [globalStats, setGlobalStats] = React.useState(null);
  const globalStatsLoaded = React.useRef(false);
  const limit = 12;

  // Redirect if not logged in
  React.useEffect(() => {
    if (!me) {
      navigate("/auth", { state: { from: "/my-functions" } });
    }
  }, [me, navigate]);

  // Fetch functions
  const fetchFunctions = React.useCallback(async () => {
    if (!me || !jwt) return;

    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams();
      params.set("page", page.toString());
      params.set("limit", limit.toString());
      if (search) params.set("search", search);
      if (visibility !== "all") params.set("visibility", visibility);

      const data = await apiFetch(`/me/functions?${params.toString()}`, { jwt });
      setFunctions(data.items || []);
      setTotal(data.total || 0);
      // Only set global stats once to prevent re-animation on page change
      if (!globalStatsLoaded.current && data.global_stats) {
        setGlobalStats(data.global_stats);
        globalStatsLoaded.current = true;
      }
    } catch (err) {
      setError(err?.message || "Failed to load functions");
    } finally {
      setLoading(false);
    }
  }, [me, jwt, page, search, visibility]);

  React.useEffect(() => {
    fetchFunctions();
  }, [fetchFunctions]);

  // Debounced search
  const [searchInput, setSearchInput] = React.useState("");
  React.useEffect(() => {
    const timeout = setTimeout(() => {
      setSearch(searchInput);
      setPage(1);
    }, 300);
    return () => clearTimeout(timeout);
  }, [searchInput]);

  const totalPages = Math.ceil(total / limit);

  if (!me) return null;

  return (
    <div className="min-h-screen bg-white selection:bg-black selection:text-white overflow-x-hidden">
      <GridPattern />

      {/* Hero Header */}
      <div className="relative overflow-hidden">
        <div className="max-w-7xl mx-auto px-5 sm:px-6 pt-12 pb-10 md:pt-16 md:pb-14">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-8">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
            >
              {/* Badge */}
              <div className="inline-flex items-center gap-2 mb-6 px-4 py-2 rounded-full border border-neutral-200 bg-white/80 backdrop-blur-xl text-xs font-medium text-neutral-600">
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-black opacity-40"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-black"></span>
                </span>
                Developer Dashboard
              </div>

              <h1 className="text-4xl md:text-5xl lg:text-6xl font-bold tracking-tight text-black mb-4">
                My{" "}
                <span className="relative inline-block">
                  <span className="text-shimmer">Functions</span>
                  <span className="absolute -bottom-1 left-0 right-0 h-1 bg-black" />
                </span>
              </h1>

              <p className="text-neutral-500 text-lg md:text-xl max-w-lg leading-relaxed">
                Manage, monitor, and monetize your published tools.
              </p>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.1, ease: EASE_OUT_EXPO }}
            >
              <Link to="/editor">
                <motion.button
                  whileHover={{ scale: 1.02, y: -2 }}
                  whileTap={{ scale: 0.98 }}
                  className="h-14 md:h-16 px-8 md:px-10 rounded-2xl md:rounded-full bg-black text-white font-semibold flex items-center gap-3 shadow-[0_10px_40px_-10px_rgba(0,0,0,0.4)] transition-shadow duration-300 text-base md:text-lg"
                >
                  <Plus size={20} />
                  New Function
                  <ArrowRight size={18} className="hidden md:block" />
                </motion.button>
              </Link>
            </motion.div>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="max-w-7xl mx-auto px-5 sm:px-6 pb-20">
        {/* Stats Summary - always visible once loaded, independent of loading state */}
        {globalStats && globalStats.total_functions > 0 && (
          <StatsSummary globalStats={globalStats} />
        )}

        {/* Filters */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.2, ease: EASE_OUT_EXPO }}
          className="flex flex-col md:flex-row gap-4 mb-10"
        >
          {/* Search */}
          <div className="relative flex-1">
            <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400" />
            <input
              type="text"
              placeholder="Search functions..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="w-full h-14 pl-12 pr-4 rounded-2xl border border-neutral-200 bg-white text-black placeholder:text-neutral-400 focus:outline-none focus:ring-2 focus:ring-black focus:border-transparent transition-all duration-200 text-base"
            />
          </div>

          {/* Visibility Filter */}
          <div className="flex items-center gap-1.5 p-1.5 bg-neutral-100 rounded-2xl">
            {[
              { value: "all", label: "All" },
              { value: "monetized", label: "Published" },
              { value: "unlisted", label: "Unlisted" },
            ].map((opt) => (
              <button
                key={opt.value}
                onClick={() => { setVisibility(opt.value); setPage(1); }}
                className={cls(
                  "px-5 py-3 rounded-xl text-sm font-semibold transition-all duration-200",
                  visibility === opt.value
                    ? "bg-black text-white shadow-lg"
                    : "text-neutral-500 hover:text-black hover:bg-white"
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>

          {/* Refresh */}
          <button
            onClick={fetchFunctions}
            disabled={loading}
            className="h-14 w-14 flex items-center justify-center rounded-2xl border border-neutral-200 bg-white text-neutral-500 hover:text-black hover:border-neutral-300 hover:shadow-lg transition-all duration-200 disabled:opacity-50"
          >
            <RefreshCw size={20} className={loading ? "animate-spin" : ""} />
          </button>
        </motion.div>

        {/* Error State */}
        <AnimatePresence mode="wait">
          {error && (
            <motion.div
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.3 }}
              className="bg-gradient-to-r from-rose-50 to-rose-100 border border-rose-200 rounded-2xl p-6 mb-8"
            >
              <div className="flex items-start gap-4">
                <div className="w-10 h-10 rounded-xl bg-rose-500 flex items-center justify-center shrink-0">
                  <AlertTriangle size={20} className="text-white" />
                </div>
                <div>
                  <p className="text-rose-700 font-medium mb-2">{error}</p>
                  <button
                    onClick={fetchFunctions}
                    className="text-sm font-bold text-rose-600 hover:text-rose-800 underline underline-offset-2"
                  >
                    Try again
                  </button>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Content */}
        {loading ? (
          <LoadingState />
        ) : functions.length === 0 ? (
          <EmptyState />
        ) : (
          <>
            {/* Functions Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {functions.map((fn, i) => (
                <FunctionCard key={fn.id} fn={fn} index={i} />
              ))}
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.3, duration: 0.4 }}
                className="flex items-center justify-center gap-3 mt-16"
              >
                <button
                  onClick={() => setPage(p => Math.max(1, p - 1))}
                  disabled={page === 1}
                  className="px-6 py-3 rounded-xl border border-neutral-200 bg-white text-neutral-600 font-medium hover:bg-neutral-50 hover:border-neutral-300 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200"
                >
                  Previous
                </button>

                <div className="flex items-center gap-1 px-2">
                  {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
                    let pageNum;
                    if (totalPages <= 5) {
                      pageNum = i + 1;
                    } else if (page <= 3) {
                      pageNum = i + 1;
                    } else if (page >= totalPages - 2) {
                      pageNum = totalPages - 4 + i;
                    } else {
                      pageNum = page - 2 + i;
                    }
                    return (
                      <button
                        key={pageNum}
                        onClick={() => setPage(pageNum)}
                        className={cls(
                          "w-12 h-12 rounded-xl font-semibold transition-all duration-200",
                          page === pageNum
                            ? "bg-black text-white shadow-lg"
                            : "text-neutral-500 hover:bg-neutral-100"
                        )}
                      >
                        {pageNum}
                      </button>
                    );
                  })}
                </div>

                <button
                  onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  className="px-6 py-3 rounded-xl border border-neutral-200 bg-white text-neutral-600 font-medium hover:bg-neutral-50 hover:border-neutral-300 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200"
                >
                  Next
                </button>
              </motion.div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
