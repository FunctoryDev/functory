// src/pages/WaitlistPage.jsx
import React, { useEffect, useMemo, useState, useRef } from "react";
import { Link } from "react-router-dom";
import Logo from "../assets/logo.png";
import { trackEvent } from "@/lib/analytics";

import ShinyButton from "../components/fancy-atoms/ShinyButton";

const isDev = !!import.meta?.env?.DEV;
const API_BASE = (import.meta?.env?.VITE_API_BASE ?? (isDev ? "http://localhost:8000" : "/api")).trim();
console.log("VITE_API_BASE", import.meta.env.VITE_API_BASE);
console.log("API_BASE", API_BASE)
const DBG = true;
const dbg = (...args) => { if (DBG) console.log("[WL]", ...args); };
const backendURL = (path) => {
  const p = path.startsWith("/") ? path : `/${path}`;
  if (!API_BASE || API_BASE === "/") return p;
  try { return new URL(p, API_BASE).toString(); } catch { return `${API_BASE.replace(/\/+$/,"")}${p}`; }
};

async function api(path, { method="GET", json, headers } = {}) {
  const res = await fetch(backendURL(path), {
    method,
    headers: { "Content-Type": "application/json", ...(headers || {}) },
    body: json ? JSON.stringify(json) : undefined,
    credentials: "include",
  });
  const txt = await res.text();
  const data = (() => { try { return txt ? JSON.parse(txt) : null; } catch { return txt; } })();
  if (!res.ok) {
    const msg = (data && (data.detail || data.error || JSON.stringify(data))) || `HTTP ${res.status}`;
    const e = new Error(msg); e.status = res.status; e.data = data; throw e;
  }
  return data;
}

// lire un cookie (pour wl_r)
const readCookie = (name) => {
  try {
    return document.cookie
      .split(";")
      .map(s => s.trim())
      .filter(Boolean)
      .reduce((acc, kv) => {
        const i = kv.indexOf("="); if (i < 0) return acc;
        const k = decodeURIComponent(kv.slice(0,i));
        const v = decodeURIComponent(kv.slice(i+1));
        acc[k] = v; return acc;
      }, {})[name] || "";
  } catch { return ""; }
};

// --- helper: démarre le flux OIDC (Auth0) avec un login_hint basé sur l'email ---
function startOidcForEmail(email, forceLogin = false) {
  const redir = `${window.location.origin}/auth/callback`;
  const extra = forceLogin ? "&prompt=login&max_age=0" : "";
  const hint  = email ? `&login_hint=${encodeURIComponent(email)}` : "";
  const url = backendURL(`/auth/oidc/start?redirect=${encodeURIComponent(redir)}${extra}${hint}`);
  window.location.href = url;
}

function shinyMouseMove(e) {
  const el = e.currentTarget;
  if (!el) return;
  const r = el.getBoundingClientRect();
  el.style.setProperty("--x", `${e.clientX - r.left}px`);
  el.style.setProperty("--y", `${e.clientY - r.top}px`);
}

const saveLS = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
const readLS = (k, d=null) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } };

// ---------- UI helpers ----------
const cx = (...c) => c.filter(Boolean).join(" ");
const Input = ({ id, className, ...props }) => (
  <input
    id={id}
    className={cx(
      "w-full h-11 rounded-xl border border-slate-300 px-3 text-sm",
      "placeholder:text-slate-400",
      "focus:outline-none focus:ring-4 focus:ring-indigo-100 focus:border-indigo-500",
      "transition",
      className
    )}
    {...props}
  />
);
const Button = ({ children, className, loading, ...props }) => (
  <button
    className={cx(
      "inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl text-sm font-semibold",
      "bg-slate-900 text-white hover:bg-slate-800 shadow-sm",
      "focus:outline-none focus:ring-4 focus:ring-slate-200",
      "disabled:opacity-50 disabled:pointer-events-none",
      "transition-all duration-200",
      className
    )}
    {...props}
  >
    {loading ? <Spinner /> : null}
    <span>{loading ? "Working…" : children}</span>
  </button>
);
const ButtonGhost = ({ children, className, ...props }) => (
  <button
    className={cx(
      "inline-flex h-9 items-center justify-center rounded-lg px-3 text-sm font-medium",
      "border border-slate-300 bg-white hover:bg-slate-50",
      "focus:outline-none focus:ring-4 focus:ring-indigo-100",
      className
    )}
    {...props}
  >
    {children}
  </button>
);
const Badge = ({ children }) => (
  <span className="inline-flex items-center rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-600">
    {children}
  </span>
);
const Card = ({ children, className }) => (
  <div className={cx(
    "rounded-2xl border border-slate-200 bg-white/80 shadow-sm backdrop-blur supports-[backdrop-filter]:bg-white/70",
    className
  )}>
    {children}
  </div>
);
const Section = ({ title, children, className }) => (
  <div className={cx("p-5 md:p-6", className)}>
    {title ? <div className="mb-2 text-sm font-semibold text-slate-900">{title}</div> : null}
    {children}
  </div>
);
function Spinner({ className = "w-4 h-4" }) {
  return (
    <svg className={cx("animate-spin", className)} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 0 1 8-8v4A4 4 0 0 0 8 12H4z"/>
    </svg>
  );
}

/**
 * ShinyWaitlistButton
 * - Bordure dégradée animée (infini, très douce)
 * - Glow radial qui suit la souris
 * - Balayage "shine" au hover
 * - Lift + légère ombre
 * - Respecte prefers-reduced-motion
 */
function ShinyWaitlistButton({ children, loading, className, ...props }) {
  const ref = useRef(null);

  const updatePos = (e) => {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const x = e.clientX - r.left;
    const y = e.clientY - r.top;
    el.style.setProperty("--x", `${x}px`);
    el.style.setProperty("--y", `${y}px`);
  };

  return (
    <button
      ref={ref}
      onMouseMove={updatePos}
      className={cx(
        "group relative inline-flex h-11 w-full select-none items-center justify-center overflow-hidden rounded-xl px-4",
        "cursor-pointer disabled:cursor-not-allowed",
        "text-sm font-semibold text-white focus:outline-none focus:ring-4 focus:ring-slate-200",
        "disabled:opacity-60 disabled:pointer-events-none",
        // micro-interactions
        "transition-all duration-300 ease-out will-change-transform",
        "hover:-translate-y-0.5 active:translate-y-0",
        "shadow-sm hover:shadow-md",
        className
      )}
      {...props}
    >
      {/* Bordure blanche (fixe) */}
      <span
        className={cx("absolute inset-0 rounded-xl p-[2px]", "bg-white")}
        aria-hidden="true"
      />
      {/* Fond */}
      <span className="absolute inset-[2px] rounded-[10px] bg-slate-900" aria-hidden="true" />

      {/* Glow radial qui suit la souris (affiché au hover) */}
      <span
        className="pointer-events-none absolute inset-0 rounded-xl opacity-0 transition-opacity duration-300 ease-out group-hover:opacity-100"
        style={{
          background:
            "radial-gradient(600px circle at var(--x,50%) var(--y,50%), rgba(148,163,184,0.35), transparent 40%)",
        }}
        aria-hidden="true"
      />

      {/* Balayage "shine" */}
      <span
        className="pointer-events-none absolute inset-0 -translate-x-full rounded-xl bg-gradient-to-r from-transparent via-slate-300/30 to-transparent opacity-0 transition-all duration-700 ease-out group-hover:translate-x-full group-hover:opacity-100"
        aria-hidden="true"
      />

      {/* Contenu */}
      <span className="relative z-10 inline-flex items-center gap-2">
        {loading ? <Spinner /> : null}
        <span>{loading ? "Working…" : children}</span>
      </span>

      {/* Styles clé (keyframes + reduced motion) */}
      <style>{`
        @media (prefers-reduced-motion: no-preference) {
          @keyframes bgmove {
            0%   { background-position: 0% 50%; }
            50%  { background-position: 100% 50%; }
            100% { background-position: 0% 50%; }
          }
        }
      `}</style>
    </button>
  );
}

export default function WaitlistPage() {
  const [email, setEmail] = useState(readLS("wl_email",""));
  const [wl, setWl] = useState(readLS("wl_token",""));
  const [refCode, setRefCode] = useState(readLS("wl_ref_code",""));
  const [step, setStep] = useState("form"); // form | check | question | dashboard
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [me, setMe] = useState(null);
  const [devChoice, setDevChoice] = useState(null);
  const [around, setAround] = useState([]);
  const [copied, setCopied] = useState(false);
  const didAutoLogin = useRef(false);

  // 1) Capture ?r=... (referral) and #wl=... after confirmation
  useEffect(() => {
    try {
      const url = new URL(window.location.href);
      const rQ = url.searchParams.get("r");
      // on parse UNE SEULE FOIS le hash et on le réutilise
      const hashParams = new URLSearchParams((window.location.hash || "").replace(/^#/,""));
      const rH = hashParams.get("r");
      const r = rQ || rH || "";
      if (r) {
        saveLS("wl_referral_seen", r);
        // pose le cookie si absent (utile si l’index.html n’a pas capté)
        if (!readCookie("wl_r")) {
          document.cookie = "wl_r=" + encodeURIComponent(r) + "; Max-Age=2592000; Path=/; SameSite=Lax";
        }
      }
      dbg("mount: URL r=", rQ, "hash r=", rH, "→ saved LS/cookie if present");
      const wlTok = hashParams.get("wl");
      const rc = hashParams.get("ref");
      dbg("mount: hash wl=", wlTok, "ref=", rc);
      if (wlTok) { setWl(wlTok); saveLS("wl_token", wlTok); }
      if (rc)    { setRefCode(rc); saveLS("wl_ref_code", rc); }
      if (wlTok || rc) {
        const clean = url.pathname + url.search; history.replaceState(null, "", clean);
        dbg("mount: cleaned URL to", clean);
      }
    } catch {}
  }, []);

  // 2) If wl_token is present → fetch my state
  useEffect(() => {
    (async () => {
      if (!wl) return;
      dbg("me: fetching /waitlist/me for wl_token=", wl);
      try {
        const m = await api(`/waitlist/me?wl_token=${encodeURIComponent(wl)}`);
        dbg("me: response", m);
        setMe(m);
        if (!m.confirmed) {
          setStep("check");
        } else if (m.developer === null || m.developer === undefined) {
          setStep("question");
        } else {
          setStep("dashboard");
        }
        if (m.ref_code) { setRefCode(m.ref_code); saveLS("wl_ref_code", m.ref_code); }
      } catch (e) {
        dbg("me: error", e);
      if (e && e.status === 401) {
        try { localStorage.removeItem("wl_token"); } catch {}
        setWl("");
      }
        // invalid/expired wl_token — ignore silently
      }
    })();
  }, [wl]);

  // 3) Fenêtre relative (2 au-dessus, 2 en dessous) autour de moi
  useEffect(() => {
    (async () => {
      if (!wl || step !== "dashboard") return;
      try {
        const res = await api(`/waitlist/around?wl_token=${encodeURIComponent(wl)}&k=2`);
        setAround(res?.window || []);
      } catch {}
    })();
  }, [wl, step, me?.position]);

  const referralParam = useMemo(() => {
    try {
        const u = new URL(window.location.href);
        const nowUrl = u.searchParams.get("r");
        const fromLS = readLS("wl_referral_seen", "");
        const fromCookie = readCookie("wl_r") || "";
        const val = nowUrl || fromLS || fromCookie || "";
        dbg("referralParam useMemo:", { nowUrl, fromLS, fromCookie, val });
        return val;
    } catch {
        const fromLS2 = readLS("wl_referral_seen", "");
        const fromCookie2 = readCookie("wl_r") || "";
        const val2 = fromLS2 || fromCookie2 || "";
        dbg("referralParam useMemo (fallback):", { fromLS: fromLS2, fromCookie: fromCookie2, val: val2 });
        return val2;
    }
    }, []);

    // --- AUTO: si l'email local est "activé", redirige direct vers l'OIDC au chargement ---
  useEffect(() => {
    if (didAutoLogin.current) return;
    const mail = (readLS("wl_email","") || "").trim().toLowerCase();
    if (!mail) return;
    didAutoLogin.current = true;

    // Garde 0 : on vient de se déconnecter → ne rien faire
    if (sessionStorage.getItem("auth:justLoggedOut") === "1") return;
    // (optionnel) snooze temporel
    const snoozeUntil = Number(localStorage.getItem("wl:auto_snooze_until") || "0");
    if (Date.now() < snoozeUntil) return;

    // Garde 1 : on revient du callback → ne rien faire
    if (sessionStorage.getItem("auth:justLoggedIn") === "1") return;

    (async () => {
        try {
        // Garde 2 : déjà connecté côté API ? → ne rien faire
        try {
            const m = await api("/me");
            if (m && (m.id || m.email)) return;
        } catch {}

        const st = await api(`/waitlist/status?email=${encodeURIComponent(mail)}`);
        if (st?.allowed_login) {
            // (optionnel) pré-register pour capter le referral, puis OIDC
            const seenRef = referralParam || readLS("wl_referral_seen","") || readCookie("wl_r") || "";
            const headers = seenRef ? { "X-Referral": seenRef } : undefined;
            const body = { email: mail, ...(seenRef ? { ref: seenRef } : {}) };
            try { await api("/waitlist/register", { method: "POST", json: body, headers }); } catch(e){ dbg("auto pre-register (non fatal)", e); }
            startOidcForEmail(mail);
        }
        } catch (e) {
        dbg("auto-oidc status check failed", e);
        }
    })();

    // volontairement pas dépendant de `email` pour ne pas rerun à chaque saisie
    }, [referralParam]);
  const shareURL = useMemo(() => {
    const base = window.location.origin;
    const code = refCode || (me && me.ref_code) || "";
    return code ? `${base}/?r=${code}` : base;
  }, [refCode, me]);

  async function onSubmitEmail(e) {
    e.preventDefault();
    setError(""); setLoading(true);
    trackEvent("waitlist_submit_start");
    try {
      const normalized = String(email || "").trim().toLowerCase();
      dbg("submit: email=", normalized);

      // 0) Surcouche: si l'email est activé (ou whiteliste) → redirige vers Auth0
      try {
        const st = await api(`/waitlist/status?email=${encodeURIComponent(normalized)}`);
        if (st?.allowed_login || normalized === "aubourgadrien@gmail.com") {
          const seenRef0 = referralParam || readLS("wl_referral_seen", "") || readCookie("wl_r") || "";
          const headers0 = seenRef0 ? { "X-Referral": seenRef0 } : undefined;
          const body0 = { email: normalized, ...(seenRef0 ? { ref: seenRef0 } : {}) };
          dbg("submit: allowed_login → pre-register", { body0, headers0 });
          try { await api("/waitlist/register", { method: "POST", json: body0, headers: headers0 }); } catch (e) { dbg("pre-register error (non fatal)", e); }
          startOidcForEmail(normalized, true);
          return;
        }
      } catch (_) {
        // en cas d'erreur /waitlist/status: on ignore et on continue le flow waitlist normal
      }

      // 1) Flow waitlist "de base"
      const body = { email: normalized };
      const seenRef = referralParam || readLS("wl_referral_seen", "") || readCookie("wl_r") || "";
      if (seenRef) body.ref = seenRef;
      const headers = seenRef ? { "X-Referral": seenRef } : undefined;
      dbg("submit: /waitlist/register body+headers", body, headers);
      const res = await api("/waitlist/register", { method: "POST", json: body, headers });
      dbg("submit: /waitlist/register response", res);
        saveLS("wl_email", normalized);
        if (res?.ref_code) { setRefCode(res.ref_code); saveLS("wl_ref_code", res.ref_code); }
        // Cas 1: le backend demande un OIDC direct (activated/whitelisted)
        if (res?.redirect_auth_url) {
          dbg("submit: redirect_auth_url ->", res.redirect_auth_url);
          let u;
          try {
            u = new URL(res.redirect_auth_url, window.location.origin);
          } catch {
            // fallback simple si URL absolue déjà valide
            window.location.href = res.redirect_auth_url;
            return;
          }
          // 👉 impose la page de login (évite SSO silencieux)
          u.searchParams.set("prompt", "login");
          u.searchParams.set("max_age", "0");
          if (normalized) u.searchParams.set("login_hint", normalized);
          window.location.href = u.toString();
          return;
        }
        // Cas 2: email déjà confirmé → on a une URL de ranking (#wl=...&ref=...)
        if (res?.redirect_ranking_url) {
            dbg("submit: redirect_ranking_url ->", res.redirect_ranking_url);
            window.location.href = res.redirect_ranking_url;
            return;
        }
        // Cas 3: confirmé mais profil incomplet → poser la question "dev ?"
        if (res?.status === "confirmed_needs_profile" && res?.wl_token) {
            saveLS("wl_token", res.wl_token);
            setWl(res.wl_token);
            setStep("question");
            dbg("submit: status=confirmed_needs_profile wl=", res.wl_token);
            return;
        }
        // Cas 4: confirmé et profil complet → aller direct au dashboard
        if (res?.status === "confirmed_profile_complete") {
            setStep("dashboard");
            dbg("submit: status=confirmed_profile_complete");
            return;
        }
        // Cas 5: flux normal → demander de vérifier l'email
        trackEvent("waitlist_join", { has_referral: !!seenRef });
        setStep("check");
    } catch (err) {
      trackEvent("waitlist_error", { error: err.message });
      setError(err.message || "Error");
      dbg("submit: error", err);
    } finally { setLoading(false); }
  }

  async function onSetDev(e) {
    e?.preventDefault();
    setError(""); setLoading(true);
    try {
      const res = await api("/waitlist/profile", { method: "POST", json: { wl_token: wl, developer: devChoice } });
      setMe((m) => ({ ...(m||{}), developer: res.developer, position: res.position, confirmed_referrals: res.confirmed_referrals }));
      setStep("dashboard");
    } catch (err) {
      setError(err.message || "Error");
    } finally { setLoading(false); }
  }

  function copyShare() {
    trackEvent("referral_link_copy");
    navigator.clipboard.writeText(shareURL).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    }).catch(()=>{});
  }

  return (
    <main className="min-h-screen bg-gradient-to-b from-slate-50 to-white text-slate-900 antialiased">
      <div className="mx-auto w-full max-w-lg px-6 py-10">
        <Card>
          <div className="border-b border-slate-200 px-6 pt-6 pb-5">
            <div className="text-center space-y-2">
              {/* Brand — identical to App.jsx Header */}
              <div
                to="/"
                className="inline-flex items-center gap-3 whitespace-nowrap text-[1.6875rem] leading-none font-bold tracking-tight text-slate-800"
              >
                <img
                  src={Logo}
                  alt="functory logo"
                  width={36}
                  height={36}
                  className="h-9 w-9 inline-block align-middle object-contain rounded-md"
                  fetchPriority="high"
                  decoding="async"
                />
                functory
              </div>

              {/* Sous-titre plus petit */}
                {/*
              <div className="text-base font-semibold text-slate-800">
                Paste your code. We host it private. You earn when it runs.
              </div>

               */}

              <div className="text-base font-semibold text-slate-800">
                Ship your logic. Not your secrets. Get paid every time it runs.
              </div>

              {/* Tagline encore plus petite */}
              <p className="text-[11px] text-slate-500">
                API-ready. AI-agent friendly. Human-simple.
              </p>
            </div>
          </div>

          <div className="px-6 py-5">
            {error ? (
              <div
                role="alert"
                aria-live="polite"
                className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800"
              >
                {error}
              </div>
            ) : null}

            {step === "form" && (
              <form onSubmit={onSubmitEmail} className="space-y-4">
                <div>
                  <label htmlFor="email" className="mb-1 block text-sm font-medium">Your email</label>
                  <Input
                    id="email"
                    type="email"
                    required
                    autoFocus
                    placeholder="you@example.com"
                    value={email}
                    onChange={(e)=>setEmail(e.target.value)}
                    aria-describedby="email-help"
                  />
                  <p id="email-help" className="mt-2 text-xs text-slate-500">
                    We’ll send a confirmation email (double opt-in, because we dislike spam).
                  </p>
                </div>

                {/* CTA avec anim hover ultra fluide */}
                <div className="flex justify-center">
                  <ShinyButton type="submit" loading={loading} size="big" radius="" aria-live="polite" aria-busy={loading}>
                    Join the waitlist
                  </ShinyButton>
                </div>


                {referralParam && (
                  <div className="mt-2">
                    <Badge>Referral code spotted: <b className="ml-1">{referralParam}</b></Badge>
                  </div>
                )}
              </form>
            )}

            {step === "check" && (
              <div className="space-y-3">
                <div className="text-lg font-semibold">Check your inbox ✉️</div>
                <p className="text-sm text-slate-600">
                  We sent a confirmation link to <b>{email || me?.email}</b>. Click it and we’ll count you in right away.
                </p>
                <p className="text-xs text-slate-500">
                  Can’t find it? Search “Functory” or peek at your spam folder. After you click the link, you’ll return here.
                </p>
              </div>
            )}

            {step === "question" && (
              <form onSubmit={onSetDev} className="space-y-4">
                <div>
                  <div className="text-lg font-semibold">Are you a developer?</div>
                  <div className="mb-2 text-xs text-slate-500">Helps us tailor early access. One click.</div>
                  <div role="radiogroup" className="grid grid-cols-2 gap-3">
                    <label
                      className={cx(
                        "flex items-center justify-center gap-2 rounded-xl border px-3 py-2 cursor-pointer",
                        devChoice === true ? "border-indigo-400 bg-indigo-50" : "border-slate-300 hover:bg-slate-50"
                      )}
                    >
                      <input
                        type="radio"
                        name="dev"
                        className="sr-only"
                        checked={devChoice === true}
                        onChange={()=>setDevChoice(true)}
                      />
                      <span className="text-sm">Yes</span>
                    </label>
                    <label
                      className={cx(
                        "flex items-center justify-center gap-2 rounded-xl border px-3 py-2 cursor-pointer",
                        devChoice === false ? "border-indigo-400 bg-indigo-50" : "border-slate-300 hover:bg-slate-50"
                      )}
                    >
                      <input
                        type="radio"
                        name="dev"
                        className="sr-only"
                        checked={devChoice === false}
                        onChange={()=>setDevChoice(false)}
                      />
                      <span className="text-sm">Nope</span>
                    </label>
                  </div>
                </div>

                <Button type="submit" disabled={devChoice===null} loading={loading}>
                  Continue
                </Button>
              </form>
            )}

            {step === "dashboard" && (
              <div className="space-y-6">
                <div>
                  <div className="text-lg font-semibold">Welcome to the waitlist 🎉</div>
                  <p className="mt-1 text-xs text-slate-600">Share your link to move up faster.</p>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <Stat label="Position" value={me?.position > 0 ? `#${me.position}` : "Pending…"} />
                  <Stat label="Confirmed referrals" value={me?.confirmed_referrals ?? 0} />
                </div>

                <Card className="border-slate-200">
                  <Section title="Your personal invite link">
                    <div className="flex items-center gap-2">
                      <Input readOnly value={shareURL} className="flex-1" />
                      <ButtonGhost onClick={copyShare}>
                        {copied ? "Copied ✓" : "Copy"}
                      </ButtonGhost>
                    </div>
                    <p className="mt-2 text-xs text-slate-500">
                      Every confirmed friend bumps you up the list. Be the friend who shares cool stuff.
                    </p>
                  </Section>
                </Card>

                {around?.length > 0 && (
                  <Card>
                    <Section title="People near your spot" className="pb-4">
                      <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200">
                        {around.map((r) => (
                          <li
                            key={r.pos}
                            className={cx(
                              "grid grid-cols-3 items-center px-4 py-2 text-sm",
                              r.is_me
                                ? "bg-indigo-50/60 border-l-4 border-indigo-300 font-semibold"
                                : ""
                            )}
                          >
                            <span className="tabular-nums text-slate-500">#{r.pos}</span>
                            <span className={cx("justify-self-center", r.is_me ? "text-slate-900" : "text-slate-700")}>
                              {r.who}
                            </span>
                            <span className="tabular-nums justify-self-end text-slate-500">{r.count}</span>
                          </li>
                        ))}
                      </ul>
                    </Section>
                  </Card>
                )}

                <p className="text-center text-xs text-slate-500">
                  Pro tip: invite <b>friends</b> to skyrocket the waitlist. (They’ll thank you later.)
                </p>
              </div>
            )}
          </div>
        </Card>
      </div>
    </main>
  );
}

function Stat({ label, value }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-center shadow-sm">
      <div className="text-xs font-medium text-slate-500">{label}</div>
      <div className="mt-1 text-xl font-bold tracking-tight">{String(value)}</div>
    </div>
  );
}
