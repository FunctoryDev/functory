// frontend/src/entry-server.jsx

import React from "react";
import { renderToString } from "react-dom/server";
import App, { ToastProvider, AuthProvider } from "./App.jsx";
import { SettingsProvider } from "./settings.jsx";
import { StaticRouter } from "react-router-dom/server";
import {
  DEFAULT_SEO,
  makeCanonical,
  computeRobotsFromPath,
  isStagingHost,
  jsonLdOrganization,
  jsonLdWebsite,
} from "./lib/seo.js";

// ========= Config backend pour SSR (même logique que server.js) =========

const RAW_API_TARGET =
  process.env.API_TARGET ||
  process.env.SSR_API_BASE_URL ||
  process.env.PUBLIC_API_BASE_URL ||
  process.env.API_BASE_URL ||
  "http://localhost:8000";

const API_TARGET = String(RAW_API_TARGET).replace(/\/+$/, "");

// =================== Helpers catalog SSR (pageProps) =====================

const CATALOG_PAGE_SIZE = 24;

// même logique que computeMode côté client
function computeCatalogMode(tabKey, q) {
  const hasQuery = !!(q && q.trim());
  switch (tabKey) {
    case "t24":
      return "trending-24h";
    case "t7":
      return "trending-7d";
    case "ai":
      return "category-ai";
    case "utils":
      return "category-utils";
    case "finance":
      return "category-finance";
    case "all":
    default:
      return hasQuery ? "search" : "all";
  }
}

function shapeCatalog(res, mode) {
  return {
    mode,
    items: Array.isArray(res?.items) ? res.items : [],
    nextOffset: res?.next_offset ?? null,
  };
}

// équivalent SSR de fetchFirst côté client
async function fetchCatalogFirstSSR({ mode, q }) {
  const trimmedQ = (q || "").trim();

  if (mode === "all") {
    const url = `${API_TARGET}/catalog/search?limit=${CATALOG_PAGE_SIZE}&offset=0&q=`;
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status} on ${url}`);
    const json = await res.json();
    return shapeCatalog(json, "all");
  }

  if (mode === "search") {
    const url = `${API_TARGET}/catalog/search?q=${encodeURIComponent(
      trimmedQ
    )}&limit=${CATALOG_PAGE_SIZE}&offset=0`;
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status} on ${url}`);
    const json = await res.json();
    return shapeCatalog(json, "search");
  }

  if (mode === "trending-24h" || mode === "trending-7d") {
    const days = mode === "trending-24h" ? 1 : 7;
    const url = `${API_TARGET}/catalog/trending/cached?days=${encodeURIComponent(
      days
    )}&limit=${CATALOG_PAGE_SIZE}&offset=0`;
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status} on ${url}`);
    const json = await res.json();
    return shapeCatalog(json, mode);
  }

  // catégories via keyword + q combiné
  const cat = mode.replace("category-", "");
  // Vue "Toutes" (pas de categorySlug) :
    //   → on laisse le backend renvoyer son index complet
    //      (ex: "30 par catégorie").
    // Vue "catégorie" :
    //   → on pagine côté backend.
    const params = new URLSearchParams();
    if (categorySlug) {
      params.set("categorySlug", categorySlug);
      params.set("limit", String(ARTICLES_PAGE_SIZE));
      params.set("offset", "0");
    }

    const qs = params.toString();
    const url =
      qs.length > 0
        ? `${API_TARGET}/v0/articles?${qs}`
        : `${API_TARGET}/v0/articles`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status} on ${url}`);
  const json = await res.json();
  return shapeCatalog(json, mode);
}


// 🔹 NEW: SSR loader pour une page fonction publique (/f/:slug)
async function fetchFunctionPageSSR(slug) {
  if (!slug) return null;

  const safeSlug = encodeURIComponent(slug);

  // Détails de la fonction (même endpoint que PublicFunctionPage)
  const infoRes = await fetch(
    `${API_TARGET}/f_page/${safeSlug}`,
    { method: "GET", headers: { Accept: "application/json" } }
  );

  if (!infoRes.ok) {
    throw new Error(`HTTP ${infoRes.status} on /f_page/${safeSlug}`);
  }

  const info = await infoRes.json();

  // (Optionnel) si tu veux plus tard précharger aussi un aperçu de reviews,
  // tu pourras ajouter ici un deuxième fetch, ex:
  // const reviewsRes = await fetch(`${API_TARGET}/f_page/${safeSlug}/reviews?limit=10`, { ... });
  // const reviews = reviewsRes.ok ? await reviewsRes.json() : null;

  return {
    slug,
    info,
    // reviews, // ← à activer quand PublicFunctionReviews supportera initialReviews
  };
}

// 🔹 NEW: helpers pour enrichir les articles côté SSR (mêmes règles que la page)
function stripHtmlSSR(s) {
  return (s || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

function deriveExcerptFromHtmlSSR(html) {
  if (!html) return "";
  const m = html.match(/<p[^>]*>([\s\S]*?)<\/p>/i);
  let txt = m ? stripHtmlSSR(m[1]) : stripHtmlSSR(html);
  if (txt.length > 180) txt = txt.slice(0, 177) + "…";
  return txt;
}

function readingMinutesFromHtmlSSR(html) {
  const wc = stripHtmlSSR(html || "").split(/\s+/).filter(Boolean).length;
  return wc ? Math.max(1, Math.round(wc / 200)) : null;
}


function enrichArticlesListSSR(list) {
  const enriched = (list || []).map((a) => {
    const excerpt =
      a.excerpt ||
      a.meta_description ||
      deriveExcerptFromHtmlSSR(a.html || "");
    const readMins =
      a.reading_minutes || readingMinutesFromHtmlSSR(a.html || "");
    return { ...a, excerpt, _readMins: readMins };
  });

  enriched.sort(
    (a, b) =>
      new Date(b.published_at || 0) - new Date(a.published_at || 0)
  );

  return enriched;
}

// 🔹 NEW: SSR loader pour la liste des articles (/b/ideas)
// Désormais on lit directement depuis le backend: GET /v0/articles
// Optionnellement filtré par catégorie via categorySlug (pour /b/ideas/t/:category)
const ARTICLES_PAGE_SIZE = 30; // cohérent avec PAGE_SIZE côté client

async function fetchArticlesIndexSSR(categorySlug = null) {
  try {
    // Vue "Toutes" (pas de categorySlug) :
    //   → on laisse le backend renvoyer son index complet
    //      (ex: "30 par catégorie").
    // Vue "catégorie" :
    //   → on pagine côté backend.
    const params = new URLSearchParams();
    if (categorySlug) {
      params.set("categorySlug", categorySlug);
      params.set("limit", String(ARTICLES_PAGE_SIZE));
      params.set("offset", "0");
    }

    const qs = params.toString();
    const url =
      qs.length > 0
        ? `${API_TARGET}/v0/articles?${qs}`
        : `${API_TARGET}/v0/articles`;

    const res = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json" },
    });

    if (!res.ok) {
      throw new Error(`HTTP ${res.status} on ${url}`);
    }

    const payload = await res.json();

    // On accepte:
    //  - [ {...}, {...} ]
    //  - { items: [...], categories: [...], total: n, ... }
    let items = [];
    let categories = [];
    let total = 0;

    if (Array.isArray(payload)) {
      items = payload;
      total = payload.length;
    } else {
      items = Array.isArray(payload.items) ? payload.items : [];
      categories = Array.isArray(payload.categories)
        ? payload.categories
        : [];
      total =
        typeof payload.total === "number"
          ? payload.total
          : items.length;

    // Pour la vue "Toutes", on considère que le backend a renvoyé
    // l'ensemble de l’index (ex: "30 par catégorie") → on borne total
    // au nombre d’items effectivement reçus.
    if (!categorySlug) {
      total = items.length;
    }
    }

    

    const enrichedItems = enrichArticlesListSSR(items);

    return {
      items: enrichedItems,
      categories,
      total,
      // On marque explicitement le cas "SSR sur une catégorie"
      ...(categorySlug ? { categorySlug } : {}),
    };
  } catch (e) {
    console.error("[SSR] Failed to fetch articles index:", e);
    return null;
  }
}


// 🔹 NEW: SSR loader pour une page de profil publique (/u/:handle)
// On suppose un endpoint backend GET ${API_TARGET}/u_page/:handle qui renvoie
// les infos de profil consommées par <ProfilePage />.
// Si ton endpoint est différent, adapte juste cette URL.
async function fetchProfilePageSSR(handle) {
  if (!handle) return null;

  const safeHandle = encodeURIComponent(handle);
  const res = await fetch(`${API_TARGET}/u_page/${safeHandle}`, {
    method: "GET",
    headers: { Accept: "application/json" },
  });

  // On considère 404 comme "profil inexistant", pas une erreur SSR globale
  if (res.status === 404) {
    return { handle, profile: null, notFound: true };
  }
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} on /u_page/${safeHandle}`);
  }

  const profile = await res.json();
  return { handle, profile, notFound: false };
}

// Construit les pageProps globaux pour App (catalog, public function, …)

async function buildPageProps(url) {
  try {
    const pathname = url.pathname || "/";

    // 0) Page Articles /b/ideas → précharger la liste (vue "Toutes")
    if (pathname === "/b/ideas" || pathname === "/b/ideas/") {
      const articlesIndex = await fetchArticlesIndexSSR(null);
      if (
        articlesIndex &&
        Array.isArray(articlesIndex.items) &&
        articlesIndex.items.length
      ) {
        // Shape attendue côté client :
        //   { articlesIndex: { items, categories?, total? } }
        return { articlesIndex };
      }
      // en cas d’erreur / liste vide, on laisse le client faire son fetch normal
      return {};
    }
    // 0bis) Page Articles filtrés par catégorie: /b/ideas/t/:slug
    const catIndexMatch = pathname.match(/^\/b\/ideas\/t\/([^/]+)\/?$/);
    if (catIndexMatch) {
      const catSlug = decodeURIComponent(catIndexMatch[1] || "");
      if (catSlug) {
        const articlesIndex = await fetchArticlesIndexSSR(catSlug);
        if (
          articlesIndex &&
          Array.isArray(articlesIndex.items) &&
          articlesIndex.items.length
        ) {
          // Shape identique à /b/ideas, mais avec articlesIndex.categorySlug
          return { articlesIndex };
        }
      }
      // en cas d’erreur / liste vide, on laisse le client faire son fetch normal
      return {};
    }

    // 0ter) Page détail d’article: /b/ideas/:slug
    const artMatch = pathname.match(/^\/b\/ideas\/([^/]+)\/?$/);
    if (artMatch) {
      const slug = decodeURIComponent(artMatch[1] || "");
      if (!slug) return {};
      try {
        const safeSlug = encodeURIComponent(slug);
        // ⚠ adapte cette URL à ce que ton backend expose vraiment
        const res = await fetch(
          `${API_TARGET}/v0/articles/${safeSlug}`,
          { method: "GET", headers: { Accept: "application/json" } }
        );
        if (res.status === 404) {
          return { articlePage: { slug, article: null, notFound: true } };
        }
        if (!res.ok) {
          throw new Error(`HTTP ${res.status} on /v0/articles/${safeSlug}`);
        }
        const article = await res.json();
        return { articlePage: { slug, article, notFound: false } };
      } catch (e) {
        console.error("[SSR] Failed to fetch article detail:", e);
        return {};
      }
    }

    // 1) Catalogue public
    if (pathname === "/catalog") {
      const searchParams = url.searchParams;
      const tabParam = searchParams.get("tab");
      const qParam = searchParams.get("q") || "";

      const VALID_TABS = new Set(["all", "t24", "t7", "ai", "utils", "finance"]);
      const initialTab = VALID_TABS.has(tabParam) ? tabParam : "all";

      const mode = computeCatalogMode(initialTab, qParam);

      const data = await fetchCatalogFirstSSR({ mode, q: qParam });

      return {
        catalog: {
          initialItems: data.items,
          initialNextOffset: data.nextOffset,
          initialMode: data.mode,
          initialQ: qParam,
          initialTab,
        },
      };
    }

    // 2) Page publique d'une fonction: /f/:slug
    const fnMatch = pathname.match(/^\/f\/([^/]+)\/?$/);
    if (fnMatch) {
      const slug = decodeURIComponent(fnMatch[1] || "");
      if (!slug) return {};

      const fnPage = await fetchFunctionPageSSR(slug);
      if (!fnPage) return {};

      return { functionPage: fnPage };
    }

    // 3) Page publique d'un profil: /u/:handle
    const uMatch = pathname.match(/^\/u\/([^/]+)\/?$/);
    if (uMatch) {
      const handle = decodeURIComponent(uMatch[1] || "");
      if (!handle) return {};

      const profilePage = await fetchProfilePageSSR(handle);
      if (!profilePage) return {};

      // On expose { profilePage: { handle, profile, notFound } }
      return { profilePage };
    }

    // 4) Autres routes → pas de pageProps spécifiques
    return {};
  } catch (e) {
    console.error("[SSR] Failed to prefetch pageProps:", e);
    // En cas d’erreur, on retombe sur le comportement actuel (skeleton + fetch client)
    return {};
  }
}

// ============================ Utils divers ================================

function escapeHtml(str = "") {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/**
 * render(ctx)
 * ctx peut être:
 *  - une string: "/path"
 *  - un objet: { url, host, origin }
 * On renvoie:
 *  - { appHtml, headTags } pour que server.js puisse injecter le <head> SSR.
 */
export async function render(ctx) {
  const urlOriginal = typeof ctx === "string" ? ctx : ctx?.url || "/";
  const host =
    (typeof ctx === "object" && (ctx.host || ctx.headers?.host)) ||
    "functory.dev";

  const originFromCtx =
    typeof ctx === "object" && typeof ctx.origin === "string"
      ? ctx.origin
      : `https://${host}`;

  const url = new URL(urlOriginal, originFromCtx);

  // Exposé pour isStagingHost() côté SSR (et autres hooks)
  globalThis.__SSR_HOST__ = url.hostname;
  globalThis.__SSR_ORIGIN__ = originFromCtx;

  const onStaging = isStagingHost(url.hostname);
  const canonical = makeCanonical(url.origin, url.pathname, url.search);
  const robots = onStaging
    ? "noindex,nofollow"
    : computeRobotsFromPath(url.pathname);

  const title =
    DEFAULT_SEO?.title || "Functory — Run, Publish & Monetize compute";
  const description =
    DEFAULT_SEO?.description ||
    "Run, Publish & Monetize compute. API-first, agent-ready. Build functions, ship APIs, get paid.";
  const keywords = (DEFAULT_SEO?.keywords || []).join(", ");
  const siteName = DEFAULT_SEO?.siteName || "Functory";

  // 🔹 NEW: construire les pageProps en fonction de l’URL (SSR)
  const pageProps = await buildPageProps(url);
  // Exposé pour server.js (qui va sérialiser window.__PAGE_PROPS__)
  globalThis.__SSR_PAGE_PROPS__ = pageProps;

  const appHtml = renderToString(
    <React.StrictMode>
      <StaticRouter location={urlOriginal}>
        <ToastProvider>
          <AuthProvider>
            <SettingsProvider>
              <App pageProps={pageProps} />
            </SettingsProvider>
          </AuthProvider>
        </ToastProvider>
      </StaticRouter>
    </React.StrictMode>
  );

  const headTags = [
    `<title>${escapeHtml(title)}</title>`,
    `<meta name="description" content="${escapeHtml(description)}" />`,
    keywords
      ? `<meta name="keywords" content="${escapeHtml(keywords)}" />`
      : "",
    `<meta name="robots" content="${escapeHtml(robots)}" />`,
    `<link rel="canonical" href="${escapeHtml(canonical)}" />`,

    // Open Graph
    `<meta property="og:type" content="website" />`,
    `<meta property="og:site_name" content="${escapeHtml(siteName)}" />`,
    `<meta property="og:title" content="${escapeHtml(title)}" />`,
    `<meta property="og:description" content="${escapeHtml(description)}" />`,
    `<meta property="og:url" content="${escapeHtml(canonical)}" />`,

    // Twitter (simple, cohérent)
    `<meta name="twitter:card" content="summary_large_image" />`,
    `<meta name="twitter:title" content="${escapeHtml(title)}" />`,
    `<meta name="twitter:description" content="${escapeHtml(
      description
    )}" />`,

    // JSON-LD (non échappé, JSON valide)
    `<script type="application/ld+json" data-seo-id="organization">${JSON.stringify(
      jsonLdOrganization(url.origin)
    )}</script>`,
    `<script type="application/ld+json" data-seo-id="website">${JSON.stringify(
      jsonLdWebsite(url.origin)
    )}</script>`,
  ]
    .filter(Boolean)
    .join("\n    ");

  return { appHtml, headTags };
}
