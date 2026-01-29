// frontend/renderer/+onBeforeRender.js

import { backendURL } from "../src/lib/config.js";

const PAGE_SIZE = 24;

const TABS = [
  { key: "all", label: "All" },
  { key: "t24", label: "🔥 Trending 24h" },
  { key: "t7", label: "Trending 7d" },
  { key: "ai", label: "AI" },
  { key: "utils", label: "Utils" },
  { key: "finance", label: "Finance" },
];

function computeMode(tabKey, q) {
  const hasQuery = !!(q && q.trim());
  switch (tabKey) {
    case "t24": return "trending-24h";
    case "t7": return "trending-7d";
    case "ai": return "category-ai";
    case "utils": return "category-utils";
    case "finance": return "category-finance";
    case "all":
    default:
      return hasQuery ? "search" : "all";
  }
}

function shape(res, mode) {
  return {
    mode,
    items: Array.isArray(res?.items) ? res.items : [],
    nextOffset: res?.next_offset ?? null,
  };
}

async function fetchJson(path) {
  const url = backendURL(path);
  const res = await fetch(url, {
    headers: { accept: "application/json" },
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`SSR catalog fetch failed (${res.status}): ${text || url}`);
  }
  return res.json();
}

async function fetchFirstSSR({ mode, q }) {
  if (mode === "all") {
    const url = `/catalog/search?limit=${PAGE_SIZE}&offset=0&q=`;
    const res = await fetchJson(url);
    return shape(res, "all");
  }
  if (mode === "search") {
    const url = `/catalog/search?q=${encodeURIComponent((q || "").trim())}&limit=${PAGE_SIZE}&offset=0`;
    const res = await fetchJson(url);
    return shape(res, "search");
  }
  if (mode === "trending-24h" || mode === "trending-7d") {
    const days = mode === "trending-24h" ? 1 : 7;
    const url = `/catalog/trending?days=${encodeURIComponent(days)}&limit=${PAGE_SIZE}&offset=0`;
    const res = await fetchJson(url);
    return shape(res, mode);
  }
  // catégories via keywords + q combiné
  const cat = mode.replace("category-", "");
  const params = new URLSearchParams();
  params.set("keyword", cat);
  params.set("limit", String(PAGE_SIZE));
  params.set("offset", "0");
  if ((q || "").trim()) params.set("q", (q || "").trim());
  const res = await fetchJson(`/catalog/search?${params.toString()}`);
  return shape(res, mode);
}

export async function onBeforeRender(pageContext) {
  // On se donne une base pour construire l’URL (obligatoire côté Node)
  const base = "https://functory.dev";
  const url = new URL(pageContext.urlOriginal, base);

  if (url.pathname !== "/catalog") {
    // Pour toutes les autres pages : pas de data loader
    return {};
  }

  const sp = url.searchParams;
  const urlTab = sp.get("tab");
  const q = sp.get("q") || "";

  const tab = TABS.some((t) => t.key === urlTab) ? urlTab : "all";
  const mode = computeMode(tab, q);

  let initial;
  try {
    initial = await fetchFirstSSR({ mode, q });
  } catch (e) {
    console.error("[SSR catalog] failed:", e);
    // En cas de fail, pas de crash de la page : on laisse le client faire le fetch
    return {};
  }

  const prevPageProps = pageContext.pageProps || {};

  return {
    pageContext: {
      ...pageContext,
      pageProps: {
        ...prevPageProps,
        catalog: {
          initialItems: initial.items,
          initialNextOffset: initial.nextOffset,
          initialMode: initial.mode,
          initialQ: q || "",
          initialTab: tab,
        },
      },
    },
  };
}
