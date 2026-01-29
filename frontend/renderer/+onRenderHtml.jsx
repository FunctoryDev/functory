// frontend/renderer/+onRenderHtml.jsx

import React from "react";
import { renderToString } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";

import App, { ToastProvider, AuthProvider } from "../src/App.jsx";
import { SettingsProvider } from "../src/settings.jsx";
import {
  DEFAULT_SEO,
  makeCanonical,
  computeRobotsFromPath,
  isStagingHost,
} from "../src/lib/seo.js";

function escapeHtml(str = "") {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&#39;");
}

export async function onRenderHtml(pageContext) {
  const base = "https://functory.dev";
  const url = new URL(pageContext.urlOriginal, base);

  const pathname = url.pathname || "/";
  const search = url.search || "";
  const origin = url.origin;

  globalThis.__SSR_HOST__ = url.hostname;

  const onStaging = isStagingHost(url.hostname);
  const canonical = makeCanonical(origin, pathname, search);
  const robots = onStaging
    ? "noindex,nofollow"
    : computeRobotsFromPath(pathname);

  const title =
    DEFAULT_SEO?.title || "Functory — Run, Publish & Monetize compute";
  const description =
    DEFAULT_SEO?.description ||
    "Run, Publish & Monetize compute. API-first, agent-ready. Build functions, ship APIs, get paid.";
  const keywords = (DEFAULT_SEO?.keywords || []).join(", ");

  const appHtml = renderToString(
    <React.StrictMode>
      <StaticRouter location={pageContext.urlOriginal}>
        <ToastProvider>
          <AuthProvider>
            <SettingsProvider>
              <App pageProps={pageContext.pageProps || {}} />
            </SettingsProvider>
          </AuthProvider>
        </ToastProvider>
      </StaticRouter>
    </React.StrictMode>
  );

  const documentHtml = `<!DOCTYPE html>
<html lang="fr" data-theme="light">
  <head>
    <meta charSet="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />

    <title>${escapeHtml(title)}</title>
    <meta name="description" content="${escapeHtml(description)}" />
    ${keywords
      ? `<meta name="keywords" content="${escapeHtml(keywords)}" />`
      : ""}
    <meta name="robots" content="${escapeHtml(robots)}" />
    <link rel="canonical" href="${escapeHtml(canonical)}" />

    <!-- Icons alignés avec index.html -->
    <link rel="icon" href="/favicon.ico">
    <link rel="icon" type="image/svg+xml" href="/favicon.svg" sizes="any">
    <link rel="icon" type="image/png" sizes="32x32" href="/favicon-32x32.png">
    <link rel="icon" type="image/png" sizes="16x16" href="/favicon-16x16.png">
    <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
    <link rel="mask-icon" href="/safari-pinned-tab.svg" color="#0f172a">
    <link rel="shortcut icon" href="/favicon.ico">
    <link rel="manifest" href="/site.webmanifest">
    <meta name="theme-color" content="#0f172a">

    <!-- vpssr injecte ici les <link>/<script> de build -->
  </head>
  <body class="min-h-screen bg-[var(--bg)] text-[var(--text)]">
    <div id="root">${appHtml}</div>
  </body>
</html>`;

  return { documentHtml };
}
