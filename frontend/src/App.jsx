// src/App.jsx
// Version 3.0 — Router + Providers + Shared UI/Utils (pages chargées en lazy)

import React, {
  useEffect,
  useMemo,
  useState,
  createContext,
  useContext,
  useCallback,
  useRef,
  Suspense,
} from "react";
import { createRoot } from "react-dom/client";
import { createPortal } from "react-dom";
import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  NavLink,
  useNavigate,
  useLocation,
  Navigate
} from "react-router-dom";

import SEOInspector from "./components/SEOInspector";

import {
  ToastProvider, useToast,
  AuthProvider, useAuth,
  useApi, apiFetch, useDebounce, useLocalStorage,
  IfAdmin, IfNotAdmin,
  Page, Button, Input, Select, SkeletonCard, CopyButton,
  cls, fmtDate, fmtInt, shortId, TERMINAL_STATUSES,
} from "@/app-ctx";

import Logo from "./assets/logo.png";

// --- NEW: sleek icons
import {
  Search as IconSearch,
  Edit3 as IconEditor,
  Users as IconCommunity,
  Code2 as IconDevelopers,
  BookOpen as IconResources,
  Lightbulb as IconIdea,
  FileCode2 as IconHowTo,
  BookText as IconDocs,
  BadgeDollarSign as IconPricing,
  History as IconChangelog,
  Info as IconAbout,
  Menu as IconMenu,
  X as IconClose,
  LogIn as IconLogIn,
  BookOpen as IconBookOpen,
  Route as IconRoadmap,
} from "lucide-react";

import Header from "./components/Header";
import Footer from "./components/Footer";


const PagePropsContext = createContext({});

export function usePageProps() {
  return useContext(PagePropsContext) || {};
}

import { SettingsProvider, usePriceDisplay, useSettings, useTheme, ThemeInitializer } from "@/settings";

import { API_BASE, isDev, backendURL } from "@/lib/config";

// --- ajout : mini composant de redirection vers le backend
function RedirectToBackend({ to }) {
  useEffect(() => {
    window.location.replace(backendURL(to));
  }, [to]);
  return null;
}

import { SEO, DEFAULT_SEO, computeRobotsFromPath, makeCanonical, jsonLdOrganization, jsonLdWebsite, isStagingHost } from "@/lib/seo";
import { trackPageView, trackEvent } from "@/lib/analytics";

import { ChangelogEntryPage } from "./pages/other/ChangelogPage";

import WaitlistPage from "./pages/WaitlistPage";
import Home from "./pages/Home";
import CatalogPage from "./pages/CatalogPage";
import FunctionDetailPage from "./pages/FunctionPageWrapper.jsx";
import PublishPage from "./pages/PublishPage";
import AccountPage from "./pages/AccountPage";
import RunsPage from "./pages/account/RunsPage";
import EditorPage from "./pages/EditorPage";
import PricingPage from "./pages/other/PricingPage";
import AboutPage from "./pages/other/AboutPage";
import ChangelogPage from "./pages/other/ChangelogPage";
import RoadmapPage from "./pages/other/RoadmapPage";
import TermsPage from "./pages/other/TermsPage";
import PrivacyPage from "./pages/other/PrivacyPage";
import ContactPage from "./pages/other/ContactPage";
import TransactionsPage from "./pages/account/TransactionsPage";
import ProfilePage from "./pages/ProfilePage";
import AdminPage from "./pages/AdminPage";
import AdminWaitlistPage from "./pages/other/admin/AdminWaitlistPage";
import SettingsPage from "./pages/account/SettingsPage.jsx";
import HowToFunctionPage from "./pages/other/HowToFunctionPage";
import SDKsPage from "./pages/other/SDKsPage";
import ApiReferencePage from "./pages/ApiReferencePage";
import MCPReferencePage from "./pages/MCPReferencePage";
import IdeasPage from "./pages/IdeasPage/index.jsx";
import ArticlesIndexPage from "./pages/articles/ArticlesIndexPage.jsx";
import ArticleDetailPage from "./pages/articles/ArticleDetailPage.jsx";
import MyFunctionsPage from "./pages/MyFunctionsPage.jsx";
import MyFavoritesPage from "./pages/MyFavoritesPage.jsx";
import FunctionAnalyticsPage from "./pages/FunctionAnalyticsPage.jsx";
import MyFilesPage from "./pages/MyFilesPage.jsx";
import SharedFilePage from "./pages/SharedFilePage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";

// SaaS pages
import MySaasPage from "./pages/saas/MySaasPage.jsx";
import CreateSaasPage from "./pages/saas/CreateSaasPage.jsx";

// AI Usage page (dev/beta only)
import MyAIUsagePage from "./pages/MyAIUsagePage.jsx";



import SchemaRunner from "./components/SchemaRunner";
import UsernamePromptModal from "./components/UsernamePromptModal";
import GlobalFeedbackWidget from "./components/GlobalFeedbackWidget";
import SignupBonusModal from "./components/SignupBonusModal";
import DevQuestionModal from "./components/DevQuestionModal";


// ===== Debug helpers (admin-only by défaut) =====
const DEBUG_KEY = "debug_api";             // toggle manuel localStorage.debug_api = "1"
const DEBUG_ADMIN_KEY = "debug_api_admin"; // auto-toggle si me.is_admin === true
function shouldDebug() {
  try {
    return (
      localStorage.getItem(DEBUG_KEY) === "1" ||
      localStorage.getItem(DEBUG_ADMIN_KEY) === "1"
    );
  } catch { return false; }
}








// =========================== GENERIC UI ===================================


// --- Ultra-light spinner (SVG, aucune dépendance, tourne très vite)
function Spinner({ size = 22, stroke = 3, speed = 0.6, title = "Loading", className = "" }) {
  const r = (size - stroke) / 2;
  const cx = size / 2;
  const cy = size / 2;
  const arc = 2 * Math.PI * r * 0.75; // segment visible (75%)
  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      role="status"
      aria-live="polite"
      aria-label={title}
      className={className}
    >
      {/* piste pâle */}
      <circle cx={cx} cy={cy} r={r} fill="none" stroke="currentColor" strokeOpacity="0.2" strokeWidth={stroke} />
      {/* arc animé */}
      <circle
        cx={cx}
        cy={cy}
        r={r}
        fill="none"
        stroke="currentColor"
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeDasharray={arc}
        strokeDashoffset={arc * 0.6}
      >
        <animateTransform
          attributeName="transform"
          type="rotate"
          from={`0 ${cx} ${cy}`}
          to={`360 ${cx} ${cy}`}
          dur={`${speed}s`}
          repeatCount="indefinite"
        />
      </circle>
    </svg>
  );
}

// --- Fallback pleine page/section pour Suspense ou chargements globaux
function PageSpinner({ label = "Loading…" }) {
  return (
    <div className="min-h-[40vh] flex items-center justify-center">
      <div className="flex items-center gap-3 text-slate-600">
        <Spinner />
        <span className="text-sm">{label}</span>
      </div>
    </div>
  );
}

// --- Optionnel: wrapper pour des éléments ponctuels (cartes, listes…)
function WithLoader({ loading, label = "Loading…", children }) {
  if (loading) return (
    <div className="flex items-center gap-2 text-slate-500 py-6">
      <Spinner size={18} stroke={3} speed={0.5} />
      <span className="text-xs">{label}</span>
    </div>
  );
  return children;
}



// ---- File helpers for schema fields
function isFileObjectDef(def) {
  const p = def?.properties || {};
  const hasTriplet =
    p.file_b64?.type === "string" &&
    p.filename?.type === "string" &&
    p.mimetype?.type === "string";
  return ((def?.type === "object") && hasTriplet) || def?.["x-ui"] === "file";
}
function isBase64StringDef(def) {
  return def?.type === "string" && (
    def?.contentEncoding === "base64" || def?.["x-ui"] === "file-b64"
  );
}
function getAcceptFromDef(def) {
  const enumTypes = def?.properties?.mimetype?.enum;
  if (Array.isArray(enumTypes) && enumTypes.length) return enumTypes.join(",");
  if (def?.contentMediaType) return def.contentMediaType;
  if (def?.["x-accept"]) return def["x-accept"];
  return undefined;
}
function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => {
      const res = String(r.result || "");
      resolve(res.includes(",") ? res.split(",", 2)[1] : res);
    };
    r.onerror = () => reject(r.error || new Error("readAsDataURL failed"));
    r.readAsDataURL(file);
  });
}

// ---- Auto form helpers
const TYPE_MAP = {
  str: "string", string: "string", text: "string", undefined: "string",
  int: "number", integer: "number", float: "number", number: "number",
  bool: "boolean", boolean: "boolean",
  dict: "object", object: "object", json: "object",
  list: "array", array: "array",
};

function inputsSchemaFromArgs(args = []) {
  const properties = {};
  const required = [];

  for (const a of args) {
    const name = a.name;
    const rawType = String(a.type || "").trim();
    const tLower = rawType.toLowerCase();

    // --- Cas spécial: FilePath => string + UI d'upload (PAS file-triplet)
    // (marqué pour SchemaRunner via format/x-ui "filepath")
    if (tLower === "filepath" || String(a["x-ui"] || "").toLowerCase() === "filepath") {
      const def = {
        type: "string",
        format: "filepath",
        "x-ui": "filepath",
        title: a.title || name,
        description: a.description,
        default: "", // important pour l'init
      };

      // Optionnel: filtrage MIME/extension si fourni (lu par SchemaRunner.getAcceptFromDef)
      const accept =
        a.accept || a.mimetype || a.mimetypes || a.contentMediaType || a["x-accept"];
      if (Array.isArray(accept) && accept.length) def["x-accept"] = accept.join(",");
      else if (typeof accept === "string" && accept) def["x-accept"] = accept;
      else if (a.contentMediaType) def.contentMediaType = a.contentMediaType;

      properties[name] = def;
      if (a.required !== false) required.push(name);
      continue;
    }

    // --- Types "normaux"
    const t = (TYPE_MAP && TYPE_MAP[tLower]) || "string";
    const def = { type: t, title: a.title || name };

    if (a.description) def.description = a.description;
    if (Array.isArray(a.enum)) def.enum = a.enum;

    if (a.default !== undefined) {
      def.default = a.default;
    } else {
      // Valeurs par défaut raisonnables
      if (t === "boolean") def.default = false;
      else if (t === "number" || t === "integer") def.default = 0;
      else if (t === "object") def.default = {};
      else if (t === "array") def.default = [];
      else def.default = "";
    }

    properties[name] = def;
    if (a.required !== false) required.push(name);
  }

  return { type: "object", properties, required };
}

// Small Python signature parser:
function parsePythonSignature(sig = "") {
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
      try {
        defParsed = JSON.parse(py);
      } catch {
        defParsed = py.replace(/^["']|["']$/g, "");
      }
    }
    args.push({ name, type: (type || "").toLowerCase(), default: defParsed, required });
  }
  return args;
}
// Extract "def main(...):"
function extractMainSignatureFromCode(code = "") {
  const m = code.match(/def\s+main\s*\(([\s\S]*?)\)\s*:/m);
  return m ? `def main(${m[1]}):` : null;
}
function normalizeSignature(sig) {
  if (!sig) return null;
  return sig.replace(/\s+/g, " ").trim();
}


const SIGNUP_BONUS_SEEN_PREFIX = "ui:signupBonusSeen:";

function getSignupBonusSeenKey(me) {
  if (!me) return null;
  const id = me.user_id || me.userId || me.id;
  if (!id) return null;
  return `${SIGNUP_BONUS_SEEN_PREFIX}${id}`;
}



// =========================== APP & ROUTER =================================
function App({ pageProps = {} }) {

  const location = useLocation();
  const hideChrome = /^\/waitlist(?:$|\/)/.test(location.pathname) || /^\/share\//.test(location.pathname); // true sur /waitlist et /share/:token

  // --- PATCH: Scroll to top on route change
  const mainRef = useRef(null);
  useEffect(() => {
    // On remonte le conteneur principal
    if (mainRef.current) mainRef.current.scrollTo(0, 0);
    // Par sécurité, on remonte aussi la window (utile sur mobile/certains layouts)
    window.scrollTo(0, 0);
  }, [location.pathname]);

  // --- Google Analytics: track page views on route changes
  useEffect(() => {
    const path = location.pathname + (location.search || "");
    trackPageView(path);
  }, [location.pathname, location.search]);

  // --- SEO Fallback global (toujours monté)
  // Utilisé comme filet de sécurité pour toutes les pages qui ne rendent PAS leur propre <SEO />.
  // Les pages individuelles peuvent surcharger en important <SEO /> et en le rendant plus bas dans l'arbre :
  // le dernier <SEO /> monté prend la priorité (titre, description, etc.).
  const w = typeof window !== "undefined" ? window : null;
  const origin = w ? w.location.origin : "https://functory.dev";
  const hostForSsr = w ? w.location.hostname : (typeof globalThis !== "undefined" ? (globalThis.__SSR_HOST__ || "") : "");
  const onStaging = isStagingHost(hostForSsr);
  const canonical = makeCanonical(origin, location.pathname, location.search);
  const seoKey = `${location.pathname || ""}${location.search || ""}`;
  const robots = onStaging ? "noindex,nofollow" : computeRobotsFromPath(location.pathname);

  // Valeurs de secours robustes si DEFAULT_SEO est (mal) configuré.
  const fallbackTitle =
    (DEFAULT_SEO && DEFAULT_SEO.title) ||
    "Functory — Run, Publish & Monetize compute";
  const fallbackDescription =
    (DEFAULT_SEO && DEFAULT_SEO.description) ||
    "Run, publish & monetize backend functions & compute. API-first, agent-ready.";

  // Utilisé pour preconnect backend dans les metas
  let backendOrigin;
  try {
    backendOrigin = new URL(backendURL("/")).origin;
  } catch {}

  // --- REDIRECT NON-AUTH -> /waitlist (global) ---
  const { me, meLoading, jwt } = useAuth();
  const [showUsernameModal, setShowUsernameModal] = useState(false);
  const [usernameDraft, setUsernameDraft] = useState("");
  const nav = useNavigate();
  const { push } = useToast();
  const [showSignupBonus, setShowSignupBonus] = useState(false);
  const [showDevQuestion, setShowDevQuestion] = useState(false);
  const [signupIsDeveloper, setSignupIsDeveloper] = useState(true);

  // === DEBUG: afficher les modals à la demande ===
  useEffect(() => {
    window.__forceSignupBonus = () => {
      console.log("Debug: signup bonus forced");
      setShowSignupBonus(true);
    };
    window.__forceDevQuestion = () => {
      console.log("Debug: dev question forced");
      setShowDevQuestion(true);
    };
    return () => {
      delete window.__forceSignupBonus;
      delete window.__forceDevQuestion;
    };
  }, []);

  // --- Détection front-only du "signup bonus" (aucun changement back nécessaire)
  useEffect(() => {
    if (meLoading || !me || !jwt) return;

    const seenKey = getSignupBonusSeenKey(me);
    if (!seenKey) return;

    // Si on a déjà montré le bonus pour cet utilisateur dans ce navigateur → rien à faire
    try {
      if (localStorage.getItem(seenKey) === "1") return;
    } catch {
      // ignore erreurs de storage
    }

    let cancelled = false;

    (async () => {
      try {
        // On regarde les dernières transactions de tokens
        const res = await apiFetch("/me/tokens/transactions?limit=50&offset=0", { jwt });
        if (cancelled || !res || !Array.isArray(res.items)) return;

        const bonusTxn = res.items.find(
          (tx) =>
            tx &&
            tx.kind === "credit" &&
            typeof tx.note === "string" &&
            tx.note.toLowerCase() === "signup bonus"
        );

        if (!bonusTxn) {
          // Si aucun "signup bonus", on marque quand même comme vu pour éviter de refetch à chaque render
          try { localStorage.setItem(seenKey, "1"); } catch {}
          return;
        }

        // Optionnel : si tu veux limiter aux comptes très récents, tu peux dé-commenter ce bloc :
        /*
        const createdAt = Date.parse(bonusTxn.at || "");
        if (!Number.isNaN(createdAt)) {
          const ageMs = Date.now() - createdAt;
          // Par ex: ne montrer que si le bonus a moins de 24h
          if (ageMs > 24 * 60 * 60 * 1000) {
            try { localStorage.setItem(seenKey, "1"); } catch {}
            return;
          }
        }
        */

        // On a trouvé un "signup bonus" → on montre d'abord la question dev, puis le bonus
        setShowDevQuestion(true);
        try { localStorage.setItem(seenKey, "1"); } catch {}
      } catch {
        // silencieux: en cas d'erreur réseau, on ne casse rien
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [meLoading, me, jwt]);

  const handleSaveUsername = React.useCallback(async (value) => {
    await apiFetch("/me/username", { method: "POST", json: { username: value }, jwt });
    push("Username updated ✔️", "success");
    setShowUsernameModal(false);
  }, [jwt, push]);

  // --- Username check par user (robuste, 1x par onglet) ---
  const [usernameCheckKey, setUsernameCheckKey] = useState("");
  useEffect(() => {
    const uid = me?.user_id || me?.userId || null;
    setUsernameCheckKey(uid ? `username:checked:v2:${uid}` : "");
  }, [me?.user_id]);

  useEffect(() => {
    if (meLoading) return;
    if (me && /^\/waitlist(?:\/|$)/.test(location.pathname)) {
      const from = (location.state && location.state.from) || "/";
      nav(from || "/", { replace: true });
    }
  }, [me, meLoading, location.pathname, location.state, nav]);
  // Ouverture robuste du modal (pas dépendant d’un TTL trop court)
  const USERNAME_PROMPT_CHECKED = "ui:usernamePromptChecked";

  useEffect(() => {
    if (meLoading || !me || !jwt || !usernameCheckKey) return;

    // évite de spammer: on ne checke qu'une fois par onglet et par user
    if (sessionStorage.getItem(usernameCheckKey) === "1") return;

    (async () => {
      try {
        const profile = await apiFetch("/me/profile", { jwt });
        // Désactivé : ne plus jamais ouvrir le modal de choix de username
        // if (!profile?.username_updated_at) {
        //   setUsernameDraft(profile?.username || "");
        //   setShowUsernameModal(true);
        // }
      } catch {
        // silencieux
      } finally {
        sessionStorage.setItem(usernameCheckKey, "1"); // on a *tenté* le check pour cet onglet
        sessionStorage.removeItem("auth:justLoggedIn"); // nettoyage défensif
      }
    })();
  }, [meLoading, me, jwt, usernameCheckKey]);

  // 🔒 AuthGate : redirection *synchrone* avant le mount des pages protégées
  function AuthGate({ children }) {
    const { me, meLoading } = useAuth();
    const location = useLocation();
    

    // 1) Heuristique ultra-rapide : pas de JWT local => direct /waitlist
    const hasLocalJwt = (() => {
      try { return !!localStorage.getItem("jwt"); } catch { return false; }
    })();
    if (!hasLocalJwt) {
      return (
        <Navigate
          to="/waitlist"
          replace
          state={{ from: location.pathname + (location.search || "") }}
        />
      );
    }

    // 2) JWT présent : on attend la validation serveur sans monter l'enfant
    if (meLoading) return <PageSpinner label="Checking session…" />;

    // 3) Validation terminée mais pas d'utilisateur => /waitlist
    if (!me) {
      return (
        <Navigate
          to="/waitlist"
          replace
          state={{ from: location.pathname + (location.search || "") }}
        />
      );
    }

    // 4) Auth OK -> on rend l'enfant (le lazy import ne démarre qu'ici)
    return children;
  }

  // 🧪 BetaGate : protège les features beta (nécessite AuthGate + is_beta_tester)
  function BetaGate({ children }) {
    const { me, meLoading } = useAuth();
    const { settings } = useSettings() || {};
    const isBetaTester = !!settings?.["ui.is_beta_tester"];

    // Attendre que tout soit chargé
    if (meLoading) return <PageSpinner label="Checking access…" />;

    // Pas connecté - AuthGate devrait gérer, mais au cas où
    if (!me) {
      return <Navigate to="/waitlist" replace />;
    }

    // Non beta tester -> page 404 ou redirection
    if (!isBetaTester) {
      return (
        <div className="min-h-[60vh] flex items-center justify-center">
          <div className="text-center max-w-md p-8">
            <div className="text-6xl mb-4">🧪</div>
            <h1 className="text-2xl font-bold text-slate-800 mb-2">Beta Feature</h1>
            <p className="text-slate-600 mb-6">
              This feature is currently in beta testing.
              Contact us if you'd like early access!
            </p>
            <Link
              to="/"
              className="inline-flex items-center px-4 py-2 bg-slate-800 text-white rounded-lg hover:bg-slate-700 transition"
            >
              Back to Home
            </Link>
          </div>
        </div>
      );
    }

    return children;
  }

  // 🔧 DevGate : protège les features dev/beta (nécessite AuthGate + is_developer OU is_beta_tester)
  function DevGate({ children }) {
    const { me, meLoading } = useAuth();
    const { settings } = useSettings() || {};
    const isDeveloper = !!settings?.["ui.is_developer"];
    const isBetaTester = !!settings?.["ui.is_beta_tester"];
    const hasAccess = isDeveloper || isBetaTester;

    // Attendre que tout soit chargé
    if (meLoading) return <PageSpinner label="Checking access…" />;

    // Pas connecté - AuthGate devrait gérer, mais au cas où
    if (!me) {
      return <Navigate to="/waitlist" replace />;
    }

    // Non dev/beta -> page de blocage
    if (!hasAccess) {
      return (
        <div className="min-h-[60vh] flex items-center justify-center">
          <div className="text-center max-w-md p-8">
            <div className="text-6xl mb-4">🔧</div>
            <h1 className="text-2xl font-bold text-slate-800 mb-2">Developer Feature</h1>
            <p className="text-slate-600 mb-6">
              This feature is available for developers and beta testers.
              Enable Developer Mode in your settings to access it!
            </p>
            <Link
              to="/account/settings"
              className="inline-flex items-center px-4 py-2 bg-slate-800 text-white rounded-lg hover:bg-slate-700 transition"
            >
              Go to Settings
            </Link>
          </div>
        </div>
      );
    }

    return children;
  }

  // --- Page /auth : lance OIDC et affiche un loader "Connecting…" ---
  function AuthEntry() {
    useEffect(() => {
      // Check if this is an MCP OAuth flow
      const params = new URLSearchParams(window.location.search);
      const mcpPending = params.get("mcp_pending");

      // Check if user already has a valid JWT in localStorage
      let existingJwt = null;
      try {
        const raw = localStorage.getItem("jwt");
        if (raw) {
          // Handle both quoted string (from JSON.stringify) and raw string
          existingJwt = raw.startsWith('"') ? JSON.parse(raw) : raw;
        }
      } catch {
        existingJwt = null;
      }

      // If user is already logged in
      if (existingJwt && existingJwt.length > 10) {
        if (mcpPending) {
          // MCP OAuth flow: redirect directly to consent page with existing token
          // Use origin (same domain) for OAuth routes which are at root level, not under /api
          const mcpConsentUrl = `${window.location.origin}/mcp/oauth/consent?pending_id=${mcpPending}&_ft=${encodeURIComponent(existingJwt)}`;
          window.location.assign(mcpConsentUrl);
        } else {
          // Normal auth: user is already logged in, go to home
          window.location.assign(window.location.origin + "/");
        }
        return;
      }

      // User is NOT logged in - proceed with OIDC flow
      // Store MCP pending ID if present (for use after OIDC callback)
      if (mcpPending) {
        sessionStorage.setItem("mcp_pending_id", mcpPending);
      }

      const redir = `${window.location.origin}/auth/callback`;
      let url = backendURL(`/auth/oidc/start?redirect=${encodeURIComponent(redir)}`);
      // équivalent de startOidc(true) → force login
      url += "&prompt=login&max_age=0";
      window.location.assign(url);
    }, []);

    return <PageSpinner label="Connecting…" />;
  }

  // --- OIDC callback page (stores JWT then redirects) ---
  function AuthCallback() {
    const { setJwt } = useAuth();
    const nav = useNavigate();

    useEffect(() => {
      const frag = new URLSearchParams(window.location.hash.replace(/^#/, ""));
      let tok = frag.get("token");
      const signup = frag.get("signup"); // 👈 NEW

      if (!tok) {
        const qs = new URLSearchParams(window.location.search);
        tok = qs.get("token");
      }

      // Si le backend nous dit que c'est un nouveau signup
      if (signup === "1") {
        trackEvent("sign_up", { method: "oidc" });
        try {
          sessionStorage.setItem("ui:signupBonusPending", "1");
        } catch {
          // ignore
        }
      }

      if (tok) {
        trackEvent("login", { method: "oidc", is_new_user: signup === "1" });
        try { setJwt(tok); } catch {}
        sessionStorage.setItem("auth:justLoggedIn", "1");
      }

      // Check if we need to return to MCP OAuth flow
      const mcpPendingId = sessionStorage.getItem("mcp_pending_id");
      if (mcpPendingId && tok) {
        // Clear the pending ID
        sessionStorage.removeItem("mcp_pending_id");
        // Token is already saved in localStorage via setJwt(tok) above
        // Redirect directly to MCP OAuth consent page with the token in query param
        // Use origin (same domain) for OAuth routes which are at root level
        const mcpConsentUrl = `${window.location.origin}/mcp/oauth/consent?pending_id=${mcpPendingId}&_ft=${encodeURIComponent(tok)}`;
        window.location.assign(mcpConsentUrl);
        return;
      }

      nav("/", { replace: true });
    }, [setJwt, nav]);

    return (
      <Page title="Signing you in">
        <div className="text-slate-500">Finalizing sign-in…</div>
      </Page>
    );
  }

  // --- MCP Auth page: checks localStorage and shows login button if needed ---
  function MCPAuthPage() {
    const [showLogin, setShowLogin] = React.useState(false);
    const [pendingId, setPendingId] = React.useState(null);

    useEffect(() => {
      const params = new URLSearchParams(window.location.search);
      const pid = params.get("pending_id");
      setPendingId(pid);

      if (!pid) {
        // No pending ID, show error
        setShowLogin(true);
        return;
      }

      // Check if user has a valid JWT in localStorage
      let jwt = null;
      try {
        const raw = localStorage.getItem("jwt");
        if (raw) {
          jwt = raw.startsWith('"') ? JSON.parse(raw) : raw;
        }
      } catch {
        jwt = null;
      }

      if (jwt && jwt.length > 10) {
        // User is logged in - redirect to consent page with token
        // Use origin (same domain) for OAuth routes which are at root level
        const consentUrl = `${window.location.origin}/mcp/oauth/consent?pending_id=${pid}&_ft=${encodeURIComponent(jwt)}`;
        window.location.assign(consentUrl);
      } else {
        // User is NOT logged in - show login button (no auto-redirect)
        setShowLogin(true);
      }
    }, []);

    if (!showLogin) {
      return <PageSpinner label="Connecting to Functory..." />;
    }

    const loginUrl = pendingId
      ? `${window.location.origin}/auth?mcp_pending=${pendingId}`
      : `${window.location.origin}/auth`;

    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-6">
        <div className="bg-white rounded-3xl border border-gray-200 shadow-xl max-w-md w-full p-10 text-center">
          <div className="w-14 h-14 bg-black rounded-2xl flex items-center justify-center mx-auto mb-6 shadow-lg">
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2">
              <path d="M12 2L2 7l10 5 10-5-10-5z"/>
              <path d="M2 17l10 5 10-5"/>
              <path d="M2 12l10 5 10-5"/>
            </svg>
          </div>
          <h1 className="text-2xl font-semibold text-black mb-3 tracking-tight">Connect to Functory</h1>
          <p className="text-gray-500 mb-8 leading-relaxed">
            Sign in to authorize Claude to access your Functory tools and resources.
          </p>
          <a
            href={loginUrl}
            className="flex items-center justify-center gap-2 w-full h-13 bg-black text-white rounded-xl font-semibold hover:shadow-lg hover:-translate-y-0.5 transition-all"
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/>
              <polyline points="10 17 15 12 10 7"/>
              <line x1="15" y1="12" x2="3" y2="12"/>
            </svg>
            Sign in with Functory
          </a>
        </div>
      </div>
    );
  }

  function WaitlistGate() {
    const { me, meLoading } = useAuth();
    const nav = useNavigate();
    const location = useLocation();

    useEffect(() => {
      if (meLoading) return;
      if (me) {
        const from = location.state?.from || "/";
        nav(from, { replace: true });
      }
    }, [meLoading, me, nav, location.state]);

    if (me) return null;
    return <WaitlistPage />;
  }


  // === Auto-reload si le backend a été recyclé pendant que l'onglet était inactif ===
  const pingBackend = React.useCallback(async (timeoutMs = 2500) => {
    try {
      const ac = new AbortController();
      const id = setTimeout(() => ac.abort(), timeoutMs);

      // Cache-buster + pas de cache pour éviter un 200 bfcache
      const res = await fetch(backendURL(`/health?ts=${Date.now()}`), {
        signal: ac.signal,
        credentials: "include",
        cache: "no-store",
      });
      clearTimeout(id);

      // Si 2xx → OK. 3xx/4xx/5xx => considéré comme KO pour forcer un refresh.
      return res.ok;
    } catch {
      return false; // TypeError: Failed to fetch, CORS, timeout, etc.
    }
  }, []);

  const maybeHardReloadIfBackendDown = React.useCallback(async () => {
    // Si l’utilisateur est offline, ne pas recharger en boucle.
    if (typeof navigator !== "undefined" && navigator.onLine === false) return;

    // Anti-boucle : si on vient de recharger il y a < 5s, on ignore.
    const last = Number(sessionStorage.getItem("ui:lastReloadBecauseBackendDown") || "0");
    if (Date.now() - last < 5000) return;

    const ok = await pingBackend();
    if (!ok) {
      sessionStorage.setItem("ui:lastReloadBecauseBackendDown", String(Date.now()));
      window.location.reload();
    }
  }, [pingBackend]);

  React.useEffect(() => {
    // 1) Quand la page revient visible (onglet re-sélectionné)
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        maybeHardReloadIfBackendDown();
      }
    };

    // 2) Quand la fenêtre reprend le focus (ex: alt+tab)
    //    On ignore le tout premier focus à l'arrivée sur la page.
    let firstFocusPassed = false;
    const onFocus = () => {
      if (!firstFocusPassed) { firstFocusPassed = true; return; }
      maybeHardReloadIfBackendDown();
    };

    // 3) Quand la page revient du bfcache (Safari/Firefox)
    const onPageShow = (e) => {
      if (e.persisted) {
        maybeHardReloadIfBackendDown();
      }
    };

    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("focus", onFocus);
    window.addEventListener("pageshow", onPageShow);

    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("pageshow", onPageShow);
    };
  }, [maybeHardReloadIfBackendDown]);
   return (
    <>
      <SEO
        key={seoKey}
        title={fallbackTitle}
        description={fallbackDescription}
        keywords={DEFAULT_SEO?.keywords}
        canonical={canonical}
        robots={robots}
        preconnectHref={backendOrigin}
        openGraph={{ siteName: "Functory" }}
        jsonLd={[jsonLdOrganization(origin), jsonLdWebsite(origin)]}
      />
      <PagePropsContext.Provider value={pageProps}>
        <div
          className={cls(
            "min-h-screen md:min-h-dvh grid bg-[var(--bg)] text-[var(--text)]",
            hideChrome ? "grid-rows-[1fr]" : "grid-rows-[auto,1fr,auto]"
          )}
        >
      
      {!hideChrome && <Header />}
      

      <main ref={mainRef} className="min-h-0 overflow-y-auto">
        <div className="page-reset">
        <Routes location={location}>
          <Route
            path="/"
            element={<Home />}
          />

          <Route
            path="/catalog"
            element={<CatalogPage />}
          />

          <Route
            path="/functions/:id"
            element={<FunctionDetailPage />}
          />

          <Route
            path="/editor"
            element={
              <AuthGate>
                <EditorPage />
              </AuthGate>
            }
          />

          <Route
            path="/editor/:pid"
            element={
              <AuthGate>
                <EditorPage />
              </AuthGate>
            }
          />

          <Route
            path="/publish"
            element={
              <AuthGate>
                <PublishPage />
              </AuthGate>
            }
          />

          <Route
            path="/my-functions"
            element={
              <AuthGate>
                <MyFunctionsPage />
              </AuthGate>
            }
          />

          <Route
            path="/my-favorites"
            element={
              <MyFavoritesPage />
            }
          />

          <Route
            path="/my-files"
            element={
              <AuthGate>
                <MyFilesPage />
              </AuthGate>
            }
          />

          <Route
            path="/my-functions/:id/analytics"
            element={
              <AuthGate>
                <FunctionAnalyticsPage />
              </AuthGate>
            }
          />

          <Route
            path="/runs"
            element={<RunsPage />}
          />

          <Route
            path="/account/api-keys"
            element={
              <AuthGate>
                <AccountPage />
              </AuthGate>
            }
          />

          <Route
            path="/waitlist"
            element={<WaitlistGate />}
          />

          <Route
            path="/auth"
            element={<AuthEntry />}
          />

          <Route
            path="/auth/callback"
            element={<AuthCallback />}
          />

          <Route
            path="/mcp/auth"
            element={<MCPAuthPage />}
          />

          <Route
            path="/pricing"
            element={<PricingPage />}
          />

          <Route
            path="/changelog/:year/:month/:day"
            element={<ChangelogEntryPage />}
          />

          <Route
            path="/about"
            element={<AboutPage />}
          />

          <Route
            path="/roadmap"
            element={<RoadmapPage />}
          />

          <Route
            path="/changelog"
            element={<ChangelogPage />}
          />

          <Route
            path="/legal/terms"
            element={<TermsPage />}
          />

          <Route
            path="/legal/privacy"
            element={<PrivacyPage />}
          />

          <Route
            path="/contact"
            element={<ContactPage />}
          />

          <Route
            path="/account/transactions"
            element={<TransactionsPage />}
          />

          <Route
            path="/f/:slug"
            element={<FunctionDetailPage />}
          />

          <Route path="/u/:handle" element={<ProfilePage />} />

          <Route
            path="/admin"
            element={<AdminPage />}
          />

          <Route
            path="/admin/waitlist"
            element={<AdminWaitlistPage />}
          />

          <Route
            path="/account/settings"
            element={<SettingsPage />}
          />

          {/* OpenAPI YAML → redirection côté client vers le backend */}
          <Route
            path="/openapi.yaml"
            element={<RedirectToBackend to="/v0/openapi.yaml" />}
          />
          {/* (optionnel si tu veux aussi un alias JSON côté front) */}
          {/* <Route path="/openapi.json" element={<RedirectToBackend to="/v0/openapi.json" />} /> */}

          <Route
            path="/docs/how-to-function"
            element={<HowToFunctionPage />}
          />

          <Route
            path="/docs/sdks"
            element={<SDKsPage />}
          />

          <Route
            path="/api-doc"
            element={<ApiReferencePage />}
          />

          <Route
            path="/docs/mcp"
            element={<MCPReferencePage />}
          />

          {/* Redirection /redoc → /api-doc */}
          <Route
            path="/redoc"
            element={<Navigate to="/api-doc" replace />}
          />

          <Route
            path="/ideas"
            element={<IdeasPage />}
          />

          <Route
            path="/b/ideas"
            element={<ArticlesIndexPage />}
          />

          <Route
            path="/b/ideas/t/:category"
            element={<ArticlesIndexPage />}
          />

          <Route
            path="/b/ideas/:slug"
            element={<ArticleDetailPage />}
          />
          <Route path="/articles" element={<Navigate to="/b/ideas" replace />} />
          <Route path="/articles/:slug" element={<Navigate to="/b/ideas/:slug" replace />} />

          {/* Shared file download page */}
          <Route path="/share/:token" element={<SharedFilePage />} />

          {/* AI Usage route (dev/beta) */}
          <Route
            path="/my-ai-usage"
            element={
              <AuthGate>
                <DevGate>
                  <MyAIUsagePage />
                </DevGate>
              </AuthGate>
            }
          />

          {/* SaaS management routes (beta) */}
          <Route
            path="/my-saas"
            element={
              <AuthGate>
                <BetaGate>
                  <MySaasPage />
                </BetaGate>
              </AuthGate>
            }
          />
          <Route
            path="/saas/create"
            element={
              <AuthGate>
                <BetaGate>
                  <CreateSaasPage />
                </BetaGate>
              </AuthGate>
            }
          />

          {/* 404 catch-all */}
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
        </div>
        
      </main>

      {/* Question dev : s'affiche en premier après inscription */}
      <DevQuestionModal
        open={showDevQuestion}
        onClose={() => {
          setShowDevQuestion(false);
          // Après la question dev, on affiche le bonus
          setShowSignupBonus(true);
        }}
        onAnswer={(isDev) => {
          setSignupIsDeveloper(isDev);
        }}
      />

      {/* Bonus d'inscription : s'affiche APRÈS la question dev */}
      <SignupBonusModal
        open={showSignupBonus && !showDevQuestion}
        onClose={() => setShowSignupBonus(false)}
        isDeveloper={signupIsDeveloper}
      />

      <UsernamePromptModal
        open={showUsernameModal && !showSignupBonus && !showDevQuestion} // 👈 ne s'affiche qu'après les deux
        initial={usernameDraft}
        onClose={() => setShowUsernameModal(false)}
        onSave={handleSaveUsername}
        Input={Input}
        Button={Button}
      />
      {!hideChrome && <Footer />}
      {!hideChrome && me && <GlobalFeedbackWidget />}
      {(me?.is_admin || shouldDebug()) && <SEOInspector />}
    </div>
    </PagePropsContext.Provider>
    </>
  );
}



// =========================== EXPORTS (helpers pour les pages) =============
export {
  // Hooks & API
  useApi,
  apiFetch,
  useAuth,
  useToast,
  useDebounce,
  useLocalStorage,

  // UI primitives
  Page,
  Button,
  Input,
  Select,
  SkeletonCard,
  CopyButton,
  

  // Utils
  cls,
  fmtDate,
  fmtInt,
  shortId,

  // Constants
  TERMINAL_STATUSES,

  // Schema / parsing helpers
  SchemaRunner,
  extractMainSignatureFromCode,
  normalizeSignature,
  parsePythonSignature,
  inputsSchemaFromArgs,

  // Local runs history helper
  RunsHistory,
};

// --- Runs (local history) helper (conservé ici pour export) ---
const RunsHistory = {
  key: "runsHistory",
  load: () => JSON.parse(localStorage.getItem("runsHistory") || "[]"),
  add: (run_id, meta) => {
    const list = RunsHistory.load();
    list.unshift({ run_id, meta, created_at: new Date().toISOString() });
    localStorage.setItem("runsHistory", JSON.stringify(list.slice(0, 50)));
  },
  clear: () => localStorage.setItem("runsHistory", "[]"),
};


export default App;
export { ToastProvider, AuthProvider };
export { IfAdmin, IfNotAdmin };