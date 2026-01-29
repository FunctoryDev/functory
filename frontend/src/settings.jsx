// src/settings.jsx
import React, {
  createContext,
  useContext,
  useEffect,
  useState,
  useMemo,
  useCallback,
  useRef,
} from "react";
import { useApi, useAuth, fmtInt } from "@/app-ctx";

/* ========================= FALLBACKS (si non connecté) ========================= */
const FALLBACK_SETTINGS = Object.freeze({
  // UI / Général
  "ui.language": "en",
  "ui.timezone": "UTC",
  "ui.time_display": "24h",            // "24h" | "12h"
  "ui.date_format": "YYYY-MM-DD",      // "YYYY-MM-DD" | "DD/MM/YYYY" | "MM/DD/YYYY"
  "ui.dark_mode": true,                // true = dark mode, false = light mode
  "ui.is_developer": true,             // Mode développeur activé par défaut
  "ui.is_beta_tester": false,          // Beta tester désactivé par défaut

  // Prix & Monétisation
  // Devise d'affichage préférée (accepte "tokens" ou un code ISO ex: "USD","EUR","GBP","JPY",…)
  "pricing.display_currency": "USD",
  // Prix d'1 token dans une devise de référence (par défaut: 0.001 USD)
  "pricing.token_price_base": "USD",
  "pricing.token_price_amount": 0.001,

  // FX / conversions
  // - base = devise pivot (toutes les rates sont exprimées par rapport à cette base)
  // - ttl = âge max (minutes) avant de considérer les rates comme "stale"
  "pricing.fx_base": "EUR",
  "pricing.fx_ttl_minutes": 180,       // 3h
  // ordre des providers à essayer (sans clés, tous CORS friendly)
  //   - "frankfurter" : https://api.frankfurter.app/latest?from=BASE
  //   - "exchangerate_host" : https://api.exchangerate.host/latest?base=BASE
  //   - "fawaz" : https://cdn.jsdelivr.net/.../currencies/<base>.json
  "pricing.fx_providers": ["frankfurter", "exchangerate_host", "fawaz"],
});

/* ========================= CONTEXT ============================================= */
const SettingsContext = createContext({
  settings: FALLBACK_SETTINGS,
  loading: false,
  refresh: () => {},
});

export function useSettings() {
  return useContext(SettingsContext);
}

/* ========================= HOOK PRINCIPAL (user settings) ======================= */
function useUserSettings() {
  const { me } = useAuth();
  const userId = me?.user_id || me?.id || me?.userId || null;
  const cacheKey = userId ? `functory:settings:${userId}` : null;

  // 1) Eager bootstrap depuis localStorage
  const [snapshot, setSnapshot] = useState(() => {
    if (!cacheKey) return null;
    try { return JSON.parse(localStorage.getItem(cacheKey) || "null"); } catch { return null; }
  });

  // 2) SWR backend
  const { data, refetch, isLoading } = useApi(me ? "/me/settings" : null);

  // Reload cache si user change
  useEffect(() => {
    if (!cacheKey) { setSnapshot(null); return; }
    try { setSnapshot(JSON.parse(localStorage.getItem(cacheKey) || "null")); } catch { setSnapshot(null); }
  }, [cacheKey]);

  // Ecraser le cache si différent
  useEffect(() => {
    if (!cacheKey || !data) return;
    const incoming = {
      settings: data.settings ?? null,
      updated_at: data.updated_at ?? null,
    };
    const changed =
      !snapshot ||
      snapshot?.updated_at !== incoming.updated_at ||
      JSON.stringify(snapshot?.settings) !== JSON.stringify(incoming.settings);

    if (changed) {
      setSnapshot(incoming);
      try { localStorage.setItem(cacheKey, JSON.stringify(incoming)); } catch {}
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, cacheKey]);

  const settings = useMemo(
    () => ({ ...FALLBACK_SETTINGS, ...(snapshot?.settings || {}) }),
    [snapshot]
  );

  useEffect(() => {
    const onRefresh = () => refetch?.();
    window.addEventListener("functory:settings:refresh", onRefresh);
    return () => window.removeEventListener("functory:settings:refresh", onRefresh);
  }, [refetch]);

  return {
    settings,
    loading: !!me && !snapshot && (isLoading || !data),
    refresh: refetch,
  };
}

/* ========================= PROVIDER ============================================ */
export function SettingsProvider({ children }) {
  const { settings, loading, refresh } = useUserSettings();
  const value = useMemo(() => ({ settings, loading, refresh }), [settings, loading, refresh]);
  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

/* ========================= FX: multi-sources + cache ===========================

  - Charge depuis localStorage d’abord (instantané).
  - Ne rafraîchit QUE si "stale" (TTL configurable) ou sur demande.
  - Essaie les providers dans l’ordre configuré jusqu’au premier succès.
  - Normalise les codes devise en UPPERCASE.
  - Expose: { convert, format, rates, base, updatedAt, provider, loading, error, refresh }.

  Cache shape (par base):
    key: functory:fx:BASE
    value: {
      base: "EUR",
      rates: { USD: 1.08, ... },      // 1 BASE -> X TARGET
      provider: "frankfurter",
      updated_at: "2025-10-18T09:12:00.000Z"
    }
============================================================================== */

/** Petits utilitaires */
const clamp = (n, a, b) => Math.min(b, Math.max(a, n));
const upper = (s) => String(s || "").toUpperCase();

function useStableNow() {
  const ref = useRef(Date.now());
  // on ne bouge pas entre renders d'un même commit
  return ref.current;
}

async function fetchWithTimeout(url, { timeoutMs = 5000, signal } = {}) {
  const ac = new AbortController();
  const to = setTimeout(() => ac.abort(new DOMException("Timeout", "AbortError")), timeoutMs);
  try {
    const res = await fetch(url, { signal: signal || ac.signal, credentials: "omit", mode: "cors" });
    return res;
  } finally {
    clearTimeout(to);
  }
}

function normalizeRatesMap(base, map) {
  const out = {};
  for (const [k, v] of Object.entries(map || {})) {
    const K = upper(k);
    if (K === upper(base)) continue; // pas besoin de base->base
    const num = Number(v);
    if (Number.isFinite(num) && num > 0) out[K] = num;
  }
  return out;
}

/* ---------- Providers (tous sans clé) ---------- */
async function fromFrankfurter(base) {
  const B = upper(base);
  const res = await fetchWithTimeout(`https://api.frankfurter.app/latest?from=${encodeURIComponent(B)}`, { timeoutMs: 5000 });
  if (!res.ok) throw new Error(`frankfurter ${res.status}`);
  const j = await res.json();
  // shape: { amount:1, base:"EUR", date:"2025-10-18", rates: { USD: 1.08, ... } }
  return {
    base: upper(j.base || B),
    rates: normalizeRatesMap(B, j.rates || {}),
    provider: "frankfurter",
    updated_at: new Date().toISOString(),
  };
}

async function fromExchangeRateHost(base) {
  const B = upper(base);
  const res = await fetchWithTimeout(`https://api.exchangerate.host/latest?base=${encodeURIComponent(B)}`, { timeoutMs: 5000 });
  if (!res.ok) throw new Error(`exchangerate_host ${res.status}`);
  const j = await res.json();
  // shape: { base:"EUR", rates:{ USD: 1.08, ... }, date:"..." }
  return {
    base: upper(j.base || B),
    rates: normalizeRatesMap(B, j.rates || {}),
    provider: "exchangerate_host",
    updated_at: new Date().toISOString(),
  };
}

async function fromFawazCdn(base) {
  // https://github.com/fawazahmed0/currency-api
  const b = String(base || "EUR").toLowerCase();
  const url = `https://cdn.jsdelivr.net/gh/fawazahmed0/currency-api@1/latest/currencies/${encodeURIComponent(b)}.json`;
  const res = await fetchWithTimeout(url, { timeoutMs: 5000 });
  if (!res.ok) throw new Error(`fawaz ${res.status}`);
  const j = await res.json();
  // shape: { date:"2025-10-18", eur: { usd: 1.08, ... } }
  const payload = j[b] || {};
  return {
    base: upper(base),
    rates: normalizeRatesMap(base, payload),
    provider: "fawaz",
    updated_at: new Date().toISOString(),
  };
}

const FX_PROVIDER_MAP = {
  frankfurter: fromFrankfurter,
  exchangerate_host: fromExchangeRateHost,
  fawaz: fromFawazCdn,
};

function readFxCache(base) {
  try {
    const raw = localStorage.getItem(`functory:fx:${upper(base)}`);
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}
function writeFxCache(entry) {
  try {
    if (!entry?.base) return;
    localStorage.setItem(`functory:fx:${upper(entry.base)}`, JSON.stringify(entry));
  } catch {}
}

/** Hook FX */
export function useFx() {
  const { settings } = useSettings();
  const now0 = useStableNow();

  const base = upper(settings["pricing.fx_base"] || "EUR");
  const ttlMin = clamp(Number(settings["pricing.fx_ttl_minutes"] ?? 180) || 180, 5, 1440);
  const providersOrder = (settings["pricing.fx_providers"] || FALLBACK_SETTINGS["pricing.fx_providers"])
    .map(upperId => String(upperId).toLowerCase())
    .filter(id => FX_PROVIDER_MAP[id]);

  const [state, setState] = useState(() => {
    const cached = readFxCache(base);
    return cached ? { ...cached, loading: false, error: null } :
      { base, rates: {}, provider: null, updated_at: null, loading: false, error: null };
  });

  // si base change -> re-hydrate
  useEffect(() => {
    const cached = readFxCache(base);
    setState(cached ? { ...cached, loading: false, error: null } :
      { base, rates: {}, provider: null, updated_at: null, loading: false, error: null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [base]);

  // helper: is stale?
  const isStale = useMemo(() => {
    if (!state?.updated_at) return true;
    const ageMs = now0 - new Date(state.updated_at).getTime();
    const ttlMs = ttlMin * 60 * 1000;
    return !Number.isFinite(ageMs) || ageMs > ttlMs;
  }, [state?.updated_at, ttlMin, now0]);

  const doFetch = useCallback(async () => {
    if (!providersOrder?.length) return;
    setState(s => ({ ...s, loading: true, error: null }));

    let lastErr = null;
    for (const id of providersOrder) {
      try {
        const fn = FX_PROVIDER_MAP[id];
        const entry = await fn(base);
        if (!entry?.rates || Object.keys(entry.rates).length === 0) throw new Error(`${id} empty`);
        writeFxCache(entry);
        setState({ ...entry, loading: false, error: null });
        return;
      } catch (e) {
        lastErr = e;
        // on essaie le suivant
      }
    }
    setState(s => ({ ...s, loading: false, error: lastErr || new Error("All FX providers failed") }));
  }, [base, providersOrder]);

  // SWR: si stale -> rafraîchir en arrière-plan
  useEffect(() => {
    if (isStale) { doFetch(); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isStale, doFetch]);

  // Écoute refresh global
  useEffect(() => {
    const onFxRefresh = () => doFetch();
    window.addEventListener("functory:fx:refresh", onFxRefresh);
    return () => window.removeEventListener("functory:fx:refresh", onFxRefresh);
  }, [doFetch]);

  // Re-fetch si la liste d’order providers change (ex: settings modifiés)
  const providersKey = providersOrder.join(",");
  useEffect(() => {
    // si pas stale mais providers changés, on peut laisser tel quel;
    // si stale, doFetch s’occupera au prochain render; on force un léger debounce ici :
    if (isStale) doFetch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [providersKey]);

  // convert: amount FROM -> TO (en passant par base)
  const convert = useCallback((amount, fromCode, toCode) => {
    const from = upper(fromCode);
    const to = upper(toCode);
    if (!Number.isFinite(amount)) return NaN;
    if (from === to) return amount;
    if (!state?.rates) return NaN;
    // rates: 1 base -> X target
    if (from === base) {
      const r = state.rates[to];            // base -> to
      return Number.isFinite(r) ? amount * r : NaN;
    }
    if (to === base) {
      const r = state.rates[from];          // base -> from
      return Number.isFinite(r) ? amount / r : NaN;
    }
    const rFrom = state.rates[from];
    const rTo = state.rates[to];
    if (!Number.isFinite(rFrom) || !Number.isFinite(rTo)) return NaN;
    // amount * (to/base) / (from/base) = amount * rTo / rFrom
    return amount * (rTo / rFrom);
  }, [state?.rates, base]);

  // format selon la langue UI
  const format = useCallback((amount, code) => {
    const lang = String(settings["ui.language"] || "en").trim();
    const C = upper(code);
    const a = Number(amount);
    const abs = Math.abs(a);

    // Décimales dynamiques: min 2, sinon jusqu'à la 1ère décimale significative
    const decimals = (() => {
        if (!isFinite(abs) || abs === 0) return 2;   // 0 -> 0.00
        if (abs >= 1) return 2;                      // ex: 1.2276 -> 1.23 ; 1.00001 -> 1.00
        // (0,1): position du 1er chiffre non nul après la virgule = -exponent
        const [, eStr] = abs.toExponential().split("e");   // ex: 0.000897 -> "8.97e-4"
        const e = parseInt(eStr, 10) || 0;                 // -> -4
        const pos = Math.max(1, -e);                       // -> 4
        return Math.max(2, pos);                           // min 2, sinon jusqu'au 1er significatif
    })();
    const minFD = decimals;
    const maxFD = decimals;

    // Style d'affichage des symboles (settings)
    const stylePref = String(settings["pricing.currency_symbol_style"] || "symbol");
    const currencyDisplay =
        stylePref === "code" ? "code" : stylePref === "narrow" ? "narrowSymbol" : "symbol";

    try {
        // Cas EUR spécifique (rendu FR avec espace insécable) sauf si "code"
        if (C === "EUR" && currencyDisplay !== "code") {
        const num = new Intl.NumberFormat(lang, {
            minimumFractionDigits: minFD,
            maximumFractionDigits: maxFD,
        }).format(a);
        return `${num}\u00A0€`;
        }
        // Rendu générique via Intl / CLDR
        return new Intl.NumberFormat(lang, {
        style: "currency",
        currency: C,
        currencyDisplay,
        currencySign: "standard",
        minimumFractionDigits: minFD,
        maximumFractionDigits: maxFD,
        }).format(a);
    } catch {
        // Fallback sans Intl : on approxime selon le style demandé
        if (stylePref === "code") {
        return `${C}\u00A0${a.toFixed(maxFD)}`;
        }
        if (stylePref === "narrow") {
        // Formes compactes volontairement ambiguës (pratique si une seule devise à l'écran)
        const NARROW = {
            USD: "$", EUR: "€", GBP: "£", JPY: "¥", CNY: "¥", CNH: "¥",
            AUD: "$", CAD: "$", NZD: "$", MXN: "$",
            HKD: "$", SGD: "$",
            CHF: "Fr", KRW: "₩", INR: "₹", BRL: "R$", ZAR: "R",
        };
        const s = NARROW[C] || C;
        const sep = s.length === 1 ? "" : " ";
        return `${s}${sep}${a.toFixed(maxFD)}`;
        }
        // style "symbol" (désambiguïsé)
        if (C === "EUR") return `${a.toFixed(maxFD)}\u00A0€`;
        const SYM = {
        USD: "$", GBP: "£",
        JPY: "¥", CNY: "CN¥", CNH: "CNH¥",
        AUD: "A$", CAD: "CA$", NZD: "NZ$",
        CHF: "CHF", HKD: "HK$", SGD: "S$",
        KRW: "₩", INR: "₹", BRL: "R$", ZAR: "R", MXN: "MX$",
        };
        const sym = SYM[C] || `${C} `;
        return `${sym}${a.toFixed(maxFD)}`;
    }
    }, [settings]);

  // expose
  return {
    base,
    rates: state.rates,
    provider: state.provider,
    updatedAt: state.updated_at,
    loading: !!state.loading,
    error: state.error,
    refresh: doFetch,
    convert,
    format,
  };
}

/* ========================= HELPERS ============================================ */

/** Format date/heure selon les préférences utilisateur. */
export function fmtDateUser(isoOrDate, opts = {}) {
  const { settings } = useSettings();
  const tz = settings["ui.timezone"] || "UTC";
  const hour12 = String(settings["ui.time_display"] || "24h") === "12h";
  const fmt = settings["ui.date_format"] || "YYYY-MM-DD";
  const d = isoOrDate instanceof Date ? isoOrDate : new Date(isoOrDate || Date.now());

  const ymd = new Intl.DateTimeFormat("en-CA", {
    timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit",
  }).format(d); // "YYYY-MM-DD"

  const [Y, M, D] = ymd.split("-");
  let dateStr = ymd;
  if (fmt === "DD/MM/YYYY") dateStr = `${D}/${M}/${Y}`;
  else if (fmt === "MM/DD/YYYY") dateStr = `${M}/${D}/${Y}`;
  else dateStr = `${Y}-${M}-${D}`;

  if (opts.withTime) {
    const timeStr = new Intl.DateTimeFormat("en-US", {
      timeZone: tz, hour: "2-digit", minute: "2-digit", hour12,
    }).format(d);
    return `${dateStr} ${timeStr}`;
  }
  return dateStr;
}

/** Affichage prix selon la préférence.
 *  - Si display === "usd/eur" mais qu’on n’a pas cette devise, on essaie de convertir
 *    à partir de l’autre devise disponible (ex: on a USD → afficher EUR via FX).
 *  - Les tokens restent des tokens (pas de conversion token→fiat ici).
 */
export function usePriceDisplay() {
  const { settings } = useSettings();
  const displayRaw = String(settings["pricing.display_currency"] || "tokens").trim();
  const display = /^(tokens)$/i.test(displayRaw) ? "tokens" : upper(displayRaw);
  // normalise: "usd"/"USD" -> "USD", sinon "tokens"
  const fx = useFx(); // conversion on-demand & cachée
  const tokenBase = upper(settings["pricing.token_price_base"] || "USD");
  const tokenPrice = Number(settings["pricing.token_price_amount"] ?? 0.001); // fiat per token in tokenBase

  /** Montant (numérique) des tokens dans la devise d'affichage (si != tokens). */
  const tokensAmountInDisplay = (tokens) => {
    const t = Number(tokens);
    if (!Number.isFinite(t) || t <= 0) return NaN;
    if (display === "tokens") return t; // cohérence
    const amtInBase = t * tokenPrice;  // ex: USD
    const v = fx.convert(amtInBase, tokenBase, display);
    return Number.isFinite(v) ? v : NaN;
  };

  /** Texte formaté des tokens dans la devise d'affichage (ou "◆ N" si tokens). */
  const tokensText = (tokens) => {
    if (display === "tokens") return `◆ ${fmtInt(tokens)}`;
    const v = tokensAmountInDisplay(tokens);
    if (Number.isFinite(v)) return fx.format(v, display);
    // fallback si pas de rate: rester en tokens
    return `◆ ${fmtInt(tokens)}`;
  };

  const asText = (tokens, priced = {}) => {
    // priced peut contenir: { usd, eur } OU { amount, currency }
    const { usd = null, eur = null, amount = null, currency = null } = priced;

    if (display === "USD") {
      if (usd != null) return `$${Number(usd).toFixed(2)}`;
      if (eur != null) {
        const v = fx.convert(Number(eur), "EUR", "USD");
        if (Number.isFinite(v)) return `$${v.toFixed(2)}`;
      }
      if (amount != null && currency) {
        const v = fx.convert(Number(amount), currency, "USD");
        if (Number.isFinite(v)) return `$${v.toFixed(2)}`;
      }
      // sinon: convertir via règle token→USD si possible
      const vTok = tokensAmountInDisplay(tokens);
      if (Number.isFinite(vTok)) return `$${vTok.toFixed(2)}`;
      return `◆ ${fmtInt(tokens)}`;
    }

    if (display !== "tokens") {
      // Affichage générique: toute devise ISO
      if (amount != null && currency) {
        const v = fx.convert(Number(amount), currency, display);
        if (Number.isFinite(v)) return fx.format(v, display);
      }
      if (usd != null) {
        const v = fx.convert(Number(usd), "USD", display);
        if (Number.isFinite(v)) return fx.format(v, display);
      }
      if (eur != null) {
        const v = fx.convert(Number(eur), "EUR", display);
        if (Number.isFinite(v)) return fx.format(v, display);
      }
      const vTok = tokensAmountInDisplay(tokens);
      if (Number.isFinite(vTok)) return fx.format(vTok, display);
      return `◆ ${fmtInt(tokens)}`;
    }

    // tokens
    return `◆ ${fmtInt(tokens)}`;
  };

  return {
    display,         // "tokens" ou code ISO (ex: "EUR")
    asText,          // affiche un prix (obj priced) avec fallback tokens→devise
    tokensText,      // affiche directement tokens dans la devise choisie (ou "◆ N")
    tokensAmountInDisplay, // renvoie juste le nombre (utile pour additionner)
    tokenBase,
    tokenPrice,
  };
}

/** Helper de garde avant run (popup si coût estimé dépasse le seuil). */
export function useRunConfirm() {
  const { settings } = useSettings();
  const threshold = Number(settings["runs.confirm_over_tokens"] ?? 500);
  return useCallback((estimatedTokens) => Number(estimatedTokens) > threshold, [threshold]);
}

/** Helper pour récupérer le timeout par défaut des runs. */
export function useRunDefaults() {
  const { settings } = useSettings();
  return { defaultTimeoutSec: Number(settings["runs.default_timeout_sec"] ?? 600) };
}

/* ========================= THEME MANAGEMENT ================================== */

/**
 * Hook pour gérer le thème (dark/light).
 * - Applique automatiquement data-theme sur <html>
 * - Basé sur le setting boolean ui.dark_mode
 * - Retourne: { isDark, resolvedTheme }
 */
export function useTheme() {
  const { settings } = useSettings();
  // ui.dark_mode est un boolean : true = dark, false = light
  const isDarkMode = settings["ui.dark_mode"] !== false; // default to true (dark)

  const resolvedTheme = isDarkMode ? "dark" : "light";

  // Appliquer le thème au document
  useEffect(() => {
    if (typeof document === "undefined") return;

    const root = document.documentElement;

    if (isDarkMode) {
      root.setAttribute("data-theme", "dark");
      root.classList.add("dark");
    } else {
      root.removeAttribute("data-theme");
      root.classList.remove("dark");
    }

    // Mettre à jour la couleur du meta theme-color pour mobile
    const metaThemeColor = document.querySelector('meta[name="theme-color"]');
    if (metaThemeColor) {
      metaThemeColor.setAttribute("content", isDarkMode ? "#0b1220" : "#f8fafc");
    }
  }, [isDarkMode]);

  return {
    isDark: isDarkMode,
    resolvedTheme,                 // "light" | "dark"
  };
}

/**
 * Composant wrapper qui initialise le thème.
 * À utiliser dans App.jsx pour s'assurer que le thème est appliqué.
 */
export function ThemeInitializer({ children }) {
  useTheme(); // Just initialize the theme effect
  return children;
}
