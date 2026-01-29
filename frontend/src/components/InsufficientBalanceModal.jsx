// src/components/InsufficientBalanceModal.jsx
/**
 * Modal for insufficient balance - automatically calculates and rounds up the required top-up amount.
 *
 * Rounding rules (in USD):
 * - $0-30 needed: round up to next $5 increment (5, 10, 15, 20, 25, 30)
 * - >$30 needed: round up to next $10 increment (40, 50, 60, ...)
 *
 * Note: Tokens are priced at $1 = 1000 tokens (or 0.001 USD per token)
 * The checkout is always in USD regardless of user's display currency.
 */
import React, { useState, useEffect, useMemo } from "react";
import { createPortal } from "react-dom";
import { motion, AnimatePresence } from "framer-motion";
import { X, ArrowRight, Loader2, Shield, CreditCard, Coins, AlertCircle } from "lucide-react";
import { useAuth, apiFetch, cls } from "@/app-ctx";
import { usePriceDisplay, useFx } from "@/settings";

// Easing curves
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];
const EASE_OUT_QUART = [0.25, 1, 0.5, 1];

// Pricing constants
// In the database, prices are stored in "micro-tokens" where 1000 micro-tokens = 1 visible token
// Token pricing: $1 = 1000 visible tokens = 1,000,000 micro-tokens
// So: 1 micro-token = $0.000001
const MICRO_TOKENS_PER_USD = 1_000_000;
const VISIBLE_TOKENS_PER_USD = 1000;

/**
 * Calculate the rounded top-up amount based on the shortfall in USD
 * @param {number} shortfallUsd - The shortfall in USD
 * @returns {number} - The rounded amount in USD
 */
function calculateRoundedTopUpUsd(shortfallUsd) {
  if (shortfallUsd <= 0) return 5; // Minimum $5

  if (shortfallUsd <= 30) {
    // Round up to next $5 increment
    return Math.ceil(shortfallUsd / 5) * 5;
  } else {
    // Round up to next $10 increment
    return Math.ceil(shortfallUsd / 10) * 10;
  }
}

export default function InsufficientBalanceModal({
  open,
  onClose,
  shortfallTokens = 0, // Token shortfall in micro-tokens
  requiredTokens = 0,  // Total required tokens
  currentBalance = 0,  // Current balance in micro-tokens
}) {
  const { jwt } = useAuth();
  const { tokensText } = usePriceDisplay();
  const fx = useFx();
  const [loading, setLoading] = useState(false);
  const [canPortal, setCanPortal] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (typeof document !== "undefined") setCanPortal(true);
  }, []);

  useEffect(() => {
    if (!open) {
      setError(null);
      setLoading(false);
    }
  }, [open]);

  // Convert shortfall (in micro-tokens) to USD for checkout calculation
  // shortfallTokens comes from the API in micro-tokens
  // $1 = 1,000,000 micro-tokens
  const shortfallUsd = useMemo(() => {
    return shortfallTokens / MICRO_TOKENS_PER_USD;
  }, [shortfallTokens]);

  // Calculate the suggested top-up amount in USD
  const suggestedAmountUsd = useMemo(() => {
    return calculateRoundedTopUpUsd(shortfallUsd);
  }, [shortfallUsd]);

  // Format display values in user's preferred currency
  const displayValues = useMemo(() => {
    const shortfallDisplay = tokensText(shortfallTokens / 1000);
    const requiredDisplay = tokensText(requiredTokens / 1000);
    const balanceDisplay = tokensText(currentBalance / 1000);
    return { shortfallDisplay, requiredDisplay, balanceDisplay };
  }, [shortfallTokens, requiredTokens, currentBalance, tokensText]);

  // Format USD amount
  const formatUsd = (amount) => {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: 0,
      maximumFractionDigits: 0,
    }).format(amount);
  };

  const handleCheckout = async () => {
    if (loading) return;
    setLoading(true);
    setError(null);

    try {
      // Send amount in USD cents to Stripe
      const resp = await apiFetch("/stripe/checkout-session", {
        method: "POST",
        jwt,
        json: { custom_amount_cents: Math.round(suggestedAmountUsd * 100) },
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

            {/* Header with warning icon */}
            <div className="px-8 pt-8 pb-6">
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.05, duration: 0.3, ease: EASE_OUT_EXPO }}
                className="flex items-start gap-4"
              >
                <div className="flex-shrink-0 w-12 h-12 rounded-2xl bg-amber-100 flex items-center justify-center">
                  <Coins className="w-6 h-6 text-amber-600" />
                </div>
                <div>
                  <h2 className="text-2xl font-bold text-black tracking-tight">Insufficient Balance</h2>
                  <p className="text-neutral-500 mt-1 leading-relaxed">
                    You need more tokens to run this function.
                  </p>
                </div>
              </motion.div>
            </div>

            {/* Balance breakdown */}
            <div className="px-8 pb-6">
              <motion.div
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.12, duration: 0.35, ease: EASE_OUT_EXPO }}
                className="bg-neutral-50 rounded-2xl p-5 space-y-3"
              >
                <div className="flex items-center justify-between">
                  <span className="text-neutral-500 text-sm">Required</span>
                  <span className="font-semibold text-neutral-900">{displayValues.requiredDisplay}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-neutral-500 text-sm">Your balance</span>
                  <span className="font-semibold text-neutral-900">{displayValues.balanceDisplay}</span>
                </div>
                <div className="border-t border-neutral-200 pt-3">
                  <div className="flex items-center justify-between">
                    <span className="text-amber-600 text-sm font-medium">Shortfall</span>
                    <span className="font-bold text-amber-600">{displayValues.shortfallDisplay}</span>
                  </div>
                </div>
              </motion.div>

              {/* Suggested top-up */}
              <motion.div
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.18, duration: 0.35, ease: EASE_OUT_EXPO }}
                className="mt-4"
              >
                <div className="text-xs font-semibold text-neutral-400 uppercase tracking-wider mb-3">
                  Suggested Top-up
                </div>
                <div className="flex items-center justify-center py-6 bg-gradient-to-br from-amber-50 to-orange-50 rounded-2xl border-2 border-amber-200">
                  <div className="text-center">
                    <div className="text-4xl font-bold text-amber-600">{formatUsd(suggestedAmountUsd)}</div>
                    <div className="text-sm text-amber-600/70 mt-1">
                      ≈ {(suggestedAmountUsd * VISIBLE_TOKENS_PER_USD).toLocaleString()} tokens
                    </div>
                  </div>
                </div>
                <p className="mt-2 text-xs text-neutral-400 text-center">
                  Rounded up to cover your shortfall with some extra buffer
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
                    className="mt-4 p-3 bg-red-50 border border-red-100 rounded-xl text-sm text-red-600 flex items-center gap-2"
                  >
                    <AlertCircle className="w-4 h-4 flex-shrink-0" />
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
                transition={{ delay: 0.24, duration: 0.35, ease: EASE_OUT_EXPO }}
                onClick={handleCheckout}
                disabled={loading}
                whileTap={!loading ? { scale: 0.98 } : {}}
                className={cls(
                  "relative w-full py-4 rounded-2xl font-bold text-base flex items-center justify-center gap-2 transition-all duration-200",
                  !loading
                    ? "bg-gradient-to-r from-amber-500 to-orange-500 text-white hover:from-amber-600 hover:to-orange-600 shadow-lg shadow-amber-500/25"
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
                    <span>Top up {formatUsd(suggestedAmountUsd)} to continue</span>
                    <ArrowRight className="w-5 h-5" />
                  </>
                )}
              </motion.button>

              {/* Trust badges */}
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.3, duration: 0.3 }}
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
