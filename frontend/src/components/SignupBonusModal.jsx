// src/components/SignupBonusModal.jsx
import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { motion, AnimatePresence, useMotionValue, animate } from "framer-motion";
import { CheckCircle2, Zap, ArrowRight } from "lucide-react";

const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

// Animated counter - elegant version
function AnimatedCounter({ value, duration = 1.5 }) {
  const [displayValue, setDisplayValue] = useState(0);
  const count = useMotionValue(0);

  useEffect(() => {
    const controls = animate(count, value, {
      duration,
      ease: [0.22, 1, 0.36, 1],
      onUpdate: (v) => setDisplayValue(Math.round(v)),
    });
    return controls.stop;
  }, [value, duration, count]);

  return <span>{displayValue}</span>;
}

function SignupBonusModal({ open, onClose, amountUsd = 10, isDeveloper = true }) {
  const [showCounter, setShowCounter] = useState(false);
  const [showConfetti, setShowConfetti] = useState(false);
  const [canPortal, setCanPortal] = useState(false);

  useEffect(() => {
    if (typeof document !== "undefined") setCanPortal(true);
  }, []);

  // Elegant celebration sequence
  useEffect(() => {
    if (!open) {
      setShowCounter(false);
      setShowConfetti(false);
      return;
    }

    const t1 = setTimeout(() => setShowCounter(true), 300);
    const t2 = setTimeout(() => setShowConfetti(true), 600);
    const t3 = setTimeout(() => setShowConfetti(false), 2500);

    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      clearTimeout(t3);
    };
  }, [open]);

  if (!canPortal) return null;

  // Confetti particles
  const confettiItems = Array.from({ length: 40 }).map((_, i) => ({
    id: i,
    x: (Math.random() - 0.5) * 350,
    y: -(Math.random() * 250 + 100),
    rotation: Math.random() * 360,
    delay: Math.random() * 0.5,
    size: 3 + Math.random() * 5,
    opacity: 0.4 + Math.random() * 0.4,
  }));

  // Content based on user type
  const features = isDeveloper
    ? [
        { text: "Run Python functions instantly" },
        { text: "Deploy API endpoints in seconds" },
        { text: "No credit card required", highlight: true },
      ]
    : [
        { text: "Access powerful ready-made tools" },
        { text: "Run any tool with one click" },
        { text: "No credit card required", highlight: true },
      ];

  const subtitle = isDeveloper
    ? "Welcome to Functory. Free computing power to build and deploy."
    : "Welcome to Functory. Free credits to use any tool you need.";

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.3 }}
          className="fixed inset-0 z-[80] flex items-center justify-center bg-black/10 backdrop-blur-[2px]"
        >
          {/* Confetti */}
          <div className="absolute inset-0 overflow-hidden pointer-events-none flex items-center justify-center">
            {showConfetti && confettiItems.map((c) => (
              <motion.div
                key={c.id}
                initial={{ x: 0, y: 0, rotate: 0, opacity: c.opacity, scale: 0 }}
                animate={{
                  x: c.x,
                  y: [0, c.y, c.y + 500],
                  rotate: c.rotation,
                  opacity: [0, c.opacity, 0],
                  scale: [0, 1, 0.5],
                }}
                transition={{
                  duration: 2.2,
                  delay: c.delay,
                  ease: [0.22, 1, 0.36, 1]
                }}
                className="absolute rounded-full bg-black"
                style={{ width: c.size, height: c.size }}
              />
            ))}
          </div>

          {/* Modal Card */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9, y: 30, filter: "blur(20px)" }}
            animate={{ opacity: 1, scale: 1, y: 0, filter: "blur(0px)" }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
            className="relative w-full max-w-sm mx-4 z-10"
          >
            <div className="relative overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl shadow-black/15">

              <div className="relative z-10 px-8 pt-12 pb-8 flex flex-col items-center text-center">

                {/* Giant Amount */}
                <motion.div
                  initial={{ opacity: 0, scale: 0.5 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: 0.1, duration: 0.7, ease: [0.175, 0.885, 0.32, 1.275] }}
                  className="mb-4"
                >
                  <div className="text-[120px] leading-none font-black tracking-tighter text-black flex items-start justify-center">
                    <span className="text-5xl text-slate-400 mt-6 mr-1">$</span>
                    <motion.span
                      animate={showCounter ? {
                        scale: [1, 1.08, 1],
                      } : {}}
                      transition={{ duration: 0.4, delay: 1.3 }}
                    >
                      {showCounter ? <AnimatedCounter value={amountUsd} duration={1.2} /> : "0"}
                    </motion.span>
                  </div>
                </motion.div>

                {/* Title */}
                <motion.h2
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.25, duration: 0.5, ease: EASE_OUT_EXPO }}
                  className="text-lg font-semibold text-black tracking-tight mb-2"
                >
                  Free credits unlocked
                </motion.h2>

                {/* Subtitle */}
                <motion.p
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: 0.35, duration: 0.5 }}
                  className="text-slate-500 text-sm leading-relaxed mb-8 max-w-[260px]"
                >
                  {subtitle}
                </motion.p>

                {/* Feature List */}
                <motion.div
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.45, duration: 0.5, ease: EASE_OUT_EXPO }}
                  className="w-full space-y-2.5 mb-8"
                >
                  {features.map((item, i) => (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, x: -15 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.55 + i * 0.08, duration: 0.4 }}
                      className="flex items-center gap-3 text-sm"
                    >
                      <CheckCircle2 size={16} className={item.highlight ? "text-black" : "text-slate-300"} />
                      <span className={item.highlight ? "text-black font-medium" : "text-slate-600"}>
                        {item.text}
                      </span>
                    </motion.div>
                  ))}
                </motion.div>

                {/* CTA Button */}
                <motion.button
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.75, duration: 0.5, ease: EASE_OUT_EXPO }}
                  whileHover={{ scale: 1.02, y: -2 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={onClose}
                  className="group w-full relative overflow-hidden rounded-xl bg-black px-8 py-4 text-white font-semibold shadow-xl shadow-black/20 transition-all hover:shadow-2xl hover:shadow-black/30"
                >
                  <span className="absolute inset-0 overflow-hidden rounded-xl">
                    <span className="absolute inset-0 bg-gradient-to-r from-transparent via-white/10 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
                  </span>

                  <span className="relative flex items-center justify-center gap-2">
                    {isDeveloper ? "Start building" : "Explore tools"}
                    <ArrowRight size={18} className="group-hover:translate-x-1 transition-transform" />
                  </span>
                </motion.button>

              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}

export default SignupBonusModal;
