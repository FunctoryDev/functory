// src/app-ctx.jsx
import React, {
  useEffect, useMemo, useState, createContext, useContext, useCallback,
} from "react";
import { backendURL } from "@/lib/config";

/* ---------------- Debug flag (identique à App.jsx) ---------------- */
const DEBUG_KEY = "debug_api";
const DEBUG_ADMIN_KEY = "debug_api_admin";
function shouldDebug() {
  try {
    return (
      localStorage.getItem(DEBUG_KEY) === "1" ||
      localStorage.getItem(DEBUG_ADMIN_KEY) === "1"
    );
  } catch { return false; }
}

/* ---------------- Small utils ---------------- */
export const cls = (...xs) => xs.filter(Boolean).join(" ");
export const fmtDate = (s) => (s ? new Date(s).toLocaleString("en-US") : "—");
export const fmtInt = (n) => (typeof n === "number" ? n.toLocaleString("en-US") : "—");
export const shortId = (s) => (s ? `${s.slice(0, 8)}…` : "—");
export const TERMINAL_STATUSES = new Set(["completed", "failed", "crashed", "cancelled", "canceled"]);

/* ---------------- Local storage + debounce ---------------- */
export function useLocalStorage(key, initialValue) {
  const [storedValue, setStoredValue] = useState(() => {
    try {
      const item = window.localStorage.getItem(key);
      return item ? JSON.parse(item) : initialValue;
    } catch {
      return initialValue;
    }
  });
  const setValue = (value) => {
    try {
      const v = value instanceof Function ? value(storedValue) : value;
      setStoredValue(v);
      window.localStorage.setItem(key, JSON.stringify(v));
    } catch {}
  };
  return [storedValue, setValue];
}
export function useDebounce(value, delay) {
  const [debouncedValue, setDebouncedValue] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebouncedValue(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return debouncedValue;
}

/* ---------------- API fetch + hook ---------------- */
export async function apiFetch(path, { method = "GET", json, jwt, apiKey, signal } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (jwt) headers["Authorization"] = `Bearer ${jwt}`;
  if (apiKey) headers["X-API-Key"] = apiKey;
  if (shouldDebug()) headers["X-Debug"] = "1";
  const url = backendURL(path);
  const res = await fetch(url, {
    method, headers, body: json ? JSON.stringify(json) : undefined, signal, credentials: "include",
  });
  const requestId = res.headers.get("X-Request-Id") || res.headers.get("x-request-id") || null;
  const text = await res.text();
  let data; try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const msg =
      (data && (data.message || data.detail || data.error || JSON.stringify(data))) ||
      `HTTP ${res.status}`;
    const err = new Error(msg);
    err.status = res.status; err.data = data; err.requestId = requestId;
    err.traceback = data?.detail?.traceback || data?.traceback || null;
    err.exception = data?.detail?.exception || null;
    if (shouldDebug()) {
      const link = requestId ? backendURL(`/__debug/errors/${requestId}`) : null;
      console.groupCollapsed(
        `[API ERROR] ${method} ${path} → ${res.status}${requestId ? ` (#${requestId})` : ""}`
      );
      console.log("URL:", url);
      if (json) console.log("Request JSON:", json);
      console.log("Response payload:", data);
      if (err.traceback) console.log("Traceback (server):\n" + err.traceback);
      if (link) console.log("More details:", link);
      console.groupEnd();
    }
    throw err;
  }
  return data;
}

import { createPortal } from "react-dom";
import { motion, AnimatePresence } from "framer-motion";

const ToastCtx = createContext({ push: () => {} });
export function useToast() { return useContext(ToastCtx); }

// Icons for different toast types
const toastIcons = {
  success: (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
    </svg>
  ),
  error: (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
    </svg>
  ),
  warning: (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
    </svg>
  ),
  info: (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
  ),
};

// Styles for different toast types
const toastStyles = {
  success: {
    bg: "bg-gradient-to-r from-emerald-500 to-teal-500",
    border: "border-emerald-400/30",
    shadow: "shadow-emerald-500/25",
    iconBg: "bg-white/20",
  },
  error: {
    bg: "bg-gradient-to-r from-red-500 to-rose-500",
    border: "border-red-400/30",
    shadow: "shadow-red-500/25",
    iconBg: "bg-white/20",
  },
  warning: {
    bg: "bg-gradient-to-r from-amber-500 to-orange-500",
    border: "border-amber-400/30",
    shadow: "shadow-amber-500/25",
    iconBg: "bg-white/20",
  },
  info: {
    bg: "bg-gradient-to-r from-slate-800 to-slate-900",
    border: "border-slate-600/50",
    shadow: "shadow-slate-900/50",
    iconBg: "bg-white/10",
  },
};

function ToastItem({ id, message, type = "info", onDismiss }) {
  const style = toastStyles[type] || toastStyles.info;
  const icon = toastIcons[type] || toastIcons.info;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: -20, scale: 0.95 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, x: 100, scale: 0.95 }}
      transition={{ type: "spring", stiffness: 500, damping: 30 }}
      className={`
        relative overflow-hidden
        flex items-center gap-3
        px-4 py-3
        rounded-2xl
        border ${style.border}
        ${style.bg}
        text-white
        shadow-xl ${style.shadow}
        backdrop-blur-sm
        cursor-pointer
        group
      `}
      onClick={() => onDismiss(id)}
      role="status"
      aria-live="polite"
    >
      {/* Shimmer effect */}
      <div className="absolute inset-0 -translate-x-full group-hover:translate-x-full transition-transform duration-1000 bg-gradient-to-r from-transparent via-white/10 to-transparent" />

      {/* Icon */}
      <div className={`shrink-0 p-2 rounded-xl ${style.iconBg}`}>
        {icon}
      </div>

      {/* Message */}
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium leading-tight truncate">
          {message}
        </p>
      </div>

      {/* Close button */}
      <button
        type="button"
        className="shrink-0 p-1.5 rounded-lg hover:bg-white/20 transition-colors"
        onClick={(e) => {
          e.stopPropagation();
          onDismiss(id);
        }}
      >
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>

      {/* Progress bar */}
      <motion.div
        className="absolute bottom-0 left-0 h-0.5 bg-white/30"
        initial={{ width: "100%" }}
        animate={{ width: "0%" }}
        transition={{ duration: 4, ease: "linear" }}
      />
    </motion.div>
  );
}

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const remove = useCallback((id) => {
    setToasts((current) => current.filter((x) => x.id !== id));
  }, []);

  const push = useCallback((msg, kind = "info") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    const schedule =
      typeof window !== "undefined" && typeof window.requestAnimationFrame === "function"
        ? window.requestAnimationFrame
        : (cb) => setTimeout(cb, 0);
    schedule(() => {
      setToasts((prev) => {
        // Limit to 5 toasts max
        const limited = prev.length >= 5 ? prev.slice(1) : prev;
        return [...limited, { id, msg, kind }];
      });
      setTimeout(() => remove(id), 4000);
    });
  }, [remove]);

  return (
    <ToastCtx.Provider value={{ push }}>
      {children}
      {typeof document !== "undefined" &&
        createPortal(
          <div className="fixed top-4 right-4 z-[9999] flex flex-col gap-2 w-80 pointer-events-none">
            <AnimatePresence mode="popLayout">
              {toasts.map((t) => (
                <div key={t.id} className="pointer-events-auto">
                  <ToastItem
                    id={t.id}
                    message={t.msg}
                    type={t.kind}
                    onDismiss={remove}
                  />
                </div>
              ))}
            </AnimatePresence>
          </div>,
          document.body
        )}
    </ToastCtx.Provider>
  );
}

const AuthCtx = createContext(null);
export function useAuth() { return useContext(AuthCtx); }

export function useApi(path, options = {}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [isLoading, setIsLoading] = useState(!!path);
  const { jwt: ctxJwt, apiKey: ctxApiKey } = useAuth() || {};
  const jwt = options.jwt ?? ctxJwt;
  const apiKey = options.apiKey ?? ctxApiKey;

  const fetchData = useCallback(
    async (signal) => {
      if (!path) return;
      setIsLoading(true); setError(null);
      try {
        const result = await apiFetch(path, { ...options, jwt, apiKey, signal });
        setData(result);
      } catch (err) { if (err.name !== "AbortError") setError(err); }
      finally { setIsLoading(false); }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [path, JSON.stringify(options), jwt, apiKey]
  );

  useEffect(() => {
    const ac = new AbortController();
    fetchData(ac.signal);
    return () => ac.abort();
  }, [fetchData]);

  const refetch = () => fetchData();
  return { data, error, isLoading, refetch, setData };
}

export function AuthProvider({ children }) {
  const [jwt, setJwt] = useLocalStorage("jwt", "");
  const [apiKey, setApiKey] = useLocalStorage("apiKey", "");
  const { data: me, setData: setMe, error: meError, isLoading: meLoading } = useApi("/me", { jwt });

  useEffect(() => { if (!jwt) setMe(null); }, [jwt, setMe]);
  useEffect(() => {
    if (meError?.status === 401) {
      try { localStorage.removeItem("jwt"); localStorage.removeItem("apiKey"); } catch {}
      setJwt(""); setApiKey(""); setMe(null);
    }
  }, [meError, setJwt, setApiKey, setMe]);

  useEffect(() => {
    try {
      if (me?.is_admin) localStorage.setItem("debug_api_admin", "1");
      else localStorage.removeItem("debug_api_admin");
    } catch {}
  }, [me?.is_admin]);

  const value = useMemo(() => ({ jwt, setJwt, apiKey, setApiKey, me, meLoading }),
    [jwt, setJwt, apiKey, setApiKey, me, meLoading]);

  // hash token/apiKey catcher (identique à App.jsx)
  useEffect(() => {
    try {
      const hash = window.location.hash || "";
      if (hash.startsWith("#")) {
        const params = new URLSearchParams(hash.slice(1));
        const t = params.get("token");
        const k = params.get("apiKey");
        if (t) setJwt(t);
        if (k) setApiKey(k);
        if (t || k) {
          sessionStorage.setItem("auth:justLoggedIn", "1");
          setTimeout(() => sessionStorage.removeItem("auth:justLoggedIn"), 5000);
          const clean = window.location.pathname + window.location.search;
          window.history.replaceState(null, "", clean);
        }
      }
    } catch {}
  }, [setJwt, setApiKey]);

  // récupérer la clé browser si jwt mais pas apiKey
  useEffect(() => {
    (async () => {
      if (!jwt || apiKey) return;
      try {
        const list = await apiFetch("/me/api-keys?include_full=1", { jwt });
        const browser = (list || []).find((k) => k?.name === "browser" && k?.full_key);
        if (browser?.full_key) setApiKey(browser.full_key);
      } catch {}
    })();
  }, [jwt, apiKey, setApiKey]);

  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>;
}

/* ---------------- Admin helpers ---------------- */
export function useIsAdmin() {
  const { me, meLoading } = useAuth();
  return { isAdmin: !!me?.is_admin, meLoading };
}
export function IfAdmin({ children, fallback = null, showWhileLoading = null }) {
  const { isAdmin, meLoading } = useIsAdmin();
  if (meLoading) return showWhileLoading ?? null;
  return isAdmin ? children : fallback;
}
export function IfNotAdmin({ children, fallback = null, showWhileLoading = null }) {
  const { isAdmin, meLoading } = useIsAdmin();
  if (meLoading) return showWhileLoading ?? null;
  return !isAdmin ? children : fallback;
}

/* ---------------- UI atoms used by pages ---------------- */
export function Page({
  children,
  title,
  actions,
  hideHeader = false,
  fullBleed = false,   // ← NEW
  bare = false,        // ← NEW (pas de panneau bg/border)
}) {
  const showHeader = !hideHeader && (title || actions);
  const outerCls = fullBleed
    ? "max-w-none mx-auto p-0"                 // pas de conteneur étroit
    : "max-w-6xl mx-auto p-4 sm:p-6 lg:p-8";   // conteneur normal
  return (
    <main className={outerCls}>
      {showHeader && (
        <div className="flex items-center justify-between mb-5">
          {title ? <h1 className="text-2xl font-bold tracking-tight text-[var(--text)]">{title}</h1> : <span />}
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      {bare || fullBleed ? children : (
        <div className="bg-[var(--surface)] border border-[var(--border)] rounded-[var(--radius)] shadow-soft p-4 sm:p-6">
          {children}
        </div>
      )}
    </main>
  );
}

export function Button({ onClick, children, className = "bg-[var(--text)] text-[var(--surface)]", type = "button", ...props }) {
  return (
    <button type={type} onClick={onClick}
      className={cls("px-3 py-1.5 text-sm font-semibold rounded shadow-sm transition-all hover:opacity-80 disabled:opacity-50", className)}
      {...props}>{children}</button>
  );
}
export function Input({ label, ...props }) {
  return (
    <div>
      {label && <label className="block text-xs font-medium text-[var(--text-muted)] mb-1">{label}</label>}
      <input className="border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] rounded px-2 py-1.5 w-full text-sm transition-colors focus:ring-2 focus:ring-[var(--ring)]" {...props}/>
    </div>
  );
}
export function Select({ label, children, ...props }) {
  return (
    <div>
      {label && <label className="block text-xs font-medium text-[var(--text-muted)] mb-1">{label}</label>}
      <select className="border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] rounded px-2 py-1.5 w-full text-sm transition-colors focus:ring-2 focus:ring-[var(--ring)]" {...props}>
        {children}
      </select>
    </div>
  );
}
export function SkeletonCard() {
  return (
    <div className="border border-[var(--border)] rounded-lg p-3 bg-[var(--surface)] animate-pulse">
      <div className="flex items-center justify-between">
        <div className="h-4 bg-[var(--bg-elev1)] rounded w-2/3"></div>
        <div className="h-4 bg-[var(--bg-elev1)] rounded w-1/4"></div>
      </div>
      <div className="mt-2 h-3 bg-[var(--bg-elev1)] rounded w-1/2"></div>
      <div className="mt-1 h-3 bg-[var(--bg-elev1)] rounded w-1/3"></div>
    </div>
  );
}
export function CopyButton({ text, className = "bg-[var(--bg-elev1)] text-[var(--text)]", label = "Copy" }) {
  const { push } = useToast();
  const onCopy = async () => {
    try { await navigator.clipboard.writeText(String(text ?? "")); push("Copied to clipboard.", "success"); }
    catch { push("Copy failed.", "error"); }
  };
  return (
    <button type="button" onClick={onCopy}
      className={cls("px-2 py-1 text-xs font-semibold rounded border border-[var(--border)] shadow-sm hover:opacity-80 transition", className)}
      title="Copy to clipboard">{label}</button>
  );
}

/* ---------------- Signature → schema (identique) ---------------- */
const TYPE_MAP = {
  str: "string", string: "string", text: "string", undefined: "string",
  int: "number", integer: "number", float: "number", number: "number",
  bool: "boolean", boolean: "boolean",
  dict: "object", object: "object", json: "object",
  list: "array", array: "array",
};
export function inputsSchemaFromArgs(args = []) {
  const properties = {}; const required = [];
  for (const a of args) {
    const name = a.name;
    const rawType = String(a.type || "").trim();
    const tLower = rawType.toLowerCase();
    if (tLower === "filepath" || String(a["x-ui"] || "").toLowerCase() === "filepath") {
      const def = {
        type: "string", format: "filepath", "x-ui": "filepath",
        title: a.title || name, description: a.description, default: "",
      };
      const accept =
        a.accept || a.mimetype || a.mimetypes || a.contentMediaType || a["x-accept"];
      if (Array.isArray(accept) && accept.length) def["x-accept"] = accept.join(",");
      else if (typeof accept === "string" && accept) def["x-accept"] = accept;
      else if (a.contentMediaType) def.contentMediaType = a.contentMediaType;
      properties[name] = def; if (a.required !== false) required.push(name); continue;
    }
    const t = (TYPE_MAP && TYPE_MAP[tLower]) || "string";
    const def = { type: t, title: a.title || name };
    if (a.description) def.description = a.description;
    if (Array.isArray(a.enum)) def.enum = a.enum;
    if (a.default !== undefined) def.default = a.default;
    else if (t === "boolean") def.default = false;
    else if (t === "number" || t === "integer") def.default = 0;
    else if (t === "object") def.default = {};
    else if (t === "array") def.default = [];
    else def.default = "";
    properties[name] = def;
    if (a.required !== false) required.push(name);
  }
  return { type: "object", properties, required };
}
export function parsePythonSignature(sig = "") {
  const m = sig.match(/\((.*)\)/);
  if (!m) return [];
  const inner = m[1].trim();
  if (!inner) return [];
  const rawParts = inner.split(",").map(s => s.trim()).filter(Boolean);
  const args = [];
  for (let part of rawParts) {
    part = part.replace(/^\*+\s*/, "");
    let name = part, type = undefined, defv = undefined, required = true;
    if (part.includes(":")) {
      const [n, restRaw] = part.split(":", 2);
      name = n.trim();
      let rest = restRaw.trim();
      if (rest.includes("=")) {
        const [typ, dflt] = rest.split("=", 2);
        type = (typ || "").replace(/\s+/g, " ").trim();
        defv = (dflt || "").trim();
      } else {
        type = rest;
      }
    } else if (part.includes("=")) {
      const [n, d] = part.split("=", 2);
      name = n.trim(); defv = d.trim();
    } else {
      name = part.trim();
    }
    if (defv !== undefined) required = false;
    if (type && /\bNone\b|Optional/i.test(type)) required = false;
    if (type && type.includes("|")) {
      const firstNonNone = type.split("|").map(s => s.trim()).find(s => !/^none$/i.test(s));
      type = firstNonNone || type;
    }
    let defParsed = undefined;
    if (defv !== undefined) {
      const py = defv.replace(/\bTrue\b/g, "true").replace(/\bFalse\b/g, "false").replace(/\bNone\b/g, "null");
      try { defParsed = JSON.parse(py); } catch { defParsed = py.replace(/^["']|["']$/g, ""); }
    }
    args.push({ name, type: (type || "").toLowerCase(), default: defParsed, required });
  }
  return args;
}
