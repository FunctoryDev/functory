// src/pages/MyFavoritesPage.jsx
import React, { useEffect, useState, useCallback } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion, AnimatePresence, useScroll, useTransform } from "framer-motion";
import {
  Heart, ArrowRight, Search, Loader2, HeartOff, Sparkles,
  Grid3X3, List, ChevronDown
} from "lucide-react";

import {
  Page, Button,
  apiFetch, useToast, cls, fmtInt,
  useAuth,
} from "@/App";

import { FunctionCard } from "./CatalogPage";

/* ============================================================================
   ANIMATION CONSTANTS (matching Home.jsx style)
============================================================================ */

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

// Firefox detection - blur animations kill perf on Firefox
const isFirefox = typeof navigator !== 'undefined' && navigator.userAgent.toLowerCase().includes('firefox');

const FADE_UP = {
  hidden: { opacity: 0, y: 40, ...(isFirefox ? {} : { filter: "blur(10px)" }) },
  visible: {
    opacity: 1,
    y: 0,
    ...(isFirefox ? {} : { filter: "blur(0px)" }),
    transition: {
      duration: 0.8,
      ease: EASE_OUT_EXPO
    }
  }
};

const FADE_UP_FAST = {
  hidden: { opacity: 0, y: 20 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.5, ease: EASE_OUT_EXPO }
  }
};

const SCALE_IN = {
  hidden: { opacity: 0, scale: 0.9, ...(isFirefox ? {} : { filter: "blur(10px)" }) },
  visible: {
    opacity: 1,
    scale: 1,
    ...(isFirefox ? {} : { filter: "blur(0px)" }),
    transition: { duration: 0.6, ease: EASE_OUT_EXPO }
  }
};

const STAGGER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.06 } }
};

const CARD_ANIM = {
  hidden: { opacity: 0, y: 30, scale: 0.95 },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { duration: 0.5, ease: EASE_OUT_EXPO }
  },
  exit: {
    opacity: 0,
    scale: 0.9,
    y: -20,
    transition: { duration: 0.3, ease: "easeIn" }
  }
};

/* ============================================================================
   VISUAL COMPONENTS (matching Home.jsx style)
============================================================================ */

const GridPattern = () => {
  const { scrollYProgress } = useScroll();
  const opacity = useTransform(scrollYProgress, [0, 0.3], [1, 0.3]);

  return (
    <motion.div style={{ opacity }} className="absolute inset-0 -z-10 h-full w-full overflow-hidden">
      {/* Animated gradient mesh */}
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(0,0,0,0.03),transparent)]" />

      {/* Grid lines */}
      <div
        className="absolute h-full w-full"
        style={{
          backgroundImage: `
            linear-gradient(to right, rgba(0,0,0,0.04) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(0,0,0,0.04) 1px, transparent 1px)
          `,
          backgroundSize: '40px 40px',
          maskImage: 'radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)'
        }}
      />

      {/* Floating orbs */}
      <motion.div
        animate={{
          y: [0, -30, 0],
          opacity: [0.3, 0.5, 0.3],
          scale: [1, 1.1, 1]
        }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-[5%] left-[5%] w-[200px] h-[200px] md:w-[400px] md:h-[400px] md:left-[15%] md:top-[10%] rounded-full bg-gradient-to-br from-rose-500/[0.05] to-transparent blur-3xl"
      />
      <motion.div
        animate={{
          y: [0, 20, 0],
          opacity: [0.2, 0.4, 0.2],
          scale: [1, 1.05, 1]
        }}
        transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
        className="absolute top-[20%] right-[5%] w-[150px] h-[150px] md:w-[300px] md:h-[300px] md:right-[10%] md:top-[30%] rounded-full bg-gradient-to-bl from-pink-500/[0.05] to-transparent blur-3xl"
      />
    </motion.div>
  );
};

// Animated counter for stats
const AnimatedCounter = ({ value, suffix = "" }) => {
  const [displayValue, setDisplayValue] = useState(0);

  useEffect(() => {
    const duration = 1000;
    const startTime = Date.now();
    const startValue = displayValue;

    const animate = () => {
      const elapsed = Date.now() - startTime;
      const progress = Math.min(elapsed / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplayValue(Math.round(startValue + (value - startValue) * eased));

      if (progress < 1) {
        requestAnimationFrame(animate);
      }
    };

    requestAnimationFrame(animate);
  }, [value]);

  return <span>{displayValue}{suffix}</span>;
};

/* ============================================================================
   MAIN PAGE COMPONENT
============================================================================ */

export default function MyFavoritesPage() {
  const { me, jwt } = useAuth();
  const { push } = useToast();
  const navigate = useNavigate();

  const [favorites, setFavorites] = useState([]);
  const [loading, setLoading] = useState(true);
  const [total, setTotal] = useState(0);
  const [nextOffset, setNextOffset] = useState(null);
  const [loadingMore, setLoadingMore] = useState(false);

  // Fetch favorites
  const fetchFavorites = useCallback(async (offset = 0, append = false) => {
    if (!jwt) return;
    try {
      const res = await apiFetch(`/favorites?limit=24&offset=${offset}`, { jwt });
      if (res) {
        if (append) {
          setFavorites(prev => [...prev, ...res.items]);
        } else {
          setFavorites(res.items || []);
        }
        setTotal(res.total || 0);
        setNextOffset(res.next_offset);
      }
    } catch (err) {
      console.error("Failed to fetch favorites:", err);
      push({ type: "error", message: "Failed to load favorites" });
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }, [push, jwt]);

  useEffect(() => {
    if (me && jwt) {
      fetchFavorites();
    } else {
      setLoading(false);
    }
  }, [me, jwt, fetchFavorites]);

  // Handle favorite toggle (remove from list when unfavorited)
  const handleToggleFavorite = useCallback((functionId, isFavorite) => {
    if (!isFavorite) {
      // Remove from local list with animation
      setFavorites(prev => prev.filter(f => f.id !== functionId));
      setTotal(prev => Math.max(0, prev - 1));
    }
  }, []);

  // Load more
  const handleLoadMore = () => {
    if (nextOffset !== null && !loadingMore) {
      setLoadingMore(true);
      fetchFavorites(nextOffset, true);
    }
  };

  // Not logged in - Beautiful sign-in prompt
  if (!me) {
    return (
      <Page hideHeader fullBleed>
        <div className="w-full min-h-screen bg-white selection:bg-rose-500 selection:text-white relative overflow-x-hidden">
          <GridPattern />

          <section className="relative pt-24 pb-32 md:pt-40 md:pb-48 min-h-[90vh] flex items-center">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10 w-full">
              <motion.div
                initial="hidden"
                animate="visible"
                variants={STAGGER}
                className="flex flex-col items-center text-center"
              >
                {/* Icon */}
                <motion.div
                  variants={SCALE_IN}
                  className="mb-8 relative"
                >
                  <div className="absolute inset-0 bg-rose-500/20 rounded-full blur-2xl scale-150" />
                  <div className="relative p-6 bg-gradient-to-br from-rose-50 to-pink-50 rounded-full border border-rose-100 shadow-xl shadow-rose-500/10">
                    <Heart size={48} className="text-rose-400" />
                  </div>
                </motion.div>

                {/* Title */}
                <motion.h1
                  variants={FADE_UP}
                  className="text-5xl md:text-7xl font-bold tracking-tighter text-black mb-6"
                >
                  My Favorites
                </motion.h1>

                {/* Subtitle */}
                <motion.p
                  variants={FADE_UP}
                  className="text-lg md:text-xl text-slate-500 mb-10 max-w-xl leading-relaxed"
                >
                  Sign in to save your favorite functions and access them quickly anytime.
                </motion.p>

                {/* CTA Button */}
                <motion.div variants={FADE_UP_FAST}>
                  <Link to="/auth" state={{ from: "/my-favorites" }}>
                    <Button className="h-14 px-10 text-lg rounded-full bg-black text-white hover:bg-slate-800 shadow-xl shadow-black/20 flex items-center gap-3 group transition-all duration-300 hover:-translate-y-1">
                      Sign in to continue
                      <ArrowRight size={20} className="group-hover:translate-x-1 transition-transform" />
                    </Button>
                  </Link>
                </motion.div>

                {/* Decorative cards */}
                <motion.div
                  variants={FADE_UP}
                  className="mt-20 grid grid-cols-3 gap-4 opacity-30"
                >
                  {[1, 2, 3].map((i) => (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, y: 20 }}
                      animate={{ opacity: 0.5, y: 0 }}
                      transition={{ delay: 0.5 + i * 0.1, duration: 0.5 }}
                      className="w-32 md:w-48 h-24 md:h-32 bg-gradient-to-br from-slate-100 to-slate-50 rounded-2xl border border-slate-200"
                    />
                  ))}
                </motion.div>
              </motion.div>
            </div>
          </section>
        </div>
      </Page>
    );
  }

  // Loading state - Premium skeleton
  if (loading) {
    return (
      <Page hideHeader fullBleed>
        <div className="w-full min-h-screen bg-white relative overflow-hidden">
          <GridPattern />

          <section className="relative pt-24 pb-32 md:pt-40 min-h-[90vh] flex items-center justify-center">
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              className="flex flex-col items-center gap-6"
            >
              <div className="relative">
                <div className="absolute inset-0 bg-rose-500/20 rounded-full blur-xl animate-pulse" />
                <div className="relative p-4 bg-white rounded-full shadow-lg">
                  <Loader2 size={40} className="text-rose-400 animate-spin" />
                </div>
              </div>
              <div className="text-center">
                <p className="text-lg font-semibold text-slate-700 mb-1">Loading your favorites</p>
                <p className="text-sm text-slate-400">Just a moment...</p>
              </div>
            </motion.div>
          </section>
        </div>
      </Page>
    );
  }

  // Empty state - Beautiful call to action
  if (favorites.length === 0) {
    return (
      <Page hideHeader fullBleed>
        <div className="w-full min-h-screen bg-white selection:bg-rose-500 selection:text-white relative overflow-x-hidden">
          <GridPattern />

          <section className="relative pt-24 pb-32 md:pt-40 md:pb-48 min-h-[90vh]">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10">
              <motion.div
                initial="hidden"
                animate="visible"
                variants={STAGGER}
                className="flex flex-col items-center text-center"
              >
                {/* Icon with glow */}
                <motion.div variants={SCALE_IN} className="mb-8 relative">
                  <div className="absolute inset-0 bg-rose-500/20 rounded-full blur-2xl scale-150 animate-pulse" />
                  <div className="relative p-6 bg-gradient-to-br from-rose-50 to-pink-50 rounded-full border border-rose-100 shadow-xl shadow-rose-500/10">
                    <HeartOff size={48} className="text-rose-300" />
                  </div>
                </motion.div>

                {/* Title */}
                <motion.h1
                  variants={FADE_UP}
                  className="text-5xl md:text-7xl font-bold tracking-tighter text-black mb-6"
                >
                  No favorites yet
                </motion.h1>

                {/* Subtitle */}
                <motion.p
                  variants={FADE_UP}
                  className="text-lg md:text-xl text-slate-500 mb-10 max-w-xl leading-relaxed"
                >
                  Start exploring the catalog and click the heart icon on any function to save it here for quick access.
                </motion.p>

                {/* CTA */}
                <motion.div variants={FADE_UP_FAST}>
                  <Link to="/catalog">
                    <Button className="h-14 px-10 text-lg rounded-full bg-black text-white hover:bg-slate-800 shadow-xl shadow-black/20 flex items-center gap-3 group transition-all duration-300 hover:-translate-y-1">
                      <Search size={20} />
                      Explore Catalog
                      <ArrowRight size={20} className="group-hover:translate-x-1 transition-transform" />
                    </Button>
                  </Link>
                </motion.div>

                {/* Visual hint */}
                <motion.div
                  variants={FADE_UP}
                  className="mt-16 flex items-center gap-3 text-slate-400"
                >
                  <div className="flex items-center gap-2 px-4 py-2 bg-slate-50 rounded-full border border-slate-100">
                    <Heart size={16} className="text-rose-400" />
                    <span className="text-sm font-medium">Click to favorite</span>
                  </div>
                </motion.div>

                {/* Decorative empty cards */}
                <motion.div
                  variants={FADE_UP}
                  className="mt-12 grid grid-cols-2 md:grid-cols-4 gap-4 opacity-30 max-w-3xl"
                >
                  {[1, 2, 3, 4].map((i) => (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, y: 20 }}
                      animate={{ opacity: 0.5, y: 0 }}
                      transition={{ delay: 0.5 + i * 0.1, duration: 0.5 }}
                      className="aspect-[4/3] bg-gradient-to-br from-slate-100 to-slate-50 rounded-2xl border border-slate-200 border-dashed"
                    />
                  ))}
                </motion.div>
              </motion.div>
            </div>
          </section>
        </div>
      </Page>
    );
  }

  // Favorites list - Premium grid layout
  return (
    <Page hideHeader fullBleed>
      <div className="w-full min-h-screen bg-white selection:bg-rose-500 selection:text-white relative overflow-x-hidden">
        <GridPattern />

        {/* Hero Header */}
        <section className="relative pt-16 pb-8 md:pt-24 md:pb-12">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10">
            <motion.div
              initial="hidden"
              animate="visible"
              variants={STAGGER}
              className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-8"
            >
              <div>
                {/* Badge */}
                <motion.div variants={FADE_UP_FAST} className="flex items-center gap-3 mb-4">
                  <div className="p-2.5 bg-gradient-to-br from-rose-50 to-pink-50 rounded-xl border border-rose-100 shadow-sm">
                    <Heart size={20} className="text-rose-500 fill-rose-500" />
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-rose-500 bg-rose-50 px-3 py-1 rounded-full">
                      <AnimatedCounter value={total} /> {total === 1 ? "function" : "functions"}
                    </span>
                    <span className="text-sm text-slate-400">saved</span>
                  </div>
                </motion.div>

                {/* Title */}
                <motion.h1
                  variants={FADE_UP}
                  className="text-4xl md:text-6xl font-bold tracking-tighter text-black mb-3"
                >
                  My Favorites
                </motion.h1>

                {/* Subtitle */}
                <motion.p
                  variants={FADE_UP}
                  className="text-base md:text-lg text-slate-500 max-w-lg"
                >
                  Your saved functions for quick access. Click the heart to remove from favorites.
                </motion.p>
              </div>

              {/* Action button */}
              <motion.div variants={FADE_UP_FAST} className="shrink-0">
                <Link to="/catalog">
                  <Button className="rounded-full px-6 py-3 text-base bg-slate-100 text-black hover:bg-slate-200 transition-all flex items-center gap-2 group shadow-sm hover:shadow-md">
                    <Search size={18} />
                    Explore More
                    <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" />
                  </Button>
                </Link>
              </motion.div>
            </motion.div>
          </div>
        </section>

        {/* Favorites Grid */}
        <section className="pb-24 relative z-10">
          <div className="max-w-7xl mx-auto px-4 sm:px-6">
            <motion.div
              initial="hidden"
              animate="visible"
              variants={STAGGER}
              className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6"
            >
              <AnimatePresence mode="popLayout">
                {favorites.map((item) => (
                  <motion.div
                    key={item.id}
                    variants={CARD_ANIM}
                    initial="hidden"
                    animate="visible"
                    exit="exit"
                    layout
                    className="h-full"
                  >
                    <FunctionCard
                      item={item}
                      isFavorite={true}
                      onToggleFavorite={handleToggleFavorite}
                      showFavoriteButton={true}
                    />
                  </motion.div>
                ))}
              </AnimatePresence>
            </motion.div>

            {/* Load More Button */}
            {nextOffset !== null && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.3 }}
                className="mt-16 flex justify-center"
              >
                <Button
                  onClick={handleLoadMore}
                  disabled={loadingMore}
                  className="h-14 px-10 rounded-full bg-white border-2 border-slate-200 text-black font-bold text-base hover:bg-slate-50 hover:border-slate-300 hover:shadow-xl transition-all flex items-center gap-3 disabled:opacity-50 group"
                >
                  {loadingMore ? (
                    <>
                      <Loader2 size={20} className="animate-spin" />
                      Loading...
                    </>
                  ) : (
                    <>
                      Load More
                      <ChevronDown size={20} className="group-hover:translate-y-1 transition-transform" />
                    </>
                  )}
                </Button>
              </motion.div>
            )}
          </div>
        </section>

        {/* Bottom CTA Section */}
        <section className="py-20 relative overflow-hidden">
          {/* Background */}
          <div className="absolute inset-0 bg-gradient-to-b from-slate-50 to-white" />
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_120%,rgba(244,63,94,0.05),transparent)]" />

          <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10">
            <motion.div
              initial={{ opacity: 0, y: 30 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
              className="relative"
            >
              {/* Card */}
              <div className="relative p-8 md:p-12 bg-white rounded-[2rem] border border-slate-200 shadow-2xl shadow-slate-200/50 overflow-hidden">
                {/* Decorative gradient */}
                <div className="absolute top-0 right-0 w-[400px] h-[400px] bg-gradient-to-bl from-rose-500/5 to-transparent rounded-full blur-3xl -translate-y-1/2 translate-x-1/2" />

                <div className="relative flex flex-col md:flex-row items-center justify-between gap-8">
                  <div className="flex items-center gap-5">
                    <div className="p-4 bg-gradient-to-br from-rose-50 to-pink-50 rounded-2xl border border-rose-100 shadow-lg shadow-rose-500/10">
                      <Sparkles size={32} className="text-rose-500" />
                    </div>
                    <div>
                      <h3 className="text-2xl md:text-3xl font-bold text-black mb-2">
                        Discover more functions
                      </h3>
                      <p className="text-slate-500 text-base md:text-lg">
                        Explore our catalog to find more powerful tools for your needs.
                      </p>
                    </div>
                  </div>
                  <Link to="/catalog" className="shrink-0 w-full md:w-auto">
                    <Button className="w-full md:w-auto h-14 px-10 rounded-full bg-black text-white font-bold text-lg hover:bg-slate-800 transition-all flex items-center justify-center gap-3 shadow-xl shadow-black/20 group hover:-translate-y-1">
                      Browse Catalog
                      <ArrowRight size={20} className="group-hover:translate-x-1 transition-transform" />
                    </Button>
                  </Link>
                </div>
              </div>
            </motion.div>
          </div>
        </section>
      </div>
    </Page>
  );
}
