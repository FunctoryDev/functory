// src/pages/PricingPage.jsx
import React, { useEffect, useState } from "react";
import { Page, Button, cls } from "@/App";
import { motion, AnimatePresence } from "framer-motion";
import {
  Check, Zap, CreditCard, Building2,
  Sparkles, X, Mail, Info
} from "lucide-react";
import { useAuth } from "@/app-ctx";
import { useSettings } from "@/settings";
import TopUpModal from "@/components/TopUpModal";

const SUPPORT_EMAIL = "hello@functory.dev";

// Pricing constants
const USD_TO_TOKENS = 1000; // 1 USD -> 1000 tokens
const SUB_PRICE_USD = 20;   // $20/month
const SUB_BONUS = 0.20;     // +20% tokens
const SUB_BASE_TOKENS = SUB_PRICE_USD * USD_TO_TOKENS;              // 20,000
const SUB_BONUS_TOKENS = Math.round(SUB_BASE_TOKENS * (1 + SUB_BONUS)); // 24,000
const fmt = (n) => n.toLocaleString();

/* -------------------- Visual Atoms -------------------- */

// Pattern identique à la Home pour la cohérence
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-white pointer-events-none">
     <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
     <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/50 to-white" />
  </div>
);

const FADE_UP = {
  hidden: { opacity: 0, y: 30 },
  visible: { 
    opacity: 1, 
    y: 0, 
    transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1] } 
  }
};

const STAGGER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.1 } }
};

/* -------------------- Components -------------------- */

function AlphaModal({ open, onClose }) {
  useEffect(() => {
    function onKey(e) {
      if (e.key === "Escape") onClose();
    }
    if (open) window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
        >
          {/* Overlay optimisé : simple opacité au lieu de blur lourd pour Firefox */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-black/40"
            onClick={onClose}
          />
          <motion.div 
            initial={{ opacity: 0, scale: 0.95, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            transition={{ type: "spring", duration: 0.5 }}
            className="relative w-full max-w-sm rounded-3xl bg-white p-8 shadow-2xl overflow-hidden"
          >
            {/* Décoration interne */}
            <div className="absolute -top-10 -right-10 w-32 h-32 bg-sky-100 rounded-full blur-2xl pointer-events-none" />
            
            <button
              onClick={onClose}
              className="absolute right-4 top-4 p-2 rounded-full text-neutral-400 hover:bg-neutral-100 hover:text-black transition-colors"
            >
              <X size={20} />
            </button>

            <div className="mb-4 inline-flex items-center justify-center w-12 h-12 rounded-2xl bg-sky-50 text-sky-600">
               <Info size={24} />
            </div>

            <h3 className="mb-3 text-2xl font-bold tracking-tight">We’re still in alpha</h3>
            <p className="text-sm text-neutral-600 leading-relaxed mb-6">
              Everything is free to use for now. Purchases and subscriptions are
              not enabled yet. If you need higher limits during alpha, send us an email :)
            </p>

            <div className="flex flex-col gap-3">
              <a
                href={`mailto:${SUPPORT_EMAIL}?subject=Access%20during%20alpha&body=Hi!%20I%27d%20love%20more%20access%20during%20alpha.`}
                className="inline-flex items-center justify-center rounded-xl px-4 py-3 text-sm font-bold bg-black text-white hover:bg-neutral-800 shadow-lg shadow-neutral-200 transition-all active:scale-95"
              >
                <Mail size={16} className="mr-2" />
                Email us
              </a>
              <button
                onClick={onClose}
                className="inline-flex items-center justify-center rounded-xl px-4 py-3 text-sm font-bold bg-white text-neutral-900 border border-neutral-200 hover:bg-neutral-50 transition-colors"
              >
                Okay, got it
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

const PricingCard = ({ title, description, price, features, buttonText, onClick, isPopular, icon: Icon }) => (
  <motion.div 
    variants={FADE_UP}
    className={cls(
      "relative flex flex-col p-8 rounded-[2rem] border transition-all duration-300 transform-gpu",
      isPopular 
        ? "bg-black text-white border-black shadow-xl scale-100 md:scale-105 z-10" 
        : "bg-white text-black border-slate-200 hover:border-slate-300 hover:shadow-xl hover:-translate-y-1"
    )}
  >
    {isPopular && (
      <div className="absolute top-0 left-1/2 -translate-x-1/2 -translate-y-1/2 bg-gradient-to-r from-sky-400 to-emerald-400 text-white text-[10px] uppercase font-bold tracking-widest px-3 py-1 rounded-full shadow-sm">
        Most Popular
      </div>
    )}

    <div className="mb-6">
      <div className={cls(
        "w-12 h-12 rounded-2xl flex items-center justify-center mb-4",
        isPopular ? "bg-white/10 text-white" : "bg-slate-50 text-black border border-slate-100"
      )}>
        <Icon size={24} />
      </div>
      <h3 className="text-xl font-bold">{title}</h3>
      <p className={cls("text-sm mt-2 leading-relaxed", isPopular ? "text-slate-400" : "text-slate-500")}>
        {description}
      </p>
    </div>

    <div className="mb-8">
       {price}
    </div>

    <ul className="space-y-4 mb-8 flex-1">
      {features.map((feat, i) => (
        <li key={i} className="flex items-start gap-3 text-sm">
           <Check size={18} className={cls("shrink-0", isPopular ? "text-emerald-400" : "text-black")} />
           <span className={isPopular ? "text-slate-300" : "text-slate-600"}>{feat}</span>
        </li>
      ))}
    </ul>

    <button
      onClick={onClick}
      className={cls(
        "w-full py-4 rounded-xl font-bold text-sm transition-all shadow-sm active:scale-95",
        isPopular 
          ? "bg-white text-black hover:bg-slate-200" 
          : "bg-black text-white hover:bg-neutral-800"
      )}
    >
      {buttonText}
    </button>
  </motion.div>
);

/* -------------------- Main Page -------------------- */

export default function PricingPage() {
  const { me } = useAuth();
  const { settings } = useSettings() || {};
  const isBetaTester = !!settings?.["ui.is_beta_tester"];
  const [showAlpha, setShowAlpha] = useState(false);
  const [topUpOpen, setTopUpOpen] = useState(false);

  // Handler for buy buttons - opens TopUp modal if logged in AND beta tester, otherwise shows alpha modal
  const handleBuyClick = () => {
    if (me && isBetaTester) {
      setTopUpOpen(true);
    } else {
      setShowAlpha(true);
    }
  };

  return (
    <Page title="Pricing" hideHeader>
      <div className="relative min-h-screen w-full font-sans text-black selection:bg-sky-500 selection:text-white pb-20">
        <GridPattern />
        <AlphaModal open={showAlpha} onClose={() => setShowAlpha(false)} />
        <TopUpModal open={topUpOpen} onClose={() => setTopUpOpen(false)} />

        <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10 pt-12 md:pt-24">
          
          {/* Header */}
          <motion.div 
            initial="hidden"
            animate="visible"
            variants={FADE_UP}
            className="text-center max-w-3xl mx-auto mb-20 space-y-6"
          >
             <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                </span>
                We are currently in Alpha — Free usage
             </div>
            
            <h1 className="text-5xl md:text-7xl font-bold tracking-tighter text-black">
              Pricing, <span className="text-slate-400">simplified.</span>
            </h1>
            
            <p className="text-lg md:text-xl text-slate-500 leading-relaxed max-w-2xl mx-auto">
              1 token ≈ 1 second of secure execution. <br className="hidden md:block"/>
              Creators set their own margin and optional fixed fee per run.
            </p>
          </motion.div>

          {/* Pricing Grid */}
          <motion.div 
            variants={STAGGER}
            initial="hidden"
            animate="visible"
            className="grid grid-cols-1 md:grid-cols-3 gap-6 md:gap-8 items-start"
          >
            {/* Pay as you go */}
            <PricingCard 
              title="Pay-as-you-go"
              description="Top up whenever you need. No commitment, tokens never expire."
              icon={Zap}
              price={
                <div className="flex items-baseline gap-1">
                  <span className="text-4xl font-bold tracking-tight">$1</span>
                  <span className="text-slate-500 font-medium">/ top-up</span>
                </div>
              }
              features={[
                <><b>{fmt(USD_TO_TOKENS)}</b> tokens per dollar</>,
                "Tokens never expire",
                "No monthly fee",
                "Community support"
              ]}
              buttonText="Buy Tokens"
              onClick={handleBuyClick}
            />

            {/* Subscription */}
            <PricingCard 
              isPopular
              title="Subscription"
              description="Best value for regular creators and heavy users."
              icon={CreditCard}
              price={
                 <div className="flex items-baseline gap-1">
                  <span className="text-4xl font-bold tracking-tight">${SUB_PRICE_USD}</span>
                  <span className="text-slate-400 font-medium">/ month</span>
                </div>
              }
              features={[
                <>Includes <b>{fmt(SUB_BASE_TOKENS)}</b> tokens</>,
                <><b>+20% bonus</b> tokens</>,
                <>Total: <b>{fmt(SUB_BONUS_TOKENS)}</b> tokens/mo</>,
                "Priority support",
                "Early access to features"
              ]}
              buttonText={`Subscribe for $${SUB_PRICE_USD}`}
              onClick={handleBuyClick}
            />

            {/* Enterprise */}
            <PricingCard 
              title="Enterprise"
              description="For teams needing dedicated clusters and SLAs."
              icon={Building2}
              price={
                 <div className="flex items-baseline gap-1">
                  <span className="text-4xl font-bold tracking-tight">Custom</span>
                </div>
              }
              features={[
                "Custom token volume",
                "Dedicated Ray cluster",
                "SLA & private endpoint",
                "Team management & SSO",
                "Audit logs"
              ]}
              buttonText="Contact Us"
              onClick={() => window.location.href = "/contact"}
            />
          </motion.div>

          {/* Footnote / Conversion details */}
          <motion.div 
            variants={FADE_UP}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true }}
            className="mt-20 pt-10 border-t border-slate-200 text-center"
          >
            <div className="inline-flex flex-col md:flex-row items-center gap-2 md:gap-6 text-sm text-slate-500 bg-slate-50 px-6 py-4 rounded-2xl border border-slate-100">
                <div className="flex items-center gap-2">
                    <Sparkles size={16} className="text-sky-500" />
                    <span><b>Standard Rate:</b> 1 USD = {fmt(USD_TO_TOKENS)} tokens</span>
                </div>
                <div className="hidden md:block w-px h-4 bg-slate-300" />
                <div className="flex items-center gap-2">
                    <CreditCard size={16} className="text-emerald-500" />
                     <span><b>Subscription:</b> ${SUB_PRICE_USD}/mo = {fmt(SUB_BONUS_TOKENS)} tokens (+20%)</span>
                </div>
            </div>
            <p className="mt-6 text-xs text-slate-400 max-w-xl mx-auto">
              Usage is billed per token (≈ per second of compute). Prices are subject to change. 
              By using the service you agree to our terms of service.
            </p>
          </motion.div>

        </div>
      </div>
    </Page>
  );
}