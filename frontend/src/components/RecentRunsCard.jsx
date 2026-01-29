// src/components/RecentRunsCard.jsx
import React from "react";
// On garde les imports logiques
import { Button, fmtInt, useAuth, useToast, apiFetch, cls } from "@/App";
import { fmtDateUser, usePriceDisplay } from "@/settings";

// On ajoute les assets visuels du nouveau design (Framer Motion + Lucide)
import { motion, AnimatePresence } from "framer-motion";
import {
  Activity,
  History,
  Clock,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Ban,
  Coins,
  ChevronDown,
  Loader2
} from "lucide-react";

// --- Sub-components de Design ---

// Animation variants pour l'apparition en cascade (fluide)
const containerVariants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: {
      staggerChildren: 0.05
    }
  }
};

const itemVariants = {
  hidden: { opacity: 0, y: 10 },
  show: { opacity: 1, y: 0, transition: { type: "spring", stiffness: 200, damping: 20 } }
};

function ModernStatusBadge({ status }) {
  const s = String(status || "").toLowerCase();
  
  let icon = Activity;
  let colorClass = "text-slate-500 bg-slate-100 border-slate-200";
  
  if (s === "completed") {
    icon = CheckCircle2;
    colorClass = "text-emerald-600 bg-emerald-50 border-emerald-100";
  } else if (s === "running") {
    icon = Loader2; // Sera animé
    colorClass = "text-blue-600 bg-blue-50 border-blue-100";
  } else if (s === "failed" || s === "crashed") {
    icon = XCircle;
    colorClass = "text-rose-600 bg-rose-50 border-rose-100";
  } else if (s === "cancelled" || s === "canceled") {
    icon = Ban;
    colorClass = "text-amber-600 bg-amber-50 border-amber-100";
  }

  const IconComp = icon;

  return (
    <div className={cls(
      "flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[11px] font-semibold uppercase tracking-wide shadow-sm transition-colors",
      colorClass
    )}>
      <IconComp size={12} className={cls(s === "running" && "animate-spin")} />
      {status || "Unknown"}
    </div>
  );
}

/**
 * Composant Principal
 * Logique inchangée, Design refait à neuf.
 */
export default function PublicRecentRunsCard({
  fnId,
  editorProjectId,
  onOpenDetail,
  pageSize = 5,
}) {
  const { jwt } = useAuth() || {};
  const { push } = useToast();
  const { tokensText, display } = usePriceDisplay();

  const [loading, setLoading] = React.useState(false);
  const [loadingMore, setLoadingMore] = React.useState(false);
  const [items, setItems] = React.useState([]);
  const [total, setTotal] = React.useState(0);
  const [nextOffset, setNextOffset] = React.useState(0);
  const [hasMore, setHasMore] = React.useState(false);

  // --- LOGIC START (Identique à l'original) ---
  const fetchPage = React.useCallback(
    async ({ offset = 0, append = false } = {}) => {
      if (!jwt || (!fnId && !editorProjectId)) return;
      let url =
        `/me/runs?limit=${encodeURIComponent(pageSize)}` +
        `&offset=${encodeURIComponent(offset)}`;
      if (fnId) url += `&function_id=${encodeURIComponent(fnId)}`;
      if (editorProjectId) url += `&editor_project_id=${encodeURIComponent(editorProjectId)}`;

      const res = await apiFetch(url, { method: "GET", jwt });
      const arr = Array.isArray(res?.items) ? res.items : [];
      setTotal(Number(res?.total || arr.length || 0));
      setHasMore(!!res?.has_more);
      setNextOffset(
        Number.isFinite(res?.next_offset) ? Number(res.next_offset) : offset + pageSize
      );

      setItems((prev) => {
        const base = append ? prev : [];
        const map = new Map(base.map((r) => [r.id, r]));
        for (const r of arr) map.set(r.id, r);
        return Array.from(map.values());
      });
    },
    [jwt, fnId, editorProjectId, pageSize]
  );

  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      if (!jwt || (!fnId && !editorProjectId)) {
        setItems([]);
        setTotal(0);
        setHasMore(false);
        return;
      }
      setLoading(true);
      try {
        await fetchPage({ offset: 0, append: false });
      } catch (e) {
        if (!cancelled) {
          setItems([]);
          setTotal(0);
          setHasMore(false);
          push(`Failed to load recent runs: ${e?.message || e}`, "error");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [jwt, fnId, editorProjectId, fetchPage, push]);

  React.useEffect(() => {
    if (!jwt || (!fnId && !editorProjectId)) return;
    const last = { ts: 0 };
    const onRefresh = (e) => {
      const fid = e?.detail?.function_id;
      const eid = e?.detail?.editor_project_id;
      if (fnId && fid && String(fid) !== String(fnId)) return;
      if (editorProjectId && eid && String(eid) !== String(editorProjectId)) return;
      const now = Date.now();
      if (now - last.ts < 800) return;
      last.ts = now;
      fetchPage({ offset: 0, append: false }).catch(() => {});
    };
    window.addEventListener("functory:runs:refresh", onRefresh);
    return () => window.removeEventListener("functory:runs:refresh", onRefresh);
  }, [jwt, fnId, editorProjectId, fetchPage]);

  const onLoadMore = async () => {
    if (loadingMore || !hasMore) return;
    setLoadingMore(true);
    try {
      await fetchPage({ offset: nextOffset, append: true });
    } catch (e) {
      push(`Failed to load more: ${e?.message || e}`, "error");
    } finally {
      setLoadingMore(false);
    }
  };
  // --- LOGIC END ---

  if (!jwt || (!fnId && !editorProjectId)) return null;
  if (!loading && (!items?.length || total <= 0)) return null; 

  return (
    // Container style "Bento" : fond blanc, border subtile, shadow légère.
    // Pas de Card générique ici pour un contrôle total du design.
    <div className="w-full bg-white rounded-[1.5rem] border border-slate-200 shadow-sm overflow-hidden flex flex-col relative group hover:border-slate-300 transition-colors duration-500">
      
      {/* Header "Epic" */}
      <div className="px-6 py-5 border-b border-slate-100 flex items-center justify-between bg-white z-10">
        <div className="flex items-center gap-3">
            <div className="h-8 w-8 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-center text-slate-700">
                <History size={16} />
            </div>
            <div>
                <h3 className="text-lg font-bold text-black tracking-tight leading-none">Usage History</h3>
                <p className="text-xs text-slate-400 font-medium mt-1">Your recent executions</p>
            </div>
        </div>
        {!loading && (
            <div className="text-[10px] font-bold uppercase tracking-widest text-slate-300 bg-slate-50 px-2 py-1 rounded-md border border-slate-100">
                Live
            </div>
        )}
      </div>

      {/* Content Area */}
      <div className="relative">
        {loading ? (
          <div className="p-4 space-y-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <div
                key={i}
                className="rounded-xl border border-slate-100 p-4 bg-slate-50/50 animate-pulse flex items-center justify-between"
              >
                <div className="flex gap-3 w-1/2">
                   <div className="h-8 w-20 bg-slate-200/50 rounded-full" />
                   <div className="h-8 w-24 bg-slate-200/50 rounded-full" />
                </div>
                <div className="h-4 w-16 bg-slate-200/50 rounded" />
              </div>
            ))}
          </div>
        ) : (
          <div className="flex flex-col">
            <AnimatePresence mode="popLayout">
            {items.map((r) => (
              <motion.button
                layout
                initial="hidden"
                animate="show"
                exit={{ opacity: 0, height: 0 }}
                key={r.id}
                variants={itemVariants}
                type="button"
                onClick={() => onOpenDetail?.(r.id)}
                // Design de la ligne : hover fluide, pas de backdrop-filter pour Firefox, usage de bg-slate-50
                className="group/row w-full text-left relative p-4 border-b border-slate-50 last:border-0 hover:bg-slate-50 transition-all duration-200 cursor-pointer outline-none focus:bg-slate-50"
              >
                {/* Petit accent bar à gauche au survol */}
                <div className="absolute left-0 top-0 bottom-0 w-1 bg-black scale-y-0 group-hover/row:scale-y-100 transition-transform origin-center duration-300" />

                <div className="flex items-center justify-between gap-4 pl-2">
                  <div className="flex items-center gap-3 min-w-0">
                    <ModernStatusBadge status={r.status} />
                    
                    <div className="flex items-center gap-1.5 text-xs text-slate-400 group-hover/row:text-slate-600 transition-colors font-medium">
                      <Clock size={12} className="text-slate-300 group-hover/row:text-slate-500" />
                      {r.submitted_at ? fmtDateUser(r.submitted_at, { withTime: true }) : "—"}
                    </div>
                  </div>

                  {/* Pricing Section (Logic Identical) */}
                  <div className="shrink-0 text-right">
                    <div className="inline-flex items-center justify-end gap-2 px-2.5 py-1 rounded-lg bg-white border border-slate-100 group-hover/row:border-slate-200 group-hover/row:shadow-sm transition-all">
                        <Coins size={12} className="text-slate-300" />
                        <div className="text-xs text-slate-700">
                            {(() => {
                            // 1) Source principale: backend -> pricing.owner_discount
                            const od = r?.pricing?.owner_discount;
                            let normal = null, paid = null;
                            if (od && od.eligible) {
                                if (Number.isFinite(od.price_public_tokens)) {
                                normal = Number(od.price_public_tokens) / 1000;
                                }
                                if (Number.isFinite(od.price_public_paid_tokens)) {
                                paid = Number(od.price_public_paid_tokens) / 1000;
                                }
                            }
                            // 2) Fallback legacy
                            if (normal == null || paid == null) {
                                const par = r?.parameters || {};
                                if (normal == null && Number.isFinite(par?._price_public_tokens)) {
                                normal = Number(par._price_public_tokens) / 1000;
                                }
                                if (paid == null && Number.isFinite(par?._price_public_paid_tokens)) {
                                paid = Number(par._price_public_paid_tokens) / 1000;
                                }
                            }
                            // 3) Dernier recours
                            if (paid == null && normal == null && Number.isFinite(r?.pricing?.total_price_tokens)) {
                                paid = Number(r.pricing.total_price_tokens) / 1000;
                            }

                            if (paid == null && normal == null) return <span className="text-slate-300">—</span>;

                            const paidTok = Number(paid ?? normal ?? 0);
                            const showFiat = display !== "tokens";

                            if (normal != null && paid != null && normal !== paid) {
                                const normalTok = Number(normal);
                                return (
                                    <span title={`Discount applied`} className="flex items-center gap-1.5">
                                    {showFiat && (
                                        <>
                                        <span className="font-bold font-mono text-black">{tokensText(paidTok)}</span>
                                        <span className="text-[10px] text-slate-400 line-through decoration-slate-300">
                                            {tokensText(normalTok)}
                                        </span>
                                        </>
                                    )}
                                    <span className={cls("font-mono", showFiat ? "text-[10px] text-slate-400" : "font-bold text-slate-800")}>
                                        {showFiat ? "·" : ""} ◆{fmtInt(paidTok)}
                                    </span>
                                    </span>
                                );
                            }
                            // Pas de réduction
                            return (
                                <span className="flex items-center gap-1.5">
                                    {showFiat && <span className="font-bold font-mono text-black">{tokensText(paidTok)}</span>}
                                    <span className={cls("font-mono", showFiat ? "text-[10px] text-slate-400" : "font-bold text-slate-800")}>
                                    {showFiat ? "·" : ""} ◆{fmtInt(paidTok)}
                                    </span>
                                </span>
                            );
                            })()}
                        </div>
                    </div>
                  </div>
                </div>
              </motion.button>
            ))}
          </AnimatePresence>
          </div>
        )}
      </div>

      {/* Footer / Pagination */}
      <div className="bg-slate-50/50 p-3 border-t border-slate-100 flex items-center justify-between">
            <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider pl-2">
              Run History
            </div>
            
            <div className="flex items-center gap-3">
                <span className="text-xs text-slate-400 font-medium">
                   {total > 0 ? `${items.length} / ${total}` : "0 runs"}
                </span>
                
                {hasMore && (
                <Button
                    onClick={onLoadMore}
                    disabled={loadingMore}
                    className="h-8 rounded-full bg-white border border-slate-200 text-slate-700 hover:bg-black hover:text-white hover:border-black transition-all px-4 text-xs font-bold shadow-sm flex items-center gap-2"
                >
                    {loadingMore && <Loader2 size={12} className="animate-spin" />}
                    {loadingMore ? "Loading..." : "View more"}
                    {!loadingMore && <ChevronDown size={12} />}
                </Button>
                )}
            </div>
      </div>
    </div>
  );
}