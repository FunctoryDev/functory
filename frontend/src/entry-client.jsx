// frontend/src/entry-client.jsx

// 0) Sync token/apiKey depuis le hash AVANT React (même logique que dans main.jsx)
(function syncAuthFromHash() {
  if (typeof window === "undefined") return;
  const hash = window.location.hash || "";
  if (!hash || hash.length < 2) return;
  const params = new URLSearchParams(hash.slice(1));
  const token = params.get("token");
  const apiKey = params.get("apiKey");
  try {
    if (token) localStorage.setItem("jwt", JSON.stringify(token));
    if (token && !apiKey) localStorage.removeItem("apiKey");
    if (apiKey) localStorage.setItem("apiKey", JSON.stringify(apiKey));
  } catch {}
  if (token || apiKey) {
    window.history.replaceState(
      null,
      "",
      window.location.pathname + window.location.search
    );
  }
})();

import React from "react";
import { hydrateRoot, createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import "./index.css";
import "./css/landing.css";
import "./css/components.css";

import App, { ToastProvider, AuthProvider } from "./App.jsx";
import { SettingsProvider } from "./settings.jsx";
import makeDroppable from "./lib/makeDroppable";

const container = document.getElementById("root");

// NEW: hydrate pageProps depuis le SSR (si dispo)
const initialPageProps =
  typeof window !== "undefined" && window.__PAGE_PROPS__
    ? window.__PAGE_PROPS__
    : {};

const app = (
  <React.StrictMode>
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <SettingsProvider>
            <App pageProps={initialPageProps} />
          </SettingsProvider>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  </React.StrictMode>
);

// Optionnel : nettoyer après usage
if (typeof window !== "undefined") {
  try {
    delete window.__PAGE_PROPS__;
  } catch {}
}

// Si SSR a injecté du HTML → hydrate, sinon → render classique (dev)
if (container && container.hasChildNodes()) {
  hydrateRoot(container, app);
} else if (container) {
  createRoot(container).render(app);
}

// === DnD global (reprend exactement ce que tu avais dans main.jsx)
function attachFileDnD() {
  document.querySelectorAll('input[type="file"]').forEach((el) => {
    if (!el.__dndInstalled) makeDroppable(el);
  });
}

if (document.readyState === "loading") {
  document.addEventListener(
    "DOMContentLoaded",
    () => setTimeout(attachFileDnD, 0),
    { once: true }
  );
} else {
  setTimeout(attachFileDnD, 0);
}

const mo = new MutationObserver(() => attachFileDnD());
mo.observe(document.body, { childList: true, subtree: true });

const isFileDrag = (e) => {
  const types = e?.dataTransfer?.types;
  return (
    types &&
    (types.includes ? types.includes("Files") : types.indexOf("Files") >= 0)
  );
};

window.addEventListener("dragover", (e) => {
  if (isFileDrag(e)) e.preventDefault();
});

window.addEventListener("drop", (e) => {
  if (isFileDrag(e)) {
    const onInput =
      e.target?.closest && e.target.closest('input[type="file"]');
    if (!onInput) e.preventDefault();
  }
});
