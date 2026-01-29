// src/pages/SimpleFunctionPage.jsx
/**
 * SimpleFunctionPage - Vue simplifiee moderne pour les utilisateurs non-developpeurs
 * Design: Clean, moderne, inspiré des meilleures landing pages SaaS
 */
import React, { useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  SkeletonCard,
  useApi, apiFetch, useAuth,
  cls,
} from "@/App";

import {
  Zap, Play, Share2, Heart, Clock, History, ChevronRight,
  Sparkles, Lock, Loader2, CheckCircle2, XCircle, Ban, Coins,
  Copy, Check, Link as LinkIcon, Star, ArrowRight, User
} from "lucide-react";
import InsufficientBalanceModal from "@/components/InsufficientBalanceModal";

import {
  HIDDEN_NAMESPACE, to6, pick,
  canEditFunction, normalizeMonetization,
  buildSchemaFromInfo, defaultsFromSchema, getDescription,
  isOwnerOfFunction, getInputUi
} from "./DetailFunction/publicFunctionUtils";

import { evaluatePricingCodeLocally, formatPriceUsd } from "./DetailFunction/PublicFunctionPanels";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeRaw from "rehype-raw";

import PublicFunctionReviews from "./DetailFunction/PublicFunctionReviews.jsx";
import RunDetailSheet from "@/components/RunDetailSheet";
import { backendURL } from "@/lib/config";
import { submitMainFile } from "@lib/apiClient";
import SimpleExecutionSpinner from "./DetailFunction/SimpleExecutionSpinner.jsx";
import { SEO, makeCanonical, jsonLdFunction } from "@/lib/seo";
import { trackEvent } from "@/lib/analytics";
import { useLocalNotification } from "@/components/EditorNotification";
import { SchemaRunner, fmtInt, Button } from "@/App";
import { InfoI } from "./DetailFunction/PublicAtoms";
import { usePriceDisplay, fmtDateUser } from "@/settings";
import ShinyButton from "../components/fancy-atoms/ShinyButton";

import {
  postSSE,
  pickUserLog,
  collapseDepsInLogs,
  extractFunctionReturnFromText,
} from "./editor/runUtils";

/* ======================= DESIGN SYSTEM ======================= */

// Animated gradient background
const HeroBackground = () => (
  <div className="absolute inset-0 -z-10 overflow-hidden">
    {/* Base gradient */}
    <div className="absolute inset-0 bg-gradient-to-br from-slate-50 via-white to-slate-100" />

    {/* Animated orbs */}
    <motion.div
      animate={{
        x: [0, 30, 0],
        y: [0, -20, 0],
        scale: [1, 1.1, 1],
      }}
      transition={{ duration: 20, repeat: Infinity, ease: "easeInOut" }}
      className="absolute top-0 right-0 w-[600px] h-[600px] bg-gradient-to-br from-purple-200/40 to-blue-200/40 rounded-full blur-3xl"
    />
    <motion.div
      animate={{
        x: [0, -20, 0],
        y: [0, 30, 0],
        scale: [1, 1.15, 1],
      }}
      transition={{ duration: 25, repeat: Infinity, ease: "easeInOut", delay: 2 }}
      className="absolute -bottom-32 -left-32 w-[500px] h-[500px] bg-gradient-to-tr from-emerald-200/30 to-cyan-200/30 rounded-full blur-3xl"
    />

    {/* Subtle grid */}
    <div
      className="absolute inset-0 opacity-[0.015]"
      style={{
        backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23000000' fill-opacity='1'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`
      }}
    />
  </div>
);

// Glass card component
const GlassCard = ({ children, className, hover = true, glow = false }) => (
  <motion.div
    whileHover={hover ? { y: -2, scale: 1.005 } : {}}
    transition={{ duration: 0.2 }}
    className={cls(
      "relative overflow-hidden rounded-3xl",
      "bg-white/80 backdrop-blur-xl",
      "border border-white/60 shadow-xl shadow-slate-200/50",
      hover && "hover:shadow-2xl hover:shadow-slate-300/50 hover:border-slate-200/80",
      glow && "ring-1 ring-purple-500/10",
      "transition-all duration-300",
      className
    )}
  >
    {/* Subtle inner glow */}
    <div className="absolute inset-0 bg-gradient-to-br from-white/50 via-transparent to-transparent pointer-events-none" />
    <div className="relative">{children}</div>
  </motion.div>
);

// Section title component
const SectionTitle = ({ icon: Icon, title, subtitle, action }) => (
  <div className="flex items-center justify-between mb-6">
    <div className="flex items-center gap-3">
      {Icon && (
        <div className="p-2.5 rounded-xl bg-gradient-to-br from-slate-100 to-slate-50 border border-slate-200/50 text-slate-600 shadow-sm">
          <Icon size={18} strokeWidth={2} />
        </div>
      )}
      <div>
        <h3 className="text-lg font-bold text-slate-900 tracking-tight">{title}</h3>
        {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
      </div>
    </div>
    {action}
  </div>
);

// Price badge component - shows DYNAMIC indicator when applicable
const PriceBadge = ({ price, baseRate = null, isDynamic = false, isOwner = false, isCalculated = false }) => (
  <div className="inline-flex items-center gap-2">
    <div className={cls(
      "inline-flex items-center gap-2 px-4 py-2 rounded-full font-mono text-sm font-semibold shadow-lg transition-all",
      isCalculated
        ? "bg-gradient-to-r from-emerald-600 to-emerald-700 text-white shadow-emerald-500/25"
        : "bg-gradient-to-r from-slate-800 to-slate-900 text-white shadow-slate-500/25"
    )}>
      <Zap size={14} className={isCalculated ? "text-emerald-200" : "text-amber-400"} />
      <span>{price}</span>
      {isDynamic && (
        <span className="text-[10px] font-medium px-1.5 py-0.5 rounded-full bg-purple-400/30 text-purple-200">
          DYNAMIC
        </span>
      )}
      {isOwner && (
        <span className="text-[10px] font-medium px-1.5 py-0.5 rounded-full bg-emerald-400/30 text-emerald-100">
          owner
        </span>
      )}
    </div>
    {/* Base rate shown to the right when price is calculated */}
    {baseRate && (
      <span className="text-sm text-slate-500 font-medium">
        {baseRate}
      </span>
    )}
  </div>
);

/* ======================= HELPERS ======================= */

function isUUID(str) {
  if (!str || typeof str !== "string") return false;
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(str.trim());
}

function emitRecentRunsRefresh(functionId) {
  try {
    window.dispatchEvent(
      new CustomEvent("functory:runs:refresh", {
        detail: { function_id: functionId, ts: Date.now() },
      })
    );
  } catch {}
}

function toDisplayString(val) {
  if (val === null || val === undefined) return "";
  if (typeof val === "string") return val;
  try { return JSON.stringify(val, null, 2); }
  catch { return String(val); }
}

function useClipboard(timeout = 2000) {
  const [copied, setCopied] = useState(false);
  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), timeout);
    } catch { setCopied(false); }
  };
  return { copied, copy };
}

/* ======================= SUB-COMPONENTS ======================= */

// Beautiful Run Card with inputs
function RunCard({
  schema,
  inputs,
  setInputs,
  runFunction,
  running,
  fnId,
  apiKey,
  monet = {},
  isOwner = false,
  description = null,
  userBalance = null,
  onOpenTopUp = null,
}) {
  const hasInputs = useMemo(() => {
    const props = schema?.properties;
    return props && typeof props === "object" && Object.keys(props).length > 0;
  }, [schema]);

  const pfTokens = Number(monet?.price_fixed_tokens ?? 0) / 1000;
  const ppsTokens = Number(monet?.price_per_second_tokens ?? 0) / 1000;
  const pf6 = to6(pfTokens);
  const pps6 = to6(ppsTokens);

  const pricingMode = monet?.pricing_mode || "fixed";
  const pricingSummary = monet?.pricing_summary;
  const pricingCode = monet?.pricing_code || null;
  const isDynamicPricing = pricingMode === "dynamic";

  const { tokensText } = usePriceDisplay();

  // 🎯 Dynamic pricing calculation
  const [dynamicPrice, setDynamicPrice] = useState(null);

  useEffect(() => {
    if (!isDynamicPricing || !pricingCode) {
      setDynamicPrice(null);
      return;
    }

    // Filter out empty inputs
    const cleanInputs = {};
    for (const [key, value] of Object.entries(inputs || {})) {
      if (value instanceof File) {
        cleanInputs[key] = { filename: value.name, size: value.size, type: value.type };
      } else if (value !== undefined && value !== null && value !== "") {
        cleanInputs[key] = value;
      }
    }

    const result = evaluatePricingCodeLocally(pricingCode, cleanInputs);
    if (result.success) {
      setDynamicPrice(result);
    } else {
      setDynamicPrice(null);
    }
  }, [isDynamicPricing, pricingCode, inputs]);

  // Base rate for display
  const baseRateLabel = useMemo(() => {
    if (!isDynamicPricing || !pricingSummary) return null;
    return pricingSummary.replace(/\/run$/i, "").trim();
  }, [isDynamicPricing, pricingSummary]);

  const priceLabel = useMemo(() => {
    // 🎯 Dynamic pricing: show calculated price if available
    if (isDynamicPricing) {
      if (dynamicPrice?.success && dynamicPrice?.price_usd !== undefined) {
        return formatPriceUsd(dynamicPrice.price_usd);
      }
      // Fallback to pricing_summary
      if (pricingSummary) {
        return pricingSummary.replace(/\/run$/i, "").trim();
      }
      return "Dynamic";
    }
    // Fixed pricing: show fixed + variable/s
    const parts = [];
    if (pf6 > 0) parts.push(tokensText(pf6));
    parts.push(`${tokensText(Math.max(1, Math.round(pps6 || 1)))}/s`);
    return parts.join(" + ");
  }, [pf6, pps6, tokensText, isDynamicPricing, pricingSummary, dynamicPrice]);

  // --- Balance Check Logic (supports dynamic pricing) ---
  const effectivePriceTokens = useMemo(() => {
    // Use dynamic price if available, otherwise fall back to fixed price
    if (isDynamicPricing && dynamicPrice?.success && dynamicPrice?.price_tokens != null) {
      return dynamicPrice.price_tokens;
    }
    return Number(monet?.price_fixed_tokens ?? 0);
  }, [isDynamicPricing, dynamicPrice, monet?.price_fixed_tokens]);

  const hasInsufficientBalance = useMemo(() => {
    if (isOwner) return false;
    if (userBalance === null) return false;
    if (effectivePriceTokens <= 0) return false;
    return userBalance < effectivePriceTokens;
  }, [userBalance, effectivePriceTokens, isOwner]);

  const balanceShortfall = useMemo(() => {
    if (!hasInsufficientBalance || userBalance === null) return 0;
    return Math.max(0, effectivePriceTokens - userBalance);
  }, [hasInsufficientBalance, userBalance, effectivePriceTokens]);

  const schemaSubmitRef = useRef(null);
  const getPayloadRef = useRef(null);
  const inputsRef = useRef(inputs);
  useEffect(() => { inputsRef.current = inputs; }, [inputs]);

  const safeOnChange = React.useCallback(
    (updater) => {
      const deepMerge = (prev, patch) => {
        if (patch === null || patch === undefined) return prev;
        if (typeof patch !== "object" || Array.isArray(patch)) return patch;
        const out = { ...prev };
        for (const [k, v] of Object.entries(patch)) {
          if (v && typeof v === "object" && !Array.isArray(v) && prev && typeof prev[k] === "object" && !Array.isArray(prev[k])) {
            out[k] = deepMerge(prev[k], v);
          } else {
            out[k] = v;
          }
        }
        return out;
      };
      const apply = (prev) => typeof updater === "function" ? updater(prev) : deepMerge(prev, updater || {});
      if (typeof queueMicrotask === "function") {
        queueMicrotask(() => setInputs(apply));
      } else {
        Promise.resolve().then(() => setInputs(apply));
      }
    },
    [setInputs]
  );

  const uploadPublicFile = React.useCallback(
    async ({ file, def, fieldKey, onProgress, controls }) => {
      if (!apiKey) throw new Error("Please sign in to upload files.");
      if (!file || file.size <= 0) {
        onProgress?.({ phase: "idle", loaded: 0, total: 0, percent: 0 });
        return "";
      }
      const contentType = file.type || def?.properties?.mimetype?.enum?.[0] || "application/octet-stream";
      const sess = await apiFetch("/files/sessions", {
        method: "POST",
        apiKey,
        json: { filename: file.name, content_type: contentType, size_hint: file.size, asset_kind: "user_upload", target_bucket: "tmp", meta: { fieldKey } },
      });
      const { url } = await apiFetch(`/files/sessions/${encodeURIComponent(sess.session_id)}/sign-part?part_number=1`, { method: "POST", apiKey });
      const etag = await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        if (controls) { controls.xhr = xhr; controls.controller = { abort: () => { try { xhr.abort(); } catch {} } }; }
        xhr.open("PUT", url, true);
        xhr.upload.onprogress = (e) => {
          onProgress?.({ phase: "upload", loaded: e.loaded || 0, total: file.size || 0, percent: file.size ? (e.loaded / file.size) * 100 : 0 });
        };
        xhr.onload = () => {
          if (xhr.status < 200 || xhr.status >= 300) return reject(new Error(`PUT failed: ${xhr.status}`));
          const tag = (xhr.getResponseHeader("ETag") || "").replace(/"/g, "");
          if (!tag) return reject(new Error("Missing ETag"));
          resolve(tag);
        };
        xhr.onerror = () => reject(new Error("Network error"));
        xhr.onabort = () => reject(new DOMException("Aborted", "AbortError"));
        try { xhr.send(file); } catch (e) { reject(e); }
      });
      await apiFetch(`/files/sessions/${encodeURIComponent(sess.session_id)}/complete`, {
        method: "POST", apiKey, json: { parts: [{ ETag: etag, PartNumber: 1 }] },
      });
      onProgress?.({ phase: "complete", loaded: file.size, total: file.size, percent: 100 });
      return `${sess.bucket}/${sess.object_key}`;
    },
    [apiKey]
  );

  const onRunClick = async () => {
    // If balance is insufficient, open TopUp modal instead of running
    if (hasInsufficientBalance && onOpenTopUp) {
      onOpenTopUp();
      return;
    }

    let latest = undefined;
    if (schemaSubmitRef.current) {
      const res = await Promise.resolve(schemaSubmitRef.current());
      if (res === false) return;
      if (res && typeof res === "object") latest = res.values ?? res.data ?? res;
    }
    if (!latest && getPayloadRef.current) {
      try { latest = getPayloadRef.current(); } catch { return; }
    }
    if (!latest) latest = inputsRef.current;
    runFunction(latest);
  };

  const hasDescription = description && description.trim();

  return (
    <div className="p-6 md:p-8">
      {/* About section - just title + markdown */}
      {hasDescription && (
        <div className="mb-8">
          <h3 className="text-lg font-bold text-slate-900 mb-4">About</h3>
          <div className="prose prose-sm prose-slate max-w-none
            prose-p:text-slate-600 prose-p:leading-relaxed prose-p:my-2
            prose-a:text-violet-600 prose-a:font-medium prose-a:no-underline hover:prose-a:underline
            prose-strong:text-slate-700 prose-strong:font-semibold
            prose-code:text-violet-600 prose-code:bg-violet-50 prose-code:px-1.5 prose-code:py-0.5 prose-code:rounded prose-code:text-xs prose-code:before:content-none prose-code:after:content-none
            prose-pre:bg-slate-900 prose-pre:text-slate-100 prose-pre:rounded-xl prose-pre:p-4 prose-pre:overflow-x-auto prose-pre:text-xs
            prose-ul:text-slate-600 prose-ul:my-2 prose-ul:pl-4
            prose-ol:text-slate-600 prose-ol:my-2 prose-ol:pl-4
            prose-li:text-slate-600 prose-li:my-1
            prose-headings:text-slate-800 prose-headings:font-semibold prose-headings:mt-4 prose-headings:mb-2
            prose-h1:text-base prose-h2:text-sm prose-h3:text-sm
            prose-blockquote:border-l-violet-400 prose-blockquote:bg-slate-50 prose-blockquote:py-2 prose-blockquote:px-4 prose-blockquote:rounded-r-lg prose-blockquote:not-italic prose-blockquote:text-slate-500 prose-blockquote:my-3
            [&_br]:block [&_br]:my-1
            whitespace-pre-line
          ">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              rehypePlugins={[rehypeRaw]}
              components={{
                // Preserve line breaks in paragraphs
                p: ({ children }) => <p className="whitespace-pre-wrap">{children}</p>,
              }}
            >
              {description}
            </ReactMarkdown>
          </div>
        </div>
      )}

      {/* Auth Warning */}
      {!apiKey && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-6 p-4 rounded-2xl bg-gradient-to-r from-amber-50 to-orange-50 border border-amber-200/50"
        >
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-amber-100">
              <Lock size={16} className="text-amber-600" />
            </div>
            <div>
              <p className="font-semibold text-amber-900">Sign in required</p>
              <p className="text-sm text-amber-700">
                <Link to="/waitlist" className="underline font-medium hover:text-amber-900">
                  Sign in
                </Link>{" "}to use this tool
              </p>
            </div>
          </div>
        </motion.div>
      )}

      {/* Form */}
      <div className={cls("transition-all duration-300", running && "opacity-50 pointer-events-none blur-[1px]")}>
        <SchemaRunner
          schema={schema}
          values={inputs}
          onChange={safeOnChange}
          uploadFile={uploadPublicFile}
          renderLabel={(fieldKey, def, defaultLabel) => (
            <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-700">
              {defaultLabel}
              {def?.description ? <InfoI text={String(def.description)} /> : null}
            </span>
          )}
          renderControls={({ submit, getPayload }) => {
            schemaSubmitRef.current = submit;
            getPayloadRef.current = getPayload;
            return null;
          }}
        />
      </div>

      {/* Footer with price and run button */}
      <div className="mt-8 pt-6 border-t border-slate-100">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
          {/* Cost display */}
          <div className="flex flex-col items-start gap-2">
            <div className="flex items-center gap-3">
              <div className={cls(
                "inline-flex items-center gap-2 px-4 py-2 rounded-xl font-mono text-sm font-bold border transition-all",
                dynamicPrice?.success
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                  : "bg-slate-100 text-slate-700 border-slate-200/50"
              )}>
                <Zap size={14} className={dynamicPrice?.success ? "text-emerald-500" : "text-slate-500"} />
                {priceLabel}
              </div>
              {/* Base rate shown to the right when price is calculated */}
              {isDynamicPricing && baseRateLabel && dynamicPrice?.success && (
                <span className="text-xs text-slate-500 font-medium">
                  {baseRateLabel}
                </span>
              )}
            </div>
            {isOwner && (
              <span className="inline-flex items-center gap-1 text-xs text-emerald-600 font-medium">
                <CheckCircle2 size={12} /> Owner rate applied
              </span>
            )}
            {hasInsufficientBalance && (
              <span className="inline-flex items-center gap-1 text-xs text-amber-600 font-medium">
                <Coins size={12} /> Insufficient balance ({tokensText(balanceShortfall / 1000)} needed)
              </span>
            )}
          </div>

          {/* Run Button - shows Top Up if insufficient balance */}
          {hasInsufficientBalance ? (
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={onRunClick}
              className={cls(
                "group relative px-8 py-4 rounded-2xl font-bold text-base transition-all duration-300",
                "bg-gradient-to-r from-amber-500 via-orange-500 to-amber-500 text-white",
                "shadow-xl shadow-amber-500/25 hover:shadow-2xl hover:shadow-amber-500/30",
                "min-w-[180px]"
              )}
            >
              <span className="relative flex items-center justify-center gap-2">
                <Coins size={20} />
                Top Up to Run
              </span>
            </motion.button>
          ) : (
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={onRunClick}
              disabled={running || !fnId || !apiKey}
              className={cls(
                "group relative px-8 py-4 rounded-2xl font-bold text-base transition-all duration-300",
                "bg-gradient-to-r from-slate-900 via-slate-800 to-slate-900 text-white",
                "shadow-xl shadow-slate-900/25 hover:shadow-2xl hover:shadow-slate-900/30",
                "disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:shadow-xl",
                "min-w-[180px]"
              )}
            >
              {/* Shine effect */}
              <div className="absolute inset-0 rounded-2xl overflow-hidden">
                <motion.div
                  animate={{ x: ["-100%", "200%"] }}
                  transition={{ duration: 3, repeat: Infinity, ease: "easeInOut", repeatDelay: 2 }}
                  className="absolute inset-y-0 w-1/2 bg-gradient-to-r from-transparent via-white/10 to-transparent skew-x-12"
                />
              </div>

              <span className="relative flex items-center justify-center gap-2">
                {running ? (
                  <>
                    <Loader2 className="animate-spin" size={20} />
                    Running...
                  </>
                ) : (
                  <>
                    <Play size={20} fill="currentColor" className="group-hover:scale-110 transition-transform" />
                    Run
                    <ArrowRight size={16} className="opacity-0 -ml-4 group-hover:opacity-100 group-hover:ml-0 transition-all" />
                  </>
                )}
              </span>
            </motion.button>
          )}
        </div>
      </div>
    </div>
  );
}

// Share URL Card
function ShareCard({ slug, canonicalSlug, fnId }) {
  const { copied, copy } = useClipboard();

  const shareId = fnId || (isUUID(slug) ? slug : null) || canonicalSlug || slug || "";
  const shareAbsolute = `https://functory.dev/f/${encodeURIComponent(shareId)}`;

  return (
    <div className="p-6">
      <SectionTitle icon={Share2} title="Share" subtitle="Share this tool with others" />

      <div className="space-y-4">
        {/* URL Input */}
        <div className="relative group">
          <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
            <LinkIcon size={16} className="text-slate-400 group-focus-within:text-slate-600 transition-colors" />
          </div>
          <input
            readOnly
            value={shareAbsolute}
            className="w-full pl-11 pr-24 py-3.5 bg-slate-50/80 border border-slate-200 rounded-xl text-sm font-medium text-slate-700 outline-none focus:ring-2 focus:ring-slate-200 focus:border-slate-300 transition-all truncate"
            onClick={(e) => e.target.select()}
          />
          <div className="absolute top-1/2 -translate-y-1/2 right-2">
            <motion.button
              whileTap={{ scale: 0.95 }}
              onClick={() => copy(shareAbsolute)}
              className={cls(
                "px-4 py-2 rounded-lg flex items-center gap-2 font-semibold text-xs transition-all",
                copied
                  ? "bg-emerald-500 text-white"
                  : "bg-slate-900 text-white hover:bg-slate-800"
              )}
            >
              {copied ? <Check size={14} /> : <Copy size={14} />}
              {copied ? "Copied!" : "Copy"}
            </motion.button>
          </div>
        </div>

        <p className="text-xs text-slate-400 text-center">
          Anyone with this link can use this tool
        </p>
      </div>
    </div>
  );
}

// Usage History Card
function UsageHistoryCard({ fnId, onOpenDetail, onCountChange, hidden = false }) {
  const { jwt } = useAuth() || {};
  const { tokensText } = usePriceDisplay();
  const [loading, setLoading] = useState(false);
  const [items, setItems] = useState([]);
  const pageSize = 5;

  const fetchRuns = React.useCallback(async () => {
    if (!jwt || !fnId) return;
    setLoading(true);
    try {
      const res = await apiFetch(`/me/runs?limit=${pageSize}&offset=0&function_id=${encodeURIComponent(fnId)}`, { method: "GET", jwt });
      const fetchedItems = Array.isArray(res?.items) ? res.items : [];
      setItems(fetchedItems);
      onCountChange?.(fetchedItems.length);
    } catch {
      setItems([]);
      onCountChange?.(0);
    }
    finally { setLoading(false); }
  }, [jwt, fnId, onCountChange]);

  useEffect(() => { fetchRuns(); }, [fetchRuns]);

  useEffect(() => {
    if (!jwt || !fnId) return;
    const onRefresh = () => fetchRuns();
    window.addEventListener("functory:runs:refresh", onRefresh);
    return () => window.removeEventListener("functory:runs:refresh", onRefresh);
  }, [jwt, fnId, fetchRuns]);

  // If hidden, don't render anything (but still fetch to track count)
  if (hidden) return null;

  if (!jwt || !fnId) return null;

  const StatusIcon = ({ status }) => {
    const s = String(status || "").toLowerCase();
    if (s === "completed") return <CheckCircle2 size={14} className="text-emerald-500" />;
    if (s === "running") return <Loader2 size={14} className="text-blue-500 animate-spin" />;
    if (s === "failed") return <XCircle size={14} className="text-red-500" />;
    if (s === "cancelled") return <Ban size={14} className="text-amber-500" />;
    return <Clock size={14} className="text-slate-400" />;
  };

  return (
    <div className="p-6">
      <SectionTitle icon={History} title="Usage History" subtitle="Your recent executions" />

      {loading ? (
        <div className="space-y-2">
          {[1,2,3].map(i => (
            <div key={i} className="h-12 bg-slate-100 rounded-xl animate-pulse" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="text-center py-8 text-slate-400">
          <History size={24} className="mx-auto mb-2 opacity-50" />
          <p className="text-sm">No usage yet</p>
        </div>
      ) : (
        <div className="space-y-2">
          {items.slice(0, 5).map((r) => (
            <motion.button
              key={r.id}
              whileHover={{ x: 4 }}
              onClick={() => onOpenDetail?.(r.id)}
              className="w-full flex items-center justify-between p-3 rounded-xl hover:bg-slate-50 transition-colors text-left group"
            >
              <div className="flex items-center gap-3">
                <StatusIcon status={r.status} />
                <span className="text-sm text-slate-600">
                  {r.submitted_at ? fmtDateUser(r.submitted_at, { withTime: true }) : "—"}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-mono text-slate-500">
                  {(() => {
                    const paid = r?.pricing?.total_price_tokens ? Number(r.pricing.total_price_tokens) / 1000 : null;
                    return paid != null ? tokensText(paid) : "—";
                  })()}
                </span>
                <ChevronRight size={14} className="text-slate-300 group-hover:text-slate-500 transition-colors" />
              </div>
            </motion.button>
          ))}
        </div>
      )}
    </div>
  );
}

/* ======================= MAIN PAGE ======================= */

export default function SimpleFunctionPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const { me, jwt, apiKey } = useAuth() || {};
  const { notify: push, NotificationContainer } = useLocalNotification();

  const { data: info, error, isLoading, refetch } = useApi(slug ? `/f_page/${encodeURIComponent(slug)}` : null);

  const creatorUsername = useMemo(() =>
    info?.created_by_username || pick(info, "creator.username") || pick(info, "user.username") || null,
    [info]
  );

  const description = useMemo(() => getDescription(info || {}), [info]);
  const hasDescription = !!(description && description.trim());

  const rawSchema = useMemo(() => {
    const result = buildSchemaFromInfo(info || {});
    console.log("[DEBUG SimpleFunctionPage] buildSchemaFromInfo result:", result);
    return result;
  }, [info]);
  const schema = useMemo(() => {
    const props = rawSchema?.properties || {};
    return Object.keys(props).length > 0 ? rawSchema : { type: "object", properties: {} };
  }, [rawSchema]);

  const monet = useMemo(() => normalizeMonetization(info || {}), [info]);

  const fnIdFromUrl = isUUID(slug) ? slug : null;
  const fnId = fnIdFromUrl || info?.id || info?.function_id || info?.functionId || pick(info, "function.id") || null;

  const isOwner = isOwnerOfFunction(me, info || {});

  // Runner States
  const [inputs, setInputs] = useState({});

  // Track the schema content to avoid unnecessary reinitializations
  const lastSchemaContent = useRef("");

  // Update inputs when schema changes meaningfully
  useEffect(() => {
    if (!schema) return;

    // Create a key from schema properties to detect real changes
    const schemaContent = JSON.stringify(schema.properties || {});

    // Only update if schema content actually changed
    if (schemaContent !== lastSchemaContent.current) {
      const defaults = defaultsFromSchema(schema);
      console.log("[DEBUG SimpleFunctionPage] defaultsFromSchema result:", defaults);
      console.log("[DEBUG SimpleFunctionPage] schema properties:", schema.properties);

      // Only update if we have actual properties with defaults
      const hasDefaults = Object.keys(defaults).length > 0;
      const hasProperties = Object.keys(schema.properties || {}).length > 0;


      if (hasProperties) {
        console.log("[DEBUG SimpleFunctionPage] Setting inputs to:", defaults);
        setInputs(defaults);
        lastSchemaContent.current = schemaContent;
      }
    }
  }, [schema]);

  // 🎯 Dynamic pricing calculation for header
  const pricingCodeHeader = monet?.pricing_code || null;
  const isDynamicPricingHeader = (monet?.pricing_mode || "fixed") === "dynamic";
  const [headerDynamicPrice, setHeaderDynamicPrice] = useState(null);

  useEffect(() => {
    if (!isDynamicPricingHeader || !pricingCodeHeader) {
      setHeaderDynamicPrice(null);
      return;
    }

    const cleanInputs = {};
    for (const [key, value] of Object.entries(inputs || {})) {
      if (value instanceof File) {
        cleanInputs[key] = { filename: value.name, size: value.size, type: value.type };
      } else if (value !== undefined && value !== null && value !== "") {
        cleanInputs[key] = value;
      }
    }

    const result = evaluatePricingCodeLocally(pricingCodeHeader, cleanInputs);
    if (result.success) {
      setHeaderDynamicPrice(result);
    } else {
      setHeaderDynamicPrice(null);
    }
  }, [isDynamicPricingHeader, pricingCodeHeader, inputs]);

  const [running, setRunning] = useState(false);
  const [runRes, setRunRes] = useState(null);
  const [streamLogs, setStreamLogs] = useState("");
  const abortControllerRef = useRef(null);
  const streamOpenRef = useRef(false);
  const runRefreshEmittedRef = useRef(false);
  const logsBufRef = useRef("");
  const flushTimerRef = useRef(0);
  const depRef = useRef({ installing: false, started: false, done: false, printedStart: false, printedEnd: false, installSince: 0, lastEvtAt: 0 });

  const flushLogsBuffered = () => {
    if (!logsBufRef.current) return;
    const chunk = logsBufRef.current;
    logsBufRef.current = "";
    setStreamLogs((prev) => {
      const MAX = 200_000;
      const s = (prev + chunk);
      return s.length > MAX ? s.slice(-MAX) : s;
    });
  };

  const scheduleFlush = () => {
    if (flushTimerRef.current) return;
    const delay = document.hidden ? 30 : 16;
    flushTimerRef.current = window.setTimeout(() => {
      flushTimerRef.current = 0;
      flushLogsBuffered();
      if (streamOpenRef.current) scheduleFlush();
    }, delay);
  };

  useEffect(() => () => { if (flushTimerRef.current) clearTimeout(flushTimerRef.current); }, []);

  // Favorites
  const [isFavorite, setIsFavorite] = useState(false);
  const [favoriteLoading, setFavoriteLoading] = useState(false);
  const [showFavAnim, setShowFavAnim] = useState(false);

  // TopUp Modal & User Balance state
  const [topUpOpen, setTopUpOpen] = useState(false);
  const [userBalance, setUserBalance] = useState(null);

  // Fetch user balance
  useEffect(() => {
    if (!me || !jwt) {
      setUserBalance(null);
      return;
    }
    (async () => {
      try {
        const res = await apiFetch("/me/tokens/balance", { jwt });
        setUserBalance(res?.balance ?? null);
      } catch {
        setUserBalance(null);
      }
    })();
  }, [me, jwt]);

  // Listen for balance refresh events
  useEffect(() => {
    if (!me || !jwt) return;
    const onRefresh = async () => {
      try {
        const res = await apiFetch("/me/tokens/balance", { jwt });
        setUserBalance(res?.balance ?? null);
      } catch {}
    };
    window.addEventListener("functory:tokens:refresh", onRefresh);
    return () => window.removeEventListener("functory:tokens:refresh", onRefresh);
  }, [me, jwt]);

  // Run Detail Sheet
  const [runSheetOpen, setRunSheetOpen] = useState(false);
  const [runSheetId, setRunSheetId] = useState(null);

  // Usage count for conditional ShareCard visibility
  const [usageCount, setUsageCount] = useState(0);

  const openRunDetail = (runId) => {
    if (!runId) return;
    setRunSheetOpen(true);
    setRunSheetId(runId);
  };

  const closeRunDetail = () => {
    setRunSheetOpen(false);
    setRunSheetId(null);
  };

  useEffect(() => {
    if (!me || !jwt || !fnId) return;
    (async () => {
      try {
        const res = await apiFetch(`/favorites/${fnId}/status`, { jwt });
        setIsFavorite(res?.is_favorite || false);
      } catch { setIsFavorite(false); }
    })();
  }, [me, jwt, fnId]);

  const toggleFavorite = async () => {
    if (!me || !jwt || !fnId || favoriteLoading) return;
    setFavoriteLoading(true);
    try {
      const res = await apiFetch(`/favorites/${fnId}/toggle`, { method: "POST", jwt });
      if (res?.is_favorite !== undefined) {
        setIsFavorite(res.is_favorite);
        if (res.is_favorite) {
          setShowFavAnim(true);
          setTimeout(() => setShowFavAnim(false), 1500);
        }
      }
    } catch (e) { push(`Failed: ${e?.message || e}`, "error"); }
    finally { setFavoriteLoading(false); }
  };

  // File upload
  const isFileLike = (v) =>
    typeof File !== "undefined" && v instanceof File ||
    (v && typeof v === "object" && typeof v.name === "string" && Number.isFinite(v.size));

  async function uploadOneFile(file, fieldKey) {
    const mimetype = file?.type || "application/octet-stream";
    const res = await submitMainFile({ file, fieldKey, mimetype });
    if (typeof res === "string") return res;
    if (res?.remotePath) return res.remotePath;
    if (res?.bucket && res?.objectKey) return `${res.bucket}/${res.objectKey}`;
    throw new Error("Upload response missing remotePath");
  }

  async function preUploadInputs(raw, path = []) {
    if (isFileLike(raw)) return await uploadOneFile(raw, path.join(".") || "file");
    if (Array.isArray(raw)) {
      const out = [];
      for (let i = 0; i < raw.length; i++) out.push(await preUploadInputs(raw[i], path.concat(String(i))));
      return out;
    }
    if (raw && typeof raw === "object") {
      const out = {};
      for (const [k, v] of Object.entries(raw)) out[k] = await preUploadInputs(v, path.concat(k));
      return out;
    }
    return raw;
  }

  // Run function
  const runFunction = async (overrideInputs) => {
    if (!slug || !apiKey) {
      push("Please sign in to use this tool.", "error");
      return;
    }

    trackEvent("function_run_start", { function_slug: slug });

    let functionId = fnId;
    if (!functionId && isUUID(slug)) functionId = slug;
    if (!functionId) {
      try {
        const fresh = await refetch();
        functionId = fresh?.data?.id || fresh?.data?.function_id || pick(fresh?.data, "function.id") || null;
      } catch {}
    }

    if (!functionId) {
      push("Unable to determine function ID.", "error");
      return;
    }

    setRunning(true);
    setRunRes(null);
    setStreamLogs("");
    streamOpenRef.current = true;
    runRefreshEmittedRef.current = false;
    logsBufRef.current = "";
    depRef.current = { installing: false, started: false, done: false, printedStart: false, printedEnd: false, installSince: 0, lastEvtAt: 0 };
    abortControllerRef.current = new AbortController();

    let cookedInputs;
    try {
      cookedInputs = await preUploadInputs(overrideInputs ?? inputs ?? {});
    } catch (e) {
      setRunning(false);
      streamOpenRef.current = false;
      push(`Upload failed: ${e?.message || e}`, "error");
      return;
    }

    const payload = { function_id: functionId, only_main: true, main_args: [], main_kwargs: cookedInputs };

    try {
      const final = await postSSE(
        `/gateway/submit?stream=true`,
        payload,
        { apiKey, signal: abortControllerRef.current?.signal },
        {
          onFirstByte: () => {
            setRunRes({ status: "running" });
            scheduleFlush();
            if (!runRefreshEmittedRef.current && functionId) {
              emitRecentRunsRefresh(functionId);
              runRefreshEmittedRef.current = true;
            }
          },
          onEvent: (evt) => {
            if (evt?.stage === "cancelled" || evt?.status === "cancelled") {
              setRunRes((old) => ({ ...(old || {}), status: "cancelled", cancel_reason: evt?.cancel_reason || "user" }));
              return;
            }
            let line = pickUserLog(evt, depRef);
            if (!line && typeof evt?.stdout === "string") line = pickUserLog(evt.stdout, depRef);
            if (!line && typeof evt?.stderr === "string") line = pickUserLog(evt.stderr, depRef);
            if (line) {
              logsBufRef.current += line.endsWith("\n") ? line : (line + "\n");
              scheduleFlush();
            }
            if (evt?.status) setRunRes((old) => ({ ...(old || {}), status: evt.status, ...evt }));
          },
        }
      );

      flushLogsBuffered();

      const cleanReturn = final?.meta?.function_return ?? final?.raw?.function_return ?? final?.result ??
        extractFunctionReturnFromText((final?.raw?.stdout || "") + "\n" + (final?.logs || "") + "\n" + (streamLogs || ""));

      setRunRes((old) => ({
        ...(old || {}),
        status: final?.status || "completed",
        ...final,
        function_return: cleanReturn,
        result: cleanReturn,
        result_display: toDisplayString(cleanReturn),
      }));

      trackEvent("function_run_complete", { function_slug: slug, function_id: functionId });
      push("Completed!", "success");
      try { window.dispatchEvent(new Event("functory:tokens:refresh")); } catch {}
      if (functionId) emitRecentRunsRefresh(functionId);

    } catch (e) {
      flushLogsBuffered();
      const msg = e?.message || String(e);
      if (e?.name === "AbortError" || msg.includes("Aborted")) {
        setRunRes((old) => ({ ...(old || {}), status: "cancelled" }));
      } else {
        trackEvent("function_run_error", { function_slug: slug, error: msg });
        push(`Failed: ${msg}`, "error");
        setRunRes({ status: "failed", error: msg });
      }
    } finally {
      setRunning(false);
      streamOpenRef.current = false;
      abortControllerRef.current = null;
    }
  };

  const clearResult = () => { setRunRes(null); setStreamLogs(""); };

  /* ======================= RENDER ======================= */

  if (isLoading && !info) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <SkeletonCard />
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center p-10">
        <div className="text-center">
          <h1 className="text-3xl font-bold mb-4">Oops</h1>
          <p className="text-slate-600 mb-6">{error?.status === 404 ? "Not found" : error?.message || "Error"}</p>
          <Link to="/catalog" className="text-blue-600 underline">Go to Catalog</Link>
        </div>
      </div>
    );
  }

  // Pricing
  const pricingMode = monet?.pricing_mode || "fixed";
  const pricingSummary = monet?.pricing_summary;
  const isDynamicPricing = pricingMode === "dynamic";
  const pf = Number(monet?.price_fixed_tokens ?? 0) / 1000;
  const pps = Number(monet?.price_per_second_tokens ?? 0) / 1000;

  // 🎯 Dynamic pricing: show calculated price + base rate
  let priceText;
  let baseRateText = null;
  if (isDynamicPricing) {
    if (headerDynamicPrice?.success && headerDynamicPrice?.price_usd !== undefined) {
      priceText = formatPriceUsd(headerDynamicPrice.price_usd);
      if (pricingSummary) {
        baseRateText = pricingSummary.replace(/\/run$/i, "").trim();
      }
    } else {
      priceText = pricingSummary
        ? pricingSummary.replace(/\/run$/i, "").trim()
        : "Dynamic";
    }
  } else {
    // Fixed pricing: show fixed + variable/s
    priceText = pf === 0 && pps === 0 ? "0.001/s" : `${to6(pf)} + ${to6(pps)}/s`;
  }

  // SEO
  const origin = typeof window !== "undefined" ? window.location.origin : "https://functory.dev";
  const canonical = makeCanonical(origin, `/f/${encodeURIComponent(info?.slug || slug || "")}`);

  const showExecution = running || !!runRes;

  return (
    <div className="relative min-h-screen text-slate-900 font-sans selection:bg-purple-200 selection:text-purple-900">
      <HeroBackground />

      <SEO title={`${info?.name || slug} — Functory`} canonical={canonical} />

      <div className="relative z-10 max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 pt-20 pb-32">

        {/* ===== HERO SECTION ===== */}
        <motion.header
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
          className="text-center mb-16"
        >
          {/* Title */}
          <h1 className="text-4xl sm:text-5xl md:text-6xl lg:text-7xl font-extrabold tracking-tight text-slate-900 mb-6 leading-[1.1]">
            <span className="bg-gradient-to-r from-slate-900 via-slate-700 to-slate-900 bg-clip-text text-transparent">
              {info?.name || slug}
            </span>
          </h1>

          {/* Meta badges */}
          <div className="flex flex-wrap items-center justify-center gap-3 mb-8">
            <PriceBadge
              price={priceText}
              baseRate={baseRateText}
              isDynamic={isDynamicPricing}
              isOwner={isOwner}
              isCalculated={headerDynamicPrice?.success}
            />

            {creatorUsername && !isOwner && (
              <Link
                to={`/u/${creatorUsername}`}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-white/80 backdrop-blur border border-slate-200/50 hover:border-slate-300 transition-all shadow-sm hover:shadow-md"
              >
                <div className="w-6 h-6 rounded-full bg-gradient-to-br from-violet-400 to-indigo-500 flex items-center justify-center">
                  <User size={12} className="text-white" />
                </div>
                <span className="text-sm font-medium text-slate-700">@{creatorUsername}</span>
              </Link>
            )}

            {isOwner && (
              <span className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm font-semibold">
                <Lock size={14} /> You own this
              </span>
            )}

            {/* Favorite button */}
            {me && !isOwner && (
              <motion.button
                whileTap={{ scale: 0.9 }}
                onClick={toggleFavorite}
                disabled={favoriteLoading}
                className={cls(
                  "relative p-3 rounded-full border transition-all shadow-sm",
                  isFavorite
                    ? "bg-rose-50 border-rose-200 text-rose-500"
                    : "bg-white/80 border-slate-200 text-slate-400 hover:text-rose-500 hover:border-rose-200"
                )}
              >
                <motion.div
                  animate={showFavAnim ? { scale: [1, 1.4, 1] } : {}}
                  transition={{ duration: 0.4 }}
                >
                  <Heart size={18} className={isFavorite ? "fill-rose-500" : ""} />
                </motion.div>

                {/* Burst animation */}
                <AnimatePresence>
                  {showFavAnim && (
                    <motion.div
                      initial={{ scale: 0, opacity: 1 }}
                      animate={{ scale: 2.5, opacity: 0 }}
                      exit={{ opacity: 0 }}
                      className="absolute inset-0 rounded-full border-2 border-rose-400"
                    />
                  )}
                </AnimatePresence>
              </motion.button>
            )}
          </div>

        </motion.header>

        {/* ===== MAIN CONTENT GRID ===== */}
        <motion.div
          layout
          className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start"
          transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
        >

          {/* LEFT COLUMN - Run Card (full width when no history, 7 cols otherwise) */}
          <motion.div
            layout
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{
              layout: { duration: 0.5, ease: [0.22, 1, 0.36, 1] },
              opacity: { delay: 0.3 }
            }}
            className={cls(
              "space-y-8",
              usageCount >= 1 ? "lg:col-span-7" : "lg:col-span-12"
            )}
          >
            <motion.div layout transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}>
              <GlassCard glow>
                <RunCard
                  schema={schema}
                  inputs={inputs}
                  setInputs={setInputs}
                  runFunction={runFunction}
                  running={running}
                  fnId={fnId || fnIdFromUrl}
                  apiKey={apiKey}
                  monet={monet}
                  isOwner={isOwner}
                  description={description}
                  userBalance={userBalance}
                  onOpenTopUp={() => setTopUpOpen(true)}
                />
              </GlassCard>
            </motion.div>

            {/* Execution Result */}
            <AnimatePresence mode="wait">
              {showExecution && (
                <motion.div
                  layout
                  initial={{ opacity: 0, y: 20, scale: 0.98 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -20, scale: 0.98 }}
                  transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
                >
                  <SimpleExecutionSpinner
                    running={running}
                    runRes={runRes}
                    liveLogs={streamLogs}
                    onClose={clearResult}
                  />
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>

          {/* RIGHT COLUMN - Share & History (only visible when there's history) */}
          <AnimatePresence>
            {usageCount >= 1 && (
              <motion.div
                layout
                initial={{ opacity: 0, x: 40, scale: 0.95 }}
                animate={{ opacity: 1, x: 0, scale: 1 }}
                exit={{ opacity: 0, x: 40, scale: 0.95 }}
                transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
                className="lg:col-span-5 space-y-6"
              >
                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.1, duration: 0.4 }}
                >
                  <GlassCard>
                    <ShareCard slug={slug} canonicalSlug={info?.slug} fnId={fnId || fnIdFromUrl} />
                  </GlassCard>
                </motion.div>

                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.2, duration: 0.4 }}
                >
                  <GlassCard hover={false}>
                    <UsageHistoryCard
                      fnId={fnId || fnIdFromUrl}
                      onOpenDetail={openRunDetail}
                      onCountChange={setUsageCount}
                    />
                  </GlassCard>
                </motion.div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Hidden component to track usage count when no history yet */}
          {usageCount < 1 && (
            <UsageHistoryCard
              fnId={fnId || fnIdFromUrl}
              onOpenDetail={openRunDetail}
              onCountChange={setUsageCount}
              hidden
            />
          )}
        </motion.div>

        {/* ===== REVIEWS SECTION ===== */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5 }}
          className="mt-16"
        >
          <PublicFunctionReviews slug={slug} fnId={fnId || fnIdFromUrl} isOwner={isOwner} />
        </motion.div>

      </div>

      {/* Run Detail Sheet */}
      <RunDetailSheet
        open={runSheetOpen}
        onClose={closeRunDetail}
        runId={runSheetId}
      />

      {/* Insufficient Balance Modal */}
      <InsufficientBalanceModal
        open={topUpOpen}
        onClose={() => setTopUpOpen(false)}
        shortfallTokens={Math.max(0, (monet?.price_fixed_tokens || 0) - (userBalance || 0))}
        requiredTokens={monet?.price_fixed_tokens || 0}
        currentBalance={userBalance || 0}
      />

      <NotificationContainer />
    </div>
  );
}
