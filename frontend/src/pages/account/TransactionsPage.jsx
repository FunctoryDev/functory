// src/pages/TransactionsPage.jsx
import React, { useEffect, useMemo, useState } from "react";
import { Page, apiFetch, useAuth, fmtInt, CopyButton, SkeletonCard, cls } from "@/App"; // Assure-toi que cls est exporté ou utilise une fonction utilitaire
import { usePriceDisplay } from "@/settings";
import { motion } from "framer-motion";
import { 
  Search, RefreshCw, Download, 
  TrendingUp, TrendingDown, Activity,
  ArrowRight, Hash, Key
} from "lucide-react";

/* --- VISUAL ASSETS (Inspired by Home) --- */

const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-slate-50/50 fixed">
    <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
    <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/80 to-white pointer-events-none" />
  </div>
);

const FADE_UP = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.4, ease: "easeOut" } }
};

/* --- COMPONENTS --- */

function Pill({ active, onClick, children }) {
  return (
    <button
      onClick={onClick}
      className={[
        "relative px-4 py-2 rounded-full text-xs font-bold tracking-wide transition-all duration-300",
        active
          ? "bg-black text-white shadow-lg shadow-black/10 scale-105"
          : "bg-white text-slate-500 hover:text-black hover:bg-slate-100 border border-slate-200",
      ].join(" ")}
    >
      {children}
    </button>
  );
}

function Badge({ kind }) {
  const k = String(kind || "").toLowerCase();
  let style = "bg-slate-100 text-slate-600 border-slate-200";
  let icon = null;

  if (k.startsWith("credit")) {
    style = "bg-emerald-50 text-emerald-700 border-emerald-200";
    icon = <TrendingUp size={10} className="mr-1" />;
  } else if (k.startsWith("debit")) {
    style = "bg-rose-50 text-rose-700 border-rose-200";
    icon = <TrendingDown size={10} className="mr-1" />;
  }

  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider border ${style}`}>
      {icon}
      {kind || "OTHER"}
    </span>
  );
}

function StatCard({ label, value, hint, intent = "neutral", icon: Icon }) {
  const colorClass =
    intent === "pos" ? "text-emerald-600" :
    intent === "neg" ? "text-rose-600" :
    "text-black";

  return (
    <motion.div 
      variants={FADE_UP}
      className="relative overflow-hidden rounded-[1.5rem] border border-slate-200 bg-white p-6 shadow-sm hover:shadow-md transition-shadow group"
    >
      {/* Decorative Blob for visual consistency with Home */}
      <div className={`absolute -right-10 -top-10 h-32 w-32 rounded-full opacity-0 group-hover:opacity-20 transition-opacity duration-500 blur-2xl pointer-events-none ${
         intent === 'pos' ? 'bg-emerald-400' : intent === 'neg' ? 'bg-rose-400' : 'bg-slate-400'
      }`} />

      <div className="flex items-start justify-between mb-4">
        <div className="text-xs font-bold text-slate-400 uppercase tracking-widest">{label}</div>
        {Icon && <div className="p-2 bg-slate-50 rounded-full text-slate-400 group-hover:text-black transition-colors"><Icon size={16} /></div>}
      </div>
      
      <div className={`text-3xl font-mono font-bold tracking-tight ${colorClass}`}>
        {value}
      </div>
      {hint && <div className="text-xs text-slate-400 mt-2 font-medium">{hint}</div>}
    </motion.div>
  );
}

function MobileTxnCard({ t, display, tokensText }) {
  const amountPos = t.amount >= 0;
  const formattedDate = new Date(t.at).toLocaleString("en-US", { month: 'short', day: 'numeric', hour: '2-digit', minute:'2-digit' });
  const sign = t.amount < 0 ? "−" : "+";
  const absTok = Math.abs(t.amount) / 1000;
  
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm active:scale-[0.98] transition-transform">
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="space-y-1">
          <p className="text-xs font-medium text-slate-400">{formattedDate}</p>
          <Badge kind={t.kind} />
        </div>
        <div className={`text-right ${amountPos ? "text-emerald-600" : "text-rose-600"}`}>
          {display === "tokens" ? (
            <span className="font-mono text-base font-bold">{sign}◆ {fmtInt(absTok)}</span>
          ) : (
            <div className="flex flex-col items-end">
              <span className="font-bold text-base">{sign}{tokensText(absTok)}</span>
              <span className="font-mono text-[10px] text-slate-400">{fmtInt(absTok)} toks</span>
            </div>
          )}
        </div>
      </div>
      
      {t.note && (
        <div className="bg-slate-50 rounded-xl p-3 mb-3 border border-slate-100">
           <p className="text-sm text-slate-700 italic">"{t.note}"</p>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2 text-[10px] text-slate-500 pt-2 border-t border-slate-100">
        <div className="flex items-center gap-1">
          <Key size={10} />
          <span className="font-mono">{t.api_key_id?.slice(0, 6) || "—"}</span>
        </div>
        <div className="flex items-center justify-end gap-1">
          <Hash size={10} />
          {t.run_id ? (
            <div className="inline-flex items-center gap-2">
              <span className="font-mono">{String(t.run_id).slice(0, 8)}…</span>
              <CopyButton text={t.run_id} label="" size="xs" />
            </div>
          ) : "—"}
        </div>
      </div>
    </div>
  );
}

function DesktopTxnRow({ t, display, tokensText }) {
  const amountClass = t.amount < 0 ? "text-rose-600" : "text-emerald-600";
  const formattedDate = new Date(t.at).toLocaleString("en-US", { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute:'2-digit' });
  const sign = t.amount < 0 ? "−" : "+";
  const absTok = Math.abs(t.amount) / 1000;

  return (
    <tr className="group hover:bg-slate-50/80 transition-colors border-b border-slate-100 last:border-0">
      <td className="px-6 py-4 text-sm font-medium text-slate-600 whitespace-nowrap">
        {formattedDate}
      </td>
      <td className="px-6 py-4">
        <Badge kind={t.kind} />
      </td>
      <td className="px-6 py-4">
         {t.note ? <span className="text-sm text-slate-700 truncate max-w-[200px] block" title={t.note}>{t.note}</span> : <span className="text-slate-300">—</span>}
      </td>
      <td className={`px-6 py-4 text-right ${amountClass}`}>
        {display === "tokens" ? (
          <span className="font-mono text-sm font-bold bg-slate-50 px-2 py-1 rounded-md">{sign}◆ {fmtInt(absTok)}</span>
        ) : (
          <div className="inline-flex flex-col items-end">
            <span className="font-bold text-sm">{sign}{tokensText(absTok)}</span>
            <span className="font-mono text-[10px] text-slate-400">{fmtInt(absTok)} toks</span>
          </div>
        )}
      </td>
      <td className="px-6 py-4 text-right">
        {t.run_id ? (
          <span className="inline-flex items-center justify-end gap-2 group-hover:opacity-100 opacity-60 transition-opacity">
            <span className="font-mono text-xs text-slate-500 bg-white border border-slate-200 px-1.5 py-0.5 rounded">{String(t.run_id).slice(0, 8)}…</span>
            <CopyButton text={t.run_id} label="" />
          </span>
        ) : (
          <span className="text-slate-300 text-xs">—</span>
        )}
      </td>
    </tr>
  );
}

/* --- MAIN PAGE --- */

export default function TransactionsPage() {
  const { jwt, me } = useAuth();
  const { display, tokensText } = usePriceDisplay();

  const [txns, setTxns] = useState([]);
  const [stats, setStats] = useState({ credits: 0, debits: 0, net: 0 });
  const [tab, setTab] = useState("all");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchPage = async (reset = false) => {
    if (!jwt) return;
    setLoading(true);
    try {
      const res = await apiFetch(`/me/tokens/transactions?limit=50&offset=${reset ? 0 : offset}`, { jwt });
      if (reset) {
        setTxns(res.items || []);
      } else {
        setTxns(prev => [...prev, ...(res.items || [])]);
      }
      setOffset(res.next_offset || 0);
      setHasMore(res.has_more);
      // recalculer stats
      const all = reset ? res.items : [...txns, ...(res.items || [])];
      const credits = all.filter(t => t.amount > 0).reduce((s, t) => s + t.amount/1000, 0);
      const debits  = all.filter(t => t.amount < 0).reduce((s, t) => s + t.amount/1000, 0);
      setStats({ credits, debits, net: credits + debits });
      setError(null);
    } catch (e) {
      setError(e?.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchPage(true); }, [jwt]);

  const filtered = useMemo(() => {
    const list = Array.isArray(txns) ? txns : [];
    const byTab =
      tab === "credit" ? list.filter(t => t.amount > 0)
      : tab === "debit" ? list.filter(t => t.amount < 0)
      : list;
    const qq = q.trim().toLowerCase();
    if (!qq) return byTab;
    return byTab.filter(t => {
      const hay = `${t.kind || ""} ${t.note || ""} ${t.api_key_id || ""} ${t.run_id || ""}`.toLowerCase();
      return hay.includes(qq);
    });
  }, [txns, tab, q]);

  const downloadCSV = () => {
    const rows = [
      ["at", "kind", "amount", "note", "api_key_id", "run_id"],
      ...(filtered || []).map(t => [
        new Date(t.at).toISOString(),
        t.kind || "",
        t.amount / 1000,
        (t.note || "").replace(/\n/g, " "),
        t.api_key_id || "",
        t.run_id || "",
      ]),
    ];
    const csv = rows.map(r => r.map(v => {
      const s = String(v ?? "");
      return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    }).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "transactions.csv"; a.click();
    URL.revokeObjectURL(url);
  };

  if (!me) {
    return (
      <Page hideHeader>
        <GridPattern />
        <div className="max-w-3xl mx-auto space-y-6 pt-24 relative z-10">
          <SkeletonCard />
          <div className="rounded-[2rem] p-8 bg-white border border-slate-200 text-center shadow-xl">
            <p className="text-slate-600 font-medium">Please sign in to view your transactions.</p>
          </div>
        </div>
      </Page>
    );
  }

  if (error) {
    return (
      <Page hideHeader>
        <GridPattern />
        <div className="max-w-3xl mx-auto space-y-6 pt-24 relative z-10">
          <h1 className="text-4xl font-bold tracking-tighter">Transactions</h1>
          <div className="rounded-[2rem] bg-white border border-red-100 shadow-sm p-8">
            <p className="text-rose-600 font-bold">Error: {error}</p>
          </div>
        </div>
      </Page>
    );
  }

  return (
    <Page hideHeader>
      <div className="relative w-full min-h-screen pb-20">
        <GridPattern />
        
        {/* Background Gradients (Similar to Home) */}
        <div className="fixed top-0 left-0 w-[500px] h-[500px] bg-sky-400/10 rounded-full blur-[120px] pointer-events-none mix-blend-multiply" />
        <div className="fixed bottom-0 right-0 w-[500px] h-[500px] bg-slate-200/40 rounded-full blur-[120px] pointer-events-none mix-blend-multiply" />

        <div className="max-w-6xl mx-auto space-y-12 pt-12 md:pt-20 px-4 md:px-8 relative z-10">
          
          {/* HERO */}
          <motion.header 
            initial="hidden" animate="visible" variants={FADE_UP}
            className="space-y-4"
          >
            <h1 className="text-4xl md:text-6xl font-bold tracking-tighter text-black">
              Transactions
            </h1>
            <p className="max-w-2xl text-lg text-slate-500 font-normal leading-relaxed">
              Review credits, debits, and per-run usage. Filter, search, or export your data to control your spend.
            </p>
          </motion.header>

          {/* TOOLBAR */}
          <motion.section 
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="rounded-[2rem] bg-white border border-slate-200 shadow-sm p-2 md:p-3"
          >
            <div className="flex flex-col md:flex-row md:items-center gap-4">
              {/* Pills Wrapper */}
              <div className="flex items-center gap-2 p-1 bg-slate-50 rounded-full border border-slate-100 overflow-x-auto no-scrollbar">
                <Pill active={tab === "all"} onClick={() => setTab("all")}>All</Pill>
                <Pill active={tab === "credit"} onClick={() => setTab("credit")}>Credits</Pill>
                <Pill active={tab === "debit"} onClick={() => setTab("debit")}>Debits</Pill>
              </div>

              <div className="h-px w-full md:w-px md:h-8 bg-slate-200 mx-2 hidden md:block" />

              {/* Search */}
              <div className="flex-1">
                <div className="group relative flex items-center gap-3 rounded-full bg-slate-50 px-4 py-2.5 transition-all focus-within:bg-white focus-within:ring-2 focus-within:ring-black/5">
                  <Search className="text-slate-400 group-focus-within:text-black transition-colors" size={18} />
                  <input
                    placeholder="Search by note, run ID, API key..."
                    className="w-full bg-transparent text-sm font-medium outline-none placeholder:text-slate-400 text-black"
                    value={q}
                    onChange={(e) => setQ(e.target.value)}
                  />
                </div>
              </div>

              {/* Actions */}
              <div className="flex items-center justify-end gap-2 pr-2">
                <button 
                  onClick={() => fetchPage(true)} 
                  className="p-3 text-slate-500 hover:text-black hover:bg-slate-50 rounded-full transition-colors"
                  title="Refresh"
                >
                  <RefreshCw size={18} />
                </button>
                <button 
                  onClick={downloadCSV} 
                  className="flex items-center gap-2 px-5 py-2.5 text-sm font-bold text-black border border-slate-200 rounded-full hover:bg-black hover:text-white transition-all shadow-sm"
                >
                  <Download size={16} />
                  <span className="hidden sm:inline">Export CSV</span>
                </button>
              </div>
            </div>
          </motion.section>

          {/* LIST */}
          {txns.length === 0 && !loading ? (
            <section className="rounded-[2.5rem] bg-white border border-slate-200 p-20 text-center">
              <div className="inline-flex items-center justify-center w-20 h-20 bg-slate-50 rounded-full mb-6 text-4xl">🧾</div>
              <h3 className="text-xl font-bold text-black mb-2">No transactions yet</h3>
              <p className="text-slate-500">Activity will show up here once you start running functions.</p>
            </section>
          ) : (
            <motion.div 
               initial={{ opacity: 0 }} 
               animate={{ opacity: 1 }} 
               transition={{ duration: 0.5 }}
            >
              {/* DESKTOP TABLE */}
              <div className="hidden md:block rounded-[2.5rem] bg-white border border-slate-200 shadow-xl shadow-slate-200/50 overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="min-w-full">
                    <thead className="bg-slate-50 border-b border-slate-100">
                      <tr>
                        <th className="text-left px-6 py-4 text-xs font-bold text-slate-400 uppercase tracking-widest">Date</th>
                        <th className="text-left px-6 py-4 text-xs font-bold text-slate-400 uppercase tracking-widest">Type</th>
                        <th className="text-left px-6 py-4 text-xs font-bold text-slate-400 uppercase tracking-widest">Note</th>
                        <th className="text-right px-6 py-4 text-xs font-bold text-slate-400 uppercase tracking-widest">
                          {display === "tokens" ? "Amount (tokens)" : `Amount (${display})`}
                        </th>
                        <th className="text-right px-6 py-4 text-xs font-bold text-slate-400 uppercase tracking-widest">Reference</th>
                      </tr>
                    </thead>
                    <tbody className="bg-white">
                      {filtered.map((t) => (
                        <DesktopTxnRow key={t.id} t={t} display={display} tokensText={tokensText} />
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* MOBILE CARDS */}
              <div className="md:hidden grid grid-cols-1 gap-4">
                {filtered.map((t) => (
                  <MobileTxnCard key={t.id} t={t} display={display} tokensText={tokensText} />
                ))}
              </div>

              {/* LOAD MORE */}
              {hasMore && (
                <div className="text-center mt-12">
                  <button
                    onClick={() => fetchPage(false)}
                    disabled={loading}
                    className="group px-8 py-3 rounded-full text-sm font-bold bg-white border border-slate-200 text-black hover:bg-black hover:text-white hover:border-black transition-all shadow-lg shadow-slate-200 hover:shadow-xl disabled:opacity-50 flex items-center justify-center gap-2 mx-auto"
                  >
                    {loading ? "Loading..." : (
                        <>
                          Load more history <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" />
                        </>
                    )}
                  </button>
                </div>
              )}
            </motion.div>
          )}

          <div className="text-center py-4">
             <p className="text-xs font-medium text-slate-400 bg-slate-50 inline-block px-4 py-2 rounded-full border border-slate-100">
                1 token ≈ 1 second of compute. Positive = credits; Negative = usage.
            </p>
          </div>
        </div>
      </div>
    </Page>
  );
}