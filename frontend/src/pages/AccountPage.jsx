// src/pages/AccountPage.jsx
import React, { useState, useMemo, useRef } from "react";
import { motion, AnimatePresence, useScroll, useTransform } from "framer-motion";
import {
  useAuth, useApi, apiFetch,
  Page, CopyButton,
  shortId
} from "../App";
import { useLocalNotification } from "@/components/EditorNotification";
import { SEO, makeCanonical } from "@/lib/seo";

// Icons
import {
  Key, Plus, Trash2, Check, Copy, Shield, Zap,
  Lock, Eye, EyeOff, RefreshCw, AlertCircle, Sparkles,
  Terminal, Globe, ChevronRight, Activity, Box
} from "lucide-react";

/* -------------------- Animation Constants -------------------- */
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
  visible: { transition: { staggerChildren: 0.08 } }
};

/* -------------------- Visual Components -------------------- */

// Animated grid background
const GridPattern = () => {
  return (
    <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden">
      {/* Animated gradient mesh */}
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(0,0,0,0.03),transparent)]" />

      {/* Grid lines */}
      <div
        className="absolute h-full w-full"
        style={{
          backgroundImage: `
            linear-gradient(to right, rgba(0,0,0,0.03) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(0,0,0,0.03) 1px, transparent 1px)
          `,
          backgroundSize: '32px 32px',
          maskImage: 'radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)'
        }}
      />

      {/* Floating orbs */}
      <motion.div
        animate={{
          y: [0, -20, 0],
          opacity: [0.3, 0.5, 0.3],
          scale: [1, 1.1, 1]
        }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-[10%] left-[10%] w-[300px] h-[300px] rounded-full bg-gradient-to-br from-black/[0.02] to-transparent blur-3xl"
      />
      <motion.div
        animate={{
          y: [0, 15, 0],
          opacity: [0.2, 0.4, 0.2],
          scale: [1, 1.05, 1]
        }}
        transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
        className="absolute top-[20%] right-[10%] w-[250px] h-[250px] rounded-full bg-gradient-to-bl from-black/[0.02] to-transparent blur-3xl"
      />
    </div>
  );
};

// Animated floating key icon
const FloatingKeyIcon = () => {
  return (
    <motion.div
      animate={{
        y: [0, -8, 0],
        rotate: [0, 5, -5, 0]
      }}
      transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
      className="relative"
    >
      <motion.div
        animate={{ scale: [1, 1.1, 1], opacity: [0.1, 0.2, 0.1] }}
        transition={{ duration: 2, repeat: Infinity }}
        className="absolute inset-0 rounded-2xl bg-black blur-xl"
      />
      <div className="relative p-4 rounded-2xl bg-black text-white shadow-[0_20px_50px_-15px_rgba(0,0,0,0.4)]">
        <Key size={28} strokeWidth={1.5} />
      </div>
    </motion.div>
  );
};

// Stats badge component
const StatBadge = ({ icon: Icon, label, color = "black" }) => {
  const colors = {
    black: "bg-white/80 text-black border-neutral-200",
    emerald: "bg-emerald-50 text-emerald-700 border-emerald-200",
    blue: "bg-blue-50 text-blue-700 border-blue-200",
    amber: "bg-amber-50 text-amber-700 border-amber-200"
  };

  return (
    <motion.div
      whileHover={{ scale: 1.05, y: -2 }}
      whileTap={{ scale: 0.98 }}
      className={`flex items-center gap-2 px-4 py-2 rounded-full border backdrop-blur-xl text-sm font-medium ${colors[color]} transition-all duration-300 shadow-sm`}
    >
      <Icon size={14} />
      <span>{label}</span>
    </motion.div>
  );
};

// Modern card component
const ModernCard = ({ children, className = "", hover = true, ...props }) => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
      whileHover={hover ? { y: -4, transition: { duration: 0.2 } } : {}}
      className={`relative overflow-hidden rounded-3xl border border-neutral-200 bg-white transition-all duration-300 ${hover ? "hover:border-neutral-300 hover:shadow-[0_20px_50px_-15px_rgba(0,0,0,0.1)]" : ""} ${className}`}
      {...props}
    >
      {children}
    </motion.div>
  );
};

// Key item component with modern design - uses variants for stagger animation
const KeyItem = ({ keyData, onCopy, onRevoke, copiedId }) => {
  return (
    <motion.div
      variants={{
        hidden: { opacity: 0, x: -20 },
        visible: { opacity: 1, x: 0 }
      }}
      whileHover={{ x: 4, backgroundColor: "rgba(250, 250, 250, 0.5)" }}
      transition={{ duration: 0.2 }}
      className="group relative p-5 md:p-6 transition-all duration-300 border-b border-neutral-100 last:border-b-0"
    >
      {/* Subtle hover gradient */}
      <div className="absolute inset-0 bg-gradient-to-r from-neutral-50 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" />

      <div className="relative flex items-center justify-between gap-4">
        <div className="flex items-center gap-4 min-w-0">
          {/* Key icon with animation */}
          <motion.div
            whileHover={{ rotate: -10, scale: 1.1 }}
            transition={{ duration: 0.2 }}
            className="p-3 rounded-2xl bg-neutral-100 group-hover:bg-black group-hover:text-white text-neutral-600 transition-all duration-300 shadow-sm"
          >
            <Key size={18} strokeWidth={1.5} />
          </motion.div>

          <div className="min-w-0">
            <div className="font-semibold text-black tracking-tight truncate text-lg">
              {keyData.name || "Unnamed key"}
            </div>
            <div className="font-mono text-sm text-neutral-400 mt-0.5">
              {keyData.prefix}••••{keyData.last4}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {/* Active badge - no initial animation, just the pulse */}
          <span className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-black text-white text-xs font-medium">
            <motion.span
              animate={{ scale: [1, 1.2, 1] }}
              transition={{ duration: 2, repeat: Infinity }}
              className="w-1.5 h-1.5 rounded-full bg-emerald-400"
            />
            Active
          </span>

          {/* Action buttons */}
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={() => onCopy(`${keyData.prefix}...${keyData.last4}`, keyData.id)}
            className="p-2.5 rounded-xl hover:bg-neutral-200 text-neutral-500 transition-all duration-200"
            title="Copy prefix"
          >
            {copiedId === keyData.id ? (
              <Check size={16} className="text-emerald-500" />
            ) : (
              <Copy size={16} />
            )}
          </motion.button>

          <motion.button
            whileHover={{ scale: 1.1, backgroundColor: "rgba(239, 68, 68, 0.1)" }}
            whileTap={{ scale: 0.9 }}
            onClick={() => onRevoke(keyData.id, keyData.name || keyData.prefix)}
            className="p-2.5 rounded-xl text-neutral-400 hover:text-red-500 transition-all duration-200"
            title="Revoke key"
          >
            <Trash2 size={16} />
          </motion.button>
        </div>
      </div>
    </motion.div>
  );
};

// Empty state component
const EmptyState = () => (
  <motion.div
    initial={{ opacity: 0, scale: 0.95 }}
    animate={{ opacity: 1, scale: 1 }}
    transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
    className="py-16 px-8 text-center"
  >
    <motion.div
      animate={{ y: [0, -8, 0] }}
      transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
      className="w-20 h-20 mx-auto rounded-3xl bg-neutral-100 flex items-center justify-center mb-6 shadow-inner"
    >
      <Key size={32} className="text-neutral-400" strokeWidth={1.5} />
    </motion.div>
    <h3 className="text-xl font-semibold text-black mb-2">No API keys yet</h3>
    <p className="text-neutral-500 max-w-sm mx-auto">
      Create your first key to start authenticating your API requests.
    </p>
  </motion.div>
);

/* -------------------- Main Component -------------------- */
export default function AccountPage() {
  const { jwt, apiKey, setApiKey, me } = useAuth();
  const { notify: push, NotificationContainer } = useLocalNotification();
  const heroRef = useRef(null);

  const origin = typeof window !== "undefined" ? window.location.origin : "https://functory.dev";
  const canonical = makeCanonical(origin, "/account/api-keys");
  const pageTitle = "API Keys | Functory";
  const pageDesc = "Manage your Functory API keys: create, copy, and revoke.";

  // Parallax effect for hero
  const { scrollYProgress } = useScroll({
    target: heroRef,
    offset: ["start start", "end start"]
  });
  const heroY = useTransform(scrollYProgress, [0, 1], [0, 100]);
  const heroOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0]);

  // Data
  const { data: keys, isLoading: loadingKeys, refetch: refetchKeys } =
    useApi(me ? "/me/api-keys" : null, { jwt });

  // State
  const [keyName, setKeyName] = useState("");
  const [justCreatedKey, setJustCreatedKey] = useState(null);
  const [creating, setCreating] = useState(false);
  const [showKey, setShowKey] = useState(false);
  const [copiedId, setCopiedId] = useState(null);

  // Generate next key name based on existing keys
  const nextKeyName = useMemo(() => {
    if (!keys || keys.length === 0) return "key-1";
    const keyNumbers = keys
      .map(k => {
        const match = (k.name || "").match(/^key-(\d+)$/);
        return match ? parseInt(match[1], 10) : 0;
      })
      .filter(n => n > 0);
    const maxNum = keyNumbers.length > 0 ? Math.max(...keyNumbers) : 0;
    return `key-${maxNum + 1}`;
  }, [keys]);

  // Actions
  const createKey = async () => {
    setCreating(true);
    try {
      const payload = { name: keyName.trim() || nextKeyName };
      const k = await apiFetch("/me/api-keys", { method: "POST", json: payload, jwt });
      setJustCreatedKey(k);
      setKeyName("");
      setShowKey(true);
      await refetchKeys();
      push("API key created successfully!", "success");
    } catch (e) {
      push(`Failed to create key: ${e.message}`, "error");
    } finally {
      setCreating(false);
    }
  };

  const useThisKey = (full) => {
    setApiKey(full || "");
    push("API key activated for this session", "success");
  };

  const revokeKey = async (id, name) => {
    if (!confirm(`Are you sure you want to revoke "${name}"? This cannot be undone.`)) return;
    try {
      await apiFetch(`/me/api-keys/${id}/revoke`, { method: "POST", jwt });
      await refetchKeys();
      push(`Key "${name}" revoked`, "info");
    } catch (e) {
      push(`Revoke failed: ${e.message}`, "error");
    }
  };

  const copyToClipboard = async (text, id) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 2000);
    } catch (e) {
      push("Failed to copy", "error");
    }
  };

  // Active and revoked keys
  const activeKeys = useMemo(() => (keys || []).filter(k => k.active), [keys]);
  const revokedKeys = useMemo(() => (keys || []).filter(k => !k.active), [keys]);

  // Not logged in state
  if (!me) {
    return (
      <>
        <SEO
          title={pageTitle}
          description={pageDesc}
          canonical={canonical}
          robots="noindex,nofollow"
          openGraph={{ title: pageTitle, description: pageDesc, url: canonical }}
        />
        <Page title="Account">
          <div className="min-h-[80vh] flex items-center justify-center relative">
            <GridPattern />
            <motion.div
              initial={{ opacity: 0, y: 40, scale: 0.95 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
              className="text-center space-y-6 relative z-10"
            >
              <motion.div
                animate={{ y: [0, -8, 0] }}
                transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
                className="w-24 h-24 mx-auto rounded-3xl bg-neutral-100 flex items-center justify-center shadow-lg"
              >
                <Lock size={40} className="text-neutral-400" strokeWidth={1.5} />
              </motion.div>
              <div>
                <h2 className="text-3xl font-bold text-black tracking-tight">Sign in required</h2>
                <p className="text-neutral-500 mt-2 text-lg">Please sign in to manage your API keys.</p>
              </div>
            </motion.div>
          </div>
        </Page>
      </>
    );
  }

  return (
    <>
      <SEO
        title={pageTitle}
        description={pageDesc}
        canonical={canonical}
        robots="noindex,nofollow"
        openGraph={{ title: pageTitle, description: pageDesc, url: canonical }}
      />
      <Page title="Account" hideHeader>
        <div className="min-h-screen bg-white relative">
          <GridPattern />

          <div className="max-w-5xl mx-auto px-4 sm:px-6 pb-24 relative z-10">

            {/* Hero Section */}
            <motion.header
              ref={heroRef}
              style={{ y: heroY, opacity: heroOpacity }}
              className="pt-8 md:pt-16 pb-12 md:pb-20"
            >
              <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-8">
                <div className="space-y-6">
                  {/* Badge */}
                  <motion.div
                    initial={{ opacity: 0, y: -20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.6, delay: 0.1, ease: EASE_OUT_EXPO }}
                  >
                    <div className="inline-flex items-center gap-2 rounded-full border border-neutral-200 bg-white/80 px-4 py-2 text-sm font-medium text-neutral-600 backdrop-blur-xl shadow-sm">
                      <span className="relative flex h-2 w-2">
                        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-black opacity-40"></span>
                        <span className="relative inline-flex rounded-full h-2 w-2 bg-black"></span>
                      </span>
                      <span className="tracking-wide">Developer Tools</span>
                    </div>
                  </motion.div>

                  {/* Title */}
                  <motion.h1
                    initial={{ opacity: 0, y: 30, ...(isFirefox ? {} : { filter: "blur(10px)" }) }}
                    animate={{ opacity: 1, y: 0, ...(isFirefox ? {} : { filter: "blur(0px)" }) }}
                    transition={{ duration: 0.8, delay: 0.2, ease: EASE_OUT_EXPO }}
                    className="text-5xl md:text-7xl font-bold tracking-tight text-black"
                  >
                    API Keys
                  </motion.h1>

                  {/* Subtitle */}
                  <motion.p
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.6, delay: 0.4, ease: EASE_OUT_EXPO }}
                    className="text-lg md:text-xl text-neutral-500 max-w-lg leading-relaxed"
                  >
                    Create and manage API keys to authenticate your requests to Functory.
                  </motion.p>

                  {/* Feature badges */}
                  <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.6, delay: 0.5, ease: EASE_OUT_EXPO }}
                    className="flex flex-wrap gap-3"
                  >
                    <StatBadge icon={Shield} label="Secure auth" color="emerald" />
                    <StatBadge icon={Zap} label="Instant activation" color="amber" />
                    <StatBadge icon={Activity} label="Usage tracking" color="blue" />
                  </motion.div>
                </div>

                {/* Floating icon - hidden on mobile */}
                <motion.div
                  initial={{ opacity: 0, scale: 0.8 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ duration: 0.8, delay: 0.6, ease: EASE_OUT_EXPO }}
                  className="hidden md:block"
                >
                  <FloatingKeyIcon />
                </motion.div>
              </div>
            </motion.header>

            {/* Create New Key Section */}
            <motion.section
              initial={{ opacity: 0, y: 40 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.3, ease: EASE_OUT_EXPO }}
              className="mb-8"
            >
              <ModernCard className="overflow-visible" hover={false}>
                <div className="p-6 md:p-8">
                  <div className="flex items-center gap-4 mb-6">
                    <motion.div
                      whileHover={{ rotate: -10, scale: 1.1 }}
                      className="p-3 rounded-2xl bg-black text-white shadow-lg"
                    >
                      <Plus size={20} strokeWidth={1.5} />
                    </motion.div>
                    <div>
                      <h2 className="text-xl md:text-2xl font-bold text-black tracking-tight">Create new key</h2>
                      <p className="text-neutral-500 text-sm">Generate a new API key in one click</p>
                    </div>
                  </div>

                  <div className="flex flex-col sm:flex-row gap-3">
                    <div className="flex-1 relative">
                      <input
                        type="text"
                        placeholder={`Optional name (default: ${nextKeyName})`}
                        value={keyName}
                        onChange={(e) => setKeyName(e.target.value)}
                        onKeyDown={(e) => e.key === "Enter" && createKey()}
                        className="w-full px-5 py-4 rounded-2xl border border-neutral-200 bg-neutral-50 focus:bg-white focus:border-black focus:ring-2 focus:ring-black/10 outline-none transition-all text-black placeholder:text-neutral-400 text-base"
                      />
                    </div>
                    <motion.button
                      whileHover={{ scale: 1.02, y: -2 }}
                      whileTap={{ scale: 0.98 }}
                      onClick={createKey}
                      disabled={creating}
                      className="px-8 py-4 rounded-2xl bg-black hover:bg-neutral-800 text-white font-semibold transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed shadow-[0_10px_40px_-10px_rgba(0,0,0,0.4)] text-base"
                    >
                      {creating ? (
                        <>
                          <RefreshCw size={18} className="animate-spin" />
                          Creating...
                        </>
                      ) : (
                        <>
                          <Key size={18} />
                          Create API Key
                        </>
                      )}
                    </motion.button>
                  </div>
                </div>

                {/* Just Created Key Display */}
                <AnimatePresence>
                  {justCreatedKey?.full_key && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.4, ease: EASE_OUT_EXPO }}
                      className="border-t border-neutral-100 overflow-hidden"
                    >
                      <div className="p-6 md:p-8 bg-gradient-to-br from-neutral-50 to-white">
                        <div className="flex items-start gap-4 mb-5">
                          <motion.div
                            initial={{ scale: 0 }}
                            animate={{ scale: 1 }}
                            transition={{ delay: 0.2, type: "spring", stiffness: 400 }}
                            className="p-3 rounded-2xl bg-black text-white shrink-0 shadow-lg"
                          >
                            <Check size={20} />
                          </motion.div>
                          <div>
                            <h3 className="font-bold text-xl text-black">Key created successfully!</h3>
                            <p className="text-neutral-500 mt-1">Copy it now — it won't be shown again.</p>
                          </div>
                        </div>

                        <motion.div
                          initial={{ opacity: 0, y: 10 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ delay: 0.3 }}
                          className="relative"
                        >
                          <div className="flex items-center gap-3 p-4 rounded-2xl bg-white border-2 border-black shadow-lg">
                            <code className="flex-1 font-mono text-sm md:text-base text-black break-all">
                              {showKey ? justCreatedKey.full_key : "•".repeat(Math.min(justCreatedKey.full_key.length, 40))}
                            </code>
                            <div className="flex gap-1 shrink-0">
                              <motion.button
                                whileHover={{ scale: 1.1 }}
                                whileTap={{ scale: 0.9 }}
                                onClick={() => setShowKey(!showKey)}
                                className="p-2.5 rounded-xl hover:bg-neutral-100 text-neutral-500 transition-colors"
                                title={showKey ? "Hide key" : "Show key"}
                              >
                                {showKey ? <EyeOff size={18} /> : <Eye size={18} />}
                              </motion.button>
                              <motion.button
                                whileHover={{ scale: 1.1 }}
                                whileTap={{ scale: 0.9 }}
                                onClick={() => copyToClipboard(justCreatedKey.full_key, "new")}
                                className="p-2.5 rounded-xl hover:bg-neutral-100 text-neutral-500 transition-colors"
                                title="Copy to clipboard"
                              >
                                {copiedId === "new" ? (
                                  <Check size={18} className="text-emerald-500" />
                                ) : (
                                  <Copy size={18} />
                                )}
                              </motion.button>
                            </div>
                          </div>
                        </motion.div>

                        <motion.div
                          initial={{ opacity: 0 }}
                          animate={{ opacity: 1 }}
                          transition={{ delay: 0.4 }}
                          className="flex flex-wrap gap-3 mt-5"
                        >
                          <motion.button
                            whileHover={{ scale: 1.02 }}
                            whileTap={{ scale: 0.98 }}
                            onClick={() => useThisKey(justCreatedKey.full_key)}
                            className="px-5 py-2.5 rounded-xl bg-black hover:bg-neutral-800 text-white font-medium transition-colors flex items-center gap-2 shadow-lg"
                          >
                            <Zap size={16} />
                            Use this key now
                          </motion.button>
                          <motion.button
                            whileHover={{ scale: 1.02 }}
                            whileTap={{ scale: 0.98 }}
                            onClick={() => setJustCreatedKey(null)}
                            className="px-5 py-2.5 rounded-xl bg-neutral-100 hover:bg-neutral-200 text-neutral-700 font-medium transition-colors"
                          >
                            Dismiss
                          </motion.button>
                        </motion.div>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </ModernCard>
            </motion.section>

            {/* Active Keys List */}
            <motion.section
              initial={{ opacity: 0, y: 40 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.4, ease: EASE_OUT_EXPO }}
              className="mb-8"
            >
              <ModernCard hover={false}>
                <div className="p-6 md:p-8 border-b border-neutral-100">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-4">
                      <motion.div
                        whileHover={{ rotate: -10 }}
                        className="p-3 rounded-2xl bg-neutral-100"
                      >
                        <Key size={20} className="text-neutral-600" strokeWidth={1.5} />
                      </motion.div>
                      <div>
                        <h2 className="text-xl md:text-2xl font-bold text-black tracking-tight">Your API Keys</h2>
                        <p className="text-neutral-500 text-sm">
                          {activeKeys.length} active key{activeKeys.length !== 1 ? "s" : ""}
                        </p>
                      </div>
                    </div>
                    <motion.button
                      whileHover={{ scale: 1.1, rotate: 180 }}
                      whileTap={{ scale: 0.9 }}
                      onClick={refetchKeys}
                      className="p-3 rounded-xl hover:bg-neutral-100 text-neutral-500 transition-colors"
                      title="Refresh"
                    >
                      <RefreshCw size={20} />
                    </motion.button>
                  </div>
                </div>

                <div>
                  {loadingKeys && (
                    <div className="py-16 text-center">
                      <motion.div
                        animate={{ rotate: 360 }}
                        transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                        className="w-10 h-10 mx-auto mb-4"
                      >
                        <RefreshCw size={40} className="text-neutral-300" />
                      </motion.div>
                      <p className="text-neutral-500">Loading keys...</p>
                    </div>
                  )}

                  {!loadingKeys && activeKeys.length === 0 && <EmptyState />}

                  {!loadingKeys && activeKeys.length > 0 && (
                    <motion.div
                      initial="hidden"
                      animate="visible"
                      variants={{
                        hidden: {},
                        visible: {
                          transition: {
                            staggerChildren: 0.06,
                            delayChildren: 0.1
                          }
                        }
                      }}
                    >
                      {activeKeys.map((k) => (
                        <KeyItem
                          key={k.id}
                          keyData={k}
                          onCopy={copyToClipboard}
                          onRevoke={revokeKey}
                          copiedId={copiedId}
                        />
                      ))}
                    </motion.div>
                  )}
                </div>
              </ModernCard>
            </motion.section>

            {/* Revoked Keys (if any) */}
            <AnimatePresence>
              {revokedKeys.length > 0 && (
                <motion.section
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -20 }}
                  transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
                  className="mb-8"
                >
                  <div className="rounded-3xl bg-neutral-50 border border-neutral-200 overflow-hidden">
                    <div className="p-6 border-b border-neutral-200">
                      <div className="flex items-center gap-3">
                        <div className="p-2.5 rounded-xl bg-neutral-200">
                          <AlertCircle size={18} className="text-neutral-500" />
                        </div>
                        <div>
                          <h3 className="font-semibold text-neutral-700">Revoked Keys</h3>
                          <p className="text-sm text-neutral-500">{revokedKeys.length} revoked</p>
                        </div>
                      </div>
                    </div>
                    <div className="divide-y divide-neutral-200">
                      {revokedKeys.map((k) => (
                        <div key={k.id} className="p-5 flex items-center justify-between gap-4 opacity-60">
                          <div className="flex items-center gap-3">
                            <div className="p-2.5 rounded-xl bg-neutral-200">
                              <Key size={16} className="text-neutral-400" />
                            </div>
                            <div>
                              <div className="font-medium text-neutral-500 line-through">{k.name || "Unnamed key"}</div>
                              <div className="font-mono text-sm text-neutral-400">{k.prefix}••••{k.last4}</div>
                            </div>
                          </div>
                          <span className="px-3 py-1.5 rounded-full bg-neutral-200 text-neutral-500 text-xs font-medium">
                            Revoked
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </motion.section>
              )}
            </AnimatePresence>

            {/* Current Session Info */}
            {apiKey && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.6 }}
                className="text-center py-6"
              >
                <p className="text-sm text-neutral-500">
                  Current session key: <code className="font-mono bg-neutral-100 px-3 py-1 rounded-lg text-neutral-700">{apiKey.slice(0, 12)}...</code>
                </p>
              </motion.div>
            )}

          </div>
        </div>
      </Page>

      <NotificationContainer />
    </>
  );
}
