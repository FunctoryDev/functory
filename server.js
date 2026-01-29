import express from "express";
import { renderPage } from "vite-plugin-ssr/server";
import compression from "compression";
import { fileURLToPath } from "url";
import path from "path";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const isProd = process.env.NODE_ENV === "production";
const root = __dirname;

const DEFAULT_DESC = "Run, Publish & Monetize compute. API-first, agent-ready. Build functions, ship APIs, get paid.";

// --------- Helpers SEO & API origin ----------
function normalizeWhitespace(s) {
  return String(s || "").replace(/\s+/g, " ").trim();
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// 2.3K / 1.2M helper (utilisé par profils & fonctions)
function abbr(n) {
  const v = Number(n) || 0;
  if (v >= 1e9) return (v / 1e9).toFixed(v < 10e9 ? 1 : 0) + "B";
  if (v >= 1e6) return (v / 1e6).toFixed(v < 10e6 ? 1 : 0) + "M";
  if (v >= 1e3) return (v / 1e3).toFixed(v < 10e3 ? 1 : 0) + "K";
  return String(v);
}

// Retire les balises SEO existantes qu’on va surcharger
function stripExistingSeo(html) {
  return html
    .replace(/<title>.*?<\/title>/is, "")
    .replace(/<meta\s+name="description"[^>]*>\s*/gi, "")
    .replace(/<meta\s+name="keywords"[^>]*>\s*/gi, "")
    .replace(/<meta\s+name="robots"[^>]*>\s*/gi, "")
    .replace(/<meta\s+name="googlebot"[^>]*>\s*/gi, "")
    .replace(/<meta\s+name="bingbot"[^>]*>\s*/gi, "")
    // Open Graph
    .replace(/<meta\s+property="og:[^"]*"[^>]*>\s*/gi, "")
    // Twitter
    .replace(/<meta\s+name="twitter:[^"]*"[^>]*>\s*/gi, "")
    // Canonical / hints
    .replace(/<link\s+rel="canonical"[^>]*>\s*/gi, "")
    .replace(/<link\s+rel="preconnect"[^>]*>\s*/gi, "")
    .replace(/<link\s+rel="dns-prefetch"[^>]*>\s*/gi, "")
    // JSON-LD potentiellement générés côté client
    .replace(/<script\s+type="application\/ld\+json"[^>]*>[\s\S]*?<\/script>\s*/gi, "");
}

function buildHeadTagsFromSeo(seo) {
  if (!seo || typeof seo !== "object") return "";
  const {
    title,
    description,
    keywords,
    canonical,
    robots,
    preconnectHref,
    openGraph = {},
    twitter = {},
    jsonLd,
    siteName,
  } = seo;

  let tags = "";
  if (title) tags += `  <title>${escapeHtml(title)}</title>\n`;
  if (description)
    tags += `  <meta name="description" content="${escapeHtml(description)}">\n`;
  if (Array.isArray(keywords) && keywords.length)
    tags += `  <meta name="keywords" content="${escapeHtml(keywords.join(", "))}">\n`;
  if (robots) {
    const r = escapeHtml(robots);
    tags += `  <meta name="robots" content="${r}">\n`;
    tags += `  <meta name="googlebot" content="${r}">\n`;
    tags += `  <meta name="bingbot" content="${r}">\n`;
  }
  if (canonical)
    tags += `  <link rel="canonical" href="${escapeHtml(canonical)}">\n`;
  if (preconnectHref) {
    const hrefEsc = escapeHtml(preconnectHref);
    tags += `  <link rel="preconnect" href="${hrefEsc}" crossorigin>\n`;
    tags += `  <link rel="dns-prefetch" href="${hrefEsc}">\n`;
  }
  // OG
  const ogTitle = openGraph.title || title;
  const ogDesc = openGraph.description || description;
  const ogUrl = openGraph.url || canonical;
  const ogSite = openGraph.siteName || siteName;
  if (openGraph.type) tags += `  <meta property="og:type" content="${escapeHtml(openGraph.type)}">\n`;
  if (ogTitle) tags += `  <meta property="og:title" content="${escapeHtml(ogTitle)}">\n`;
  if (ogDesc) tags += `  <meta property="og:description" content="${escapeHtml(ogDesc)}">\n`;
  if (ogUrl) tags += `  <meta property="og:url" content="${escapeHtml(ogUrl)}">\n`;
  if (ogSite) tags += `  <meta property="og:site_name" content="${escapeHtml(ogSite)}">\n`;
  if (openGraph.image) tags += `  <meta property="og:image" content="${escapeHtml(openGraph.image)}">\n`;
  // Twitter
  const twCard = twitter.card || "summary_large_image";
  tags += `  <meta name="twitter:card" content="${escapeHtml(twCard)}">\n`;
  if (twitter.title || ogTitle) tags += `  <meta name="twitter:title" content="${escapeHtml(twitter.title || ogTitle)}">\n`;
  if (twitter.description || ogDesc) tags += `  <meta name="twitter:description" content="${escapeHtml(twitter.description || ogDesc)}">\n`;
  if (twitter.image) tags += `  <meta name="twitter:image" content="${escapeHtml(twitter.image)}">\n`;
  // JSON-LD
  if (jsonLd) {
    const arr = Array.isArray(jsonLd) ? jsonLd : [jsonLd];
    arr.forEach((obj, i) => {
      try {
        tags += `  <script type="application/ld+json">${JSON.stringify(obj)}</script>\n`;
      } catch {}
    });
  }
  return tags.trim();
}

// Résout l’origine API depuis les envs et retire un éventuel suffixe /api
const RAW_API =
  process.env.SSR_API_BASE_URL ||
  process.env.PUBLIC_API_BASE_URL ||
  process.env.API_BASE_URL ||
  process.env.API_TARGET ||
  "http://localhost:8000";

const API_ORIGIN = (() => {
  try {
    const u = new URL(RAW_API);
    const pathNoSlash = u.pathname.replace(/\/+$/, "");
    const basePath = pathNoSlash.replace(/\/api$/, "");
    return `${u.protocol}//${u.host}${basePath}`;
  } catch {
    return RAW_API.replace(/\/+$/, "").replace(/\/api$/, "");
  }
})();

function computeFunctionSeoFromInfo(info, slug, origin) {
  if (!info || typeof info !== "object") return null;
  const baseOrigin = String(origin || "").replace(/\/$/, "");
  const effectiveSlug = info.slug || slug;
  const url = `${baseOrigin}/f/${encodeURIComponent(effectiveSlug)}`;

  const descCandidate =
    info.description ||
    info.summary ||
    info?.latest_version?.manifest?.description ||
    info?.latest_version?.manifest?.summary ||
    info.readme ||
    "";
  const description =
    normalizeWhitespace(descCandidate) ||
    "Run, Publish & Monetize compute. API-first, agent-ready. Build functions, ship APIs, get paid.";

  

  let rawKeywords =
    info?.latest_version?.manifest?.keywords ||
    info?.keywords ||
    info?.tags ||
    [];
  if (!Array.isArray(rawKeywords)) {
    rawKeywords = String(rawKeywords)
      .split(/[,\n]/g)
      .map((s) => s.trim())
      .filter(Boolean);
  }
  const keywords = Array.from(new Set(rawKeywords.map((t) => String(t || "").trim()).filter(Boolean)));

  const visibility = String(info.visibility || info?.function?.visibility || "").toLowerCase();
  const robots = visibility === "unlisted" ? "noindex,nofollow" : "index,follow";
  const name = info.name || slug || "Function";
  const title = `${name} — Functory`;

  return {
    title,
    description,
    keywords,
    canonical: url,
    robots,
    preconnectHref: API_ORIGIN,
    openGraph: { url, type: "website", title, description, siteName: "Functory" },
    jsonLd: {
      "@context": "https://schema.org",
      "@type": "SoftwareApplication",
      name,
      description,
      applicationCategory: "DeveloperApplication",
      operatingSystem: "Any",
      url,
    },
    siteName: "Functory",
  };
}

async function getFunctionSeoIfNeeded(reqUrl, origin) {
  const m = (reqUrl || "").match(/^\/f\/([^/?#]+)/);
  if (!m) return null;
  const slug = decodeURIComponent(m[1]);
  try {
    const r = await fetch(`${API_ORIGIN}/f_page/${encodeURIComponent(slug)}`, {
      method: "GET",
      headers: { Accept: "application/json" },
    });
    if (!r.ok) return null;
    const info = await r.json();
    return computeFunctionSeoFromInfo(info, slug, origin);
  } catch {
    return null;
  }
}

// ---------- SEO pour une page profil /u/:handle ----------
function computeProfileSeoFromInfo(info, handle, origin, { isStaging }) {
  if (!info || typeof info !== "object") return null;

  const baseOrigin = origin.replace(/\/$/, "");
  const username = info.username || handle || "";
  const displayName = info.display_name || username || "User";
  const canonical = `${baseOrigin}/u/${encodeURIComponent(username || handle || "")}`;

  const followers = Number(info.followers_count || 0);
  const following = Number(info.following_count || 0);
  const fnCount   = Number(info.functions_count || 0);
  const bio = normalizeWhitespace(info.bio || "");
  const bioClipped = bio ? (bio.length > 140 ? bio.slice(0,139) + "…" : bio) : "";
  const at = username ? ` (@${username})` : "";

  const title = `${displayName}${at} — Functory`;
  const description =
    `${abbr(followers)} followers · ${abbr(following)} following · ` +
    `${abbr(fnCount)} ${fnCount === 1 ? "function" : "functions"}` +
    (bioClipped ? ` · “${bioClipped}”` : "");

  // Image OG (si on a un file_id côté backend)
  let ogImage = null;
  const fileId = info.avatar_file_id || null;
  if (fileId) ogImage = `${API_TARGET}/files/${encodeURIComponent(fileId)}`;

  // Staging → noindex
  const robots = isStaging ? "noindex,nofollow" : "index,follow";

  let preconnectHref = null;
  try { preconnectHref = new URL(API_TARGET).origin; } catch {}

  // JSON-LD (Person)
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Person",
    name: displayName,
    url: canonical,
    image: ogImage || undefined,
    description: bio || undefined,
    sameAs: info.website_url ? [info.website_url] : undefined,
  };

  return {
    title,
    description: description || DEFAULT_DESC,
    canonical,
    robots,
    preconnectHref: preconnectHref || undefined,
    openGraph: {
      url: canonical,
      type: "profile",
      title,
      description,
      siteName: "Functory",
      image: ogImage || undefined,
    },
    twitter: {
      card: "summary_large_image",
      title, description,
      image: ogImage || undefined,
    },
    jsonLd,
    siteName: "Functory",
  };
}

async function getProfileSeoIfNeeded(reqUrl, origin, { isStaging }) {
  if (typeof fetch !== "function") return null;
  try {
    const u = new URL(reqUrl, origin);
    const pathname = u.pathname || "/";
    const m = pathname.match(/^\/u\/([^/?#]+)/);
    if (!m) return null;
    const handle = decodeURIComponent(m[1]);
    const resp = await fetch(`${API_TARGET}/profiles/handle/${encodeURIComponent(handle)}`, {
      method: "GET", headers: { Accept: "application/json" },
    });
    if (!resp.ok) return null;
    const info = await resp.json();
    return computeProfileSeoFromInfo(info, handle, origin, { isStaging });
  } catch (err) {
    console.error("[SSR][SEO] failed to prefetch profile SEO:", err);
    return null;
  }
}

const app = express();
app.use(compression());
app.set("trust proxy", true);

// — en production, servir les assets précompilés —
if (isProd) {
  const dist = `${root}/dist/client`;
  app.use(express.static(dist, { maxAge: "1y", index: false }));
}

// — middleware SSR —
app.get("*", async (req, res, next) => {
  const pageContextInit = { urlOriginal: req.originalUrl };

  const pageContext = await renderPage(pageContextInit);
  const { httpResponse } = pageContext;

  if (!httpResponse) return next();

  const isHtml = String(httpResponse.contentType || "").includes("text/html");
  let body = httpResponse.body;

  if (isHtml && typeof body === "string") {
    // Origine publique (http/https + host correct derrière proxy)
    const origin = `${(req.headers["x-forwarded-proto"] || req.protocol || "http")}://${req.get("host")}`;
    const host = (req.get("host") || "").split(":")[0];
    const isStaging = /(^|\.)staging\./i.test(host);

    // Préfetch SEO spécifiques (fonction + profil) en parallèle
    const [fnSeo, profileSeo] = await Promise.all([
      getFunctionSeoIfNeeded(req.originalUrl, origin),
      getProfileSeoIfNeeded(req.originalUrl, origin, { isStaging }),
    ]);

    // La page concernée gagne (profil > fonction). Si aucune, ne touche pas le head.
    const mergedSeo = profileSeo || fnSeo || null;
    if (mergedSeo) {
      const head = buildHeadTagsFromSeo(mergedSeo);
      if (head) {
        body = stripExistingSeo(body).replace("</head>", `${head}\n  </head>`);
      }
    }
  }

  res.status(httpResponse.statusCode).set(httpResponse.contentType).send(body);
});

const port = process.env.PORT || 3000;
app.listen(port, () => {
  console.log(`✅ SSR server running on http://localhost:${port}`);
});
