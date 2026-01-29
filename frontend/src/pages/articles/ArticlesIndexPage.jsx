// src/pages/ArticlesIndexPage.jsx
import React from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import { Page, fmtDate, usePageProps, cls } from "@/App"; // J'ai retiré SkeletonCard pour utiliser une version custom "Bento"
import { fetchArticlesIndex } from "@/lib/articles";
import { SEO, makeCanonical } from "@/lib/seo";
import { motion, AnimatePresence } from "framer-motion";
import { 
  Sparkles, ArrowRight, Clock, Calendar, 
  Search, Hash, Zap, BookOpen 
} from "lucide-react";

/* --------------------------- Helpers --------------------------- */

function stripHtml(s) {
  return (s || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

function deriveExcerptFromHtml(html) {
  if (!html) return "";
  const m = html.match(/<p[^>]*>([\s\S]*?)<\/p>/i);
  let txt = m ? stripHtml(m[1]) : stripHtml(html);
  if (txt.length > 180) txt = txt.slice(0, 177) + "…";
  return txt;
}

function readingMinutesFromHtml(html) {
  const wc = stripHtml(html || "").split(/\s+/).filter(Boolean).length;
  return wc ? Math.max(1, Math.round(wc / 200)) : null;
}

function enrichArticle(a) {
  const excerpt =
    a.excerpt ||
    a.meta_description ||
    deriveExcerptFromHtml(a.html || "");
  const readMins =
    a.reading_minutes || readingMinutesFromHtml(a.html || "");
  return { ...a, excerpt, _readMins: readMins };
}

const PAGE_SIZE = 30;

/* --------------------------- Design Atoms --------------------------- */

// Fond grille identique à la Home
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-white">
     <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
     <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/50 to-white pointer-events-none" />
  </div>
);

// Animations Framer Motion
const FADE_UP = {
  hidden: { opacity: 0, y: 20 },
  visible: { 
    opacity: 1, 
    y: 0, 
    transition: { duration: 0.4, ease: "easeOut" } 
  }
};

const STAGGER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.08 } }
};

// Skeleton Loader Custom "Bento Style"
const BentoSkeleton = () => (
  <div className="rounded-[2rem] border border-slate-100 bg-white p-6 h-[280px] flex flex-col justify-between animate-pulse">
    <div className="space-y-4">
      <div className="h-6 w-3/4 bg-slate-100 rounded-md" />
      <div className="h-4 w-full bg-slate-50 rounded-md" />
      <div className="h-4 w-2/3 bg-slate-50 rounded-md" />
    </div>
    <div className="flex gap-2">
       <div className="h-6 w-16 bg-slate-100 rounded-full" />
       <div className="h-6 w-12 bg-slate-100 rounded-full" />
    </div>
  </div>
);

/* --------------------------- Page --------------------------- */

export default function ArticlesIndexPage() {
  const { articlesIndex } = usePageProps();
  const initialItems = Array.isArray(articlesIndex?.items)
    ? articlesIndex.items.map(enrichArticle)
    : [];

  const { category: categorySlug } = useParams();
  const activeCategorySlug = categorySlug || null;
  
  const ssrCategorySlug =
    typeof articlesIndex?.categorySlug === "string" &&
    articlesIndex.categorySlug
      ? articlesIndex.categorySlug
      : null;

  const hasInitial =
    initialItems.length > 0 &&
    (
      (activeCategorySlug === null && ssrCategorySlug === null) ||
      (activeCategorySlug && activeCategorySlug === ssrCategorySlug)
    );

  const [loading, setLoading] = React.useState(() => !hasInitial);
  const [items, setItems] = React.useState(() =>
    hasInitial ? initialItems : []
  );

  const initialCategories = Array.isArray(articlesIndex?.categories)
    ? articlesIndex.categories
    : [];
  const initialTotal =
    typeof articlesIndex?.total === "number"
      ? articlesIndex.total
      : initialItems.length;
  const [categories, setCategories] = React.useState(
    () => initialCategories
  );

  const [allTotalCount, setAllTotalCount] = React.useState(
    () => (typeof initialTotal === "number" ? initialTotal : 0)
  );
  const [totalCount, setTotalCount] = React.useState(
    () => (typeof initialTotal === "number" ? initialTotal : 0)
  );
  const [offset, setOffset] = React.useState(() =>
    hasInitial ? initialItems.length : 0
  );
  const [loadingMore, setLoadingMore] = React.useState(false);

  const canonical = makeCanonical(
    "https://functory.dev",
    activeCategorySlug ? `/b/ideas/t/${activeCategorySlug}` : "/b/ideas",
    ""
  );

  React.useEffect(() => {
    if (hasInitial) return;

    (async () => {
      setLoading(true);
      try {
        const params = activeCategorySlug
          ? {
              limit: PAGE_SIZE,
              offset: 0,
              categorySlug: activeCategorySlug,
            }
          : {
              categorySlug: undefined,
            };

        const { items: fetched, categories, total } =
          await fetchArticlesIndex(params);
        const enriched = fetched.map(enrichArticle);
        setItems(enriched);
        setCategories(Array.isArray(categories) ? categories : []);
        setTotalCount(
          typeof total === "number" ? total : enriched.length
        );
        if (!activeCategorySlug) {
          setAllTotalCount((prev) =>
            prev && prev > 0
              ? prev
              : typeof total === "number"
                ? total
                : enriched.length
          );
        }
        setOffset(enriched.length);
      } finally {
        setLoading(false);
      }
    })();
  }, [hasInitial, activeCategorySlug]);

  const sortedItems = React.useMemo(() => {
    const copy = [...items];
    copy.sort((a, b) => {
      const ta = new Date(a.published_at || 0).getTime();
      const tb = new Date(b.published_at || 0).getTime();
      if (tb !== ta) return tb - ta;
      const sa = String(a.slug || "");
      const sb = String(b.slug || "");
      return sb.localeCompare(sa);
    });
    return copy;
  }, [items]);

  const filteredItems = React.useMemo(() => {
    if (!activeCategorySlug) return sortedItems;
    return sortedItems.filter((a) => {
      if (Array.isArray(a.category_slugs) && a.category_slugs.length) {
        return a.category_slugs.includes(activeCategorySlug);
      }
      const rawCats = Array.isArray(a.categories) && a.categories.length
        ? a.categories
        : Array.isArray(a.tags)
          ? a.tags
          : a.category
            ? [a.category]
            : [];
      if (!rawCats.length) return false;
      return rawCats.some((raw) => {
        const slug = String(raw || "")
          .toLowerCase()
          .normalize("NFD")
          .replace(/[\u0300-\u036f]/g, "")
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/^-+|-+$/g, "");
        return slug === activeCategorySlug;
      });
    });
  }, [sortedItems, activeCategorySlug]);

  const navigate = useNavigate();

  const handleGetLucky = React.useCallback(() => {
    const pool = filteredItems.length ? filteredItems : sortedItems;
    if (!pool.length) return;

    let lastSlug = null;
    try {
      if (typeof window !== "undefined") {
        lastSlug = window.localStorage.getItem("functory:lastLuckyArticle");
      }
    } catch {}

    let picked = null;
    if (pool.length === 1) {
      picked = pool[0];
    } else {
      for (let i = 0; i < 5; i++) {
        const candidate =
          pool[Math.floor(Math.random() * pool.length)];
        if (!candidate?.slug) continue;
        if (!lastSlug || candidate.slug !== lastSlug) {
          picked = candidate;
          break;
        }
      }
      if (!picked) {
        picked = pool[0];
      }
    }

    if (picked?.slug) {
      try {
        if (typeof window !== "undefined") {
          window.localStorage.setItem("functory:lastLuckyArticle", picked.slug);
        }
      } catch {}
      navigate(`/b/ideas/${picked.slug}`);
    }
  }, [filteredItems, sortedItems, navigate]);

  const [visibleCount, setVisibleCount] = React.useState(PAGE_SIZE);

  React.useEffect(() => {
    setVisibleCount(PAGE_SIZE);
  }, [activeCategorySlug, filteredItems.length]);

  const visibleItems = React.useMemo(
    () => filteredItems.slice(0, visibleCount),
    [filteredItems, visibleCount]
  );

  const handleLoadMore = React.useCallback(async () => {
    if (loadingMore) return;
    setLoadingMore(true);
    try {
      const { items: fetched, categories, total } = await fetchArticlesIndex({
        limit: PAGE_SIZE,
        offset,
        categorySlug: activeCategorySlug || undefined,
      });
      const enriched = fetched.map(enrichArticle);

      setItems((prev) => {
        const existing = new Set(prev.map((x) => x.slug));
        const merged = [...prev];
        for (const art of enriched) {
          if (!existing.has(art.slug)) {
            merged.push(art);
            existing.add(art.slug);
          }
        }
        return merged;
      });

      setCategories(Array.isArray(categories) ? categories : []);
      setTotalCount(typeof total === "number" ? total : totalCount);
      setOffset((prev) => prev + enriched.length);
      setVisibleCount((n) => n + enriched.length);
    } finally {
      setLoadingMore(false);
    }
  }, [loadingMore, offset, totalCount, activeCategorySlug]);

  // Loading View
  if (loading) {
    return (
      <Page hideHeader>
        <SEO
          title="Function Ideas Blog — Functory"
          description="A curated list of function ideas for developers. Discover code examples, tutorials, and inspiration for your next serverless project."
          canonical={canonical}
        />
        <div className="relative min-h-screen w-full bg-white pt-24 pb-20 px-4 sm:px-6">
          <GridPattern />
          <div className="max-w-7xl mx-auto space-y-12">
             <div className="flex flex-col items-center text-center space-y-6">
                <div className="h-12 w-64 bg-slate-100 rounded-full animate-pulse" />
                <div className="h-4 w-96 bg-slate-50 rounded-full animate-pulse" />
             </div>
             <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
               {Array.from({ length: 6 }).map((_, i) => <BentoSkeleton key={i} />)}
             </div>
          </div>
        </div>
      </Page>
    );
  }

  // --- RENDER PRINCIPAL ---
  return (
    <Page hideHeader>
    <SEO
          title="Function Ideas Blog — Functory"
          description="A curated list of function ideas for developers. Discover code examples, tutorials, and inspiration for your next serverless project."
          canonical={canonical}
        />
    
    <div className="relative min-h-screen w-full bg-white pt-24 pb-20 overflow-x-hidden selection:bg-sky-500 selection:text-white">
      <GridPattern />
      
      {/* Decorative Gradients (Fixed position for perf in Firefox) */}
      <div className="fixed top-[-10%] left-[-10%] w-[500px] h-[500px] bg-sky-500/5 rounded-full blur-[100px] pointer-events-none mix-blend-multiply transform-gpu translate-z-0" />
      <div className="fixed bottom-[-10%] right-[-10%] w-[500px] h-[500px] bg-slate-200/40 rounded-full blur-[100px] pointer-events-none mix-blend-multiply transform-gpu translate-z-0" />

      <div className="relative z-10 max-w-4xl mx-auto px-4 sm:px-6">
        
        {/* HEADER HERO */}
        <motion.div 
          initial="hidden" animate="visible" variants={FADE_UP}
          className="flex flex-col items-center text-center mb-16 md:mb-24"
        >
          <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/80 px-4 py-1.5 text-sm font-medium text-slate-600 backdrop-blur-sm shadow-sm mb-6">
            <BookOpen size={16} className="text-black" />
            <span className="tracking-wide">Blog & Resources</span>
          </div>

          <h1 className="text-5xl md:text-7xl font-bold tracking-tighter text-black mb-6 text-balance">
            Function Ideas <br/>
            <span className="bg-clip-text text-transparent bg-gradient-to-r from-black via-slate-600 to-black">
              & Engineering
            </span>
          </h1>
          
          <p className="max-w-2xl text-lg md:text-xl text-slate-500 leading-relaxed font-light mb-10">
            A curated list of function ideas for devs whose imagination is currently returning <span className="font-mono bg-slate-100 px-1 py-0.5 rounded text-slate-800 text-base">null</span>.
          </p>

          <button
            onClick={handleGetLucky}
            className="group relative inline-flex items-center justify-center gap-3 bg-black text-white px-8 py-4 rounded-full text-lg font-bold shadow-xl shadow-slate-200 hover:bg-slate-900 hover:-translate-y-1 hover:shadow-2xl transition-all duration-300"
          >
            <Sparkles size={20} className="text-yellow-300 fill-yellow-300" />
            <span>I'm Feeling Lucky</span>
            <ArrowRight size={18} className="opacity-0 -ml-4 group-hover:opacity-100 group-hover:ml-0 transition-all duration-300" />
          </button>
        </motion.div>


        {/* FILTER BAR (Stickyish style but static for simpler UX) */}
        {categories.length > 0 && (
          <motion.div 
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="mb-12"
          >
            <div className="flex flex-col items-center gap-4">
              <h2 className="text-xs font-bold uppercase tracking-widest text-slate-400">
                Browse by Topic
              </h2>
              <div className="flex flex-wrap justify-center gap-2.5">
                <Link
                  to="/b/ideas"
                  className={cls(
                    "relative inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-medium transition-all duration-300",
                    !activeCategorySlug
                      ? "bg-black text-white border-black shadow-lg shadow-black/10 scale-105"
                      : "bg-white text-slate-600 border-slate-200 hover:border-slate-300 hover:bg-slate-50"
                  )}
                >
                  <Search size={14} className={!activeCategorySlug ? "text-white" : "text-slate-400"} />
                  <span>All</span>
                  <span className={cls("text-xs py-0.5 px-1.5 rounded-full ml-1", !activeCategorySlug ? "bg-white/20 text-white" : "bg-slate-100 text-slate-500")}>
                    {allTotalCount}
                  </span>
                </Link>

                {categories.map((cat) => {
                   const isActive = activeCategorySlug === cat.slug;
                   return (
                    <Link
                      key={cat.slug}
                      to={`/b/ideas/t/${encodeURIComponent(cat.slug)}`}
                      className={cls(
                        "inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-medium transition-all duration-300 transform-gpu",
                        isActive
                          ? "bg-black text-white border-black shadow-lg shadow-black/10 scale-105"
                          : "bg-white text-slate-600 border-slate-200 hover:border-slate-300 hover:bg-slate-50 hover:-translate-y-0.5"
                      )}
                    >
                      <span>{cat.label}</span>
                      {isActive && <span className="absolute -top-1 -right-1 h-2.5 w-2.5 bg-sky-500 rounded-full animate-pulse border border-white" />}
                    </Link>
                  );
                })}
              </div>
            </div>
          </motion.div>
        )}

        {/* ARTICLES GRID (Bento Style) */}
        <motion.div 
          variants={STAGGER}
          initial="hidden"
          animate="visible"
          className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3"
        >
          {visibleItems.map((a) => (
            <motion.div key={a.slug} variants={FADE_UP} className="h-full">
              <Link
                to={`/b/ideas/${a.slug}`}
                className="group relative flex flex-col justify-between h-full rounded-[2rem] border border-slate-200 bg-white p-7 transition-all duration-300 hover:border-black/30 hover:shadow-2xl hover:shadow-slate-200/50 hover:-translate-y-1 overflow-hidden transform-gpu"
              >
                {/* Hover Glow Effect */}
                <div className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-slate-50 opacity-0 group-hover:opacity-100 transition-opacity duration-500 blur-3xl pointer-events-none" />
                
                <div className="relative z-10 flex flex-col h-full">
                  {/* Header: Date & Read Time */}
                  <div className="flex items-center justify-between text-xs font-medium text-slate-400 mb-5">
                     {a.published_at && (
                    <div className="flex items-center gap-1.5">
                          <Calendar size={12} />
                          {fmtDate(a.published_at)}
                      </div>
                    )}
                     {a._readMins && (
                       <div className="flex items-center gap-1.5 bg-slate-50 px-2 py-1 rounded-full border border-slate-100">
                          <Clock size={12} />
                          {a._readMins} min
                       </div>
                     )}
                  </div>

                  {/* Title */}
                  <h3 className="text-xl font-bold tracking-tight text-black mb-3 group-hover:underline decoration-2 underline-offset-4 decoration-sky-500/50 transition-all">
                    {a.title}
                  </h3>

                  {/* Excerpt */}
                  <p className="text-sm text-slate-500 leading-relaxed line-clamp-3 mb-6 flex-grow">
                    {a.excerpt}
                  </p>

                  {/* Footer: Tags & Arrow */}
                  <div className="mt-auto pt-6 border-t border-slate-100 flex items-center justify-between">
                     <div className="flex items-center gap-2 overflow-hidden">
                        {a.tags?.slice(0, 2).map((tag, i) => (
                           <span key={i} className="inline-flex items-center text-[10px] uppercase font-bold tracking-wider text-slate-500 bg-slate-50 px-2 py-1 rounded-md border border-slate-100">
                              <Hash size={10} className="mr-1 opacity-50" />
                              {tag}
                           </span>
                        ))}
                     </div>
                     <div className="h-8 w-8 rounded-full bg-slate-50 border border-slate-200 flex items-center justify-center text-slate-400 group-hover:bg-black group-hover:text-white group-hover:border-black transition-colors duration-300">
                        <ArrowRight size={14} className="-ml-0.5" />
                     </div>
                  </div>
                </div>
              </Link>
            </motion.div>
          ))}
        </motion.div>

        {/* Load More & Empty States */}
        <div className="mt-16 text-center">
          {loadingMore && (
             <div className="inline-flex items-center gap-2 text-slate-400 animate-pulse">
                <div className="h-2 w-2 bg-slate-400 rounded-full animate-bounce" />
                <div className="h-2 w-2 bg-slate-400 rounded-full animate-bounce delay-75" />
                <div className="h-2 w-2 bg-slate-400 rounded-full animate-bounce delay-150" />
             </div>
          )}
          
          {!loadingMore && visibleItems.length < totalCount && (
            <button
              type="button"
              onClick={handleLoadMore}
              className="group inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-8 py-3 text-sm font-bold text-slate-700 shadow-sm hover:border-slate-300 hover:bg-slate-50 active:scale-95 transition-all"
            >
              <span>Load more articles</span>
              <ArrowRight size={14} className="group-hover:translate-x-1 transition-transform" />
            </button>
          )}

          {!loadingMore && !filteredItems.length && (
             <motion.div 
               initial={{ opacity: 0 }} animate={{ opacity: 1 }}
               className="py-12 border border-dashed border-slate-200 rounded-[2rem] bg-slate-50/50"
             >
                <div className="mx-auto h-12 w-12 text-slate-300 mb-3">
                   <Search size={48} strokeWidth={1} />
                </div>
                <p className="text-slate-500">No articles found in this category.</p>
                <button 
                  onClick={() => navigate('/b/ideas')}
                  className="mt-4 text-sm font-bold text-black hover:underline"
                >
                  Clear filters
                </button>
             </motion.div>
          )}
        </div>

      </div>
    </div>
    </Page>
  );
}