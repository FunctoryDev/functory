// src/pages/account/RunsPage.jsx
import React, { useEffect, useState, useRef } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion"; 
import {
  Page,
  Button,
  SkeletonCard,
  useAuth,
  useToast,
  apiFetch,
  fmtInt,
} from "@/App";

import { fmtDateUser, usePriceDisplay } from "@/settings";

// Icons (Style Home)
import { 
  Activity, 
  Clock, 
  Zap, 
  Terminal, 
  ChevronRight, 
  Coins 
} from "lucide-react";

import RunDetailSheet, { StatusBadge } from "../../components/RunDetailSheet";

const PAGE_SIZE = 30;

/* ---------- Visual Atoms (Design System) ---------- */

const GridPattern = () => {
  return (
    <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-slate-50/50">
      <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/80 to-white pointer-events-none" />
    </div>
  );
};

// Animation variants (Optimisé Firefox: on anime le bloc, pas les lignes)
const FADE_UP = {
  hidden: { opacity: 0, y: 20 },
  visible: { 
    opacity: 1, 
    y: 0, 
    transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1] } 
  }
};

/* ---------- Helpers (Logique conservée) ---------- */

function getFunctionDisplayName(it) {
  const fn = it?.function;
  if (!fn) return "—";
  if (fn.name) return fn.name;
  if (fn.path) {
    const segs = String(fn.path).split("/");
    return segs[segs.length - 1] || fn.path;
  }
  if (it?.deployment_name && it.deployment_name.includes("/")) {
    const segs = String(it.deployment_name).split("/");
    return segs[segs.length - 1];
  }
  return it?.deployment_name || "—";
}

function getDisplayedPrice(it, priceOverrides) {
  const override = priceOverrides[it.id];
  const base = it?.pricing?.total_price_tokens;
  const raw = override ?? base;
  const val = Number.isFinite(raw) ? raw / 1000 : null;
  return val;
}

/* ---------- Page ---------- */

export default function RunsPage() {
  const { jwt } = useAuth();
  const { push } = useToast();
  const { display, tokensText } = usePriceDisplay();

  const [items, setItems] = useState([]);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [nextOffset, setNextOffset] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);

  // Drawer
  const [sheetOpen, setSheetOpen] = useState(false);
  const [activeId, setActiveId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  // Local overrides
  const [prices, setPrices] = useState({});
  const [detailCache, setDetailCache] = useState({});

  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const fetchPage = async (off = 0, append = false) => {
    const qs = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(off) });
    try {
      if (!append) setLoading(true);
      else setLoadingMore(true);

      const res = await apiFetch(`/me/runs?${qs.toString()}`, { jwt });
      const pageItems = Array.isArray(res?.items) ? res.items : [];

      setItems((prev) => (append ? [...prev, ...pageItems] : pageItems));
      setOffset(res?.offset ?? off);
      setHasMore(!!res?.has_more);
      setNextOffset(res?.next_offset ?? null);
    } catch (e) {
      push(`Failed to load runs: ${e?.message || e}`, "error");
    } finally {
      if (mountedRef.current) {
        setLoading(false);
        setLoadingMore(false);
      }
    }
  };

  useEffect(() => {
    if (!jwt) return;
    setPrices({});
    setDetailCache({});
    fetchPage(0, false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jwt]);

  const loadMore = () => {
    if (!hasMore || loadingMore || nextOffset == null) return;
    fetchPage(nextOffset, true);
  };

  const openDetail = async (id) => {
    setActiveId(id);
    setSheetOpen(true);

    if (detailCache[id]) {
      setDetail(detailCache[id]);
      return;
    }

    setDetail(null);
    setDetailLoading(true);
    try {
      const d = await apiFetch(`/me/runs/${id}`, { jwt });
      if (!mountedRef.current) return;

      setDetail(d);
      setDetailCache((prev) => ({ ...prev, [id]: d }));

      const newPrice = d?.pricing?.total_price_tokens;
      if (Number.isFinite(newPrice)) {
        setPrices((prev) => ({ ...prev, [id]: newPrice }));
      }

      const editorName = d?.editor_project_name;
      if (editorName) {
        setItems((prev) =>
          prev.map((it) =>
            it.id === id && !it.editor_project_name
              ? { ...it, editor_project_name: editorName }
              : it
          )
        );
      }

      if (Number.isFinite(newPrice)) {
        setItems((prev) =>
          prev.map((it) =>
            it.id === id
              ? {
                  ...it,
                  pricing: {
                    ...(it.pricing || {}),
                    total_price_tokens: Number.isFinite(it?.pricing?.total_price_tokens)
                      ? it.pricing.total_price_tokens / 1000
                      : newPrice / 1000,
                  },
                }
              : it
          )
        );
      }
    } catch (e) {
      push(`Failed to load run: ${e?.message || e}`, "error");
    } finally {
      if (mountedRef.current) setDetailLoading(false);
    }
  };

  return (
    <Page hideHeader title="Runs">
      {/* Wrapper global avec fond "GridPattern" */}
      <div className="relative min-h-screen w-full bg-white text-slate-900 pb-20">
        <GridPattern />
        
        <div className="relative max-w-6xl mx-auto px-6 pt-12 md:pt-20 space-y-12">
          
          {/* HERO SECTION */}
          <motion.div 
            initial="hidden"
            animate="visible"
            variants={FADE_UP}
            className="flex flex-col gap-6"
          >
            <div>
              <div className="flex items-center gap-3 text-sm font-bold text-slate-400 uppercase tracking-widest mb-4">
                <Activity size={16} className="text-black" />
                <span>Execution History</span>
              </div>
              <h1 className="text-5xl md:text-7xl font-bold tracking-tighter text-black mb-4">
                Your Runs
              </h1>
              <p className="text-lg text-slate-500 max-w-xl leading-relaxed">
                Track every execution, monitor costs in real-time, and debug your functions with precision.
              </p>
            </div>
          </motion.div>

          {/* TABLE SECTION */}
          <motion.section 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2, duration: 0.6 }}
            className="relative"
          >
            {loading ? (
               // Loading State
              <div className="space-y-4">
                {[1, 2, 3].map(i => (
                  <SkeletonCard key={i} className="h-24 rounded-3xl bg-slate-50 border border-slate-100" />
                ))}
              </div>
            ) : items.length === 0 ? (
              // Empty State
              <div className="rounded-[2rem] border border-dashed border-slate-300 bg-slate-50/50 p-16 text-center">
                <div className="inline-flex h-16 w-16 items-center justify-center rounded-full bg-white shadow-sm border border-slate-100 mb-6">
                  <Terminal size={32} className="text-slate-400" />
                </div>
                <h3 className="text-xl font-bold text-slate-900 mb-2">No runs detected</h3>
                <p className="text-slate-500 mb-8 max-w-md mx-auto">
                  Once you trigger a function via API or the Editor, your execution logs and pricing details will appear here instantly.
                </p>
                <Link to="/editor">
                  <Button className="rounded-full bg-black text-white px-8 py-3 font-bold shadow-lg hover:shadow-xl transition-all hover:-translate-y-1">
                    Launch Editor
                  </Button>
                </Link>
              </div>
            ) : (
              // The Table Container
              <div className="rounded-[2.5rem] border border-slate-200 bg-white shadow-2xl shadow-slate-200/50 overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left">
                    <thead>
                      <tr className="border-b border-slate-100 bg-slate-50/80 text-[11px] uppercase tracking-widest text-slate-500 font-bold">
                        <th className="px-8 py-6">Launched</th>
                        <th className="px-6 py-6">Function</th>
                        <th className="px-6 py-6">Status</th>
                        <th className="px-6 py-6">
                          {display === "tokens" ? "Cost (Tokens)" : "Cost (USD)"}
                        </th>
                        <th className="px-6 py-6 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-50">
                      {items.map((it) => {
                        const price = getDisplayedPrice(it, prices);
                        const fnName = getFunctionDisplayName(it);
                        const fnId = it?.function?.id;
                        const editorId = it?.editor_project_id;
                        const editorName = it?.editor_project_name || null;

                        return (
                          <tr
                            key={it.id}
                            // Optimisation Firefox: Hover en CSS pur
                            className="group transition-colors duration-200 hover:bg-slate-50"
                          >
                            {/* Date */}
                            <td className="px-8 py-5 whitespace-nowrap">
                              <div className="flex items-center gap-3">
                                <div className="h-10 w-10 rounded-full bg-slate-50 border border-slate-100 flex items-center justify-center text-slate-400 group-hover:border-slate-200 group-hover:bg-white transition-colors">
                                  <Clock size={16} />
                                </div>
                                <div className="flex flex-col">
                                  <span className="text-sm font-semibold text-slate-700 group-hover:text-black">
                                    {it.submitted_at ? fmtDateUser(it.submitted_at) : "—"}
                                  </span>
                                  <span className="text-xs text-slate-400 font-mono">
                                    {it.submitted_at ? it.submitted_at.split('T')[1].substring(0,8) : ""}
                                  </span>
                                </div>
                              </div>
                            </td>

                            {/* Function Name */}
                            <td className="px-6 py-5">
                              <div className="flex flex-col">
                                {fnId && fnName && fnName !== "—" ? (
                                  <Link
                                    to={`/f/${fnId}`}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="text-base font-bold text-slate-900 hover:underline decoration-slate-300 underline-offset-4 flex items-center gap-2 w-fit"
                                  >
                                    <Zap size={14} className="text-sky-500 fill-sky-500/20" />
                                    {fnName}
                                  </Link>
                                ) : !editorId ? (
                                  <span className="text-slate-400 font-mono text-sm">—</span>
                                ) : null}

                                {editorId && (
                                  <Link
                                    to={`/editor/${editorId}`}
                                    className="text-xs font-medium text-slate-500 hover:text-black mt-1 flex items-center gap-1.5 transition-colors w-fit"
                                  >
                                    <Terminal size={12} />
                                    <span>{(editorName || "Untitled")} (Editor)</span>
                                  </Link>
                                )}
                              </div>
                            </td>

                            {/* Status */}
                            <td className="px-6 py-5">
                              <StatusBadge status={it.status} />
                            </td>

                            {/* Price */}
                            <td className="px-6 py-5 whitespace-nowrap">
                              {price == null ? (
                                <span className="inline-block w-8 h-1 bg-slate-100 rounded-full animate-pulse"/>
                              ) : (
                                <div className="flex items-center gap-2">
                                  <div className={`p-1.5 rounded-lg ${display === "tokens" ? "bg-purple-50 text-purple-600" : "bg-emerald-50 text-emerald-600"}`}>
                                    <Coins size={14} strokeWidth={2.5} />
                                  </div>
                                  <div className="flex flex-col">
                                    {display === "tokens" ? (
                                       <span className="font-mono font-bold text-slate-700">{fmtInt(price)} <span className="text-slate-400 text-xs font-sans">tk</span></span>
                                    ) : (
                                      <>
                                        <span className="font-mono font-bold text-slate-900">{tokensText(price)}</span>
                                        <span className="text-[10px] text-slate-400 font-medium">approx. {fmtInt(price)} tk</span>
                                      </>
                                    )}
                                  </div>
                                </div>
                              )}
                            </td>

                            {/* Action Button */}
                            <td className="px-6 py-5 text-right">
                              <Button
                                className="bg-white hover:bg-black hover:text-white text-slate-900 border border-slate-200 hover:border-black rounded-full px-5 py-2 text-sm font-semibold transition-all shadow-sm group-hover:shadow-md"
                                onClick={() => openDetail(it.id)}
                              >
                                Details
                              </Button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {/* Footer / Load More */}
                {hasMore && (
                  <div className="p-6 border-t border-slate-100 flex justify-center bg-slate-50/50">
                    <Button
                      className="bg-black text-white rounded-full px-8 py-3 disabled:opacity-50 font-bold tracking-tight shadow-xl hover:shadow-2xl hover:scale-105 transition-all flex items-center gap-2"
                      disabled={loadingMore}
                      onClick={loadMore}
                    >
                      {loadingMore ? (
                        <div className="h-4 w-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                      ) : (
                        <ChevronRight className="rotate-90" size={18} />
                      )}
                      <span>Load more runs</span>
                    </Button>
                  </div>
                )}
              </div>
            )}
          </motion.section>
        </div>

        {/* Details drawer (Fonctionnement inchangé) */}
        <RunDetailSheet
          open={sheetOpen}
          onClose={() => setSheetOpen(false)}
          runId={activeId}
          data={detail}
          loading={detailLoading}
        />
      </div>
    </Page>
  );
}