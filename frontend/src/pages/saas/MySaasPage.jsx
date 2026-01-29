// src/pages/saas/MySaasPage.jsx
// Modern SaaS management page with fluid animations

import React, { useState, useCallback, useRef } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion, AnimatePresence, useInView } from "framer-motion";
import {
  Plus,
  ExternalLink,
  Trash2,
  RefreshCw,
  Eye,
  EyeOff,
  Sparkles,
  Zap,
  ArrowRight,
  MoreHorizontal,
  Globe,
  Layers,
  ChevronRight,
  Box,
  Check,
  X,
} from "lucide-react";

import { useAuth, useApi, apiFetch, useToast } from "@/app-ctx";

// Animation constants
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

const FADE_UP = {
  hidden: { opacity: 0, y: 30 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.6, ease: EASE_OUT_EXPO }
  }
};

const STAGGER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.08 } }
};

// Animated background pattern
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 overflow-hidden">
    <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(0,0,0,0.03),transparent)]" />
    <div
      className="absolute h-full w-full"
      style={{
        backgroundImage: `
          linear-gradient(to right, rgba(0,0,0,0.03) 1px, transparent 1px),
          linear-gradient(to bottom, rgba(0,0,0,0.03) 1px, transparent 1px)
        `,
        backgroundSize: '60px 60px',
        maskImage: 'radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)'
      }}
    />
    <motion.div
      animate={{
        y: [0, -20, 0],
        opacity: [0.3, 0.5, 0.3],
      }}
      transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
      className="absolute top-[10%] left-[10%] w-[300px] h-[300px] rounded-full bg-gradient-to-br from-black/[0.02] to-transparent blur-3xl"
    />
    <motion.div
      animate={{
        y: [0, 15, 0],
        opacity: [0.2, 0.4, 0.2],
      }}
      transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
      className="absolute top-[30%] right-[10%] w-[250px] h-[250px] rounded-full bg-gradient-to-bl from-black/[0.02] to-transparent blur-3xl"
    />
  </div>
);

// Empty state component
function EmptyState({ onCreateClick }) {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
      className="relative flex flex-col items-center justify-center py-24 md:py-32"
    >
      {/* Animated icon */}
      <motion.div
        initial={{ scale: 0, rotate: -10 }}
        animate={{ scale: 1, rotate: 0 }}
        transition={{ delay: 0.2, duration: 0.5, type: "spring", stiffness: 200 }}
        className="relative mb-8"
      >
        <motion.div
          animate={{
            boxShadow: [
              "0 0 0 0 rgba(0,0,0,0.1)",
              "0 0 0 20px rgba(0,0,0,0)",
              "0 0 0 0 rgba(0,0,0,0)"
            ]
          }}
          transition={{ duration: 2, repeat: Infinity }}
          className="w-24 h-24 rounded-3xl bg-neutral-100 flex items-center justify-center"
        >
          <Sparkles className="w-10 h-10 text-neutral-400" />
        </motion.div>

        {/* Floating particles */}
        {[...Array(3)].map((_, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, scale: 0 }}
            animate={{
              opacity: [0, 1, 0],
              scale: [0.5, 1, 0.5],
              y: [0, -40, -80],
              x: [(i - 1) * 20, (i - 1) * 30, (i - 1) * 40],
            }}
            transition={{
              duration: 2,
              repeat: Infinity,
              delay: i * 0.3,
              ease: "easeOut"
            }}
            className="absolute top-1/2 left-1/2 w-2 h-2 rounded-full bg-black"
          />
        ))}
      </motion.div>

      <motion.h2
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3, duration: 0.5 }}
        className="text-2xl md:text-3xl font-bold text-black mb-3 tracking-tight"
      >
        No SaaS products yet
      </motion.h2>

      <motion.p
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.4, duration: 0.5 }}
        className="text-neutral-500 text-center max-w-md mb-8 leading-relaxed"
      >
        Turn your Functory functions into standalone SaaS applications with
        custom branding, pricing plans, and AI-generated templates.
      </motion.p>

      <motion.button
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.5, duration: 0.5 }}
        whileHover={{ scale: 1.02, y: -2 }}
        whileTap={{ scale: 0.98 }}
        onClick={onCreateClick}
        className="h-14 px-8 rounded-full font-semibold bg-black text-white shadow-[0_10px_40px_-10px_rgba(0,0,0,0.4)] flex items-center gap-2 transition-all duration-300"
      >
        <Plus className="w-5 h-5" />
        Create Your First SaaS
      </motion.button>
    </motion.div>
  );
}

// SaaS Card component
function SaasCard({ saas, index, onDelete, onRegenerate, onTogglePublish, deletingId, regeneratingId, publishingId }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-5%" });
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40, scale: 0.95 }}
      animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
      transition={{ duration: 0.5, delay: index * 0.08, ease: EASE_OUT_EXPO }}
      whileHover={{ y: -4 }}
      className="group relative bg-white rounded-2xl border border-neutral-200 overflow-hidden transition-all duration-300 hover:border-neutral-300 hover:shadow-[0_20px_60px_-15px_rgba(0,0,0,0.1)]"
    >
      {/* Subtle gradient on hover */}
      <div className="absolute inset-0 bg-gradient-to-br from-neutral-50 to-white opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" />

      {/* Header */}
      <div className="relative p-6 pb-4">
        <div className="flex items-start justify-between gap-4">
          {/* Icon + Name */}
          <div className="flex items-start gap-4 flex-1 min-w-0">
            <motion.div
              whileHover={{ scale: 1.05, rotate: -5 }}
              transition={{ duration: 0.2 }}
              className="w-12 h-12 rounded-xl bg-neutral-100 flex items-center justify-center text-black group-hover:bg-black group-hover:text-white transition-all duration-300 shrink-0"
            >
              <Box className="w-5 h-5" />
            </motion.div>

            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-lg font-semibold text-black truncate">
                  {saas.name}
                </h3>

                {/* Status badges */}
                <div className="flex items-center gap-1.5">
                  {saas.is_published ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-black text-white uppercase tracking-wider">
                      <span className="w-1.5 h-1.5 rounded-full bg-white animate-pulse" />
                      Live
                    </span>
                  ) : (
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-neutral-100 text-neutral-500 uppercase tracking-wider">
                      Draft
                    </span>
                  )}

                  {!saas.has_template && (
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-amber-50 text-amber-600 uppercase tracking-wider">
                      No template
                    </span>
                  )}
                </div>
              </div>

              <p className="text-sm text-neutral-400 font-mono mt-1">
                /s/{saas.slug}
              </p>
            </div>
          </div>

          {/* Actions menu */}
          <div className="relative">
            <motion.button
              whileHover={{ scale: 1.1 }}
              whileTap={{ scale: 0.9 }}
              onClick={() => setMenuOpen(!menuOpen)}
              className="p-2 rounded-lg text-neutral-400 hover:text-black hover:bg-neutral-100 transition-colors"
            >
              <MoreHorizontal className="w-5 h-5" />
            </motion.button>

            <AnimatePresence>
              {menuOpen && (
                <>
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="fixed inset-0 z-40"
                    onClick={() => setMenuOpen(false)}
                  />
                  <motion.div
                    initial={{ opacity: 0, scale: 0.95, y: -10 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.95, y: -10 }}
                    transition={{ duration: 0.15 }}
                    className="absolute right-0 top-full mt-2 z-50 bg-white border border-neutral-200 rounded-xl shadow-xl py-2 min-w-[160px]"
                  >
                    {saas.is_published && saas.has_template && (
                      <a
                        href={`/s/${saas.slug}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={() => setMenuOpen(false)}
                        className="flex items-center gap-3 px-4 py-2.5 text-sm text-neutral-700 hover:bg-neutral-50 transition-colors"
                      >
                        <ExternalLink className="w-4 h-4" />
                        View Live
                      </a>
                    )}

                    <button
                      onClick={() => {
                        setMenuOpen(false);
                        onTogglePublish(saas.id, saas.is_published);
                      }}
                      disabled={publishingId === saas.id || !saas.has_template}
                      className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-neutral-700 hover:bg-neutral-50 transition-colors disabled:opacity-50"
                    >
                      {saas.is_published ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      {saas.is_published ? "Unpublish" : "Publish"}
                    </button>

                    <button
                      onClick={() => {
                        setMenuOpen(false);
                        onRegenerate(saas.id);
                      }}
                      disabled={regeneratingId === saas.id}
                      className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-neutral-700 hover:bg-neutral-50 transition-colors disabled:opacity-50"
                    >
                      <RefreshCw className={`w-4 h-4 ${regeneratingId === saas.id ? 'animate-spin' : ''}`} />
                      Regenerate
                    </button>

                    <div className="my-1.5 border-t border-neutral-100" />

                    <button
                      onClick={() => {
                        setMenuOpen(false);
                        onDelete(saas.id, saas.name);
                      }}
                      disabled={deletingId === saas.id}
                      className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-red-600 hover:bg-red-50 transition-colors disabled:opacity-50"
                    >
                      <Trash2 className="w-4 h-4" />
                      Delete
                    </button>
                  </motion.div>
                </>
              )}
            </AnimatePresence>
          </div>
        </div>
      </div>

      {/* Description */}
      {saas.description && (
        <div className="relative px-6 pb-4">
          <p className="text-sm text-neutral-500 line-clamp-2 leading-relaxed">
            {saas.description}
          </p>
        </div>
      )}

      {/* Stats bar */}
      <div className="relative px-6 py-4 border-t border-neutral-100 flex items-center justify-between">
        <div className="flex items-center gap-4 text-xs text-neutral-400">
          <div className="flex items-center gap-1.5">
            <Zap className="w-3.5 h-3.5" />
            <span>{saas.functions?.length || 0} functions</span>
          </div>
          <div className="flex items-center gap-1.5">
            <Layers className="w-3.5 h-3.5" />
            <span>{saas.plans?.length || 0} plans</span>
          </div>
        </div>

        {/* Quick actions */}
        <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity duration-300">
          {saas.is_published && saas.has_template && (
            <motion.a
              href={`/s/${saas.slug}`}
              target="_blank"
              rel="noopener noreferrer"
              whileHover={{ scale: 1.1 }}
              whileTap={{ scale: 0.9 }}
              className="p-2 rounded-lg text-neutral-400 hover:text-black hover:bg-neutral-100 transition-colors"
            >
              <ExternalLink className="w-4 h-4" />
            </motion.a>
          )}

          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={() => onRegenerate(saas.id)}
            disabled={regeneratingId === saas.id}
            className="p-2 rounded-lg text-neutral-400 hover:text-black hover:bg-neutral-100 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${regeneratingId === saas.id ? 'animate-spin' : ''}`} />
          </motion.button>
        </div>
      </div>

      {/* Hover indicator bar */}
      <motion.div
        initial={{ scaleX: 0 }}
        whileHover={{ scaleX: 1 }}
        transition={{ duration: 0.3 }}
        className="absolute bottom-0 left-0 right-0 h-0.5 bg-black origin-left"
      />
    </motion.div>
  );
}

// Stats card component
function StatsCard({ icon: Icon, label, value, delay = 0 }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true });

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay, ease: EASE_OUT_EXPO }}
      whileHover={{ y: -2, scale: 1.02 }}
      className="bg-white rounded-2xl border border-neutral-200 p-5 hover:border-neutral-300 hover:shadow-lg transition-all duration-300"
    >
      <div className="flex items-center gap-4">
        <div className="w-10 h-10 rounded-xl bg-neutral-100 flex items-center justify-center text-neutral-600">
          <Icon className="w-5 h-5" />
        </div>
        <div>
          <p className="text-2xl font-bold text-black">{value}</p>
          <p className="text-xs text-neutral-400 uppercase tracking-wider">{label}</p>
        </div>
      </div>
    </motion.div>
  );
}

// Main component
export default function MySaasPage() {
  const { jwt, me, meLoading } = useAuth();
  const { push } = useToast();
  const navigate = useNavigate();

  const { data, isLoading, error, refetch } = useApi("/api/saas", { jwt });

  const [deletingId, setDeletingId] = useState(null);
  const [regeneratingId, setRegeneratingId] = useState(null);
  const [publishingId, setPublishingId] = useState(null);

  const handleDelete = useCallback(async (id, name) => {
    if (!confirm(`Delete "${name}"? This cannot be undone.`)) return;

    setDeletingId(id);
    try {
      await apiFetch(`/api/saas/${id}`, { method: "DELETE", jwt });
      push("SaaS deleted successfully", "success");
      refetch();
    } catch (err) {
      push(err.message || "Failed to delete", "error");
    } finally {
      setDeletingId(null);
    }
  }, [jwt, push, refetch]);

  const handleRegenerate = useCallback(async (id) => {
    setRegeneratingId(id);
    try {
      await apiFetch(`/api/saas/${id}/regenerate`, { method: "POST", jwt });
      push("Template regenerated successfully", "success");
      refetch();
    } catch (err) {
      push(err.message || "Failed to regenerate template", "error");
    } finally {
      setRegeneratingId(null);
    }
  }, [jwt, push, refetch]);

  const handleTogglePublish = useCallback(async (id, currentlyPublished) => {
    setPublishingId(id);
    try {
      await apiFetch(`/api/saas/${id}/publish?publish=${!currentlyPublished}`, {
        method: "POST",
        jwt
      });
      push(currentlyPublished ? "SaaS unpublished" : "SaaS published!", "success");
      refetch();
    } catch (err) {
      push(err.message || "Failed to change publish status", "error");
    } finally {
      setPublishingId(null);
    }
  }, [jwt, push, refetch]);

  const products = data?.items || [];

  // Loading state
  if (meLoading || isLoading) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <motion.div
            animate={{ rotate: 360 }}
            transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
            className="w-10 h-10 border-2 border-neutral-200 border-t-black rounded-full"
          />
          <span className="text-sm text-neutral-400">Loading your SaaS products...</span>
        </motion.div>
      </div>
    );
  }

  // Not authenticated
  if (!me) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-center">
          <p className="text-neutral-600">Please log in to manage your SaaS products.</p>
        </div>
      </div>
    );
  }

  const publishedCount = products.filter(p => p.is_published).length;
  const totalFunctions = products.reduce((acc, p) => acc + (p.functions?.length || 0), 0);

  return (
    <div className="min-h-screen bg-neutral-50 relative">
      <GridPattern />

      {/* Header */}
      <div className="relative border-b border-neutral-200 bg-white/80 backdrop-blur-xl">
        <div className="max-w-6xl mx-auto px-6 py-8 md:py-12">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
            className="flex flex-col md:flex-row md:items-end justify-between gap-6"
          >
            <div>
              <motion.div
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.1, duration: 0.5 }}
                className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-neutral-200 bg-white text-xs font-medium text-neutral-500 mb-4"
              >
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-black opacity-40"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-black"></span>
                </span>
                Beta Feature
              </motion.div>

              <h1 className="text-3xl md:text-4xl font-bold tracking-tight text-black">
                My SaaS Products
              </h1>
              <p className="text-neutral-500 mt-2 max-w-lg">
                Build, deploy and monetize your AI-powered SaaS applications.
              </p>
            </div>

            <motion.button
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.3, duration: 0.5 }}
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => navigate("/saas/create")}
              className="h-12 px-6 rounded-full font-semibold bg-black text-white shadow-[0_10px_40px_-10px_rgba(0,0,0,0.3)] flex items-center gap-2 transition-all duration-300 shrink-0"
            >
              <Plus className="w-4 h-4" />
              Create SaaS
            </motion.button>
          </motion.div>
        </div>
      </div>

      {/* Main content */}
      <div className="max-w-6xl mx-auto px-6 py-8 md:py-12">
        {products.length === 0 ? (
          <EmptyState onCreateClick={() => navigate("/saas/create")} />
        ) : (
          <>
            {/* Stats row */}
            <motion.div
              initial="hidden"
              animate="visible"
              variants={STAGGER}
              className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8"
            >
              <StatsCard
                icon={Box}
                label="Total Products"
                value={products.length}
                delay={0}
              />
              <StatsCard
                icon={Globe}
                label="Published"
                value={publishedCount}
                delay={0.08}
              />
              <StatsCard
                icon={Zap}
                label="Functions"
                value={totalFunctions}
                delay={0.16}
              />
              <StatsCard
                icon={Layers}
                label="Plans"
                value={products.reduce((acc, p) => acc + (p.plans?.length || 0), 0)}
                delay={0.24}
              />
            </motion.div>

            {/* Products grid */}
            <div className="grid gap-4 md:grid-cols-2">
              {products.map((saas, index) => (
                <SaasCard
                  key={saas.id}
                  saas={saas}
                  index={index}
                  onDelete={handleDelete}
                  onRegenerate={handleRegenerate}
                  onTogglePublish={handleTogglePublish}
                  deletingId={deletingId}
                  regeneratingId={regeneratingId}
                  publishingId={publishingId}
                />
              ))}
            </div>

            {/* Quick tip */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.5, duration: 0.5 }}
              className="mt-12 p-6 rounded-2xl bg-neutral-100 border border-neutral-200"
            >
              <div className="flex items-start gap-4">
                <div className="w-10 h-10 rounded-xl bg-white flex items-center justify-center shrink-0">
                  <Sparkles className="w-5 h-5 text-neutral-600" />
                </div>
                <div>
                  <h3 className="font-semibold text-black mb-1">Pro tip</h3>
                  <p className="text-sm text-neutral-500 leading-relaxed">
                    The more detailed your SaaS description, the better the AI-generated template.
                    Include design preferences, layout ideas, and specific features you want.
                  </p>
                </div>
              </div>
            </motion.div>
          </>
        )}
      </div>
    </div>
  );
}
