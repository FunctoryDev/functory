// src/pages/DetailFunction/PublicFunctionPanels.jsx
import React, { useEffect, useRef, useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { SchemaRunner, fmtDate, cls, apiFetch } from "@/App";
import { to6 } from "./publicFunctionUtils";
import ResultViewer from "@/pages/editor/ResultViewer";
import { InfoI } from "./PublicAtoms";
import { usePriceDisplay, useFx } from "@/settings";
import ShinyButton from "../../components/fancy-atoms/ShinyButton";

import {
  CheckCircle2,
  XCircle,
  Terminal,
  Play,
  Activity,
  FileJson,
  ChevronRight,
  Copy,
  Check,
  Facebook,
  Linkedin,
  Twitter,
  Send,
  MessageCircle,
  Zap,
  Loader2,
  Coins
} from "lucide-react";

/* ------------------------- UI ATOMS (Global Design) ------------------------- */

// Le conteneur "Bento" standard (fond blanc) - Optimized for Safari
const BentoPanel = ({ title, children, className, icon: Icon, rightContent, noPadding = false }) => (
  <div
    className={cls(
      "relative overflow-hidden rounded-[2rem] border border-slate-200 bg-white shadow-sm transition-shadow duration-300 hover:shadow-md",
      noPadding ? "p-0" : "p-6 md:p-8",
      className
    )}
  >
    {/* Decorative gradient - no blur for performance */}
    <div className="absolute -top-10 -right-10 w-32 h-32 bg-slate-100 rounded-full opacity-30 pointer-events-none" />

    {(title || Icon) && (
      <div className={cls("relative z-10 flex items-center justify-between", !noPadding && "mb-6")}>
        <div className="flex items-center gap-3">
          {Icon && (
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-50 text-slate-700 border border-slate-100">
              <Icon size={18} strokeWidth={2} />
            </div>
          )}
          {title && (
            <h3 className="text-lg font-bold tracking-tight text-slate-900">
              {title}
            </h3>
          )}
        </div>
        {rightContent}
      </div>
    )}
    <div className="relative z-10">{children}</div>
  </div>
);

// Une variante "Glass/Dark" pour les Résultats (si affiché dans le conteneur sombre)
const ConsolePanel = ({ title, children, className, icon: Icon, rightContent }) => (
  <div className={cls("flex flex-col h-full bg-slate-950/30 rounded-2xl border border-white/10 overflow-hidden", className)}>
    {(title || Icon) && (
      <div className="flex items-center justify-between px-4 py-3 border-b border-white/5 bg-white/5">
        <div className="flex items-center gap-2 text-slate-300">
          {Icon && <Icon size={14} />}
          <span className="text-xs font-bold uppercase tracking-wider">{title}</span>
        </div>
        {rightContent}
      </div>
    )}
    <div className="flex-1 relative">{children}</div>
  </div>
);

/* ------------------------- Local Python Pricing Evaluator ------------------------- */

/**
 * Format price with smart decimal handling:
 * - $6.123 stays $6.123
 * - $6.120 becomes $6.12
 * - $6.100 becomes $6.10
 * - $6.00 stays $6.00
 * @exported for use in other components
 */
export function formatPriceUsd(priceUsd) {
  if (priceUsd >= 1) {
    return `$${priceUsd.toFixed(2)}`;
  }
  const formatted = priceUsd.toFixed(4);
  const trimmed = formatted.replace(/(\.\d{2})0+$/, '$1').replace(/(\.\d{3})0+$/, '$1');
  return `$${trimmed}`;
}

/**
 * Évalue localement un script de pricing Python simple.
 * Supporte les cas courants : accès aux variables, opérations math, max/min/len.
 * @exported for use in PublicFunctionPage header
 */
export function evaluatePricingCodeLocally(pricingCode, inputs) {
  if (!pricingCode || typeof pricingCode !== "string") {
    return { success: false, error: "No pricing code provided" };
  }

  try {
    // Coerce input types (strings to numbers/bools)
    const coercedInputs = {};
    for (const [key, value] of Object.entries(inputs || {})) {
      if (value === null || value === undefined) {
        coercedInputs[key] = value;
      } else if (typeof value === "string") {
        const trimmed = value.trim();
        // Boolean
        if (trimmed.toLowerCase() === "true") coercedInputs[key] = true;
        else if (trimmed.toLowerCase() === "false") coercedInputs[key] = false;
        // Integer
        else if (/^-?\d+$/.test(trimmed)) coercedInputs[key] = parseInt(trimmed, 10);
        // Float
        else if (/^-?\d*\.?\d+([eE][-+]?\d+)?$/.test(trimmed)) coercedInputs[key] = parseFloat(trimmed);
        else coercedInputs[key] = value;
      } else {
        coercedInputs[key] = value;
      }
    }

    console.log("[LocalPricing] Coerced inputs:", coercedInputs);
    console.log("[LocalPricing] Pricing code received:", pricingCode);

    // Extract the return statement from calculate_price function
    // Try multiple patterns to handle different code styles
    let expression = null;

    // Pattern 1: def calculate_price(...): ... return expr
    const defMatch = pricingCode.match(/def\s+calculate_price\s*\([^)]*\)\s*:[\s\S]*?return\s+(.+?)(?:\n|#|$)/);
    if (defMatch) {
      expression = defMatch[1].trim();
    }

    // Pattern 2: Just a return statement (simple script)
    if (!expression) {
      const simpleReturn = pricingCode.match(/return\s+(.+?)(?:\n|#|$)/);
      if (simpleReturn) {
        expression = simpleReturn[1].trim();
      }
    }

    // Pattern 3: Just an expression (no return keyword, last line)
    if (!expression) {
      const lines = pricingCode.trim().split('\n').filter(l => l.trim() && !l.trim().startsWith('#'));
      const lastLine = lines[lines.length - 1]?.trim();
      if (lastLine && !lastLine.startsWith('def ') && !lastLine.startsWith('import ')) {
        expression = lastLine;
      }
    }

    if (!expression) {
      console.error("[LocalPricing] Could not extract expression from pricing code:", pricingCode);
      return { success: false, error: "Could not find return statement in calculate_price" };
    }

    console.log("[LocalPricing] Extracted expression:", expression);

    // Build evaluation context with inputs as variables
    const evalContext = { ...coercedInputs };

    // Replace Python-style variable access: inputs.get("key", default) or inputs["key"]
    expression = expression.replace(/inputs\.get\s*\(\s*["'](\w+)["']\s*(?:,\s*([^)]+))?\)/g, (_, key, defaultVal) => {
      if (key in coercedInputs && coercedInputs[key] !== undefined && coercedInputs[key] !== null && coercedInputs[key] !== "") {
        return JSON.stringify(coercedInputs[key]);
      }
      return defaultVal?.trim() || "0";
    });

    expression = expression.replace(/inputs\s*\[\s*["'](\w+)["']\s*\]/g, (_, key) => {
      if (key in coercedInputs) {
        return JSON.stringify(coercedInputs[key]);
      }
      return "0";
    });

    // Replace direct variable names with their values
    for (const [key, value] of Object.entries(coercedInputs)) {
      // Only replace if it's a standalone word (not part of another identifier)
      const regex = new RegExp(`\\b${key}\\b`, "g");
      if (typeof value === "number") {
        expression = expression.replace(regex, String(value));
      } else if (typeof value === "string") {
        expression = expression.replace(regex, JSON.stringify(value));
      } else if (typeof value === "boolean") {
        expression = expression.replace(regex, value ? "true" : "false");
      }
    }

    // Replace Python functions with JS equivalents
    expression = expression.replace(/\bmax\s*\(/g, "Math.max(");
    expression = expression.replace(/\bmin\s*\(/g, "Math.min(");
    expression = expression.replace(/\babs\s*\(/g, "Math.abs(");
    expression = expression.replace(/\bround\s*\(/g, "Math.round(");
    expression = expression.replace(/\blen\s*\(/g, "((x) => (typeof x === 'string' || Array.isArray(x)) ? x.length : 0)(");
    expression = expression.replace(/\bint\s*\(/g, "parseInt(");
    expression = expression.replace(/\bfloat\s*\(/g, "parseFloat(");

    // Replace ** with Math.pow
    expression = expression.replace(/(\d+(?:\.\d+)?|\w+)\s*\*\*\s*(\d+(?:\.\d+)?|\w+)/g, "Math.pow($1, $2)");

    // Replace // (integer division) with Math.floor(/)
    expression = expression.replace(/(\d+(?:\.\d+)?|\w+)\s*\/\/\s*(\d+(?:\.\d+)?|\w+)/g, "Math.floor($1 / $2)");

    console.log("[LocalPricing] Final JS expression:", expression);

    // Evaluate the expression safely
    // eslint-disable-next-line no-new-func
    const result = new Function(`"use strict"; return (${expression});`)();

    if (typeof result !== "number" || !Number.isFinite(result)) {
      return { success: false, error: `Invalid result: ${result}` };
    }

    const priceUsd = Math.max(0, Math.min(1000, result)); // Clamp between 0 and 1000
    const priceTokens = Math.round(priceUsd * 1_000_000);

    console.log("[LocalPricing] Calculated price:", { priceUsd, priceTokens });

    return {
      success: true,
      price_usd: priceUsd,
      price_tokens: priceTokens,
    };
  } catch (err) {
    console.error("[LocalPricing] Evaluation error:", err);
    return { success: false, error: err.message || "Evaluation failed" };
  }
}

/* ------------------------- Inputs Card ------------------------- */

export function InputsCard({
  schema,
  inputs,
  setInputs,
  runFunction,
  running,
  fnId,
  apiKey,
  useStream,
  setUseStream,
  monet = { price_fixed_tokens: 0, price_per_second_tokens: 0 },
  isOwner = false,
  description,
  runOptions,
  setRunOptions,
  userBalance = null, // User's current token balance (null = not loaded yet)
  onOpenTopUp = null, // Callback to open TopUp modal
}) {
  const hasInputs = React.useMemo(() => {
    const props = schema?.properties;
    return props && typeof props === "object" && Object.keys(props).length > 0;
  }, [schema]);

  const hasDescOnly =
    !hasInputs && typeof description === "string" && description.trim().length > 0;

  // --- Pricing Logic ---
  const pfTokens = Number(monet?.price_fixed_tokens ?? 0) / 1000;
  const ppsTokens = Number(monet?.price_per_second_tokens ?? 0) / 1000;
  const pf6 = to6(pfTokens);
  const pps6 = to6(ppsTokens);

  // 🎯 Dynamic pricing
  const pricingMode = monet?.pricing_mode || "fixed";
  const pricingSummary = monet?.pricing_summary;
  const pricingDescription = monet?.pricing_description;
  const pricingCode = monet?.pricing_code || null;
  const isDynamicPricing = pricingMode === "dynamic";

  const { display, tokensText, tokensAmountInDisplay, tokenBase, tokenPrice } = usePriceDisplay();
  const fx = useFx();
  const PLATFORM_USD_PER_S = 0.001;

  // 🎯 Real-time dynamic price estimation (LOCAL calculation)
  const [dynamicPrice, setDynamicPrice] = useState(null);
  const [priceLoading, setPriceLoading] = useState(false);
  const [priceError, setPriceError] = useState(null);
  const debounceTimerRef = useRef(null);

  // Local price calculation - no API call needed
  const calculatePriceLocally = useCallback((inputsToSend) => {
    if (!pricingCode) {
      setDynamicPrice(null);
      setPriceError("No pricing code available");
      setPriceLoading(false);
      return;
    }

    // Filter out empty/File inputs for price calculation
    const cleanInputs = {};
    for (const [key, value] of Object.entries(inputsToSend || {})) {
      if (value instanceof File) {
        cleanInputs[key] = {
          filename: value.name,
          size: value.size,
          type: value.type,
        };
      } else if (value !== undefined && value !== null && value !== "") {
        cleanInputs[key] = value;
      }
    }

    console.log("[DynamicPricing] Calculating locally with inputs:", cleanInputs);

    const result = evaluatePricingCodeLocally(pricingCode, cleanInputs);

    if (result.success) {
      setDynamicPrice({
        success: true,
        price_usd: result.price_usd,
        price_tokens: result.price_tokens,
      });
      setPriceError(null);
    } else {
      setDynamicPrice(null);
      setPriceError(result.error);
    }
    setPriceLoading(false);
  }, [pricingCode]);

  // Debounced price calculation for dynamic pricing - triggered by inputs changes
  useEffect(() => {
    // Only calculate for dynamic pricing mode with pricing code
    if (!isDynamicPricing) {
      setDynamicPrice(null);
      setPriceError(null);
      return;
    }

    // Clear previous timer
    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
    }

    // Show loading briefly
    setPriceLoading(true);

    // Capture the CURRENT inputs value
    const capturedInputs = { ...inputs };

    console.log("[DynamicPricing] Inputs changed, scheduling local calculation with:", capturedInputs);

    // Very short debounce since local calculation is instant
    debounceTimerRef.current = setTimeout(() => {
      calculatePriceLocally(capturedInputs);
    }, 100);

    // Cleanup on unmount or re-trigger
    return () => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }
    };
  }, [isDynamicPricing, inputs, calculatePriceLocally]);

  // Base rate label for dynamic pricing (e.g., "$0.06/result")
  const baseRateLabel = React.useMemo(() => {
    if (!isDynamicPricing || !pricingSummary) return null;
    return pricingSummary.replace(/\/run$/i, "").trim();
  }, [isDynamicPricing, pricingSummary]);

  const priceLabel = React.useMemo(() => {
    // 🎯 Dynamic pricing with real-time calculation
    if (isDynamicPricing) {
      // Show calculated price if available
      if (dynamicPrice?.success && dynamicPrice?.price_usd !== undefined) {
        const priceUsd = dynamicPrice.price_usd;

        // Format based on display preference
        if (display === "tokens" && dynamicPrice.price_tokens !== undefined) {
          return tokensText(dynamicPrice.price_tokens / 1000);
        }

        // Format in user's preferred currency
        if (fx && typeof fx.convert === "function" && typeof fx.format === "function") {
          const converted = fx.convert(priceUsd, "USD", display);
          if (Number.isFinite(converted)) {
            return fx.format(converted, display);
          }
        }

        // Fallback: USD format
        return formatPriceUsd(priceUsd);
      }

      // Show loading indicator
      if (priceLoading) {
        return "Calculating...";
      }

      // Fallback to pricing_summary if no calculation available
      if (pricingSummary) {
        return pricingSummary.replace(/\/run$/i, "").trim();
      }

      return "Dynamic";
    }

    // Fixed pricing calculation
    const parts = [];
    let baselineTokens = NaN;
    if (display === "tokens") {
      const baseAmt =
        tokenBase === "USD"
          ? PLATFORM_USD_PER_S
          : fx && typeof fx.convert === "function"
          ? fx.convert(PLATFORM_USD_PER_S, "USD", tokenBase)
          : NaN;
      baselineTokens = Number.isFinite(baseAmt) && Number(tokenPrice) > 0 ? baseAmt / tokenPrice : NaN;
    }

    if (pf6 > 0) {
      parts.push(tokensText(pf6));
    }

    if (display === "tokens") {
      const a = Number.isFinite(pps6) ? pps6 : 0;
      const b = Number.isFinite(baselineTokens) ? baselineTokens : 0;
      const sum = a + b;
      const shown = Math.max(1, Math.round(sum || b || 0));
      parts.push(`${tokensText(shown)}/s`);
    } else {
      const a = Number(tokensAmountInDisplay(pps6));
      const aSafe = Number.isFinite(a) ? a : 0;
      const plat = fx && typeof fx.convert === "function" ? fx.convert(PLATFORM_USD_PER_S, "USD", display) : NaN;
      const total = aSafe + (Number.isFinite(plat) ? plat : 0);
      const shown = Number.isFinite(total) ? total : 0;
      const pretty =
        fx && typeof fx.format === "function"
          ? fx.format(shown, display)
          : `${shown.toFixed(shown >= 1 ? 2 : 4)} ${display}`;
      parts.push(`${pretty}/s`);
    }

    return parts.join(" + ");
  }, [pf6, pps6, display, tokensText, tokensAmountInDisplay, fx, tokenBase, tokenPrice, isDynamicPricing, pricingSummary, dynamicPrice, priceLoading]);

  // --- Balance Check Logic (supports dynamic pricing) ---
  // Use dynamic price if available, otherwise fall back to fixed price
  const effectivePriceTokens = React.useMemo(() => {
    if (isDynamicPricing && dynamicPrice?.success && dynamicPrice?.price_tokens != null) {
      return dynamicPrice.price_tokens;
    }
    return Number(monet?.price_fixed_tokens ?? 0);
  }, [isDynamicPricing, dynamicPrice, monet?.price_fixed_tokens]);

  const hasInsufficientBalance = React.useMemo(() => {
    if (isOwner) return false; // Owners don't pay fixed price
    if (userBalance === null) return false; // Balance not loaded yet, allow run
    if (effectivePriceTokens <= 0) return false; // No price, no balance check needed
    return userBalance < effectivePriceTokens;
  }, [userBalance, effectivePriceTokens, isOwner]);

  const balanceShortfall = React.useMemo(() => {
    if (!hasInsufficientBalance || userBalance === null) return 0;
    return Math.max(0, effectivePriceTokens - userBalance);
  }, [hasInsufficientBalance, userBalance, effectivePriceTokens]);

  // --- Form Logic ---
  const schemaSubmitRef = React.useRef(null);
  const getPayloadRef = React.useRef(null);
  // Note: inputsRef is already defined above for dynamic pricing

  const safeOnChange = React.useCallback(
    (updater) => {
      const deepMerge = (prev, patch) => {
        if (patch === null || patch === undefined) return prev;
        if (typeof patch !== "object" || Array.isArray(patch)) return patch;
        const out = { ...prev };
        for (const [k, v] of Object.entries(patch)) {
          if (
            v &&
            typeof v === "object" &&
            !Array.isArray(v) &&
            prev &&
            typeof prev[k] === "object" &&
            !Array.isArray(prev[k])
          ) {
            out[k] = deepMerge(prev[k], v);
          } else {
            out[k] = v;
          }
        }
        return out;
      };

      const apply = (prev) =>
        typeof updater === "function" ? updater(prev) : deepMerge(prev, updater || {});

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
      if (!apiKey) {
        throw new Error("Missing or invalid API key. Please sign in to upload files.");
      }
      if (!file || file.size <= 0) {
        onProgress?.({ phase: "idle", loaded: 0, total: 0, percent: 0 });
        return "";
      }
      const contentType =
        file.type ||
        def?.properties?.mimetype?.enum?.[0] ||
        def?.contentMediaType ||
        "application/octet-stream";

      const sess = await apiFetch("/files/sessions", {
        method: "POST",
        apiKey,
        json: {
          filename: file.name,
          content_type: contentType,
          size_hint: file.size,
          asset_kind: "user_upload",
          target_bucket: "tmp",
          meta: { fieldKey },
        },
      });
      const session_id = sess.session_id;
      const { url } = await apiFetch(
        `/files/sessions/${encodeURIComponent(session_id)}/sign-part?part_number=1`,
        { method: "POST", apiKey }
      );
      const etag = await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        if (controls) {
          controls.xhr = xhr;
          controls.controller = {
            abort: () => {
              try { xhr.abort(); } catch {}
            },
          };
        }
        xhr.open("PUT", url, true);
        xhr.upload.onprogress = (e) => {
          const loaded = e.loaded || 0;
          const total = file.size || 0;
          onProgress?.({
            phase: "upload",
            loaded,
            total,
            percent: total ? (loaded / total) * 100 : 0,
          });
        };
        xhr.onload = () => {
          if (xhr.status < 200 || xhr.status >= 300) return reject(new Error(`PUT failed: ${xhr.status}`));
          const tag = (xhr.getResponseHeader("ETag") || "").replace(/"/g, "");
          if (!tag) return reject(new Error("Missing ETag"));
          resolve(tag);
        };
        xhr.onerror = () => reject(new Error("Network error during PUT"));
        xhr.onabort = () => reject(new DOMException("Aborted", "AbortError"));
        try { xhr.send(file); } catch (e) { reject(e); }
      });
      await apiFetch(`/files/sessions/${encodeURIComponent(session_id)}/complete`, {
        method: "POST",
        apiKey,
        json: { parts: [{ ETag: etag, PartNumber: 1 }] },
      });
      const remotePath = `${sess.bucket}/${sess.object_key}`;
      onProgress?.({ phase: "complete", loaded: file.size, total: file.size, percent: 100 });
      return remotePath;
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
      if (res && typeof res === "object") {
        latest = res.values ?? res.data ?? res;
      }
    }
    if (!latest && getPayloadRef.current) {
      try { latest = getPayloadRef.current(); } catch { return; }
    }
    if (!latest) latest = inputsRef.current;
    runFunction(latest);
  };

  return (
    <div className="md:col-span-2">
      {/* Auth Warning */}
      {!apiKey && (
        <div className="mb-6 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 shadow-sm">
          <div className="flex items-center gap-2 font-bold mb-1">
            <Activity size={16} /> Authentication Required
          </div>
          You are not connected.{" "}
          <Link to="/waitlist" className="underline font-medium hover:text-amber-700">
            Sign in
          </Link>{" "}
          or create an account to run this function.
        </div>
      )}

      {/* Main Form Panel */}
      <div className="space-y-6">
        <div className={cls("relative transition-all duration-300", running && "opacity-60 pointer-events-none grayscale-[0.5]")}>
          <SchemaRunner
            schema={schema}
            values={inputs}
            onChange={safeOnChange}
            uploadFile={uploadPublicFile}
            renderLabel={(fieldKey, def, defaultLabel) => (
              <span className="inline-flex items-center gap-1.5 text-sm font-bold text-slate-800">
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

        {hasDescOnly && (
          <div className="rounded-2xl bg-slate-50 p-5 border border-slate-100 text-sm text-slate-600 leading-relaxed">
            <div className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-400">Description</div>
            {description}
          </div>
        )}

        {/* Footer Actions */}
        <div className="flex flex-col md:flex-row items-center justify-between gap-6 pt-6 border-t border-slate-100/50 mt-8">
          
          {/* Cost Info */}
          <div className="flex flex-col gap-1.5">
             <div className="flex items-center gap-2 text-xs font-medium text-slate-500 uppercase tracking-wider">
                <Zap size={14} className={cls("text-slate-400", priceLoading && "animate-pulse text-amber-500")} />
                Run Cost
                {isDynamicPricing && (
                  <span className="text-[9px] px-1.5 py-0.5 rounded bg-purple-100 text-purple-700 font-bold">
                    DYNAMIC
                  </span>
                )}
             </div>
             <div className="flex items-center gap-3">
               <div
                 className={cls(
                   "font-mono text-sm font-semibold px-3 py-1 rounded-lg border w-fit transition-all duration-200",
                   priceLoading
                     ? "text-amber-700 bg-amber-50 border-amber-200 animate-pulse"
                     : priceError
                     ? "text-red-700 bg-red-50 border-red-200"
                     : dynamicPrice?.success
                     ? "text-emerald-800 bg-emerald-50 border-emerald-200"
                     : "text-slate-900 bg-slate-100 border-slate-200"
                 )}
                 title={pricingDescription || (isDynamicPricing ? "Price calculated based on your inputs" : "")}
               >
                  {priceLoading && <Loader2 className="inline-block w-3 h-3 mr-1.5 animate-spin" />}
                  {priceLabel}
               </div>
               {/* Base rate shown on the right for dynamic pricing */}
               {isDynamicPricing && baseRateLabel && dynamicPrice?.success && (
                 <span className="text-xs text-slate-500 font-medium">
                   {baseRateLabel}
                 </span>
               )}
             </div>
             {isDynamicPricing && pricingDescription && (
                <div className="text-[10px] text-slate-600 max-w-[200px] leading-tight">
                   {pricingDescription}
                </div>
             )}
             {priceError && !priceLoading && (
                <div className="text-[10px] text-red-600 max-w-[200px] leading-tight">
                   ⚠️ {priceError}
                </div>
             )}
             {isOwner && (
                <div className="flex items-center gap-1.5 text-[10px] text-emerald-600 font-bold uppercase tracking-wider">
                   <CheckCircle2 size={12} /> Owner rate applied
                </div>
             )}
             {hasInsufficientBalance && (
                <div className="flex items-center gap-1.5 text-[10px] text-amber-600 font-bold uppercase tracking-wider">
                   <Coins size={12} /> Insufficient balance ({tokensText(balanceShortfall / 1000)} needed)
                </div>
             )}
          </div>

          <div className="flex flex-col sm:flex-row items-center gap-4 w-full md:w-auto">


            {/* Run Button - shows Top Up if insufficient balance */}
            {hasInsufficientBalance ? (
              <ShinyButton
                type="button"
                onClick={onRunClick}
                size="lg"
                className="rounded-xl font-bold px-8 w-full md:w-auto min-w-[160px] shadow-xl shadow-amber-200/50 !bg-gradient-to-r !from-amber-500 !to-orange-500"
              >
                <span className="flex items-center gap-2">
                  <Coins size={16} /> Top Up to Run
                </span>
              </ShinyButton>
            ) : (
              <ShinyButton
                type="submit"
                onClick={onRunClick}
                loading={running}
                disabled={running || !fnId || !apiKey}
                size="lg"
                className="rounded-xl font-bold px-8 w-full md:w-auto min-w-[160px] shadow-xl shadow-slate-200/50"
              >
                {running ? (
                  <span className="flex items-center gap-2">
                    <Loader2 className="animate-spin" size={16} /> Running...
                  </span>
                ) : (
                  <span className="flex items-center gap-2">
                    <Play size={16} fill="currentColor" /> Run
                  </span>
                )}
              </ShinyButton>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ------------------------- Examples ------------------------- */

export function ExamplesCard({ examples, onFill }) {
  if (!examples?.length) return null;

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {examples.map((ex, i) => (
        <div
          key={ex.id || i}
          onClick={() => onFill(ex)}
          className="group cursor-pointer relative flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 transition-all duration-300 hover:border-slate-300 hover:shadow-lg hover:-translate-y-1"
        >
          {/* Header */}
          <div className="mb-4 flex items-center justify-between">
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest bg-slate-50 px-2 py-1 rounded-md">
              {fmtDate(ex.created_at || ex.createdAt)}
            </span>
            <div
              className={cls(
                "flex h-6 w-6 items-center justify-center rounded-full border",
                ex.ok === false
                  ? "border-red-100 bg-red-50 text-red-500"
                  : "border-emerald-100 bg-emerald-50 text-emerald-500"
              )}
            >
              {ex.ok === false ? <XCircle size={14} /> : <CheckCircle2 size={14} />}
            </div>
          </div>

          {/* Payload Preview */}
          <div className="space-y-2 mb-4">
              <div className="text-xs font-bold text-slate-700 uppercase tracking-wider">Input Payload</div>
              <div className="relative overflow-hidden rounded-xl border border-slate-100 bg-slate-50 p-3 group-hover:bg-white group-hover:border-slate-200 transition-colors duration-200">
                  <pre className="text-[10px] text-slate-600 leading-relaxed line-clamp-3 font-mono">
                      {JSON.stringify(ex.inputs ?? ex.args ?? {}, null, 2)}
                  </pre>
                  {/* Fade out text */}
                  <div className="absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-slate-50/90 group-hover:to-white/90 pointer-events-none" />
              </div>
          </div>

          {/* Footer Action */}
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900 opacity-60 transition-all duration-200 group-hover:opacity-100 group-hover:translate-x-1">
             Load this example <ChevronRight size={12} strokeWidth={3} />
          </div>
        </div>
      ))}
    </div>
  );
}

/* ------------------------- Results ------------------------- */

export function ResultsCard({ runRes, liveLogs, showStatus = false }) {
  const logsRef = React.useRef(null);
  const [autoStick, setAutoStick] = React.useState(true);

  const logsText = Array.isArray(liveLogs) ? liveLogs.join("") : String(liveLogs || "");
  const status = runRes?.status || null;
  const streaming = status === "running" || status === "queued" || status === "installing";

  // Auto-scroll logic
  React.useEffect(() => {
    const el = logsRef.current;
    if (!el) return;
    if (autoStick) el.scrollTop = el.scrollHeight;
  }, [logsText, autoStick]);

  const onLogsScroll = React.useCallback(() => {
    const el = logsRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 12;
    setAutoStick(atBottom);
  }, []);

  return (
    <div className="space-y-6 h-full flex flex-col">
      {showStatus && (
        <div
           className={cls(
             "flex items-center justify-between rounded-xl border px-4 py-3 text-sm shadow-sm",
             status && status !== "completed"
               ? "border-amber-200 bg-amber-50 text-amber-900"
               : "border-slate-200 bg-white text-slate-700"
           )}
        >
           <div className="flex items-center gap-3">
              <div className="relative flex h-2.5 w-2.5">
                  {streaming ? (
                      <>
                        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75"></span>
                        <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-amber-500"></span>
                      </>
                  ) : (
                        <span className={cls("relative inline-flex rounded-full h-2.5 w-2.5", status === "failed" ? "bg-red-500" : "bg-emerald-500")}></span>
                  )}
              </div>
              <span className="font-medium">
                 Status: <b className="uppercase">{status || "Idle"}</b>
              </span>
           </div>
           {runRes?.run_id && (
              <code className="hidden sm:block rounded bg-black/5 px-2 py-0.5 font-mono text-[10px] text-slate-500 border border-black/5">
                ID: {runRes.run_id}
              </code>
           )}
        </div>
      )}

      {/* Grid Layout inside the result container */}
      <div className="grid gap-4 md:grid-cols-2 flex-1 min-h-[400px]">
        {/* LOGS PANEL */}
        <ConsolePanel title="Live Logs" icon={Terminal} className="min-h-[300px]">
             {streaming && (
                <div className="absolute top-3 right-3 px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 text-[9px] font-bold uppercase tracking-wider animate-pulse">
                    Streaming
                </div>
             )}
             <div className="absolute inset-0 pt-2 pb-0">
                 <pre
                    ref={logsRef}
                    onScroll={onLogsScroll}
                    className="h-full w-full overflow-auto p-4 pt-0 text-[11px] font-mono leading-relaxed text-slate-300 whitespace-pre-wrap scrollbar-thin scrollbar-thumb-slate-700 scrollbar-track-transparent"
                 >
                    {logsText || <span className="text-slate-600 italic">Waiting for execution logs...</span>}
                 </pre>
             </div>
        </ConsolePanel>

        {/* OUTPUT PANEL */}
        <ConsolePanel title="Result Output" icon={FileJson} className="min-h-[300px]">
            <div className="absolute inset-0 overflow-hidden bg-slate-900">
                <ResultViewer
                    value={runRes?.result ?? runRes?.result_display ?? null}
                    mime={runRes?.result_mime}
                    height="100%"
                    theme="dark" // Assure-toi que ResultViewer supporte une prop theme ou adapte ses couleurs
                />
            </div>

            {/* Error Overlay */}
            {runRes?.stderr && (
                <div className="absolute bottom-0 left-0 right-0 max-h-[40%] bg-red-950 border-t border-red-900/50 p-3 overflow-auto">
                    <div className="mb-1 flex items-center gap-2 text-[10px] font-bold uppercase tracking-wider text-red-400">
                        <Activity size={10} /> Standard Error
                    </div>
                    <pre className="text-[10px] text-red-200 whitespace-pre-wrap font-mono">
                        {runRes.stderr}
                    </pre>
                </div>
            )}

            {/* Critical Error Overlay */}
            {runRes?.error && (
                <div className="absolute inset-x-4 top-4 bg-red-900/90 border border-red-500/20 text-red-200 p-4 rounded-xl">
                    <div className="font-bold text-xs mb-1 text-red-400">Execution Error</div>
                    <div className="text-xs">{String(runRes.error)}</div>
                </div>
            )}
        </ConsolePanel>
      </div>
    </div>
  );
}

/* ------------------------- Share Panel (Legacy - voir ShareUseCard) ------------------------- */

export function SharePanel({ url }) {
  const [copied, setCopied] = React.useState(false);
  const shareUrl = url || window.location.href;

  const handleCopy = () => {
    navigator.clipboard.writeText(shareUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const socialBtnClass = "flex flex-col items-center justify-center gap-2 rounded-xl border border-slate-100 bg-white py-3 text-xs font-medium text-slate-600 shadow-sm transition-all hover:border-slate-300 hover:shadow-md hover:text-slate-900 hover:-translate-y-0.5";

  return (
    <BentoPanel className="md:col-span-2">
      <div className="flex flex-col md:flex-row gap-8 lg:gap-12">
        {/* Left Section: Actions */}
        <div className="flex-1 space-y-6">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
             <span className="h-1.5 w-1.5 rounded-full bg-slate-400" /> Share Function
          </div>
          
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
             {/* Main Copy Button */}
             <div className="sm:col-span-2">
                <button
                  onClick={handleCopy}
                  className="group relative flex w-full items-center justify-center gap-3 rounded-xl bg-slate-900 px-6 py-4 text-white shadow-xl shadow-slate-200 transition-all active:scale-[0.98] hover:bg-black hover:-translate-y-0.5"
                >
                  {copied ? <Check size={20} className="text-emerald-400" /> : <Copy size={20} />}
                  <span className="font-semibold text-lg">{copied ? "Copied!" : "Copy Link"}</span>
                </button>
             </div>

             {/* Social Grid */}
             <a href={`https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(shareUrl)}`} target="_blank" rel="noopener noreferrer" className={socialBtnClass}>
                <Facebook size={20} className="text-blue-600" />
                <span>Facebook</span>
             </a>
             <a href={`https://twitter.com/intent/tweet?url=${encodeURIComponent(shareUrl)}`} target="_blank" rel="noopener noreferrer" className={socialBtnClass}>
                <Twitter size={20} className="text-slate-900" />
                <span>X</span>
             </a>
             <a href={`https://wa.me/?text=${encodeURIComponent(shareUrl)}`} target="_blank" rel="noopener noreferrer" className={socialBtnClass}>
                <MessageCircle size={20} className="text-emerald-500" />
                <span>WhatsApp</span>
             </a>
             <a href={`https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(shareUrl)}`} target="_blank" rel="noopener noreferrer" className={socialBtnClass}>
                <Linkedin size={20} className="text-blue-700" />
                <span>LinkedIn</span>
             </a>
             <a href={`https://t.me/share/url?url=${encodeURIComponent(shareUrl)}`} target="_blank" rel="noopener noreferrer" className={socialBtnClass}>
                <Send size={20} className="text-sky-500" />
                <span>Telegram</span>
             </a>
             <a href={`https://reddit.com/submit?url=${encodeURIComponent(shareUrl)}`} target="_blank" rel="noopener noreferrer" className={socialBtnClass}>
                <span className="text-lg font-bold text-orange-600 bg-orange-50 rounded-full w-6 h-6 flex items-center justify-center">r</span>
                <span>Reddit</span>
             </a>
          </div>
        </div>

        {/* Right Section: QR Code (Image Only) */}
        <div className="flex shrink-0 flex-col items-center justify-center rounded-2xl bg-slate-50 p-6 border border-slate-100">
           <div className="bg-white p-3 rounded-xl shadow-sm border border-slate-100">
              <img 
                src={`https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${encodeURIComponent(shareUrl)}&bgcolor=ffffff`}
                alt="QR Code"
                className="h-40 w-40 rounded-lg mix-blend-multiply opacity-90"
                loading="lazy"
              />
           </div>
           <div className="mt-4 text-[10px] font-bold uppercase tracking-widest text-slate-400">
              Scan on mobile
           </div>
        </div>
      </div>
    </BentoPanel>
  );
}