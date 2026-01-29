// src/pages/CatalogPage.jsx
import React, { useEffect, useState, useCallback, useRef } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Search, X, Zap, Cpu,
  TrendingUp, Wallet,
  LayoutGrid, Star,
  Heart, Flame, Clock
} from "lucide-react";

import {
  Button,
  apiFetch, useToast, useDebounce, cls, fmtInt,
  usePageProps, useAuth,
} from "@/App";

import { usePriceDisplay, useFx, useSettings } from "@/settings";
import { trackEvent } from "@/lib/analytics";
import { useSsrListPage } from "@/hooks/useSsrListPage";

// Hook to detect if we're on desktop (md breakpoint = 768px)
const useIsDesktop = () => {
  const [isDesktop, setIsDesktop] = useState(false);
  useEffect(() => {
    const checkDesktop = () => setIsDesktop(window.innerWidth >= 768);
    checkDesktop();
    window.addEventListener('resize', checkDesktop);
    return () => window.removeEventListener('resize', checkDesktop);
  }, []);
  return isDesktop;
};

/* ============================================================================
   LOGIC CONSTANTS
============================================================================ */
const PAGE_SIZE = 24;

const TABS = [
  { key: "all", label: "Explore", icon: LayoutGrid },
  { key: "t24", label: "Hot today", icon: Flame },
  { key: "t7", label: "This week", icon: Clock },
  { key: "ai", label: "AI & ML", icon: Cpu },
  { key: "utils", label: "Utilities", icon: Zap },
  { key: "finance", label: "Finance", icon: Wallet },
];

const CATEGORY_KEYWORD_MAP = {
  ai: "ai",
  utils: "utilities",
  finance: "finance",
};

/* ============================================================================
   BACKGROUND (Static - optimized for Safari performance)
============================================================================ */
const Background = () => {
  return (
    <div className="fixed inset-0 -z-10 overflow-hidden pointer-events-none">
      {/* Warm neutral gradient base */}
      <div className="absolute inset-0 bg-gradient-to-br from-stone-50 via-white to-neutral-50" />

      {/* Static blobs - no animations for better performance */}
      <div className="absolute -top-[20%] -right-[10%] w-[600px] h-[600px] rounded-full opacity-40">
        <div className="w-full h-full rounded-full bg-gradient-to-br from-stone-200/60 to-neutral-100/40 blur-[80px]" />
      </div>

      <div className="absolute top-[40%] -left-[10%] w-[500px] h-[500px] rounded-full opacity-35">
        <div className="w-full h-full rounded-full bg-gradient-to-tr from-neutral-200/50 to-stone-100/30 blur-[100px]" />
      </div>

      <div className="absolute bottom-[10%] right-[20%] w-[300px] h-[300px] rounded-full opacity-30">
        <div className="w-full h-full rounded-full bg-gradient-to-br from-neutral-200/40 to-stone-100/20 blur-[60px]" />
      </div>
    </div>
  );
};

/* ============================================================================
   HERO SECTION (Optimized - no scroll-based animations)
============================================================================ */
const HeroSection = ({ activeTab, isDev, isSearchFocused, children }) => {
  const isDesktop = useIsDesktop();
  const currentTab = TABS.find(t => t.key === activeTab) || TABS[0];

  // Only apply focus animations on desktop
  const isFocusActive = isSearchFocused && isDesktop;

  return (
    <section
      className={cls(
        "relative px-5 transition-all duration-300",
        isFocusActive ? "pt-16 pb-2" : "pt-32 pb-12"
      )}
    >
      <div className="text-center max-w-4xl mx-auto">

        {/* Badge */}
        <div
          className={cls(
            "inline-flex items-center gap-2 overflow-hidden transition-all duration-300",
            isFocusActive ? "opacity-0 h-0 mb-0" : "opacity-100 h-auto mb-8"
          )}
        >
          <div className="flex items-center gap-2 px-4 py-2 rounded-full bg-black text-white text-sm font-medium shadow-lg shadow-black/10">
            <currentTab.icon size={16} />
            <span>{currentTab.label}</span>
          </div>
        </div>

        {/* Main title */}
        <div
          className={cls(
            "transition-all duration-300",
            isFocusActive ? "mb-4" : "mb-6"
          )}
        >
          <h1
            className={cls(
              "font-bold tracking-tight text-black leading-[1.1] transition-all duration-300",
              isFocusActive ? "text-2xl" : "text-4xl sm:text-5xl md:text-6xl lg:text-7xl"
            )}
          >
            <span>Discover amazing</span>
            {isFocusActive ? " " : <br />}
            <span className="text-neutral-400">
              {isDev ? "functions" : "tools"}
            </span>
            {isFocusActive && activeTab !== "all" && (
              <span className="inline-flex items-center gap-1.5 ml-3 px-3 py-1 rounded-full bg-neutral-100 text-neutral-600 text-sm font-medium align-middle">
                <currentTab.icon size={14} />
                {currentTab.label}
              </span>
            )}
          </h1>
        </div>

        {/* Subtitle */}
        <p
          className={cls(
            "text-lg md:text-xl text-neutral-500 max-w-xl mx-auto leading-relaxed overflow-hidden transition-all duration-300",
            isFocusActive ? "opacity-0 h-0 mb-0" : "opacity-100 h-auto mb-10"
          )}
        >
          {isDev
            ? "Explore tools built by the community. Run them instantly via API or beautiful UI."
            : "Explore tools built by the community. Run them instantly."}
        </p>

        {children}
      </div>
    </section>
  );
};

/* ============================================================================
   SEARCH INPUT (Optimized - CSS transitions only)
============================================================================ */
const SearchInput = ({ value, onChange, onClear, onFocusChange }) => {
  const [isFocused, setIsFocused] = useState(false);
  const blurTimeoutRef = React.useRef(null);

  const handleFocus = () => {
    if (blurTimeoutRef.current) {
      clearTimeout(blurTimeoutRef.current);
      blurTimeoutRef.current = null;
    }
    setIsFocused(true);
    onFocusChange?.(true);
  };

  const handleBlur = () => {
    blurTimeoutRef.current = setTimeout(() => {
      setIsFocused(false);
      onFocusChange?.(false);
    }, 150);
  };

  useEffect(() => {
    return () => {
      if (blurTimeoutRef.current) {
        clearTimeout(blurTimeoutRef.current);
      }
    };
  }, []);

  return (
    <div className="relative w-full max-w-2xl mx-auto">
      <div
        className={cls(
          "relative flex items-center bg-white rounded-2xl transition-all duration-300",
          isFocused
            ? "shadow-xl shadow-black/5 ring-2 ring-black/10 scale-[1.02]"
            : "shadow-lg shadow-neutral-200/50 hover:shadow-xl hover:shadow-neutral-200/60"
        )}
      >
        <div className={cls(
          "pl-5 transition-colors duration-300",
          isFocused ? "text-black" : "text-neutral-400"
        )}>
          <Search size={22} strokeWidth={2} />
        </div>
        <input
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onFocus={handleFocus}
          onBlur={handleBlur}
          placeholder='Search functions or creators...'
          className="flex-1 bg-transparent border-none outline-none px-4 py-5 text-base md:text-lg text-black placeholder:text-neutral-400 font-medium"
        />
        {value && (
          <button
            onClick={onClear}
            className="p-2 mr-3 rounded-xl bg-neutral-100 hover:bg-neutral-200 text-neutral-500 hover:text-black transition-all duration-200"
          >
            <X size={18} />
          </button>
        )}
      </div>
    </div>
  );
};

/* ============================================================================
   TAB BAR (Optimized - CSS transitions only)
============================================================================ */
const TabBar = ({ tabs, activeTab, onTabChange, isSearchFocused }) => {
  const isDesktop = useIsDesktop();
  const isFocusActive = isSearchFocused && isDesktop;

  return (
    <div
      className={cls(
        "flex flex-wrap items-center justify-center gap-2 overflow-hidden transition-all duration-300",
        isFocusActive ? "opacity-0 h-0 mt-0" : "opacity-100 h-auto mt-8"
      )}
    >
      {tabs.map((t) => {
        const isActive = activeTab === t.key;
        const Icon = t.icon;
        return (
          <button
            key={t.key}
            onClick={() => onTabChange(t.key)}
            className={cls(
              "relative flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition-all duration-200",
              isActive
                ? "text-white bg-black shadow-lg shadow-black/10"
                : "text-neutral-600 hover:text-black hover:bg-white/80 bg-white/40 active:scale-95"
            )}
          >
            <Icon size={16} />
            {t.label}
          </button>
        );
      })}
    </div>
  );
};

/* ============================================================================
   RESULTS HEADER (Optimized)
============================================================================ */
const ResultsHeader = ({ count, loading }) => {
  return (
    <div className="flex items-center gap-4 mb-8">
      <div className="h-px flex-1 bg-gradient-to-r from-transparent via-neutral-200 to-transparent" />
      <span className="text-sm font-medium text-neutral-400 px-2">
        {loading ? (
          <span className="flex items-center gap-2">
            <span className="inline-block w-4 h-4 border-2 border-neutral-300 border-t-black rounded-full animate-spin" />
            Loading...
          </span>
        ) : (
          `${fmtInt(count)} function${count === 1 ? '' : 's'} found`
        )}
      </span>
      <div className="h-px flex-1 bg-gradient-to-r from-transparent via-neutral-200 to-transparent" />
    </div>
  );
};

/* ============================================================================
   EMPTY STATE (Optimized - no animations)
============================================================================ */
const EmptyState = () => (
  <div className="text-center py-20">
    <div className="inline-flex items-center justify-center h-20 w-20 rounded-3xl bg-neutral-100 mb-6">
      <Search size={32} strokeWidth={1.5} className="text-neutral-400" />
    </div>
    <h3 className="text-2xl font-bold text-black mb-3">No results found</h3>
    <p className="text-neutral-500 max-w-md mx-auto leading-relaxed">
      Try adjusting your search or explore different categories.
    </p>
  </div>
);

/* ============================================================================
   SKELETON LOADER (Optimized - CSS animations only)
============================================================================ */
const SkeletonGrid = () => (
  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
    {Array.from({ length: 6 }).map((_, i) => (
      <div
        key={i}
        className="relative h-[280px] rounded-3xl bg-white overflow-hidden shadow-sm"
      >
        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-neutral-100 to-transparent skeleton-shimmer" />
        <div className="p-6 space-y-4">
          <div className="h-12 w-12 rounded-2xl bg-neutral-100" />
          <div className="h-6 w-3/4 rounded-lg bg-neutral-100" />
          <div className="space-y-2">
            <div className="h-4 w-full rounded bg-neutral-100" />
            <div className="h-4 w-2/3 rounded bg-neutral-100" />
          </div>
        </div>
      </div>
    ))}
  </div>
);

/* ============================================================================
   MAIN PAGE COMPONENT
============================================================================ */
export default function CatalogPage() {
  const { push } = useToast();
  const { me, jwt } = useAuth();
  const { catalog: initialCatalog } = usePageProps() || {};
  const { settings } = useSettings();
  // Developer mode: true or undefined => full dev experience; false => simplified user mode
  const isDev = settings?.["ui.is_developer"] !== false;

  const [isSearchFocused, setIsSearchFocused] = useState(false);
  const [favoriteIds, setFavoriteIds] = useState(new Set());

  useEffect(() => {
    if (!me || !jwt) {
      setFavoriteIds(new Set());
      return;
    }
    apiFetch("/favorites/ids", { jwt })
      .then((res) => {
        if (res?.function_ids) {
          setFavoriteIds(new Set(res.function_ids));
        }
      })
      .catch((err) => console.error("Failed to fetch favorites:", err));
  }, [me, jwt]);

  const handleToggleFavorite = useCallback((functionId, isFavorite) => {
    setFavoriteIds((prev) => {
      const next = new Set(prev);
      if (isFavorite) next.add(functionId);
      else next.delete(functionId);
      return next;
    });
  }, []);

  const hasInitial = !!(
    initialCatalog &&
    Array.isArray(initialCatalog.initialItems) &&
    typeof initialCatalog.initialMode === "string"
  );

  const initialItems = hasInitial ? initialCatalog.initialItems : [];
  const initialNextOffset = hasInitial ? initialCatalog.initialNextOffset ?? null : null;
  const initialModeFromProps = hasInitial ? initialCatalog.initialMode : null;
  const initialQFromProps = hasInitial ? (initialCatalog.initialQ || "") : "";
  const initialTabFromProps = hasInitial ? (initialCatalog.initialTab || "all") : null;

  const [sp, setSp] = useSearchParams();
  const urlQ = sp.get("q") || "";
  const [q, setQ] = useState(urlQ || (hasInitial ? initialQFromProps : ""));
  const debouncedQ = useDebounce(q, 350);

  const urlTab = sp.get("tab");
  const inferredInitialTab = TABS.some((t) => t.key === urlTab) ? urlTab : "all";
  const [tab, setTab] = useState(initialTabFromProps || inferredInitialTab);

  useEffect(() => {
    const params = new URLSearchParams(sp.toString());
    if (debouncedQ?.trim()) params.set("q", debouncedQ.trim());
    else params.delete("q");
    if (tab === "all") params.delete("tab");
    else params.set("tab", tab);
    setSp(params, { replace: true });
  }, [debouncedQ, tab]);

  useEffect(() => {
    if (debouncedQ?.trim()) {
      trackEvent("search", { search_term: debouncedQ.trim() });
    }
  }, [debouncedQ]);

  useEffect(() => {
    if (tab !== "all") {
      trackEvent("catalog_filter", { filter: tab });
    }
  }, [tab]);

  const mode = computeMode(tab, debouncedQ);

  const {
    items,
    loading,
    nextOffset,
    loadMore,
  } = useSsrListPage({
    hasInitial,
    initialItems,
    initialNextOffset,
    initialModeFromProps,
    initialQFromProps,
    mode,
    debouncedQ,
    fetchFirst,
    fetchMore,
    push,
  });

  // Infinite scroll: auto-load when sentinel is visible
  const sentinelRef = useRef(null);
  const isLoadingMore = useRef(false);

  useEffect(() => {
    const sentinel = sentinelRef.current;
    if (!sentinel) return;

    const observer = new IntersectionObserver(
      async (entries) => {
        const entry = entries[0];
        if (entry.isIntersecting && nextOffset != null && !loading && !isLoadingMore.current) {
          isLoadingMore.current = true;
          try {
            await loadMore();
          } catch (e) {
            push(`Failed to load more: ${e?.message || e}`, "error");
          } finally {
            isLoadingMore.current = false;
          }
        }
      },
      {
        rootMargin: "200px", // Start loading 200px before the sentinel is visible
        threshold: 0,
      }
    );

    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [nextOffset, loading, loadMore, push]);

  const emptyState = !loading && items.length === 0;

  return (
    <div className="w-full min-h-screen overflow-x-hidden">
      <Background />

      {/* Hero */}
      <HeroSection activeTab={tab} isDev={isDev} isSearchFocused={isSearchFocused}>
        <SearchInput
          value={q}
          onChange={setQ}
          onClear={() => setQ("")}
          onFocusChange={setIsSearchFocused}
        />
        <TabBar
          tabs={TABS}
          activeTab={tab}
          onTabChange={setTab}
          isSearchFocused={isSearchFocused}
        />
      </HeroSection>

      {/* Results */}
      <div className="relative z-10 max-w-6xl mx-auto px-5 md:px-6 pb-32 pt-4">
        <ResultsHeader count={items.length} loading={loading && items.length === 0} />

        {loading && items.length === 0 ? (
          <SkeletonGrid />
        ) : emptyState ? (
          <EmptyState />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {items.map((it, idx) => {
              const key = isProfileItem(it)
                ? `p:${it.user_id || it.username || idx}`
                : `f:${it.id || it.slug || idx}`;
              return (
                <div key={key} className="h-full">
                  {isProfileItem(it) ? (
                    <ProfileCard item={it} />
                  ) : (
                    <FunctionCard
                      item={it}
                      isFavorite={favoriteIds.has(it.id)}
                      onToggleFavorite={handleToggleFavorite}
                    />
                  )}
                </div>
              );
            })}
          </div>
        )}

        {/* Infinite scroll sentinel */}
        {nextOffset != null && (
          <div ref={sentinelRef} className="mt-16 flex justify-center">
            <div className="h-8 w-8 border-3 border-neutral-200 border-t-black rounded-full animate-spin" />
          </div>
        )}

        {loading && items.length > 0 && !nextOffset && (
          <div className="mt-12 flex justify-center">
            <div className="h-8 w-8 border-3 border-neutral-200 border-t-black rounded-full animate-spin" />
          </div>
        )}
      </div>

      {/* CSS for skeleton shimmer */}
      <style>{`
        @keyframes shimmer {
          0% { transform: translateX(-100%); }
          100% { transform: translateX(100%); }
        }
        .skeleton-shimmer {
          animation: shimmer 1.5s infinite;
        }
      `}</style>
    </div>
  );
}

/* ============================================================================
   FUNCTION CARD
============================================================================ */
export function FunctionCard({ item, className = "", isFavorite = false, onToggleFavorite = null, showFavoriteButton = true }) {
  const { display, tokensText, tokensAmountInDisplay, tokenBase, tokenPrice } = usePriceDisplay();
  const { me, jwt } = useAuth();
  const fx = useFx();
  const ratingAvg = clamp(Number(item?.rating_avg_all ?? 0), 0, 5);
  const link = item?.id ? `/f/${encodeURIComponent(item.id)}` : "#";
  const [localFavorite, setLocalFavorite] = useState(isFavorite);
  const [isTogglingFavorite, setIsTogglingFavorite] = useState(false);

  // Creator info
  const creatorUsername = item?.owner_username || item?.creator_username || item?.username;
  const creatorLink = creatorUsername ? `/u/${encodeURIComponent(creatorUsername)}` : null;

  useEffect(() => {
    setLocalFavorite(isFavorite);
  }, [isFavorite]);

  const handleFavoriteClick = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!me || isTogglingFavorite) return;

    setIsTogglingFavorite(true);
    try {
      const res = await apiFetch(`/favorites/${item.id}/toggle`, { method: "POST", jwt });
      if (res?.is_favorite !== undefined) {
        setLocalFavorite(res.is_favorite);
        onToggleFavorite?.(item.id, res.is_favorite);
      }
    } catch (err) {
      console.error("Failed to toggle favorite:", err);
    } finally {
      setIsTogglingFavorite(false);
    }
  };

  const handleCreatorClick = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (creatorLink) {
      window.open(creatorLink, '_blank', 'noopener,noreferrer');
    }
  };

  const getPriceTag = () => {
    const mono = item?.monetization || {};
    const pricingMode = mono.pricing_mode || mono.mode || "fixed";

    // 🎯 Dynamic pricing: show summary if available, otherwise "Dynamic"
    if (pricingMode === "dynamic") {
      if (mono.pricing_summary) {
        // Remove "/run" suffix if present (e.g., "$0.10/run" -> "$0.10")
        return mono.pricing_summary.replace(/\/run$/i, "").trim();
      }
      return "Dynamic";
    }

    // Fixed pricing: show fixed + variable/s
    const fixedTok = Number(mono.price_fixed_tokens || 0) / 1000;
    const varTokPerSec = Number(mono.price_per_second_tokens || 0) / 1000;
    const BASELINE_USD = 0.001;

    let baselineDisplayAmount = NaN;
    if (display === "tokens") {
      const baseAmt = tokenBase === "USD" ? BASELINE_USD : fx.convert(BASELINE_USD, "USD", tokenBase);
      baselineDisplayAmount = Number.isFinite(baseAmt) && tokenPrice > 0 ? (baseAmt / tokenPrice) : NaN;
    } else {
      baselineDisplayAmount = fx.convert(BASELINE_USD, "USD", display);
    }

    const parts = [];
    if (fixedTok > 0) {
      parts.push(display === "tokens" ? `◆ ${fmtInt(Math.round(fixedTok))}` : tokensText(fixedTok));
    }

    let perSecNum = null;
    if (display === "tokens") {
      const a = Number.isFinite(varTokPerSec) ? varTokPerSec : 0;
      const b = Number.isFinite(baselineDisplayAmount) ? baselineDisplayAmount : 0;
      perSecNum = (Number.isFinite(a + b) ? (a + b) : 0);
      if (perSecNum > 0) parts.push(`◆ ${fmtInt(Math.round(perSecNum))}/s`);
    } else {
      const a = tokensAmountInDisplay(varTokPerSec);
      const b = Number.isFinite(baselineDisplayAmount) ? baselineDisplayAmount : 0;
      perSecNum = (Number.isFinite(a) ? a : 0) + b;
      if (perSecNum > 0) parts.push(`${fx.format(perSecNum, display)}/s`);
    }
    return parts.length > 0 ? parts.join(" + ") : "Free";
  };

  const desc = item.description || "No description provided.";
  const keywords = (item.keywords || []).slice(0, 2);

  return (
    <Link
      to={link}
      className={cls("block h-full no-underline hover:no-underline group", className)}
    >
      <article
        className={cls(
          "relative flex flex-col h-full rounded-3xl p-7 transition-all duration-500 ease-out",
          "bg-white border border-neutral-200/60",
          "hover:border-neutral-300",
          "hover:shadow-2xl hover:shadow-neutral-200/60",
          "hover:scale-[1.02]"
        )}
      >
        {/* Favorite Button */}
        {me && showFavoriteButton && (
          <button
            onClick={handleFavoriteClick}
            disabled={isTogglingFavorite}
            className={cls(
              "absolute top-5 right-5 z-10 p-2.5 rounded-xl transition-all duration-300",
              localFavorite
                ? "bg-neutral-100 text-black opacity-100 hover:bg-neutral-200"
                : "opacity-0 group-hover:opacity-100 bg-neutral-100 text-neutral-500 hover:bg-neutral-200 hover:text-black",
              isTogglingFavorite && "opacity-50 cursor-wait"
            )}
          >
            <Heart size={16} className={localFavorite ? "fill-black" : ""} />
          </button>
        )}

        {/* Header */}
        <div className="mb-4">
          <h3 className="text-xl font-semibold text-black transition-colors duration-300 mb-2 pr-10 line-clamp-1">
            {item.name || "function"}
          </h3>
          {creatorUsername && (
            <button
              onClick={handleCreatorClick}
              className="text-sm text-neutral-400 hover:text-black transition-colors duration-300"
            >
              @{creatorUsername}
            </button>
          )}
        </div>

        {/* Description */}
        <p className="flex-1 text-[15px] text-neutral-500 leading-relaxed line-clamp-3 mb-6">
          {desc}
        </p>

        {/* Footer */}
        <div className="mt-auto pt-5 border-t border-neutral-100">
          <div className="flex items-center justify-between gap-4">
            {/* Left: Rating + Tag */}
            <div className="flex items-center gap-3 overflow-hidden">
              {ratingAvg > 0 && (
                <div className="flex items-center gap-1.5 shrink-0">
                  <Star size={14} className="text-neutral-300 fill-current" />
                  <span className="text-sm font-medium text-neutral-400">
                    {ratingAvg.toFixed(1)}
                  </span>
                </div>
              )}
              {keywords.length > 0 && (
                <span className="text-sm text-neutral-400 truncate">
                  {keywords[0]}
                </span>
              )}
            </div>

            {/* Right: Price */}
            <span className="shrink-0 text-base font-semibold text-black">
              {getPriceTag()}
            </span>
          </div>
        </div>
      </article>
    </Link>
  );
}

/* ============================================================================
   PROFILE CARD (Optimized - CSS transitions only)
============================================================================ */
function ProfileCard({ item, className = "" }) {
  const username = item?.username || "user";
  const link = username ? `/u/${encodeURIComponent(username)}` : `/u/${encodeURIComponent(item?.user_id || "")}`;
  const desc = item.bio || "No bio available.";

  return (
    <Link
      to={link}
      className={cls("block h-full no-underline hover:no-underline group", className)}
    >
      <article
        className="relative flex flex-col h-full rounded-3xl bg-white p-6 shadow-sm hover:shadow-xl hover:shadow-neutral-200/60 transition-all duration-300 overflow-hidden hover:-translate-y-1"
      >
        {/* Accent line */}
        <div
          className="absolute top-0 left-0 right-0 h-1 bg-black origin-left scale-x-0 group-hover:scale-x-100 transition-transform duration-300"
        />

        {/* Header */}
        <div className="flex items-start justify-between mb-4">
          <div
            className="h-14 w-14 rounded-2xl bg-black flex items-center justify-center text-white font-bold text-xl transition-transform duration-200 group-hover:scale-105"
          >
            {username.charAt(0).toUpperCase()}
          </div>
          <span className="px-3 py-1.5 rounded-full text-xs font-semibold text-neutral-600 bg-neutral-100">
            Creator
          </span>
        </div>

        {/* Username */}
        <h3 className="text-lg font-bold text-black mb-2">
          @{username}
        </h3>

        {/* Bio */}
        <p className="flex-1 text-sm text-neutral-500 leading-relaxed line-clamp-2 mb-4">
          {desc}
        </p>

        {/* Footer */}
        <div className="mt-auto pt-4 border-t border-neutral-100 flex items-center justify-between text-sm">
          <span className="text-neutral-500">
            <span className="font-semibold text-black">{fmtInt(item.followers_count || 0)}</span> followers
          </span>
          <span className="font-bold text-black">
            {fmtInt(item.functions_monetized_count || 0)} functions
          </span>
        </div>
      </article>
    </Link>
  );
}

/* ============================================================================
   LOGIC HELPERS
============================================================================ */

function isProfileItem(it) {
  if ((it?.kind || "").toLowerCase() === "profile") return true;
  return !!it?.username && !it?.name && !it?.monetization;
}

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

async function fetchFirst({ mode, q }) {
  if (mode === "all") {
    const url = `/catalog/search?limit=${PAGE_SIZE}&offset=0&q=`;
    const res = await apiFetch(url, { method: "GET" });
    return shape(res, "all");
  }
  if (mode === "search") {
    const url = `/catalog/search?q=${encodeURIComponent((q || "").trim())}&limit=${PAGE_SIZE}&offset=0`;
    const res = await apiFetch(url, { method: "GET" });
    return shape(res, "search");
  }
  if (mode === "trending-24h" || mode === "trending-7d") {
    const days = mode === "trending-24h" ? 1 : 7;
    const url = `/catalog/trending/cached?days=${encodeURIComponent(days)}&limit=${PAGE_SIZE}&offset=0`;
    const res = await apiFetch(url, { method: "GET" });
    return shape(res, mode);
  }
  const catKey = mode.replace("category-", "");
  const keyword = CATEGORY_KEYWORD_MAP[catKey] || catKey;
  const params = new URLSearchParams();
  params.set("keyword", keyword);
  params.set("limit", String(PAGE_SIZE));
  params.set("offset", "0");
  if ((q || "").trim()) params.set("q", (q || "").trim());
  const res = await apiFetch(`/catalog/search?${params.toString()}`, { method: "GET" });
  return shape(res, mode);
}

async function fetchMore({ mode, q, offset }) {
  if (mode === "all") {
    const url = `/catalog/search?limit=${PAGE_SIZE}&offset=${encodeURIComponent(offset || 0)}&q=`;
    const res = await apiFetch(url, { method: "GET" });
    return shape(res, "all");
  }
  if (mode === "search") {
    const url = `/catalog/search?q=${encodeURIComponent(q || "")}&limit=${PAGE_SIZE}&offset=${encodeURIComponent(offset || 0)}`;
    const res = await apiFetch(url, { method: "GET" });
    return shape(res, "search");
  }
  if (mode === "trending-24h" || mode === "trending-7d") {
    const days = mode === "trending-24h" ? 1 : 7;
    const url = `/catalog/trending/cached?days=${encodeURIComponent(days)}&limit=${PAGE_SIZE}&offset=${encodeURIComponent(offset || 0)}`;
    const res = await apiFetch(url, { method: "GET" });
    return shape(res, mode);
  }
  const catKey = mode.replace("category-", "");
  const keyword = CATEGORY_KEYWORD_MAP[catKey] || catKey;
  const params = new URLSearchParams();
  params.set("keyword", keyword);
  params.set("limit", String(PAGE_SIZE));
  params.set("offset", String(offset || 0));
  if ((q || "").trim()) params.set("q", (q || "").trim());
  const res = await apiFetch(`/catalog/search?${params.toString()}`, { method: "GET" });
  return shape(res, mode);
}

function shape(res, mode) {
  return {
    mode,
    items: Array.isArray(res?.items) ? res.items : [],
    nextOffset: res?.next_offset ?? null,
  };
}

function clamp(n, a, b) {
  return Math.min(Math.max(n, a), b);
}
