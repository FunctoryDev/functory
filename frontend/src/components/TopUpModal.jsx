// src/components/TopUpModal.jsx
import React, { useState, useEffect } from "react";
import { createPortal } from "react-dom";
import { motion, AnimatePresence } from "framer-motion";
import { X, ArrowRight, Loader2, Shield, CreditCard } from "lucide-react";
import { useAuth, apiFetch, cls } from "@/app-ctx";

// Easing curves
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];
const EASE_OUT_QUART = [0.25, 1, 0.5, 1];

// Spring configs
const SPRING_SMOOTH = { type: "spring", stiffness: 200, damping: 26 };

// Fixed top-up amounts (in USD)
const TOP_UP_OPTIONS = [
  { id: "topup_5", amount: 5 },
  { id: "topup_20", amount: 20, popular: true },
  { id: "topup_50", amount: 50 },
];

// Format USD amount
const formatUsd = (amount) => {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(amount);
};

export default function TopUpModal({ open, onClose }) {
  const { jwt } = useAuth();
  const [loading, setLoading] = useState(false);
  const [selectedAmount, setSelectedAmount] = useState(20);
  const [customAmount, setCustomAmount] = useState("");
  const [isCustom, setIsCustom] = useState(false);
  const [canPortal, setCanPortal] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (typeof document !== "undefined") setCanPortal(true);
  }, []);

  useEffect(() => {
    if (!open) {
      setError(null);
      setLoading(false);
      setIsCustom(false);
      setCustomAmount("");
    }
  }, [open]);

  const finalAmount = isCustom ? parseFloat(customAmount) || 0 : selectedAmount;
  const canCheckout = finalAmount >= 1 && finalAmount <= 500;

  const handleSelectPreset = (amount) => {
    setSelectedAmount(amount);
    setIsCustom(false);
    setCustomAmount("");
  };

  const handleCustomFocus = () => {
    setIsCustom(true);
  };

  const handleCheckout = async () => {
    if (loading || !canCheckout) return;
    setLoading(true);
    setError(null);

    try {
      const resp = await apiFetch("/stripe/checkout-session", {
        method: "POST",
        jwt,
        json: { custom_amount_cents: Math.round(finalAmount * 100) },
      });

      window.location.href = resp.checkout_url;
    } catch (e) {
      console.error("Checkout error:", e);
      setError(e.message || "Failed to create checkout session");
      setLoading(false);
    }
  };

  if (!canPortal) return null;

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2, ease: EASE_OUT_QUART }}
          className="fixed inset-0 z-[80] flex items-center justify-center p-4"
          onClick={(e) => e.target === e.currentTarget && onClose()}
        >
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.25 }}
            className="absolute inset-0 bg-black/50 backdrop-blur-sm"
          />

          {/* Modal */}
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.98, y: 5 }}
            transition={{ duration: 0.35, ease: EASE_OUT_EXPO }}
            className="relative w-full max-w-md bg-white rounded-3xl shadow-2xl shadow-black/20 overflow-hidden"
          >
            {/* Close button */}
            <motion.button
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.1, duration: 0.25, ease: EASE_OUT_EXPO }}
              onClick={onClose}
              className="absolute top-5 right-5 p-2 rounded-xl bg-neutral-100 hover:bg-neutral-200 transition-colors duration-200 z-10"
            >
              <X className="w-4 h-4 text-neutral-500" />
            </motion.button>

            {/* Header */}
            <div className="px-8 pt-8 pb-6">
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.05, duration: 0.3, ease: EASE_OUT_EXPO }}
              >
                <h2 className="text-2xl font-bold text-black tracking-tight">Top up your balance</h2>
                <p className="text-neutral-500 mt-2 leading-relaxed">
                  Add credit to run functions and access premium features. Your balance never expires.
                </p>
              </motion.div>
            </div>

            {/* Content */}
            <div className="px-8 pb-6">
              {/* Amount label */}
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.1, duration: 0.3 }}
                className="text-xs font-semibold text-neutral-400 uppercase tracking-wider mb-3"
              >
                Select amount
              </motion.div>

              {/* Preset amounts */}
              <div className="flex gap-3 mb-4">
                {TOP_UP_OPTIONS.map((option, index) => (
                  <motion.button
                    key={option.id}
                    initial={{ opacity: 0, y: 12 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{
                      delay: 0.12 + index * 0.04,
                      duration: 0.35,
                      ease: EASE_OUT_EXPO
                    }}
                    onClick={() => handleSelectPreset(option.amount)}
                    className={cls(
                      "flex-1 py-4 rounded-2xl border-2 transition-all duration-200 text-center relative",
                      !isCustom && selectedAmount === option.amount
                        ? "border-black bg-black"
                        : "border-neutral-200 hover:border-neutral-300 bg-white"
                    )}
                  >
                    {option.popular && (
                      <span className={cls(
                        "absolute -top-2.5 left-1/2 -translate-x-1/2 px-2 py-0.5 text-[9px] font-bold uppercase tracking-wide rounded-full transition-colors duration-200",
                        !isCustom && selectedAmount === option.amount
                          ? "bg-white text-black"
                          : "bg-black text-white"
                      )}>
                        Popular
                      </span>
                    )}
                    <div className={cls(
                      "font-bold text-xl transition-colors duration-200",
                      !isCustom && selectedAmount === option.amount ? "text-white" : "text-black"
                    )}>
                      {formatUsd(option.amount)}
                    </div>
                  </motion.button>
                ))}
              </div>

              {/* Custom amount */}
              <motion.div
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.24, duration: 0.35, ease: EASE_OUT_EXPO }}
              >
                <div
                  className={cls(
                    "relative rounded-2xl border-2 transition-all duration-200 overflow-hidden",
                    isCustom ? "border-black" : "border-neutral-200"
                  )}
                >
                  <div className="flex items-center">
                    <span className="pl-4 text-neutral-400 font-medium">$</span>
                    <input
                      type="number"
                      min="1"
                      max="500"
                      step="1"
                      value={customAmount}
                      onChange={(e) => {
                        setCustomAmount(e.target.value);
                        setIsCustom(true);
                      }}
                      onFocus={handleCustomFocus}
                      placeholder="Custom amount"
                      className="w-full px-2 py-4 bg-transparent outline-none text-black font-semibold placeholder:text-neutral-400 placeholder:font-normal"
                    />
                  </div>
                </div>
                <p className="mt-2 text-xs text-neutral-400">
                  Enter any amount between $1 and $500
                </p>
              </motion.div>

              {/* Error message */}
              <AnimatePresence>
                {error && (
                  <motion.div
                    initial={{ opacity: 0, y: 5 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -5 }}
                    transition={{ duration: 0.2 }}
                    className="mt-4 p-3 bg-red-50 border border-red-100 rounded-xl text-sm text-red-600"
                  >
                    {error}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* Footer */}
            <div className="px-8 pb-8">
              <motion.button
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.28, duration: 0.35, ease: EASE_OUT_EXPO }}
                onClick={handleCheckout}
                disabled={loading || !canCheckout}
                whileTap={!loading && canCheckout ? { scale: 0.98 } : {}}
                className={cls(
                  "relative w-full py-4 rounded-2xl font-bold text-base flex items-center justify-center gap-2 transition-all duration-200",
                  !loading && canCheckout
                    ? "bg-black text-white hover:bg-neutral-800"
                    : "bg-neutral-100 text-neutral-400 cursor-not-allowed"
                )}
              >
                {loading ? (
                  <>
                    <motion.div
                      animate={{ rotate: 360 }}
                      transition={{ duration: 0.8, repeat: Infinity, ease: "linear" }}
                    >
                      <Loader2 className="w-5 h-5" />
                    </motion.div>
                    <span>Redirecting to checkout...</span>
                  </>
                ) : (
                  <>
                    <span>Continue with {canCheckout ? formatUsd(finalAmount) : "..."}</span>
                    <ArrowRight className="w-5 h-5" />
                  </>
                )}
              </motion.button>

              {/* Trust badges */}
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.35, duration: 0.3 }}
                className="flex items-center justify-center gap-6 mt-5 pt-5 border-t border-neutral-100"
              >
                <div className="flex items-center gap-1.5 text-neutral-400">
                  <Shield className="w-4 h-4" />
                  <span className="text-xs font-medium">Secure payment</span>
                </div>
                <div className="flex items-center gap-1.5 text-neutral-400">
                  <CreditCard className="w-4 h-4" />
                  <span className="text-xs font-medium">Powered by Stripe</span>
                </div>
              </motion.div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}
