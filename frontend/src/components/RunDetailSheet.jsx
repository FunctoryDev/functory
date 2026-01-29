// src/components/RunDetailSheet.jsx
import React, { useMemo } from "react";
import { Link } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  X,
  Copy,
  Clock,
  Coins,
  Terminal,
  FileJson,
  Activity,
  CheckCircle2,
  AlertOctagon,
  PlayCircle,
  CalendarClock,
  StopCircle
} from "lucide-react";

import {
  Button,
  SkeletonCard,
  cls,
  fmtDate,
  fmtInt,
  useToast,
  IfAdmin,
} from "@/App";

import { fmtDateUser, usePriceDisplay } from "@/settings";

import ResultViewer from "../pages/editor/ResultViewer";

import {
  normalizeLogsForDisplay,
  collapseDepsInLogs,
  extractFunctionReturn,
} from "../pages/editor/runUtils";

const TERMINAL = ["completed", "failed", "cancelled", "canceled", "crashed", "stopped"];

/* ---------- Visual Atoms (Updated for Epic Look) ---------- */

// Petit pattern de fond léger pour le sheet
const SheetGridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-[fafafa] opacity-50 pointer-events-none">
    <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:24px_24px]"></div>
  </div>
);

function Badge({ children, tone = "neutral", icon: Icon }) {
  const toneCls =
    {
      neutral: "bg-neutral-100 text-neutral-600 border-neutral-200",
      blue: "bg-blue-50 text-blue-700 border-blue-200",
      green: "bg-emerald-50 text-emerald-700 border-emerald-200",
      red: "bg-rose-50 text-rose-700 border-rose-200",
      amber: "bg-amber-50 text-amber-700 border-amber-200",
      slate: "bg-slate-100 text-slate-700 border-slate-200",
    }[tone] || "bg-neutral-100 text-neutral-600 border-neutral-200";

  return (
    <span
      className={cls(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-bold uppercase tracking-wider border shadow-sm",
        toneCls
      )}
    >
      {Icon && <Icon size={12} strokeWidth={3} />}
      {children}
    </span>
  );
}

function StatusBadge({ status }) {
  const s = String(status || "").toLowerCase();
  const map = {
    completed: { tone: "green", label: "Completed", icon: CheckCircle2 },
    succeeded: { tone: "green", label: "Succeeded", icon: CheckCircle2 },
    running: { tone: "blue", label: "Running", icon: Activity },
    scheduled: { tone: "slate", label: "Scheduled", icon: CalendarClock },
    submitted: { tone: "neutral", label: "Submitted", icon: CalendarClock },
    failed: { tone: "red", label: "Failed", icon: AlertOctagon },
    crashed: { tone: "red", label: "Crashed", icon: AlertOctagon },
    cancelled: { tone: "amber", label: "Cancelled", icon: AlertOctagon },
    canceled: { tone: "amber", label: "Cancelled", icon: AlertOctagon },
    stopped: { tone: "slate", label: "Stopped", icon: StopCircle },
  };
  const meta = map[s] || { tone: "neutral", label: status || "Unknown", icon: Activity };
  return <Badge tone={meta.tone} icon={meta.icon}>{meta.label}</Badge>;
}

// Export StatusBadge for use in other components
export { StatusBadge };

function KeyVal({ k, v, mono = false, icon: Icon }) {
  return (
    <div className="flex flex-col justify-center bg-slate-50/50 p-3 rounded-2xl border border-slate-100">
      <div className="flex items-center gap-2 text-[10px] uppercase tracking-widest text-slate-400 font-bold mb-1">
        {Icon && <Icon size={12} />}
        {k}
      </div>
      <div className={cls("text-sm text-slate-900 truncate font-medium", mono && "font-mono")}>
        {v ?? "—"}
      </div>
    </div>
  );
}

function CopyButton({ text, label = "Copied!" }) {
  const { push } = useToast();
  const onCopy = async () => {
    try {
      await navigator.clipboard.writeText(text || "");
      push(label, "success");
    } catch (e) {
      push(`Copy failed: ${e?.message || e}`, "error");
    }
  };
  return (
    <button
      onClick={onCopy}
      className="group inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-semibold text-slate-600 shadow-sm transition-all hover:border-slate-300 hover:text-black active:scale-95"
    >
      <Copy size={12} />
      <span>Copy</span>
    </button>
  );
}

function isFileLike(v) {
  if (!v || typeof v !== "object") return false;
  if (typeof v._type === "string" && /^(s3file|file)$/i.test(v._type)) return true;
  if (v.presigned_url || v.url) return true;
  if (v.file_b64 && (v.filename || v.mimetype)) return true;
  return false;
}

/* ---------- Helpers ---------- */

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

function stringifyMaybeJSON(x) {
  try {
    return JSON.stringify(x, null, 2);
  } catch {
    try {
      if (typeof x === "string") {
        const parsed = JSON.parse(x);
        return JSON.stringify(parsed, null, 2);
      }
    } catch {}
    try {
      return String(x);
    } catch {
      return "—";
    }
  }
}

/* ---------- Detail modal (export default) ---------- */

export default function RunDetailSheet({ open, onClose, runId, data, loading }) {
  const totalPriceRaw = data?.pricing?.total_price_tokens;
  const totalPrice = Number.isFinite(totalPriceRaw) ? totalPriceRaw / 1000 : null;
  const fnName = data?.function ? getFunctionDisplayName({ function: data.function }) : "—";
  const fnId = data?.function?.id;
  const { display, tokensText } = usePriceDisplay();

  // Params (pretty)
  const renderedParams = useMemo(() => {
    try {
      return JSON.stringify(data?.parameters ?? {}, null, 2);
    } catch {
      return "{}";
    }
  }, [data?.parameters]);

  // Result extraction logic (Unchanged)
  const { resultValue, renderedResult, resultCameFrom } = useMemo(() => {
    if (!data) return { resultValue: null, renderedResult: null, resultCameFrom: null };
    const trySources = [
      data?.meta,
      data?.raw,
      data?.function_return,
      data?.logs,
      data?.raw?.stdout,
      data?.raw?.result_stdout,
      data?.result,
      data,
    ];
    for (const src of trySources) {
      const fr = extractFunctionReturn(src);
      if (fr != null) {
        return {
          resultValue: fr,
          renderedResult: stringifyMaybeJSON(fr),
          resultCameFrom:
            src === data?.meta ? "meta.function_return" :
            src === data?.raw ? "raw.function_return" :
            src === data?.function_return ? "function_return" :
            src === data?.logs ? "logs" :
            src === data?.raw?.stdout ? "raw.stdout" :
            src === data?.raw?.result_stdout ? "raw.result_stdout" :
            src === data?.result ? "result(text)" :
            "finals-like",
        };
      }
    }
    if (data?.result != null) {
      return {
        resultValue: data.result,
        renderedResult: stringifyMaybeJSON(data.result),
        resultCameFrom: "result(raw)",
      };
    }
    return { resultValue: null, renderedResult: null, resultCameFrom: null };
  }, [data]);

  const isFileResult = useMemo(() => isFileLike(resultValue), [resultValue]);

  // Logs logic (Unchanged)
  const logsText = useMemo(() => {
    if (!data) return null;
    const candidates = [
      data?.logs,
      data?.raw?.logs,
      data?.raw?.stdout,
      data?.raw?.result_stdout,
      data?.result,
    ].filter((x) => typeof x === "string" && x.trim());
    for (const c of candidates) {
      try {
        const t = normalizeLogsForDisplay(c, { strategy: "smart" });
        if (t && t.trim()) return t.trim();
      } catch {}
    }
    if (typeof data?.raw?.stdout === "string" && data.raw.stdout.trim()) {
      try {
        const t = collapseDepsInLogs(data.raw.stdout).trim();
        if (t) return t;
      } catch {}
    }
    return null;
  }, [data]);

  const logsTruncated = !!data?.logs_truncated;

  return (
    <AnimatePresence>
      {open && (
        <>
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fixed inset-0 z-50 bg-black/20 backdrop-blur-sm"
            onClick={onClose}
          />
          
          {/* Panel */}
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 30, stiffness: 300 }}
            className="fixed right-0 top-0 z-50 h-full w-full max-w-xl shadow-2xl bg-white"
          >
             {/* Background Pattern for "Epic" feel inside the sheet */}
             <SheetGridPattern />

            {/* Header Sticky - Firefox Optimized (Solid bg instead of heavy blur) */}
            <div className="absolute top-0 left-0 right-0 z-20 flex items-center justify-between border-b border-slate-100 bg-white/95 px-6 py-4">
              <div className="flex flex-col">
                <h2 className="text-xl font-bold tracking-tight text-slate-900">Run Details</h2>
                <span className="font-mono text-[10px] text-slate-400 mt-0.5 tracking-wide">{runId}</span>
              </div>
              <button
                onClick={onClose}
                className="group relative flex h-8 w-8 items-center justify-center rounded-full bg-slate-50 border border-slate-200 text-slate-500 transition-all hover:bg-black hover:text-white hover:border-black"
              >
                <X size={16} />
              </button>
            </div>

            {/* Scrollable Content */}
            <div className="h-full overflow-y-auto overflow-x-hidden p-6 pt-24 pb-10">
              {loading ? (
                <div className="space-y-4 animate-pulse">
                  <SkeletonCard className="h-32 rounded-3xl opacity-50" />
                  <SkeletonCard className="h-24 rounded-3xl opacity-50" />
                  <SkeletonCard className="h-64 rounded-3xl opacity-50" />
                </div>
              ) : !data ? (
                <div className="flex flex-col items-center justify-center h-64 text-slate-400">
                  <Activity size={48} strokeWidth={1} className="mb-4 text-slate-200" />
                  <p>No data found for this run.</p>
                </div>
              ) : (
                <motion.div 
                  initial="hidden"
                  animate="visible"
                  variants={{
                    visible: { transition: { staggerChildren: 0.05 } }
                  }}
                  className="space-y-6"
                >
                  {/* Hero / Status Section */}
                  <motion.section 
                    variants={{ hidden: { opacity: 0, y: 10 }, visible: { opacity: 1, y: 0 } }}
                    className="relative overflow-hidden rounded-[1.5rem] border border-slate-200 bg-white shadow-sm p-6"
                  >
                    <div className="flex items-start justify-between">
                       <div>
                          <div className="text-[10px] uppercase tracking-widest text-slate-400 font-bold mb-2">Status</div>
                          <StatusBadge status={data.status} />
                       </div>
                       <div className="text-right">
                          <div className="text-[10px] uppercase tracking-widest text-slate-400 font-bold mb-2">Submitted</div>
                          <div className="text-sm font-medium text-slate-900">
                             {data.submitted_at ? fmtDateUser(data.submitted_at, { withTime: true }) : "—"}
                          </div>
                       </div>
                    </div>
                  </motion.section>

                  {/* Metrics Grid */}
                  <motion.div 
                    variants={{ hidden: { opacity: 0, y: 10 }, visible: { opacity: 1, y: 0 } }}
                    className="grid grid-cols-2 gap-4"
                  >
                    {/* Function Info - only show if we have actual function data */}
                    {(fnName && fnName !== "—") || data.function?.version || data.function?.version_id ? (
                      <div className="col-span-2 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
                        <div className="flex items-center justify-between mb-4">
                          <div className="flex items-center gap-2 text-sm font-bold text-slate-800">
                            <Terminal size={16} /> Function
                          </div>
                          {fnId && (
                             <Link to={`/f/${fnId}`} target="_blank" className="text-xs font-medium text-sky-600 hover:text-sky-800 hover:underline">
                                Open Page →
                             </Link>
                          )}
                        </div>
                        <div className="grid grid-cols-2 gap-3">
                           <KeyVal k="Name" v={fnName} />
                           <KeyVal k="Version" v={data.function?.version || data.function?.version_id} mono />
                        </div>
                      </div>
                    ) : null}

                    {/* Cost */}
                    <div className="rounded-3xl border border-slate-200 bg-slate-50/50 p-5 shadow-sm flex flex-col justify-between">
                       <div className="flex items-center gap-2 text-sm font-bold text-slate-800 mb-2">
                          <Coins size={16} /> Cost
                       </div>
                       <div>
                          {totalPrice != null ? (
                            display === "tokens" ? (
                              <div className="font-mono text-xl font-bold text-black">◆ {fmtInt(totalPrice)}</div>
                            ) : (
                              <>
                                <div className="font-mono text-xl font-bold text-black">{tokensText(totalPrice)}</div>
                                <div className="text-xs text-slate-500 font-mono mt-1">◆ {fmtInt(totalPrice)}</div>
                              </>
                            )
                          ) : <div className="text-slate-400">—</div>}
                       </div>
                    </div>

                    {/* Timing */}
                    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
                       <div className="flex items-center gap-2 text-sm font-bold text-slate-800 mb-3">
                          <Clock size={16} /> Duration
                       </div>
                       <div className="space-y-2">
                          <div className="flex justify-between text-xs">
                             <span className="text-slate-500">Net</span>
                             <span className="font-mono font-medium text-slate-900">
                                {data.billed_seconds_net_of_children != null ? `${fmtInt(data.billed_seconds_net_of_children)}s` : "—"}
                             </span>
                          </div>
                          {data.started_at && (
                             <div className="flex justify-between text-xs">
                                <span className="text-slate-500">Start</span>
                                <span className="font-mono text-slate-700">{fmtDate(data.started_at).split(' ')[1]}</span>
                             </div>
                          )}
                       </div>
                    </div>
                  </motion.div>

                  {/* Parameters */}
                  <motion.section 
                    variants={{ hidden: { opacity: 0, y: 10 }, visible: { opacity: 1, y: 0 } }}
                    className="rounded-[1.5rem] border border-slate-200 bg-white p-1 overflow-hidden shadow-sm"
                  >
                    <div className="flex items-center justify-between px-5 py-4 border-b border-slate-50">
                       <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                          <Activity size={16} className="text-slate-400" /> Parameters
                       </h3>
                       {data?.parameters && Object.keys(data.parameters || {}).length > 0 && (
                          <CopyButton text={renderedParams} />
                       )}
                    </div>
                    <div className="p-2">
                       {data.parameters && Object.keys(data.parameters).length ? (
                          <pre className="font-mono text-[11px] leading-relaxed bg-slate-50 rounded-xl p-4 text-slate-600 overflow-auto max-h-48 border border-slate-100">
                             {renderedParams}
                          </pre>
                       ) : (
                          <div className="p-4 text-sm text-slate-400 italic text-center">No parameters provided.</div>
                       )}
                    </div>
                  </motion.section>

                  {/* Result */}
                  <motion.section 
                    variants={{ hidden: { opacity: 0, y: 10 }, visible: { opacity: 1, y: 0 } }}
                    className="rounded-[1.5rem] border border-slate-200 bg-white p-1 overflow-hidden shadow-sm"
                  >
                     <div className="flex items-center justify-between px-5 py-4 border-b border-slate-50">
                        <div className="flex items-center gap-2">
                           <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                              <FileJson size={16} className="text-slate-400" /> Result
                           </h3>
                           {resultValue != null && resultCameFrom && (
                              <span className="text-[10px] bg-slate-100 text-slate-500 px-2 py-0.5 rounded-full font-medium border border-slate-200">
                                 from {resultCameFrom}
                              </span>
                           )}
                        </div>
                        {renderedResult && (
                           <IfAdmin>
                              <CopyButton text={renderedResult} />
                           </IfAdmin>
                        )}
                        {!renderedResult && isFileResult && (
                           <CopyButton text={renderedResult} />
                        )}
                     </div>

                     <div className="p-2">
                        {resultValue == null && !renderedResult ? (
                           <div className="p-8 text-sm text-slate-400 italic text-center bg-slate-50 rounded-xl border border-dashed border-slate-200 m-2">
                              No result captured.
                           </div>
                        ) : (
                           <>
                              <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-50">
                                 <ResultViewer value={resultValue ?? data?.result ?? renderedResult} height="280px" />
                              </div>
                              <IfAdmin>
                                 {renderedResult && (
                                    <details className="mt-2 group">
                                       <summary className="text-[10px] text-slate-400 cursor-pointer list-none hover:text-slate-600 transition-colors px-2 py-1 flex items-center gap-1">
                                          <PlayCircle size={10} className="group-open:rotate-90 transition-transform" /> Show raw output
                                       </summary>
                                       <pre className="mt-1 font-mono text-[10px] bg-white border border-slate-100 rounded-lg p-3 text-slate-500 overflow-auto max-h-60 shadow-inner">
                                          {renderedResult}
                                       </pre>
                                    </details>
                                 )}
                              </IfAdmin>
                           </>
                        )}
                     </div>
                  </motion.section>

                  {/* Logs */}
                  <motion.section 
                    variants={{ hidden: { opacity: 0, y: 10 }, visible: { opacity: 1, y: 0 } }}
                    className="rounded-[1.5rem] border border-slate-200 bg-white p-1 overflow-hidden shadow-sm"
                  >
                     <div className="flex items-center justify-between px-5 py-4 border-b border-slate-50">
                        <div className="flex items-center gap-2">
                           <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                              <Terminal size={16} className="text-slate-400" /> Logs
                           </h3>
                           {logsTruncated && <Badge tone="amber">Truncated</Badge>}
                        </div>
                        {logsText && <CopyButton text={logsText} label="Logs copied!" />}
                     </div>
                     <div className="p-2">
                        {logsText ? (
                           <pre className="font-mono text-[11px] leading-5 bg-[#1a1b26] text-slate-300 rounded-xl p-4 overflow-auto max-h-[400px] whitespace-pre-wrap shadow-inner border border-slate-800">
                              {logsText}
                           </pre>
                        ) : (
                           <div className="p-8 text-sm text-slate-400 italic text-center bg-slate-50 rounded-xl border border-dashed border-slate-200 m-2">
                              No logs available.
                           </div>
                        )}
                        {logsTruncated && (
                           <div className="mt-2 mx-2 p-2 bg-amber-50 text-amber-800 text-xs rounded-lg border border-amber-100 text-center">
                              Logs truncated for performance. Check job runner for full output.
                           </div>
                        )}
                     </div>
                  </motion.section>

                  {/* Error */}
                  {data.error && (
                    <motion.section 
                      variants={{ hidden: { opacity: 0, scale: 0.95 }, visible: { opacity: 1, scale: 1 } }}
                      className="rounded-[1.5rem] border border-rose-200 bg-rose-50/50 p-5 shadow-sm"
                    >
                      <h3 className="text-sm font-bold text-rose-800 mb-2 flex items-center gap-2">
                         <AlertOctagon size={16} /> Error Details
                      </h3>
                      <pre className="font-mono text-xs text-rose-900 whitespace-pre-wrap bg-white/50 p-4 rounded-xl border border-rose-100">
                         {data.error}
                      </pre>
                    </motion.section>
                  )}
                  
                  {/* Bottom spacer */}
                  <div className="h-10" />
                </motion.div>
              )}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}