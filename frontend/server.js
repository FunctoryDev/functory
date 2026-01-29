// frontend/server.js

import fs from "node:fs";
import path from "node:path";
import express from "express";
import compression from "compression";
import { fileURLToPath } from "node:url";
import { createProxyMiddleware } from "http-proxy-middleware";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const isProd = process.env.NODE_ENV === "production";
const resolve = (p) => path.resolve(__dirname, p);

// Backend cible (FastAPI)
const RAW_API_TARGET =
  process.env.API_TARGET ||
  process.env.SSR_API_BASE_URL ||
  process.env.PUBLIC_API_BASE_URL ||
  process.env.API_BASE_URL ||
  "http://localhost:8000";
const API_TARGET = String(RAW_API_TARGET).replace(/\/+$/, "");
// Si API_TARGET se termine par /api, on garde aussi la racine pour le proxy /api
const API_TARGET_ROOT = API_TARGET.replace(/\/api$/, "");

// Fallback SEO (mêmes valeurs que DEFAULT_SEO côté front)
const DEFAULT_TITLE = "Functory — Run, Publish & Monetize compute";
const DEFAULT_DESC =
  "Run, Publish & Monetize compute. API-first, agent-ready. Build functions, ship APIs, get paid.";

// ----------------- Helpers SEO -----------------

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function normalizeWhitespace(s) {
  return String(s || "").replace(/\s+/g, " ").trim();
}

// 🔹 Sérialisation safe pour injection inline dans un <script>
function serializeForScript(value) {
  const json = JSON.stringify(value) || "null";
  return json
    .replace(/</g, "\\u003c")    // évite </script> accidentels
    .replace(/-->/g, "--\\>");   // évite de casser d'éventuels commentaires HTML
}

function stripExistingSeo(html) {
  return html
    // Title
    .replace(/<title>.*?<\/title>/is, "")
    // Meta de base
    .replace(/<meta\s+name="description"[^>]*>\s*/gi, "")
    .replace(/<meta\s+name="keywords"[^>]*>\s*/gi, "")
    .replace(/<meta\s+name="robots"[^>]*>\s*/gi, "")
    .replace(/<meta\s+name="googlebot"[^>]*>\s*/gi, "")
    .replace(/<meta\s+name="bingbot"[^>]*>\s*/gi, "")
    // Open Graph
    .replace(/<meta\s+property="og:[^"]*"[^>]*>\s*/gi, "")
    // Twitter
    .replace(/<meta\s+name="twitter:[^"]*"[^>]*>\s*/gi, "")
    // Canonical + hints
    .replace(/<link\s+rel="canonical"[^>]*>\s*/gi, "")
    .replace(/<link\s+rel="preconnect"[^>]*>\s*/gi, "")
    .replace(/<link\s+rel="dns-prefetch"[^>]*>\s*/gi, "")
    // JSON-LD SEO générés côté client/SSR (ceux marqués data-seo-id)
    .replace(
      /<script\s+type="application\/ld\+json"[^>]*data-seo-id="(?:seo-jsonld-\d+|organization|website)"[^>]*>[\s\S]*?<\/script>\s*/gi,
      ""
    );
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

  // Title
  if (title) {
    tags += `  <title>${escapeHtml(title)}</title>\n`;
  }

  // Description
  if (description) {
    tags += `  <meta name="description" content="${escapeHtml(
      description
    )}">\n`;
  }

  // Keywords
  if (Array.isArray(keywords) && keywords.length) {
    tags += `  <meta name="keywords" content="${escapeHtml(
      keywords.join(", ")
    )}">\n`;
  }

  // Robots + bots
  if (robots) {
    const r = escapeHtml(robots);
    tags += `  <meta name="robots" content="${r}">\n`;
    tags += `  <meta name="googlebot" content="${r}">\n`;
    tags += `  <meta name="bingbot" content="${r}">\n`;
  }

  // Canonical
  if (canonical) {
    tags += `  <link rel="canonical" href="${escapeHtml(canonical)}">\n`;
  }

  // Preconnect / DNS prefetch
  if (preconnectHref) {
    const hrefEsc = escapeHtml(preconnectHref);
    tags += `  <link rel="preconnect" href="${hrefEsc}" crossorigin>\n`;
    tags += `  <link rel="dns-prefetch" href="${hrefEsc}">\n`;
  }

  // Open Graph
  if (openGraph.type) {
    tags += `  <meta property="og:type" content="${escapeHtml(
      openGraph.type
    )}">\n`;
  }
  if (openGraph.title || title) {
    tags += `  <meta property="og:title" content="${escapeHtml(
      openGraph.title || title
    )}">\n`;
  }
  if (openGraph.description || description) {
    tags += `  <meta property="og:description" content="${escapeHtml(
      openGraph.description || description
    )}">\n`;
  }
  if (openGraph.url || canonical) {
    tags += `  <meta property="og:url" content="${escapeHtml(
      openGraph.url || canonical
    )}">\n`;
  }
  if (openGraph.siteName || siteName) {
    tags += `  <meta property="og:site_name" content="${escapeHtml(
      openGraph.siteName || siteName
    )}">\n`;
  }
  if (openGraph.image) {
    tags += `  <meta property="og:image" content="${escapeHtml(
      openGraph.image
    )}">\n`;
  }

  // Twitter
  if (twitter.card || true) {
    tags += `  <meta name="twitter:card" content="${escapeHtml(
      twitter.card || "summary_large_image"
    )}">\n`;
  }
  if (twitter.title || title) {
    tags += `  <meta name="twitter:title" content="${escapeHtml(
      twitter.title || title
    )}">\n`;
  }
  if (twitter.description || description) {
    tags += `  <meta name="twitter:description" content="${escapeHtml(
      twitter.description || description
    )}">\n`;
  }
  if (twitter.image) {
    tags += `  <meta name="twitter:image" content="${escapeHtml(
      twitter.image
    )}">\n`;
  }

  // JSON-LD
  if (jsonLd) {
    const arr = Array.isArray(jsonLd) ? jsonLd : [jsonLd];
    arr.forEach((obj, i) => {
      try {
        const json = JSON.stringify(obj);
        tags += `  <script type="application/ld+json" data-seo-id="seo-jsonld-${i}">${json}</script>\n`;
      } catch {
        // ignore
      }
    });
  }

  return tags.trim() ? tags : "";
}

// SEO pour une function publique depuis /f_page/:slug
function computeFunctionSeoFromInfo(info, slug, origin) {
  if (!info || typeof info !== "object") return null;

  const baseOrigin = origin.replace(/\/$/, "");
  const effectiveSlug = info.slug || slug;
  const url = `${baseOrigin}/f/${encodeURIComponent(effectiveSlug)}`;

  // Description : on pioche dans plusieurs champs possibles
  const descCandidate =
    info.description ||
    info.summary ||
    (info.latest_version &&
      info.latest_version.manifest &&
      (info.latest_version.manifest.description ||
        info.latest_version.manifest.summary)) ||
    info.readme ||
    "";

  const description =
    normalizeWhitespace(descCandidate) || DEFAULT_DESC;

  // Keywords / tags
  let rawKeywords =
    (info.latest_version &&
      info.latest_version.manifest &&
      info.latest_version.manifest.keywords) ||
    info.keywords ||
    info.tags ||
    [];

  if (!Array.isArray(rawKeywords)) {
    rawKeywords = String(rawKeywords)
      .split(/[,\n]/g)
      .map((s) => s.trim())
      .filter(Boolean);
  }

  const keywords = Array.from(
    new Set(
      rawKeywords.map((t) => String(t || "").trim()).filter(Boolean)
    )
  );

  // Visibility -> robots
  const visibility =
    String(
      info.visibility ||
        (info.function && info.function.visibility) ||
        ""
    ).toLowerCase();

  const isUnlisted = visibility === "unlisted";
  const robots = isUnlisted ? "noindex,nofollow" : "index,follow";

  // Title
  const name = info.name || slug || "Function";
  const title = `${name} — Functory`;

  // JSON-LD minimal
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name,
    description,
    applicationCategory: "DeveloperApplication",
    operatingSystem: "Any",
    url,
  };

  let preconnectHref = null;
  try {
    preconnectHref = new URL(API_TARGET).origin;
  } catch {
    // noop
  }

  return {
    title,
    description,
    keywords,
    canonical: url,
    robots,
    preconnectHref: preconnectHref || undefined,
    openGraph: {
      url,
      type: "website",
      title,
      description,
      siteName: "Functory",
    },
    jsonLd,
    siteName: "Functory",
  };
}

async function getFunctionSeoIfNeeded(reqUrl, origin) {
  if (typeof fetch !== "function") return null;

  try {
    const u = new URL(reqUrl, origin);
    const pathname = u.pathname || "/";
    const m = pathname.match(/^\/f\/([^/?#]+)/);
    if (!m) return null;

    const slug = decodeURIComponent(m[1]);

    const resp = await fetch(
      `${API_TARGET}/f_page/${encodeURIComponent(slug)}`,
      {
        method: "GET",
        headers: { Accept: "application/json" },
      }
    );

    if (!resp.ok) return null;

    const info = await resp.json();
    return computeFunctionSeoFromInfo(info, slug, origin);
  } catch (err) {
    console.error("[SSR][SEO] failed to prefetch function SEO:", err);
    return null;
  }
}

// ----------------- Serveur principal -----------------

async function start() {
  const app = express();
  app.use(compression());
  app.set("trust proxy", true);

  // Healthcheck SSR
  app.get("/healthz", (req, res) => {
    res.status(200).json({ status: "ok", ssr: true });
  });

  // 1) Proxy direct du préfixe /api vers la RACINE (évite /api/api/*)
  app.use(
    "/api",
    createProxyMiddleware({
      target: API_TARGET_ROOT || API_TARGET,
      changeOrigin: true,
      logLevel: "silent",
    })
  );

  // 2) Conveniences qui vivent côté backend sous /api/*,
  //    mais qu'on expose à la racine côté front pour simplicité.
  //    On les envoie vers API_TARGET (qui finit en général par /api).
  app.use(
    [
      "/f_page",         // public function page
      "/me",             // ✅ corrige "Failed to load profile."
      "/functions",      // endpoints fonctions
      "/gateway",        // submit/run
      "/auth",           // couvre /auth/oidc, /auth/login, /auth/logout
      "/__debug",
      "/openapi.json",
      "/openapi.yaml",
      "/v0",
      "/webhooks",
      "/health",
    ],
    createProxyMiddleware({
      target: API_TARGET,
      changeOrigin: true,
      logLevel: "silent",
    })
  );

  let vite;
  let template;
  let render; // fonction SSR (prod)

  if (!isProd) {
    const { createServer } = await import("vite");
    vite = await createServer({
      root: __dirname,
      server: { middlewareMode: true },
      appType: "custom",
    });
    app.use(vite.middlewares);
  } else {
    app.use(
      express.static(resolve("dist"), {
        index: false,
        maxAge: "1y",
      })
    );
    template = fs.readFileSync(resolve("dist/index.html"), "utf-8");
    const ssr = await import("./dist/server/entry-server.js");
    render = ssr.render;
  }

  // SSR handler
  app.use("*", async (req, res, next) => {
    try {
      const url = req.originalUrl || "/";
      const hostHeader = req.get("host") || "localhost:3000";
      const proto =
        req.headers["x-forwarded-proto"] ||
        req.protocol ||
        "http";
      const origin = `${proto}://${hostHeader}`;
      const hostName = hostHeader.split(":")[0] || hostHeader;

      // Préfetch SEO spécifique (ex: /f/:slug)
      const fnSeoPromise = getFunctionSeoIfNeeded(url, origin);

      // Reset globals par requête (utilisés par SEO.js côté SSR si présent)
      globalThis.__SSR_SEO__ = undefined;
      globalThis.__SSR_HOST__ = hostName;
      globalThis.__SSR_ORIGIN__ = origin;

      let appHtml = "";
      let legacyHeadTags = "";
      let html;

      if (!isProd) {
        let tpl = fs.readFileSync(resolve("index.html"), "utf-8");
        tpl = await vite.transformIndexHtml(url, tpl);

        const { render: devRender } = await vite.ssrLoadModule(
          "/src/entry-server.jsx"
        );
        const result = await devRender({ url, host: hostName, origin });

        if (typeof result === "string") {
          appHtml = result;
        } else if (result && typeof result === "object") {
          appHtml = result.appHtml || "";
          legacyHeadTags = result.headTags || "";
        }

        html = tpl.replace("<!--ssr-outlet-->", appHtml);
      } else {
        const result = await render({ url, host: hostName, origin });

        if (typeof result === "string") {
          appHtml = result;
        } else if (result && typeof result === "object") {
          appHtml = result.appHtml || "";
          legacyHeadTags = result.headTags || "";
        }

        html = template.replace("<!--ssr-outlet-->", appHtml);
      }

      // SEO venant potentiellement de <SEO /> côté React (si tu as ajouté la logique SSR)
      const reactSeo = globalThis.__SSR_SEO__ || {};

      // SEO préfetché pour /f/:slug
      const fnSeo = await fnSeoPromise;

      // Merge : le SEO spécifique function override le global
      const mergedSeo = {
        ...reactSeo,
        ...(fnSeo || {}),
      };

      const seoHead = buildHeadTagsFromSeo(mergedSeo);
      let finalHead = "";

      if (seoHead) {
        finalHead = seoHead;
      } else if (legacyHeadTags) {
        // fallback compat si jamais entry-server renvoie déjà des headTags
        finalHead = legacyHeadTags;
      }

      if (finalHead) {
        html = stripExistingSeo(html);
        html = html.replace("</head>", `${finalHead}\n  </head>`);
      }

      // 🔹 Injecte les pageProps SSR dans la page (consommés par entry-client.jsx)
      const pageProps = globalThis.__SSR_PAGE_PROPS__;
      if (pageProps && typeof pageProps === "object" && Object.keys(pageProps).length > 0) {
        const json = serializeForScript(pageProps);
        const inlineScript = `  <script>window.__PAGE_PROPS__ = ${json};</script>\n`;
        html = html.replace("</body>", `${inlineScript}</body>`);
      }

      res.status(200).set("Content-Type", "text/html").end(html);
    } catch (e) {
      if (!isProd && vite) vite.ssrFixStacktrace(e);
      console.error(e);
      next(e);
    } finally {
      try {
        delete globalThis.__SSR_SEO__;
        delete globalThis.__SSR_HOST__;
        delete globalThis.__SSR_ORIGIN__;
        delete globalThis.__SSR_PAGE_PROPS__;
      } catch {
        // noop
      }
    }
  });

  const port = process.env.SSR_PORT || 3000;
  app.listen(port, () => {
    console.log(
      `✅ SSR server running on http://localhost:${port} (prod=${isProd}, api=${API_TARGET})`
    );
  });
}

start();
