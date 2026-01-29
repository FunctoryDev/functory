// src/pages/Home.jsx
import * as React from "react";
import { Link } from "react-router-dom";
import { Button, cls } from "@/App";
import { useAuth } from "@/app-ctx";
import { useSettings } from "@/settings";
import { Tag } from "./DetailFunction/PublicAtoms";
import "@css/landing.css";

// Icons
import {
  Terminal, Zap, Globe, Cpu,
  ArrowRight, CheckCircle2, Code2,
  Layers, Lock, Sparkles,
  Activity, ShieldCheck, Box, DollarSign,
  ChevronRight, Rocket
} from "lucide-react";

import ShinyButton from "../components/fancy-atoms/ShinyButton";
import { motion, AnimatePresence, useScroll, useTransform, useSpring, useInView, useMotionValue, animate } from "framer-motion";

/* -------------------- Animations Constants -------------------- */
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

const STAGGER_SLOW = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.15 } }
};

// Hero Animation - BOLD & Fast "Effort → Money" flow
const HeroAnimation = () => {
  const [phase, setPhase] = React.useState(0);
  const [hoveredCard, setHoveredCard] = React.useState(null);
  const containerRef = React.useRef(null);
  const isInView = useInView(containerRef, { once: false, margin: "-10%" });

  // FAST timing - snappy transitions
  React.useEffect(() => {
    if (!isInView) {
      setPhase(0);
      return;
    }

    const sequence = async () => {
      setPhase(0);
      await new Promise(r => setTimeout(r, 400));
      setPhase(1);
      await new Promise(r => setTimeout(r, 900));
      setPhase(2);
      await new Promise(r => setTimeout(r, 900));
      setPhase(3);
      await new Promise(r => setTimeout(r, 2200));
    };

    sequence();
    const interval = setInterval(sequence, 4400);
    return () => clearInterval(interval);
  }, [isInView]);

  const cards = [
    {
      id: "code",
      icon: Code2,
      label: "YOUR CODE",
      content: "def process()",
      subtext: "Any Python function",
    },
    {
      id: "users",
      icon: Activity,
      label: "YOUR USERS",
      content: "152 runs",
      subtext: "today",
    },
    {
      id: "money",
      icon: DollarSign,
      label: "YOUR BANK",
      content: "+$847",
      subtext: "this month",
    },
  ];

  return (
    <motion.div
      ref={containerRef}
      initial={{ opacity: 0, y: 40 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.2, duration: 0.6, ease: EASE_OUT_EXPO }}
      className="w-full max-w-6xl mx-auto px-4"
    >
      {/* Flow container */}
      <div className="flex items-center justify-center gap-2 sm:gap-4 md:gap-6">
        {cards.map((card, index) => {
          const isActive = phase >= index + 1;
          const isCurrent = phase === index + 1;
          const isCompleted = phase > index + 1;
          const isHovered = hoveredCard === card.id;
          const IconComponent = card.icon;

          return (
            <React.Fragment key={card.id}>
              {/* Card */}
              <motion.div
                className="relative"
                initial={{ opacity: 0, y: 50, scale: 0.8 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                transition={{
                  delay: 0.2 + index * 0.08,
                  duration: 0.5,
                  ease: EASE_OUT_EXPO
                }}
                onMouseEnter={() => setHoveredCard(card.id)}
                onMouseLeave={() => setHoveredCard(null)}
              >
                {/* BOLD ambient glow */}
                <AnimatePresence>
                  {(isCurrent || isHovered) && (
                    <motion.div
                      className="absolute -inset-6 rounded-3xl pointer-events-none"
                      initial={{ opacity: 0, scale: 0.8 }}
                      animate={{ opacity: 1, scale: 1 }}
                      exit={{ opacity: 0, scale: 0.9 }}
                      transition={{ duration: 0.2 }}
                      style={{
                        background: "radial-gradient(ellipse at center, rgba(0,0,0,0.15) 0%, transparent 60%)",
                      }}
                    />
                  )}
                </AnimatePresence>

                <motion.div
                  className={cls(
                    "relative rounded-3xl border-[3px] px-6 py-7 sm:px-8 sm:py-9 md:px-10 md:py-12",
                    "min-w-[110px] sm:min-w-[150px] md:min-w-[180px] text-center overflow-hidden",
                    "cursor-pointer select-none"
                  )}
                  animate={{
                    backgroundColor: isActive ? "#000000" : "#ffffff",
                    borderColor: isCurrent ? "#000000" : isActive ? "#171717" : "#d4d4d4",
                    scale: isCurrent ? 1.12 : isHovered ? 1.06 : 1,
                    y: isCurrent ? -12 : isHovered ? -6 : 0,
                  }}
                  transition={{
                    type: "spring",
                    stiffness: 600,
                    damping: 28
                  }}
                  style={{
                    boxShadow: isCurrent
                      ? "0 30px 60px -15px rgba(0,0,0,0.4), 0 15px 30px -10px rgba(0,0,0,0.3)"
                      : isActive
                      ? "0 20px 40px -15px rgba(0,0,0,0.25)"
                      : isHovered
                      ? "0 15px 30px -10px rgba(0,0,0,0.15)"
                      : "0 4px 15px -5px rgba(0,0,0,0.08)"
                  }}
                >
                  {/* BOLD shimmer effect */}
                  {isCurrent && !isFirefox && (
                    <motion.div
                      className="absolute inset-0 pointer-events-none"
                      initial={{ x: "-100%" }}
                      animate={{ x: "200%" }}
                      transition={{
                        duration: 1,
                        repeat: Infinity,
                        repeatDelay: 0.5,
                        ease: "easeInOut"
                      }}
                      style={{
                        background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.2), transparent)",
                        width: "60%"
                      }}
                    />
                  )}

                  {/* Inner highlight when active */}
                  {isActive && (
                    <motion.div
                      className="absolute inset-0 pointer-events-none rounded-3xl"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ duration: 0.3 }}
                      style={{
                        background: "linear-gradient(180deg, rgba(255,255,255,0.1) 0%, transparent 40%)"
                      }}
                    />
                  )}

                  {/* BOLD Icon */}
                  <motion.div
                    className="relative z-10 flex justify-center mb-4"
                    animate={{
                      scale: isCurrent ? [1, 1.15, 1] : 1,
                      rotate: isCurrent ? [0, -3, 3, 0] : 0,
                    }}
                    transition={{
                      duration: 0.8,
                      repeat: isCurrent ? Infinity : 0,
                      ease: "easeInOut"
                    }}
                  >
                    <motion.div
                      className={cls(
                        "p-3 sm:p-4 rounded-2xl transition-all duration-300",
                        isActive ? "bg-white/15" : "bg-neutral-100"
                      )}
                      animate={{
                        rotate: isCompleted ? [0, 10, -5, 0] : 0,
                        scale: isCompleted ? [1, 1.1, 1] : 1
                      }}
                      transition={{ duration: 0.4 }}
                    >
                      <IconComponent
                        className={cls(
                          "w-6 h-6 sm:w-8 sm:h-8 transition-colors duration-300",
                          isActive ? "text-white" : "text-neutral-800"
                        )}
                        strokeWidth={2.5}
                      />
                    </motion.div>
                  </motion.div>

                  {/* BOLD Main content */}
                  <motion.div
                    className={cls(
                      "relative z-10 font-mono text-lg sm:text-xl md:text-2xl font-black tracking-tight transition-colors duration-300",
                      isActive ? "text-white" : "text-neutral-900"
                    )}
                  >
                    {card.id === "money" && isActive ? (
                      <motion.span
                        className="tabular-nums"
                        initial={{ opacity: 0, scale: 0.5, y: 20 }}
                        animate={{ opacity: 1, scale: 1, y: 0 }}
                        transition={{ type: "spring", stiffness: 500, damping: 25 }}
                      >
                        +$<CountUp end={847} duration={600} />
                      </motion.span>
                    ) : card.id === "users" && isActive ? (
                      <motion.span
                        className="tabular-nums"
                        initial={{ opacity: 0, scale: 0.5, y: 20 }}
                        animate={{ opacity: 1, scale: 1, y: 0 }}
                        transition={{ type: "spring", stiffness: 500, damping: 25 }}
                      >
                        <CountUp end={152} duration={500} /> runs
                      </motion.span>
                    ) : (
                      <motion.span
                        initial={{ opacity: 0.5 }}
                        animate={{ opacity: 1 }}
                        transition={{ duration: 0.2 }}
                      >
                        {card.content}
                      </motion.span>
                    )}
                  </motion.div>

                  {/* Subtext */}
                  <motion.div
                    className={cls(
                      "text-[11px] sm:text-xs mt-2 font-medium transition-colors duration-300",
                      isActive ? "text-neutral-400" : "text-neutral-500"
                    )}
                  >
                    {card.subtext}
                  </motion.div>

                  {/* BOLD Completed checkmark */}
                  <AnimatePresence>
                    {isCompleted && (
                      <motion.div
                        className="absolute -top-3 -right-3 z-20"
                        initial={{ scale: 0, rotate: -180 }}
                        animate={{ scale: 1, rotate: 0 }}
                        exit={{ scale: 0, rotate: 180 }}
                        transition={{
                          type: "spring",
                          stiffness: 700,
                          damping: 20
                        }}
                      >
                        <div className="bg-black rounded-full p-1.5 shadow-xl border-2 border-white">
                          <CheckCircle2 className="w-4 h-4 sm:w-5 sm:h-5 text-white" strokeWidth={3} />
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>

                  {/* BOLD Triple pulse rings */}
                  {isCurrent && (
                    <>
                      <motion.div
                        className="absolute inset-0 rounded-3xl border-[3px] border-black pointer-events-none"
                        initial={{ opacity: 0.8, scale: 1 }}
                        animate={{ opacity: 0, scale: 1.2 }}
                        transition={{ duration: 0.8, repeat: Infinity, ease: "easeOut" }}
                      />
                      <motion.div
                        className="absolute inset-0 rounded-3xl border-2 border-neutral-600 pointer-events-none"
                        initial={{ opacity: 0.5, scale: 1 }}
                        animate={{ opacity: 0, scale: 1.35 }}
                        transition={{ duration: 0.8, repeat: Infinity, ease: "easeOut", delay: 0.15 }}
                      />
                      <motion.div
                        className="absolute inset-0 rounded-3xl border border-neutral-400 pointer-events-none"
                        initial={{ opacity: 0.3, scale: 1 }}
                        animate={{ opacity: 0, scale: 1.5 }}
                        transition={{ duration: 0.8, repeat: Infinity, ease: "easeOut", delay: 0.3 }}
                      />
                    </>
                  )}
                </motion.div>

                {/* BOLD Label below */}
                <motion.p
                  className={cls(
                    "text-center mt-4 sm:mt-5 text-[11px] sm:text-xs font-black tracking-widest uppercase transition-all duration-300",
                    isActive ? "text-black" : "text-neutral-400"
                  )}
                  animate={{
                    y: isCurrent ? -4 : 0,
                    scale: isCurrent ? 1.1 : 1,
                    letterSpacing: isCurrent ? "0.15em" : "0.1em"
                  }}
                  transition={{ type: "spring", stiffness: 500, damping: 25 }}
                >
                  {card.label}
                </motion.p>
              </motion.div>

              {/* BOLD Animated connector */}
              {index < cards.length - 1 && (
                <motion.div
                  className="flex items-center relative"
                  initial={{ opacity: 0, scale: 0.5 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: 0.3 + index * 0.08, duration: 0.4 }}
                >
                  {/* Connection line */}
                  <div className="relative w-8 sm:w-12 md:w-16 h-[4px]">
                    {/* Background line */}
                    <div className="absolute inset-0 bg-neutral-200 rounded-full" />

                    {/* Animated progress line - FAST */}
                    <motion.div
                      className="absolute inset-y-0 left-0 bg-black rounded-full origin-left"
                      initial={{ scaleX: 0 }}
                      animate={{ scaleX: phase > index + 1 ? 1 : 0 }}
                      transition={{
                        duration: 0.3,
                        ease: EASE_OUT_EXPO
                      }}
                    />

                    {/* BOLD Traveling dot */}
                    <AnimatePresence>
                      {phase === index + 2 && (
                        <motion.div
                          className="absolute top-1/2 -translate-y-1/2 w-3 h-3 bg-black rounded-full shadow-lg"
                          initial={{ left: "-10%", opacity: 0, scale: 0 }}
                          animate={{
                            left: "110%",
                            opacity: [0, 1, 1, 0],
                            scale: [0, 1.2, 1.2, 0]
                          }}
                          transition={{ duration: 0.4, ease: EASE_OUT_EXPO }}
                        />
                      )}
                    </AnimatePresence>
                  </div>

                  {/* BOLD Arrow */}
                  <motion.div
                    className="ml-1"
                    animate={{
                      x: phase > index + 1 ? [0, 6, 0] : 0,
                      scale: phase > index + 1 ? 1.1 : 0.8,
                      opacity: phase > index ? 1 : 0.2,
                    }}
                    transition={{
                      duration: 0.6,
                      repeat: phase === index + 2 ? Infinity : 0,
                      repeatDelay: 0.3,
                      ease: "easeInOut"
                    }}
                  >
                    <ArrowRight className={cls(
                      "w-5 h-5 sm:w-6 sm:h-6 transition-colors duration-300",
                      phase > index + 1 ? "text-black" : "text-neutral-300"
                    )} strokeWidth={3} />
                  </motion.div>
                </motion.div>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </motion.div>
  );
};

// Smooth count up animation component
const CountUp = ({ end, decimals = 0, duration = 800 }) => {
  const [count, setCount] = React.useState(0);

  React.useEffect(() => {
    if (end === 0) {
      setCount(0);
      return;
    }

    const steps = 24;
    const increment = end / steps;
    let current = 0;
    let frame = 0;

    const timer = setInterval(() => {
      frame++;
      // Ease out cubic for smooth deceleration
      const progress = 1 - Math.pow(1 - frame / steps, 3);
      current = end * progress;

      if (frame >= steps) {
        setCount(end);
        clearInterval(timer);
      } else {
        setCount(current);
      }
    }, duration / steps);

    return () => clearInterval(timer);
  }, [end, duration]);

  return count.toFixed(decimals);
};

// Animated "function" keyword with def/func cycling effect
const FunctionKeyword = ({ delay = 0.2 }) => {
  const [phase, setPhase] = React.useState(0);
  const keywords = ["def", "func", "fn", "function"];

  React.useEffect(() => {
    const startDelay = setTimeout(() => {
      let currentPhase = 0;
      const interval = setInterval(() => {
        currentPhase++;
        if (currentPhase >= keywords.length) {
          clearInterval(interval);
          setPhase(keywords.length - 1);
        } else {
          setPhase(currentPhase);
        }
      }, 120);
      return () => clearInterval(interval);
    }, delay * 1000);
    return () => clearTimeout(startDelay);
  }, [delay]);

  return (
    <span className="relative inline-block">
      <AnimatePresence mode="wait">
        <motion.span
          key={phase}
          initial={{ opacity: 0, y: 8, scale: 0.95 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: -8, scale: 0.95 }}
          transition={{ duration: 0.1, ease: "easeOut" }}
          className={cls(
            "inline-block font-mono",
            phase < keywords.length - 1 && "text-neutral-400"
          )}
        >
          {keywords[phase]}
        </motion.span>
      </AnimatePresence>
      {phase < keywords.length - 1 && (
        <motion.span
          className="absolute -right-1 top-0 h-full w-[2px] bg-black"
          animate={{ opacity: [1, 0] }}
          transition={{ duration: 0.4, repeat: Infinity }}
        />
      )}
    </span>
  );
};

// Hero Before/After Comparison - Same style as BrutalContrast
const HeroBeforeAfter = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: false, margin: "-10%" });
  const [showAfter, setShowAfter] = React.useState(false);

  React.useEffect(() => {
    if (isInView) {
      const timer = setTimeout(() => setShowAfter(true), 1500);
      return () => clearTimeout(timer);
    } else {
      setShowAfter(false);
    }
  }, [isInView]);

  const beforeSteps = ["Code", "Docker", "CI/CD", "Cloud", "Stripe", "Marketing", "Support", "Invoices", "Accounting"];
  const afterSteps = ["Code", "Money"];

  return (
    <div ref={ref} className="w-full max-w-5xl mx-auto px-4">
      <div className="grid md:grid-cols-2 gap-6 md:gap-10 items-stretch">
        {/* BEFORE */}
        <motion.div
          initial={{ opacity: 0, x: -30 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6, delay: 0.2, ease: EASE_OUT_EXPO }}
          className="relative flex flex-col"
        >
          <motion.div
            className="text-xs uppercase tracking-[0.2em] font-medium mb-6 flex items-center gap-2"
            animate={showAfter ? { color: "#ef4444" } : { color: "#737373" }}
            transition={{ duration: 0.4 }}
          >
            <motion.span
              animate={showAfter ? { rotate: [0, -10, 0], scale: [1, 1.2, 1] } : {}}
              transition={{ duration: 0.4 }}
            >
              {showAfter ? "✗" : "○"}
            </motion.span>
            Before Functory
          </motion.div>

          <motion.div
            className="relative p-6 md:p-8 rounded-2xl md:rounded-3xl border bg-neutral-900/50 backdrop-blur-sm flex-1"
            animate={showAfter ? {
              borderColor: "rgba(239, 68, 68, 0.4)",
              scale: 0.98,
              y: 4
            } : {
              borderColor: "rgba(38, 38, 38, 1)",
              scale: 1,
              y: 0
            }}
            transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
          >
            {/* Chaotic flow */}
            <div className="flex flex-wrap gap-2 md:gap-3 items-center relative">
              {beforeSteps.map((step, i) => (
                <React.Fragment key={step}>
                  <motion.span
                    initial={{ opacity: 0, scale: 0.8, y: 10 }}
                    animate={{
                      opacity: showAfter ? 0.5 : 1,
                      scale: 1,
                      y: 0
                    }}
                    transition={{
                      delay: showAfter ? i * 0.02 : 0.4 + i * 0.08,
                      duration: 0.4,
                      ease: EASE_OUT_EXPO
                    }}
                    className={cls(
                      "relative px-3 py-1.5 md:px-4 md:py-2 rounded-lg text-xs md:text-sm font-medium border transition-all duration-300",
                      showAfter
                        ? "bg-neutral-900 text-neutral-500 border-neutral-800"
                        : "bg-neutral-800 text-neutral-400 border-neutral-700"
                    )}
                  >
                    {step}
                    {/* Individual strikethrough for each item */}
                    <AnimatePresence>
                      {showAfter && (
                        <motion.span
                          initial={{ scaleX: 0 }}
                          animate={{ scaleX: 1 }}
                          transition={{ delay: i * 0.03, duration: 0.3, ease: EASE_OUT_EXPO }}
                          className="absolute left-1 right-1 top-1/2 h-[1.5px] bg-red-500/70 origin-left pointer-events-none"
                        />
                      )}
                    </AnimatePresence>
                  </motion.span>
                  {i < beforeSteps.length - 1 && (
                    <motion.span
                      initial={{ opacity: 0 }}
                      animate={{ opacity: showAfter ? 0.15 : 0.3 }}
                      transition={{ delay: 0.5 + i * 0.08, duration: 0.3 }}
                      className="text-neutral-600"
                    >
                      →
                    </motion.span>
                  )}
                </React.Fragment>
              ))}
            </div>

            {/* Big X overlay */}
            <AnimatePresence>
              {showAfter && (
                <motion.div
                  initial={{ opacity: 0, scale: 0.5, rotate: -45 }}
                  animate={{ opacity: 0.15, scale: 1, rotate: 0 }}
                  transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
                  className="absolute inset-0 flex items-center justify-center pointer-events-none"
                >
                  <span className="text-[120px] md:text-[150px] font-bold text-red-500 select-none">✗</span>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>

          {/* Pain indicator */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{
              opacity: showAfter ? 0.5 : 1,
              y: 0,
              scale: showAfter ? 0.95 : 1
            }}
            transition={{ delay: showAfter ? 0 : 1.2, duration: 0.4 }}
            className="mt-4 flex items-center gap-2 text-neutral-500"
          >
            <Activity size={14} />
            <span className="text-xs">Complexity × Time × Stress</span>
          </motion.div>
        </motion.div>

        {/* AFTER */}
        <motion.div
          initial={{ opacity: 0, x: 30 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6, delay: 0.4, ease: EASE_OUT_EXPO }}
          className="relative flex flex-col"
        >
          <motion.div
            className="text-xs uppercase tracking-[0.2em] font-medium mb-6 flex items-center gap-2"
            animate={showAfter ? { color: "#22c55e" } : { color: "#737373" }}
            transition={{ duration: 0.4 }}
          >
            <motion.span
              animate={showAfter ? {
                rotate: [0, 360],
                scale: [1, 1.4, 1]
              } : {}}
              transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
            >
              {showAfter ? "✓" : "○"}
            </motion.span>
            With Functory
          </motion.div>

          <motion.div
            animate={showAfter ? {
              borderColor: "rgba(34, 197, 94, 0.5)",
              boxShadow: "0 0 80px -20px rgba(34, 197, 94, 0.4), 0 0 40px -10px rgba(255, 255, 255, 0.15)",
              scale: 1.02,
              y: -4
            } : {
              borderColor: "rgba(64, 64, 64, 1)",
              boxShadow: "0 0 0 0 rgba(0,0,0,0)",
              scale: 1,
              y: 0
            }}
            transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
            className="relative p-6 md:p-8 rounded-2xl md:rounded-3xl border bg-neutral-900/80 backdrop-blur-sm flex-1 flex items-center justify-center"
          >
            {/* Simple flow */}
            <div className="flex items-center gap-4 md:gap-8">
              {afterSteps.map((step, i) => (
                <React.Fragment key={step}>
                  <motion.span
                    initial={{ opacity: 0.3, scale: 0.9, y: 10 }}
                    animate={showAfter ? {
                      opacity: 1,
                      scale: 1,
                      y: 0
                    } : {
                      opacity: 0.3,
                      scale: 0.9,
                      y: 0
                    }}
                    transition={{
                      delay: showAfter ? 0.1 + i * 0.15 : 0,
                      duration: 0.5,
                      type: "spring",
                      stiffness: 200,
                      damping: 15
                    }}
                    className={cls(
                      "px-5 py-2.5 md:px-8 md:py-4 rounded-xl text-sm md:text-lg font-bold border-2 transition-all duration-500",
                      i === 0
                        ? "bg-neutral-800 text-white border-neutral-600"
                        : showAfter
                          ? "bg-white text-black border-white shadow-[0_0_40px_rgba(255,255,255,0.4)]"
                          : "bg-neutral-800 text-neutral-400 border-neutral-700"
                    )}
                  >
                    {step}
                  </motion.span>
                  {i < afterSteps.length - 1 && (
                    <motion.div
                      initial={{ opacity: 0, scale: 0, x: -10 }}
                      animate={showAfter ? { opacity: 1, scale: 1, x: 0 } : {}}
                      transition={{
                        delay: 0.25,
                        duration: 0.4,
                        type: "spring",
                        stiffness: 400,
                        damping: 15
                      }}
                      className="flex items-center relative"
                    >
                      <motion.div
                        animate={showAfter ? {
                          x: [0, 8, 0],
                          scale: [1, 1.15, 1]
                        } : {}}
                        transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut" }}
                      >
                        <ArrowRight size={28} className="text-white" strokeWidth={2.5} />
                      </motion.div>
                      {/* Glow trail */}
                      <motion.div
                        animate={showAfter ? { opacity: [0, 0.8, 0], x: [-15, 5, 25] } : { opacity: 0 }}
                        transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut" }}
                        className="absolute inset-0 blur-sm pointer-events-none"
                      >
                        <ArrowRight size={28} className="text-green-400" strokeWidth={2.5} />
                      </motion.div>
                    </motion.div>
                  )}
                </React.Fragment>
              ))}
            </div>

            {/* Success badge with particles */}
            <AnimatePresence>
              {showAfter && (
                <>
                  {/* Main badge */}
                  <motion.div
                    initial={{ opacity: 0, scale: 0, rotate: -180 }}
                    animate={{ opacity: 1, scale: 1, rotate: 0 }}
                    transition={{
                      delay: 0.3,
                      duration: 0.5,
                      type: "spring",
                      stiffness: 300,
                      damping: 15
                    }}
                    className="absolute -top-4 -right-4"
                  >
                    <motion.div
                      animate={{
                        scale: [1, 1.2, 1],
                        rotate: [0, 5, -5, 0]
                      }}
                      transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
                      className="w-10 h-10 rounded-full bg-green-500 flex items-center justify-center shadow-[0_0_30px_rgba(34,197,94,0.6)]"
                    >
                      <CheckCircle2 size={20} className="text-white" strokeWidth={2.5} />
                    </motion.div>
                  </motion.div>

                  {/* Sparkle particles */}
                  {[...Array(8)].map((_, i) => (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, scale: 0 }}
                      animate={{
                        opacity: [0, 1, 0],
                        scale: [0, 1.2, 0],
                        x: [0, (i % 2 === 0 ? 1 : -1) * (25 + i * 8)],
                        y: [0, -35 - i * 6]
                      }}
                      transition={{
                        delay: 0.35 + i * 0.04,
                        duration: 0.7,
                        ease: "easeOut"
                      }}
                      className="absolute -top-2 -right-2 w-2 h-2 rounded-full bg-green-400"
                    />
                  ))}
                </>
              )}
            </AnimatePresence>
          </motion.div>

          {/* Joy indicator */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={showAfter ? {
              opacity: 1,
              y: 0,
              scale: 1
            } : {
              opacity: 0.3,
              scale: 0.95
            }}
            transition={{ delay: showAfter ? 0.4 : 0, duration: 0.4 }}
            className="mt-4 flex items-center gap-2"
          >
            <motion.div
              animate={showAfter ? { rotate: [0, 20, -20, 0] } : {}}
              transition={{ duration: 0.5, delay: 0.5 }}
            >
              <Zap size={14} className={showAfter ? "text-green-400" : "text-neutral-500"} />
            </motion.div>
            <span className={cls(
              "text-xs font-medium transition-colors duration-300",
              showAfter ? "text-green-400" : "text-neutral-500"
            )}>
              Focus × Revenue × Freedom
            </span>
          </motion.div>
        </motion.div>
      </div>
    </div>
  );
};

/* -------------------- Visual Atoms -------------------- */

// Modern grid pattern with subtle animation
const GridPattern = () => {
  const { scrollYProgress } = useScroll();
  const opacity = useTransform(scrollYProgress, [0, 0.3], [1, 0]);

  return (
    <motion.div style={{ opacity }} className="absolute inset-0 -z-10 h-full w-full overflow-hidden">
      {/* Animated gradient mesh */}
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(0,0,0,0.03),transparent)]" />

      {/* Grid lines - smaller on mobile */}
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

      {/* Floating orbs - adjusted for mobile */}
      <motion.div
        animate={{
          y: [0, -30, 0],
          opacity: [0.3, 0.5, 0.3],
          scale: [1, 1.1, 1]
        }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-[5%] left-[5%] w-[200px] h-[200px] md:w-[400px] md:h-[400px] md:left-[15%] md:top-[10%] rounded-full bg-gradient-to-br from-black/[0.03] to-transparent blur-3xl"
      />
      <motion.div
        animate={{
          y: [0, 20, 0],
          opacity: [0.2, 0.4, 0.2],
          scale: [1, 1.05, 1]
        }}
        transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
        className="absolute top-[20%] right-[5%] w-[150px] h-[150px] md:w-[300px] md:h-[300px] md:right-[10%] md:top-[30%] rounded-full bg-gradient-to-bl from-black/[0.03] to-transparent blur-3xl"
      />

      {/* Extra mobile orb for more depth */}
      <motion.div
        animate={{
          y: [0, -15, 0],
          x: [0, 10, 0],
          opacity: [0.2, 0.3, 0.2]
        }}
        transition={{ duration: 6, repeat: Infinity, ease: "easeInOut", delay: 1 }}
        className="absolute bottom-[20%] left-[50%] w-[180px] h-[180px] md:hidden rounded-full bg-gradient-to-tr from-black/[0.02] to-transparent blur-3xl"
      />
    </motion.div>
  );
};

// Animated text that reveals letter by letter
const AnimatedText = ({ children, className, delay = 0 }) => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  const letters = children.split("");

  return (
    <span ref={ref} className={cls("inline-block", className)}>
      {letters.map((letter, i) => (
        <motion.span
          key={i}
          initial={{ opacity: 0, y: 50, rotateX: -90 }}
          animate={isInView ? { opacity: 1, y: 0, rotateX: 0 } : {}}
          transition={{
            duration: 0.5,
            delay: delay + i * 0.03,
            ease: EASE_OUT_EXPO
          }}
          className="inline-block"
          style={{ transformOrigin: "bottom" }}
        >
          {letter === " " ? "\u00A0" : letter}
        </motion.span>
      ))}
    </span>
  );
};

// Animated counter component
const AnimatedCounter = ({ value, duration = 2, decimals = 2 }) => {
  const ref = React.useRef(null);
  const motionValue = useMotionValue(0);
  const [displayValue, setDisplayValue] = React.useState("0.00");
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  React.useEffect(() => {
    if (isInView) {
      const controls = animate(motionValue, value, {
        duration,
        ease: [0.16, 1, 0.3, 1],
        onUpdate: (latest) => {
          setDisplayValue(latest.toFixed(decimals));
        }
      });
      return controls.stop;
    }
  }, [isInView, value, duration, decimals, motionValue]);

  return <span ref={ref}>{displayValue}</span>;
};

// Section title with elegant animation
const SectionTitle = ({ children, subtitle, align = "left" }) => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-15%" });

  return (
    <div
      ref={ref}
      className={cls(
        "mb-16 md:mb-24 relative z-10",
        align === "center" && "text-center flex flex-col items-center"
      )}
    >
      {children && (
        <motion.h2
          initial={{ opacity: 0, y: 30, ...(isFirefox ? {} : { filter: "blur(10px)" }) }}
          animate={isInView ? { opacity: 1, y: 0, ...(isFirefox ? {} : { filter: "blur(0px)" }) } : {}}
          transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
          className="text-4xl md:text-6xl lg:text-7xl font-bold tracking-tight text-black mb-6"
        >
          {children}
        </motion.h2>
      )}
      {subtitle && (
        <motion.p
          initial={{ opacity: 0, y: 20 }}
          animate={isInView ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.6, delay: 0.2, ease: EASE_OUT_EXPO }}
          className="text-lg md:text-xl text-neutral-500 max-w-2xl leading-relaxed"
        >
          {subtitle}
        </motion.p>
      )}
    </div>
  );
};

/* -------------------- Bento Grid Item -------------------- */
const BentoItem = ({ title, desc, icon: Icon, className, index = 0 }) => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  return (
    <motion.article
      ref={ref}
      initial={{ opacity: 0, y: 40, scale: 0.95 }}
      animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
      transition={{ duration: 0.6, delay: index * 0.1, ease: EASE_OUT_EXPO }}
      whileHover={{ y: -8, transition: { duration: 0.3 } }}
      className={cls(
        "group relative flex flex-col justify-between overflow-hidden rounded-3xl border border-neutral-200 bg-white p-8 transition-all duration-500",
        "hover:border-neutral-300 hover:shadow-[0_20px_60px_-15px_rgba(0,0,0,0.1)]",
        className
      )}
    >
      {/* Subtle gradient on hover */}
      <div className="absolute inset-0 bg-gradient-to-br from-neutral-50 to-white opacity-0 group-hover:opacity-100 transition-opacity duration-500" />

      {/* Large background icon */}
      <div className="absolute right-4 top-4 opacity-[0.03] group-hover:opacity-[0.06] transition-all duration-700 transform group-hover:scale-110 group-hover:-rotate-6 pointer-events-none">
        <Icon size={140} strokeWidth={1} />
      </div>

      <div className="relative z-10 flex flex-col h-full">
        {/* Icon container */}
        <motion.div
          whileHover={{ scale: 1.05, rotate: -5 }}
          transition={{ duration: 0.3 }}
          className="mb-6 inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-neutral-100 text-black ring-1 ring-neutral-200/50 group-hover:bg-black group-hover:text-white group-hover:ring-0 transition-all duration-400"
        >
          <Icon size={24} strokeWidth={1.5} />
        </motion.div>

        <div className="mt-auto">
          <h3 className="text-xl md:text-2xl font-semibold tracking-tight text-black mb-3 group-hover:text-black transition-colors">
            {title}
          </h3>
          <p className="text-neutral-500 leading-relaxed text-base">
            {desc}
          </p>
        </div>
      </div>
    </motion.article>
  );
};

/* -------------------- Hero Section -------------------- */

function Hero({ isDev }) {
  const { me } = useAuth();
  const heroRef = React.useRef(null);

  const { scrollYProgress } = useScroll({
    target: heroRef,
    offset: ["start start", "end start"]
  });

  const y = useTransform(scrollYProgress, [0, 1], [0, 100]);
  const opacity = useTransform(scrollYProgress, [0, 0.5], [1, 0]);

  return (
    <section ref={heroRef} className="relative min-h-[60svh] md:min-h-[100svh] flex flex-col items-center justify-start md:justify-center pt-24 pb-12 md:pt-32 md:pb-20 overflow-hidden bg-white md:bg-black -mt-16 md:-mt-16">

      {/* Desktop only: Animated background effects - GPU optimized */}
      <div className="hidden md:block">
        {/* Static grain texture */}
        <div
          className="absolute inset-0 opacity-[0.03] pointer-events-none"
          style={{
            backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)'/%3E%3C/svg%3E")`,
            backgroundSize: '128px 128px'
          }}
        />

        {/* Animated grid with fade */}
        <div
          className="absolute inset-0 opacity-[0.04]"
          style={{
            backgroundImage: `
              linear-gradient(to right, rgba(255,255,255,0.6) 1px, transparent 1px),
              linear-gradient(to bottom, rgba(255,255,255,0.6) 1px, transparent 1px)
            `,
            backgroundSize: '80px 80px',
            maskImage: 'radial-gradient(ellipse 70% 50% at 50% 50%, black 0%, transparent 70%)'
          }}
        />

        {/* Main central glow - GPU accelerated */}
        <motion.div
          animate={{
            scale: [1, 1.2, 1],
            opacity: [0.25, 0.45, 0.25]
          }}
          transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
          className="absolute top-[40%] left-1/2 rounded-full pointer-events-none"
          style={{
            width: '800px',
            height: '800px',
            transform: 'translate(-50%, -50%)',
            background: 'radial-gradient(circle, rgba(255,255,255,0.1) 0%, rgba(255,255,255,0.03) 30%, transparent 60%)',
            willChange: 'transform, opacity'
          }}
        />

        {/* Floating orb - left - pre-blurred gradient, GPU accelerated */}
        <motion.div
          animate={{
            y: [0, -50, 0],
            x: [0, 30, 0],
            scale: [1, 1.2, 1]
          }}
          transition={{ duration: 10, repeat: Infinity, ease: "easeInOut" }}
          className="absolute top-[15%] left-[5%] rounded-full pointer-events-none"
          style={{
            width: '500px',
            height: '500px',
            background: 'radial-gradient(circle, rgba(100,100,255,0.2) 0%, rgba(100,100,255,0.08) 30%, rgba(100,100,255,0.02) 50%, transparent 70%)',
            willChange: 'transform'
          }}
        />

        {/* Floating orb - right - pre-blurred gradient, GPU accelerated */}
        <motion.div
          animate={{
            y: [0, 40, 0],
            x: [0, -35, 0],
            scale: [1, 1.15, 1]
          }}
          transition={{ duration: 8, repeat: Infinity, ease: "easeInOut", delay: 2 }}
          className="absolute top-[30%] right-[0%] rounded-full pointer-events-none"
          style={{
            width: '450px',
            height: '450px',
            background: 'radial-gradient(circle, rgba(180,120,255,0.22) 0%, rgba(180,120,255,0.08) 30%, rgba(180,120,255,0.02) 50%, transparent 70%)',
            willChange: 'transform'
          }}
        />

        {/* Third orb - bottom left */}
        <motion.div
          animate={{
            y: [0, -30, 0],
            x: [0, 20, 0],
            scale: [1, 1.1, 1]
          }}
          transition={{ duration: 12, repeat: Infinity, ease: "easeInOut", delay: 4 }}
          className="absolute bottom-[10%] left-[15%] rounded-full pointer-events-none"
          style={{
            width: '350px',
            height: '350px',
            background: 'radial-gradient(circle, rgba(80,150,255,0.15) 0%, rgba(80,150,255,0.05) 40%, transparent 70%)',
            willChange: 'transform'
          }}
        />

        {/* Bottom accent glow */}
        <motion.div
          animate={{
            opacity: [0.2, 0.35, 0.2],
            scale: [1, 1.1, 1]
          }}
          transition={{ duration: 5, repeat: Infinity, ease: "easeInOut", delay: 1 }}
          className="absolute bottom-0 left-1/2 pointer-events-none"
          style={{
            width: '100%',
            height: '400px',
            transform: 'translateX(-50%)',
            background: 'radial-gradient(ellipse 80% 100% at 50% 100%, rgba(255,255,255,0.06) 0%, transparent 50%)',
            willChange: 'transform, opacity'
          }}
        />

        {/* Floating particles - GPU optimized with transform */}
        {[...Array(8)].map((_, i) => (
          <motion.div
            key={i}
            className="absolute rounded-full bg-white pointer-events-none"
            style={{
              width: `${2 + (i % 3)}px`,
              height: `${2 + (i % 3)}px`,
              left: `${10 + i * 10}%`,
              top: `${20 + (i % 3) * 25}%`,
              willChange: 'transform, opacity'
            }}
            animate={{
              y: [0, -35 - i * 4, 0],
              opacity: [0.15, 0.5, 0.15]
            }}
            transition={{
              duration: 4 + i * 0.5,
              repeat: Infinity,
              ease: "easeInOut",
              delay: i * 0.7
            }}
          />
        ))}

        {/* Spotlight effect from top */}
        <div
          className="absolute top-0 left-1/2 -translate-x-1/2 w-[120%] h-[60%] pointer-events-none"
          style={{
            background: 'conic-gradient(from 180deg at 50% 0%, transparent 40%, rgba(255,255,255,0.02) 50%, transparent 60%)'
          }}
        />
      </div>

      <motion.div style={{ y, opacity }} className="w-full max-w-7xl mx-auto px-5 sm:px-6 relative z-10">
        <div className="flex flex-col items-center text-center">


          {/* Main Title */}
          <motion.h1
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
            className="text-3xl sm:text-4xl md:text-5xl lg:text-7xl font-bold tracking-tight text-black md:text-white mb-4 md:mb-6"
          >
            {isDev ? (
              <span className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2">
                <motion.span
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.1, duration: 0.5 }}
                >
                  Ship code.
                </motion.span>
                <motion.span
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.25, duration: 0.5 }}
                >
                  Get paid.
                </motion.span>
                <motion.span
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.4, duration: 0.5 }}
                  className="relative"
                >
                  Repeat.
                  <motion.span
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: 1 }}
                    transition={{ delay: 0.7, duration: 0.5, ease: EASE_OUT_EXPO }}
                    className="absolute -bottom-1 md:-bottom-2 left-0 right-0 h-[3px] md:h-[4px] bg-black md:bg-white origin-left"
                  />
                </motion.span>
              </span>
            ) : (
              <>
                Discover{" "}
                <span className="relative inline-block">
                  <span>ready-made tools</span>
                  <motion.span
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: 1 }}
                    transition={{ delay: 0.6, duration: 0.5, ease: EASE_OUT_EXPO }}
                    className="absolute -bottom-0.5 md:-bottom-1 left-0 right-0 h-[2px] md:h-[3px] bg-neutral-900 origin-left"
                  />
                </span>
              </>
            )}
          </motion.h1>

          {/* Subtitle */}
          {isDev && (
            <motion.p
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.3, duration: 0.6 }}
              className="text-base md:text-xl text-neutral-600 md:text-neutral-400 max-w-2xl mx-auto mb-8 md:mb-16"
            >
              Deploy your Python functions. We handle hosting, billing, and payouts.
            </motion.p>
          )}

          {/* Hero Before/After Comparison - Desktop only */}
          {isDev && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.8, delay: 0.4, ease: EASE_OUT_EXPO }}
              className="hidden md:block w-full mb-12 md:mb-16"
            >
              <HeroBeforeAfter />
            </motion.div>
          )}

          {/* CTAs */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: isDev ? 0.5 : 0.4, ease: EASE_OUT_EXPO }}
            className="flex flex-col sm:flex-row items-center gap-3 w-full sm:w-auto"
          >
            {isDev ? (
              <>
                <Link
                  to={me ? "/editor" : "/auth"}
                  state={me ? undefined : { from: "/editor" }}
                  className="w-full sm:w-auto"
                >
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    className="h-12 md:h-14 px-6 md:px-8 w-full text-sm md:text-base rounded-full font-semibold bg-black md:bg-white text-white md:text-black shadow-lg shadow-black/20 md:shadow-white/10 transition-all flex items-center justify-center gap-2"
                  >
                    <Rocket className="w-4 h-4" />
                    Start Building
                  </motion.button>
                </Link>
                <Link to="/catalog" className="w-full sm:w-auto">
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    className="h-12 md:h-14 px-6 md:px-8 w-full text-sm md:text-base rounded-full border border-neutral-300 md:border-neutral-700 bg-transparent text-black md:text-white hover:bg-neutral-100 md:hover:bg-neutral-800 hover:border-neutral-400 md:hover:border-neutral-600 transition-all font-medium"
                  >
                    Explore Catalog
                  </motion.button>
                </Link>
              </>
            ) : (
              <>
                <Link to="/catalog" className="w-full sm:w-auto">
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.98 }}
                    className="h-12 md:h-14 px-6 md:px-8 w-full text-sm md:text-base rounded-full font-semibold bg-neutral-900 text-white shadow-lg shadow-neutral-900/20 transition-all"
                  >
                    Explore tools
                  </motion.button>
                </Link>
                {!me && (
                  <Link to="/auth" state={{ from: "/catalog" }} className="w-full sm:w-auto">
                    <motion.button
                      whileHover={{ scale: 1.02 }}
                      whileTap={{ scale: 0.98 }}
                      className="h-12 md:h-14 px-6 md:px-8 w-full text-sm md:text-base rounded-full border border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50 hover:border-neutral-300 transition-all font-medium"
                    >
                      Create free account
                    </motion.button>
                  </Link>
                )}
              </>
            )}
          </motion.div>

          {/* Tech hints - Minimal */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.6, delay: isDev ? 0.7 : 0.6 }}
            className="mt-10 md:mt-14 flex items-center justify-center gap-6 md:gap-8 text-[10px] md:text-xs text-neutral-500 uppercase tracking-widest"
          >
            {isDev ? (
              <>
                <span className="flex items-center gap-1.5">
                  <Terminal size={12} className="text-neutral-500 md:text-neutral-400" />
                  Python
                </span>
                <span className="w-px h-3 bg-neutral-300 md:bg-neutral-700" />
                <span className="flex items-center gap-1.5">
                  <Zap size={12} className="text-neutral-500 md:text-neutral-400" />
                  Instant
                </span>
                <span className="w-px h-3 bg-neutral-300 md:bg-neutral-700" />
                <span className="flex items-center gap-1.5">
                  <DollarSign size={12} className="text-neutral-500 md:text-neutral-400" />
                  Pay per use
                </span>
              </>
            ) : (
              <>
                <span className="flex items-center gap-1.5">
                  <Sparkles size={12} className="text-neutral-500 md:text-neutral-400" />
                  No code
                </span>
                <span className="w-px h-3 bg-neutral-300 md:bg-neutral-700" />
                <span className="flex items-center gap-1.5">
                  <Activity size={12} className="text-neutral-500 md:text-neutral-400" />
                  1-click
                </span>
                <span className="w-px h-3 bg-neutral-300 md:bg-neutral-700" />
                <span className="flex items-center gap-1.5">
                  <DollarSign size={12} className="text-neutral-500 md:text-neutral-400" />
                  Pay per use
                </span>
              </>
            )}
          </motion.div>

        </div>
      </motion.div>

      {/* Scroll indicator - Desktop only */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 1.2, duration: 0.8 }}
        className="hidden md:block absolute bottom-6 left-1/2 -translate-x-1/2"
      >
        <motion.div
          animate={{ y: [0, 6, 0] }}
          transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
          className="flex flex-col items-center gap-1"
        >
          <div className="w-5 h-8 rounded-full border border-neutral-600 flex items-start justify-center p-1.5">
            <motion.div
              animate={{ y: [0, 8, 0], opacity: [1, 0.3, 1] }}
              transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
              className="w-1 h-1.5 rounded-full bg-neutral-500"
            />
          </div>
        </motion.div>
      </motion.div>
    </section>
  );
}

/* -------------------- Animated Infographics -------------------- */

// Code to API Animation
const CodeToAPIGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  return (
    <div ref={ref} className="relative h-32 w-full flex items-center justify-center gap-4">
      {/* Code block */}
      <motion.div
        initial={{ opacity: 0, x: -20 }}
        animate={isInView ? { opacity: 1, x: 0 } : {}}
        transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
        className="relative"
      >
        <div className="w-20 h-20 rounded-xl bg-neutral-100 border border-neutral-200 p-2 font-mono text-[8px] leading-tight text-neutral-400 overflow-hidden">
          <motion.div
            animate={isInView ? { opacity: [0.5, 1, 0.5] } : {}}
            transition={{ duration: 2, repeat: Infinity }}
          >
            <span className="text-black">def</span> tool():<br/>
            &nbsp;&nbsp;<span className="text-neutral-500">return</span> data
          </motion.div>
        </div>
        <motion.div
          initial={{ scale: 0 }}
          animate={isInView ? { scale: 1 } : {}}
          transition={{ delay: 0.3, duration: 0.3 }}
          className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-black flex items-center justify-center"
        >
          <Terminal size={8} className="text-white" />
        </motion.div>
      </motion.div>

      {/* Arrow with pulse */}
      <div className="flex items-center gap-1">
        {[0, 1, 2].map((i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, scale: 0 }}
            animate={isInView ? { opacity: [0.3, 1, 0.3], scale: 1 } : {}}
            transition={{ delay: 0.5 + i * 0.1, duration: 1, repeat: Infinity, repeatDelay: 0.5 }}
            className="w-1.5 h-1.5 rounded-full bg-black"
          />
        ))}
      </div>

      {/* API + UI result */}
      <motion.div
        initial={{ opacity: 0, x: 20 }}
        animate={isInView ? { opacity: 1, x: 0 } : {}}
        transition={{ delay: 0.4, duration: 0.5, ease: EASE_OUT_EXPO }}
        className="flex flex-col gap-1.5"
      >
        <motion.div
          whileHover={{ scale: 1.05 }}
          className="h-9 w-20 rounded-lg bg-black text-white text-[8px] font-bold flex items-center justify-center gap-1"
        >
          <Globe size={10} /> API
        </motion.div>
        <motion.div
          whileHover={{ scale: 1.05 }}
          className="h-9 w-20 rounded-lg bg-white border border-neutral-200 text-[8px] font-bold flex items-center justify-center gap-1 text-black"
        >
          <Layers size={10} /> UI
        </motion.div>
      </motion.div>
    </div>
  );
};

// Monetization Coins Animation
const MonetizationGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  return (
    <div ref={ref} className="relative h-32 w-full flex items-center justify-center">
      <div className="relative">
        {/* Stacked coins animation */}
        {[0, 1, 2, 3, 4].map((i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 50, rotateX: 45 }}
            animate={isInView ? { opacity: 1, y: -i * 6, rotateX: 0 } : {}}
            transition={{ delay: 0.1 * i, duration: 0.4, ease: EASE_OUT_EXPO }}
            className="absolute left-1/2 -translate-x-1/2"
            style={{ bottom: 0 }}
          >
            <motion.div
              animate={isInView ? { y: [0, -2, 0] } : {}}
              transition={{ delay: 1 + i * 0.1, duration: 1.5, repeat: Infinity }}
              className="w-12 h-3 rounded-full bg-gradient-to-b from-neutral-200 to-neutral-300 border border-neutral-300 flex items-center justify-center"
              style={{ boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}
            >
              <span className="text-[6px] font-bold text-neutral-500">$</span>
            </motion.div>
          </motion.div>
        ))}

        {/* Floating dollar signs */}
        {[
          { x: -30, delay: 0.5 },
          { x: 30, delay: 0.8 },
          { x: 0, delay: 1.1 },
        ].map((item, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 0 }}
            animate={isInView ? { opacity: [0, 1, 0], y: -60 } : {}}
            transition={{ delay: item.delay, duration: 2, repeat: Infinity, repeatDelay: 1 }}
            className="absolute bottom-8 left-1/2 text-emerald-500 font-bold text-sm"
            style={{ x: item.x }}
          >
            +$
          </motion.div>
        ))}
      </div>
    </div>
  );
};

// Agent Network Animation
const AgentNetworkGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  const agents = [
    { name: "Claude", x: 0, y: 0 },
    { name: "GPT", x: -35, y: -25 },
    { name: "Lang", x: 35, y: -25 },
  ];

  return (
    <div ref={ref} className="relative h-32 w-full flex items-center justify-center">
      <div className="relative w-32 h-24">
        {/* Connection lines */}
        <svg className="absolute inset-0 w-full h-full" viewBox="0 0 128 96">
          {/* Lines from center to others */}
          {[
            { x1: 64, y1: 60, x2: 29, y2: 35 },
            { x1: 64, y1: 60, x2: 99, y2: 35 },
            { x1: 29, y1: 35, x2: 99, y2: 35 },
          ].map((line, i) => (
            <motion.line
              key={i}
              x1={line.x1}
              y1={line.y1}
              x2={line.x1}
              y2={line.y1}
              animate={isInView ? { x2: line.x2, y2: line.y2 } : {}}
              transition={{ delay: 0.3 + i * 0.1, duration: 0.5, ease: EASE_OUT_EXPO }}
              stroke="currentColor"
              strokeWidth="1"
              className="text-neutral-300"
            />
          ))}

          {/* Animated pulse on lines */}
          {isInView && [0, 1, 2].map((i) => (
            <motion.circle
              key={`pulse-${i}`}
              r="2"
              fill="currentColor"
              className="text-black"
              initial={{ opacity: 0 }}
              animate={{
                opacity: [0, 1, 0],
                cx: [64, i === 0 ? 29 : i === 1 ? 99 : 29, i === 0 ? 29 : i === 1 ? 99 : 99],
                cy: [60, i === 0 ? 35 : i === 1 ? 35 : 35, i === 0 ? 35 : i === 1 ? 35 : 35],
              }}
              transition={{ delay: 1 + i * 0.3, duration: 1.5, repeat: Infinity, repeatDelay: 1 }}
            />
          ))}
        </svg>

        {/* Center node - Your Tool */}
        <motion.div
          initial={{ opacity: 0, scale: 0 }}
          animate={isInView ? { opacity: 1, scale: 1 } : {}}
          transition={{ duration: 0.4, ease: EASE_OUT_EXPO }}
          className="absolute left-1/2 bottom-2 -translate-x-1/2 w-10 h-10 rounded-xl bg-black text-white flex items-center justify-center shadow-lg"
        >
          <Box size={16} />
        </motion.div>

        {/* Agent nodes */}
        {agents.slice(1).map((agent, i) => (
          <motion.div
            key={agent.name}
            initial={{ opacity: 0, scale: 0 }}
            animate={isInView ? { opacity: 1, scale: 1 } : {}}
            transition={{ delay: 0.2 + i * 0.1, duration: 0.4, ease: EASE_OUT_EXPO }}
            className="absolute w-8 h-8 rounded-lg bg-white border border-neutral-200 flex items-center justify-center text-[8px] font-bold text-neutral-600 shadow-sm"
            style={{
              left: `calc(50% + ${agent.x}px - 16px)`,
              top: `calc(35% + ${agent.y}px - 16px)`,
            }}
          >
            <motion.div
              animate={isInView ? { scale: [1, 1.1, 1] } : {}}
              transition={{ delay: 1 + i * 0.2, duration: 2, repeat: Infinity }}
            >
              <Cpu size={14} />
            </motion.div>
          </motion.div>
        ))}
      </div>
    </div>
  );
};

// Secure Sandbox Animation
const SandboxGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  return (
    <div ref={ref} className="relative h-32 w-full flex items-center justify-center">
      <div className="relative">
        {/* Outer shield ring */}
        <motion.div
          initial={{ opacity: 0, scale: 0.5 }}
          animate={isInView ? { opacity: 1, scale: 1 } : {}}
          transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
          className="relative"
        >
          {/* Rotating ring */}
          <motion.div
            animate={isInView ? { rotate: 360 } : {}}
            transition={{ duration: 20, repeat: Infinity, ease: "linear" }}
            className="w-24 h-24 rounded-full border-2 border-dashed border-neutral-200"
          />

          {/* Pulsing shield background */}
          <motion.div
            animate={isInView ? { scale: [1, 1.1, 1], opacity: [0.1, 0.2, 0.1] } : {}}
            transition={{ duration: 2, repeat: Infinity }}
            className="absolute inset-2 rounded-full bg-black"
          />

          {/* Inner shield */}
          <motion.div
            initial={{ opacity: 0, scale: 0 }}
            animate={isInView ? { opacity: 1, scale: 1 } : {}}
            transition={{ delay: 0.3, duration: 0.4, ease: EASE_OUT_EXPO }}
            className="absolute inset-3 rounded-full bg-neutral-100 border border-neutral-200 flex items-center justify-center"
          >
            <motion.div
              animate={isInView ? { y: [0, -2, 0] } : {}}
              transition={{ duration: 2, repeat: Infinity }}
            >
              <Lock size={20} className="text-black" />
            </motion.div>
          </motion.div>

          {/* Orbiting dots */}
          {[0, 1, 2].map((i) => (
            <motion.div
              key={i}
              animate={isInView ? { rotate: 360 } : {}}
              transition={{ duration: 8, repeat: Infinity, ease: "linear", delay: i * 2.67 }}
              className="absolute inset-0"
              style={{ transformOrigin: 'center' }}
            >
              <motion.div
                className="absolute -top-1 left-1/2 -translate-x-1/2 w-2 h-2 rounded-full bg-black"
                animate={isInView ? { scale: [1, 1.2, 1] } : {}}
                transition={{ duration: 1, repeat: Infinity, delay: i * 0.33 }}
              />
            </motion.div>
          ))}
        </motion.div>
      </div>
    </div>
  );
};

// Time Saver Animation
const TimeSaverGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  return (
    <div ref={ref} className="relative h-32 w-full flex items-center justify-center gap-3">
      {/* Before: Multiple steps */}
      <motion.div
        initial={{ opacity: 0, x: -20 }}
        animate={isInView ? { opacity: 1, x: 0 } : {}}
        transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
        className="flex flex-col gap-1"
      >
        {[0, 1, 2, 3].map((i) => (
          <motion.div
            key={i}
            initial={{ width: 0 }}
            animate={isInView ? { width: 32 } : {}}
            transition={{ delay: 0.1 * i, duration: 0.3 }}
            className="h-2 rounded bg-neutral-200"
          />
        ))}
        <span className="text-[8px] text-neutral-400 mt-1">Manual</span>
      </motion.div>

      {/* Arrow */}
      <motion.div
        initial={{ opacity: 0, scale: 0 }}
        animate={isInView ? { opacity: 1, scale: 1 } : {}}
        transition={{ delay: 0.5, duration: 0.3 }}
      >
        <ArrowRight size={16} className="text-neutral-300" />
      </motion.div>

      {/* After: One click */}
      <motion.div
        initial={{ opacity: 0, x: 20 }}
        animate={isInView ? { opacity: 1, x: 0 } : {}}
        transition={{ delay: 0.3, duration: 0.5, ease: EASE_OUT_EXPO }}
        className="flex flex-col items-center"
      >
        <motion.div
          whileHover={{ scale: 1.1 }}
          animate={isInView ? { boxShadow: ['0 0 0 0 rgba(0,0,0,0.1)', '0 0 0 8px rgba(0,0,0,0)', '0 0 0 0 rgba(0,0,0,0.1)'] } : {}}
          transition={{ duration: 2, repeat: Infinity }}
          className="w-12 h-12 rounded-xl bg-black text-white flex items-center justify-center"
        >
          <Zap size={20} />
        </motion.div>
        <span className="text-[8px] text-neutral-400 mt-1">1-click</span>
      </motion.div>
    </div>
  );
};

// Tools Library Animation
const ToolsLibraryGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  const tools = [
    { icon: Layers, delay: 0 },
    { icon: Activity, delay: 0.1 },
    { icon: Code2, delay: 0.2 },
    { icon: Box, delay: 0.3 },
    { icon: Sparkles, delay: 0.4 },
    { icon: Globe, delay: 0.5 },
  ];

  return (
    <div ref={ref} className="relative h-32 w-full flex items-center justify-center">
      <div className="grid grid-cols-3 gap-2">
        {tools.map((tool, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, scale: 0, rotate: -10 }}
            animate={isInView ? { opacity: 1, scale: 1, rotate: 0 } : {}}
            transition={{ delay: tool.delay, duration: 0.4, ease: EASE_OUT_EXPO }}
            whileHover={{ scale: 1.1, rotate: 5 }}
            className="w-10 h-10 rounded-lg bg-white border border-neutral-200 flex items-center justify-center shadow-sm hover:shadow-md transition-shadow cursor-pointer"
          >
            <motion.div
              animate={isInView ? { y: [0, -2, 0] } : {}}
              transition={{ delay: 1 + tool.delay, duration: 2, repeat: Infinity }}
            >
              <tool.icon size={16} className="text-neutral-600" />
            </motion.div>
          </motion.div>
        ))}
      </div>
    </div>
  );
};

// Pricing Transparency Animation
const PricingGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  return (
    <div ref={ref} className="relative h-32 w-full flex items-center justify-center">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={isInView ? { opacity: 1, y: 0 } : {}}
        transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
        className="relative"
      >
        {/* Price tag */}
        <motion.div
          whileHover={{ scale: 1.05 }}
          className="relative bg-white rounded-2xl border border-neutral-700 p-4 shadow-xl"
        >
          <div className="text-[10px] text-neutral-400 mb-1">Cost per run</div>
          <div className="flex items-baseline gap-1">
            <span className="text-2xl font-bold text-white">$0.05</span>
          </div>

          {/* Check mark */}
          <motion.div
            initial={{ scale: 0 }}
            animate={isInView ? { scale: 1 } : {}}
            transition={{ delay: 0.5, type: "spring", stiffness: 500 }}
            className="absolute -top-2 -right-2 w-6 h-6 rounded-full bg-white flex items-center justify-center shadow-md"
          >
            <CheckCircle2 size={14} className="text-black" />
          </motion.div>
        </motion.div>

        {/* Floating "no hidden fees" */}
        <motion.div
          initial={{ opacity: 0, x: -10 }}
          animate={isInView ? { opacity: 1, x: 0 } : {}}
          transition={{ delay: 0.7, duration: 0.3 }}
          className="absolute -bottom-3 -left-4 text-[8px] font-medium text-neutral-400 bg-neutral-800 px-2 py-1 rounded-full"
        >
          No hidden fees
        </motion.div>
      </motion.div>
    </div>
  );
};

/* -------------------- Brutal Contrast Section (Option C) -------------------- */
function BrutalContrast() {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });
  const [showAfter, setShowAfter] = React.useState(false);

  // Trigger after animation when in view
  React.useEffect(() => {
    if (isInView) {
      const timer = setTimeout(() => setShowAfter(true), 1500);
      return () => clearTimeout(timer);
    }
  }, [isInView]);

  const beforeSteps = [
    "Code", "Docker", "CI/CD", "Cloud", "Stripe", "Marketing", "Support", "Invoices", "Accounting"
  ];

  const afterSteps = ["Code", "Money"];

  return (
    <section ref={ref} className="py-24 md:py-40 bg-black text-white relative overflow-hidden">
      {/* Animated background grain */}
      <div className="absolute inset-0 opacity-[0.03]">
        <motion.div
          animate={{ backgroundPosition: ['0% 0%', '100% 100%'] }}
          transition={{ duration: 20, repeat: Infinity, ease: "linear" }}
          className="absolute inset-0"
          style={{
            backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)'/%3E%3C/svg%3E")`,
            backgroundSize: '128px 128px'
          }}
        />
      </div>

      {/* Glowing orb */}
      <motion.div
        animate={{
          scale: [1, 1.2, 1],
          opacity: [0.1, 0.2, 0.1]
        }}
        transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[500px] md:w-[800px] md:h-[800px] rounded-full bg-white/5 blur-[100px] pointer-events-none"
      />

      <div className="max-w-5xl mx-auto px-5 sm:px-6 relative z-10">
        {/* Main headline */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={isInView ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
          className="text-center mb-16 md:mb-24"
        >
          <h2 className="text-3xl md:text-5xl lg:text-7xl font-bold tracking-tight mb-4 md:mb-6 flex flex-wrap items-center justify-center gap-x-4 gap-y-2">
            <motion.span
              initial={{ opacity: 0, y: 20 }}
              animate={isInView ? { opacity: 1, y: 0 } : {}}
              transition={{ delay: 0.1, duration: 0.5 }}
            >
              Ship code.
            </motion.span>
            <motion.span
              initial={{ opacity: 0, y: 20 }}
              animate={isInView ? { opacity: 1, y: 0 } : {}}
              transition={{ delay: 0.25, duration: 0.5 }}
            >
              Get paid.
            </motion.span>
            <motion.span
              initial={{ opacity: 0, y: 20 }}
              animate={isInView ? { opacity: 1, y: 0 } : {}}
              transition={{ delay: 0.4, duration: 0.5 }}
              className="relative"
            >
              Repeat.
              <motion.span
                initial={{ scaleX: 0 }}
                animate={isInView ? { scaleX: 1 } : {}}
                transition={{ delay: 0.7, duration: 0.5, ease: EASE_OUT_EXPO }}
                className="absolute -bottom-1 md:-bottom-2 left-0 right-0 h-[3px] md:h-[4px] bg-white origin-left"
              />
            </motion.span>
          </h2>
          <motion.p
            initial={{ opacity: 0 }}
            animate={isInView ? { opacity: 1 } : {}}
            transition={{ delay: 0.3, duration: 0.6 }}
            className="text-lg md:text-xl text-neutral-400 max-w-2xl mx-auto"
          >
            Deploy your Python functions. We handle hosting, billing, and payouts.
          </motion.p>
        </motion.div>

        {/* Before / After Comparison */}
        <div className="grid md:grid-cols-2 gap-6 md:gap-10 items-stretch">
          {/* BEFORE */}
          <motion.div
            initial={{ opacity: 0, x: -30 }}
            animate={isInView ? { opacity: 1, x: 0 } : {}}
            transition={{ duration: 0.6, delay: 0.2, ease: EASE_OUT_EXPO }}
            className="relative flex flex-col"
          >
            <motion.div
              className="text-xs uppercase tracking-[0.2em] font-medium mb-6 flex items-center gap-2"
              animate={showAfter ? { color: "#ef4444" } : { color: "#737373" }}
              transition={{ duration: 0.4 }}
            >
              <motion.span
                animate={showAfter ? { rotate: [0, -10, 0], scale: [1, 1.2, 1] } : {}}
                transition={{ duration: 0.4 }}
              >
                {showAfter ? "✗" : "○"}
              </motion.span>
              Before Functory
            </motion.div>

            <motion.div
              className="relative p-6 md:p-8 rounded-2xl md:rounded-3xl border bg-neutral-900/50 backdrop-blur-sm flex-1"
              animate={showAfter ? {
                borderColor: "rgba(239, 68, 68, 0.4)",
                scale: 0.98,
                y: 4
              } : {
                borderColor: "rgba(38, 38, 38, 1)",
                scale: 1,
                y: 0
              }}
              transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
            >
              {/* Chaotic flow */}
              <div className="flex flex-wrap gap-2 md:gap-3 items-center relative">
                {beforeSteps.map((step, i) => (
                  <React.Fragment key={step}>
                    <motion.span
                      initial={{ opacity: 0, scale: 0.8, y: 10 }}
                      animate={isInView ? {
                        opacity: showAfter ? 0.5 : 1,
                        scale: 1,
                        y: 0
                      } : {}}
                      transition={{
                        delay: showAfter ? i * 0.02 : 0.4 + i * 0.08,
                        duration: 0.4,
                        ease: EASE_OUT_EXPO
                      }}
                      className={cls(
                        "relative px-3 py-1.5 md:px-4 md:py-2 rounded-lg text-xs md:text-sm font-medium border transition-all duration-300",
                        showAfter
                          ? "bg-neutral-900 text-neutral-500 border-neutral-800"
                          : "bg-neutral-800 text-neutral-400 border-neutral-700"
                      )}
                    >
                      {step}
                      {/* Individual strikethrough for each item */}
                      <AnimatePresence>
                        {showAfter && (
                          <motion.span
                            initial={{ scaleX: 0 }}
                            animate={{ scaleX: 1 }}
                            transition={{ delay: i * 0.03, duration: 0.3, ease: EASE_OUT_EXPO }}
                            className="absolute left-1 right-1 top-1/2 h-[1.5px] bg-red-500/70 origin-left pointer-events-none"
                          />
                        )}
                      </AnimatePresence>
                    </motion.span>
                    {i < beforeSteps.length - 1 && (
                      <motion.span
                        initial={{ opacity: 0 }}
                        animate={isInView ? { opacity: showAfter ? 0.15 : 0.3 } : {}}
                        transition={{ delay: 0.5 + i * 0.08, duration: 0.3 }}
                        className="text-neutral-600"
                      >
                        →
                      </motion.span>
                    )}
                  </React.Fragment>
                ))}
              </div>

              {/* Big X overlay */}
              <AnimatePresence>
                {showAfter && (
                  <motion.div
                    initial={{ opacity: 0, scale: 0.5, rotate: -45 }}
                    animate={{ opacity: 0.15, scale: 1, rotate: 0 }}
                    transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
                    className="absolute inset-0 flex items-center justify-center pointer-events-none"
                  >
                    <span className="text-[120px] md:text-[150px] font-bold text-red-500 select-none">✗</span>
                  </motion.div>
                )}
              </AnimatePresence>
            </motion.div>

            {/* Pain indicator */}
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={isInView ? {
                opacity: showAfter ? 0.5 : 1,
                y: 0,
                scale: showAfter ? 0.95 : 1
              } : {}}
              transition={{ delay: showAfter ? 0 : 1.2, duration: 0.4 }}
              className="mt-4 flex items-center gap-2 text-neutral-500"
            >
              <Activity size={14} />
              <span className="text-xs">Complexity × Time × Stress</span>
            </motion.div>
          </motion.div>

          {/* AFTER */}
          <motion.div
            initial={{ opacity: 0, x: 30 }}
            animate={isInView ? { opacity: 1, x: 0 } : {}}
            transition={{ duration: 0.6, delay: 0.4, ease: EASE_OUT_EXPO }}
            className="relative flex flex-col"
          >
            <motion.div
              className="text-xs uppercase tracking-[0.2em] font-medium mb-6 flex items-center gap-2"
              animate={showAfter ? { color: "#22c55e" } : { color: "#737373" }}
              transition={{ duration: 0.4 }}
            >
              <motion.span
                animate={showAfter ? {
                  rotate: [0, 360],
                  scale: [1, 1.4, 1]
                } : {}}
                transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
              >
                {showAfter ? "✓" : "○"}
              </motion.span>
              With Functory
            </motion.div>

            <motion.div
              animate={showAfter ? {
                borderColor: "rgba(34, 197, 94, 0.5)",
                boxShadow: "0 0 80px -20px rgba(34, 197, 94, 0.4), 0 0 40px -10px rgba(255, 255, 255, 0.15)",
                scale: 1.02,
                y: -4
              } : {
                borderColor: "rgba(64, 64, 64, 1)",
                boxShadow: "0 0 0 0 rgba(0,0,0,0)",
                scale: 1,
                y: 0
              }}
              transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
              className="relative p-6 md:p-8 rounded-2xl md:rounded-3xl border bg-neutral-900/80 backdrop-blur-sm flex-1 flex items-center justify-center"
            >
              {/* Simple flow */}
              <div className="flex items-center gap-4 md:gap-8">
                {afterSteps.map((step, i) => (
                  <React.Fragment key={step}>
                    <motion.span
                      initial={{ opacity: 0.3, scale: 0.9, y: 10 }}
                      animate={showAfter ? {
                        opacity: 1,
                        scale: 1,
                        y: 0
                      } : {
                        opacity: 0.3,
                        scale: 0.9,
                        y: 0
                      }}
                      transition={{
                        delay: showAfter ? 0.1 + i * 0.15 : 0,
                        duration: 0.5,
                        type: "spring",
                        stiffness: 200,
                        damping: 15
                      }}
                      className={cls(
                        "px-5 py-2.5 md:px-8 md:py-4 rounded-xl text-sm md:text-lg font-bold border-2 transition-all duration-500",
                        i === 0
                          ? "bg-neutral-800 text-white border-neutral-600"
                          : showAfter
                            ? "bg-white text-black border-white shadow-[0_0_40px_rgba(255,255,255,0.4)]"
                            : "bg-neutral-800 text-neutral-400 border-neutral-700"
                      )}
                    >
                      {step}
                    </motion.span>
                    {i < afterSteps.length - 1 && (
                      <motion.div
                        initial={{ opacity: 0, scale: 0, x: -10 }}
                        animate={showAfter ? { opacity: 1, scale: 1, x: 0 } : {}}
                        transition={{
                          delay: 0.25,
                          duration: 0.4,
                          type: "spring",
                          stiffness: 400,
                          damping: 15
                        }}
                        className="flex items-center relative"
                      >
                        <motion.div
                          animate={showAfter ? {
                            x: [0, 8, 0],
                            scale: [1, 1.15, 1]
                          } : {}}
                          transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut" }}
                        >
                          <ArrowRight size={28} className="text-white" strokeWidth={2.5} />
                        </motion.div>
                        {/* Glow trail */}
                        <motion.div
                          animate={showAfter ? { opacity: [0, 0.8, 0], x: [-15, 5, 25] } : { opacity: 0 }}
                          transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut" }}
                          className="absolute inset-0 blur-sm pointer-events-none"
                        >
                          <ArrowRight size={28} className="text-green-400" strokeWidth={2.5} />
                        </motion.div>
                      </motion.div>
                    )}
                  </React.Fragment>
                ))}
              </div>

              {/* Success badge with particles */}
              <AnimatePresence>
                {showAfter && (
                  <>
                    {/* Main badge */}
                    <motion.div
                      initial={{ opacity: 0, scale: 0, rotate: -180 }}
                      animate={{ opacity: 1, scale: 1, rotate: 0 }}
                      transition={{
                        delay: 0.3,
                        duration: 0.5,
                        type: "spring",
                        stiffness: 300,
                        damping: 15
                      }}
                      className="absolute -top-4 -right-4"
                    >
                      <motion.div
                        animate={{
                          scale: [1, 1.2, 1],
                          rotate: [0, 5, -5, 0]
                        }}
                        transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
                        className="w-10 h-10 rounded-full bg-green-500 flex items-center justify-center shadow-[0_0_30px_rgba(34,197,94,0.6)]"
                      >
                        <CheckCircle2 size={20} className="text-white" strokeWidth={2.5} />
                      </motion.div>
                    </motion.div>

                    {/* Sparkle particles */}
                    {[...Array(8)].map((_, i) => (
                      <motion.div
                        key={i}
                        initial={{ opacity: 0, scale: 0 }}
                        animate={{
                          opacity: [0, 1, 0],
                          scale: [0, 1.2, 0],
                          x: [0, (i % 2 === 0 ? 1 : -1) * (25 + i * 8)],
                          y: [0, -35 - i * 6]
                        }}
                        transition={{
                          delay: 0.35 + i * 0.04,
                          duration: 0.7,
                          ease: "easeOut"
                        }}
                        className="absolute -top-2 -right-2 w-2 h-2 rounded-full bg-green-400"
                      />
                    ))}
                  </>
                )}
              </AnimatePresence>
            </motion.div>

            {/* Joy indicator */}
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={showAfter ? {
                opacity: 1,
                y: 0,
                scale: 1
              } : {
                opacity: 0.3,
                scale: 0.95
              }}
              transition={{ delay: showAfter ? 0.4 : 0, duration: 0.4 }}
              className="mt-4 flex items-center gap-2"
            >
              <motion.div
                animate={showAfter ? { rotate: [0, 20, -20, 0] } : {}}
                transition={{ duration: 0.5, delay: 0.5 }}
              >
                <Zap size={14} className={showAfter ? "text-green-400" : "text-neutral-500"} />
              </motion.div>
              <span className={cls(
                "text-xs font-medium transition-colors duration-300",
                showAfter ? "text-green-400" : "text-neutral-500"
              )}>
                Focus × Revenue × Freedom
              </span>
            </motion.div>
          </motion.div>
        </div>

        {/* Bottom CTA hint */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={isInView && showAfter ? { opacity: 1, y: 0 } : {}}
          transition={{ delay: 0.5, duration: 0.6 }}
          className="mt-16 md:mt-24 text-center"
        >
          <motion.p
            className="text-neutral-500 text-sm md:text-base mb-6"
          >
            Join the devs who stopped wasting time on infra.
          </motion.p>
          <Link to="/editor">
            <motion.button
              whileHover={{ scale: 1.02, y: -2 }}
              whileTap={{ scale: 0.98 }}
              className="inline-flex items-center gap-2 px-8 py-4 rounded-full bg-white text-black font-semibold text-sm md:text-base shadow-[0_0_40px_-10px_rgba(255,255,255,0.3)] transition-all"
            >
              Start now
              <motion.span
                animate={{ x: [0, 4, 0] }}
                transition={{ duration: 1.5, repeat: Infinity }}
              >
                <ArrowRight size={18} />
              </motion.span>
            </motion.button>
          </Link>
        </motion.div>
      </div>
    </section>
  );
}

/* -------------------- Features Section -------------------- */
function Features({ isDev }) {
  const sectionRef = React.useRef(null);
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start end", "end start"]
  });

  const backgroundY = useTransform(scrollYProgress, [0, 1], [0, -100]);

  return (
    <section ref={sectionRef} className="py-20 md:py-40 bg-neutral-50 border-t border-neutral-100 relative overflow-hidden">
      {/* Animated section number - more visible on mobile */}
      <motion.span
        style={{ y: backgroundY }}
        className="absolute top-10 md:top-20 -left-4 md:left-8 text-[8rem] md:text-[18rem] font-bold text-white tracking-tighter select-none pointer-events-none"
      >
        01
      </motion.span>

      <div className="max-w-6xl mx-auto px-5 sm:px-6 relative z-10">
        <SectionTitle
          align="center"
          subtitle={
            isDev
              ? "We killed the ops. Write your tool, start making money in minutes."
              : "Discover unique tools to clean your files, create content, and save time."
          }
        >
          Why Functory?
        </SectionTitle>

        {/* Creative Feature Cards - Enhanced for mobile */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 md:gap-5">
          {isDev ? (
            <>
              {/* Card 1: Instant API & UI */}
              <motion.div
                initial={{ opacity: 0, y: 40, scale: 0.95 }}
                whileInView={{ opacity: 1, y: 0, scale: 1 }}
                viewport={{ once: true, margin: "-5%" }}
                transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
                whileTap={{ scale: 0.98 }}
                className="group relative p-5 md:p-6 rounded-2xl md:rounded-3xl bg-white border border-neutral-200 active:border-neutral-300 md:hover:border-neutral-300 active:shadow-lg md:hover:shadow-[0_20px_50px_-15px_rgba(0,0,0,0.1)] transition-all duration-300"
              >
                <CodeToAPIGraphic />
                <div className="mt-4 text-center">
                  <h3 className="text-base md:text-lg font-semibold text-black mb-1">Instant API & UI</h3>
                  <p className="text-sm text-neutral-500">Push code, get API + UI + SDKs automatically</p>
                </div>
              </motion.div>

              {/* Card 2: Monetization */}
              <motion.div
                initial={{ opacity: 0, y: 40, scale: 0.95 }}
                whileInView={{ opacity: 1, y: 0, scale: 1 }}
                viewport={{ once: true, margin: "-5%" }}
                transition={{ duration: 0.5, delay: 0.1, ease: EASE_OUT_EXPO }}
                whileTap={{ scale: 0.98 }}
                className="group relative p-5 md:p-6 rounded-2xl md:rounded-3xl bg-white border border-neutral-200 active:border-neutral-300 md:hover:border-neutral-300 active:shadow-lg md:hover:shadow-[0_20px_50px_-15px_rgba(0,0,0,0.1)] transition-all duration-300"
              >
                <MonetizationGraphic />
                <div className="mt-4 text-center">
                  <h3 className="text-base md:text-lg font-semibold text-black mb-1">Monetization Built-in</h3>
                  <p className="text-sm text-neutral-500">Set your price, get paid in real dollars</p>
                </div>
              </motion.div>

              {/* Card 3: Agent Ready */}
              <motion.div
                initial={{ opacity: 0, y: 40, scale: 0.95 }}
                whileInView={{ opacity: 1, y: 0, scale: 1 }}
                viewport={{ once: true, margin: "-5%" }}
                transition={{ duration: 0.5, delay: 0.15, ease: EASE_OUT_EXPO }}
                whileTap={{ scale: 0.98 }}
                className="group relative p-5 md:p-6 rounded-2xl md:rounded-3xl bg-white border border-neutral-200 active:border-neutral-300 md:hover:border-neutral-300 active:shadow-lg md:hover:shadow-[0_20px_50px_-15px_rgba(0,0,0,0.1)] transition-all duration-300"
              >
                <AgentNetworkGraphic />
                <div className="mt-4 text-center">
                  <h3 className="text-base md:text-lg font-semibold text-black mb-1">Agent Ready (MCP)</h3>
                  <p className="text-sm text-neutral-500">Works with Claude, GPT & LangChain out of the box</p>
                </div>
              </motion.div>

              {/* Card 4: Secure Sandbox */}
              <motion.div
                initial={{ opacity: 0, y: 40, scale: 0.95 }}
                whileInView={{ opacity: 1, y: 0, scale: 1 }}
                viewport={{ once: true, margin: "-5%" }}
                transition={{ duration: 0.5, delay: 0.2, ease: EASE_OUT_EXPO }}
                whileTap={{ scale: 0.98 }}
                className="group relative p-5 md:p-6 rounded-2xl md:rounded-3xl bg-white border border-neutral-200 active:border-neutral-300 md:hover:border-neutral-300 active:shadow-lg md:hover:shadow-[0_20px_50px_-15px_rgba(0,0,0,0.1)] transition-all duration-300"
              >
                <SandboxGraphic />
                <div className="mt-4 text-center">
                  <h3 className="text-base md:text-lg font-semibold text-black mb-1">Secure Sandbox</h3>
                  <p className="text-sm text-neutral-500">Isolated micro-VMs, zero shared state</p>
                </div>
              </motion.div>
            </>
          ) : (
            <>
              {/* User Card 1: Tools Library */}
              <motion.div
                initial={{ opacity: 0, y: 40, scale: 0.95 }}
                whileInView={{ opacity: 1, y: 0, scale: 1 }}
                viewport={{ once: true, margin: "-5%" }}
                transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
                whileTap={{ scale: 0.98 }}
                className="group relative p-5 md:p-6 rounded-2xl md:rounded-3xl bg-white border border-neutral-200 active:border-neutral-300 md:hover:border-neutral-300 active:shadow-lg md:hover:shadow-[0_20px_50px_-15px_rgba(0,0,0,0.1)] transition-all duration-300"
              >
                <ToolsLibraryGraphic />
                <div className="mt-4 text-center">
                  <h3 className="text-base md:text-lg font-semibold text-black mb-1">Powerful tools library</h3>
                  <p className="text-sm text-neutral-500">Ready-to-use tools for any task</p>
                </div>
              </motion.div>

              {/* User Card 2: Pricing - Dark */}
              <motion.div
                initial={{ opacity: 0, y: 40, scale: 0.95 }}
                whileInView={{ opacity: 1, y: 0, scale: 1 }}
                viewport={{ once: true, margin: "-5%" }}
                transition={{ duration: 0.5, delay: 0.1, ease: EASE_OUT_EXPO }}
                whileTap={{ scale: 0.98 }}
                className="group relative p-5 md:p-6 rounded-2xl md:rounded-3xl bg-black border border-neutral-800 active:border-neutral-600 transition-all duration-300"
              >
                <PricingGraphic />
                <div className="mt-4 text-center">
                  <h3 className="text-base md:text-lg font-semibold text-white mb-1">Safe & simple pricing</h3>
                  <p className="text-sm text-neutral-400">Pay per use, know the cost upfront</p>
                </div>
              </motion.div>

              {/* User Card 3: Time Saver */}
              <motion.div
                initial={{ opacity: 0, y: 40, scale: 0.95 }}
                whileInView={{ opacity: 1, y: 0, scale: 1 }}
                viewport={{ once: true, margin: "-5%" }}
                transition={{ duration: 0.5, delay: 0.15, ease: EASE_OUT_EXPO }}
                whileTap={{ scale: 0.98 }}
                className="group relative p-5 md:p-6 rounded-2xl md:rounded-3xl bg-white border border-neutral-200 active:border-neutral-300 md:hover:border-neutral-300 active:shadow-lg md:hover:shadow-[0_20px_50px_-15px_rgba(0,0,0,0.1)] transition-all duration-300"
              >
                <TimeSaverGraphic />
                <div className="mt-4 text-center">
                  <h3 className="text-base md:text-lg font-semibold text-black mb-1">Huge time saver</h3>
                  <p className="text-sm text-neutral-500">From manual steps to one click</p>
                </div>
              </motion.div>

              {/* User Card 4: Automations */}
              <motion.div
                initial={{ opacity: 0, y: 40, scale: 0.95 }}
                whileInView={{ opacity: 1, y: 0, scale: 1 }}
                viewport={{ once: true, margin: "-5%" }}
                transition={{ duration: 0.5, delay: 0.2, ease: EASE_OUT_EXPO }}
                whileTap={{ scale: 0.98 }}
                className="group relative p-5 md:p-6 rounded-2xl md:rounded-3xl bg-white border border-neutral-200 active:border-neutral-300 md:hover:border-neutral-300 active:shadow-lg md:hover:shadow-[0_20px_50px_-15px_rgba(0,0,0,0.1)] transition-all duration-300"
              >
                <SandboxGraphic />
                <div className="mt-4 text-center">
                  <h3 className="text-base md:text-lg font-semibold text-black mb-1">Secure & reliable</h3>
                  <p className="text-sm text-neutral-500">Your data stays safe, always</p>
                </div>
              </motion.div>
            </>
          )}
        </div>
      </div>
    </section>
  );
}

/* -------------------- Interactive Starter Pack -------------------- */
function StarterPack({ isDev }) {
  const { me } = useAuth();
  const sectionRef = React.useRef(null);
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start end", "end start"]
  });

  const backgroundY = useTransform(scrollYProgress, [0, 1], [0, -100]);

  const items = [
    { name: "Clean Duplicates", tag: "Data", desc: "Smart fuzzy deduplication for CSV/Excel.", icon: Layers },
    { name: "Tool Idea Gen", tag: "AI", desc: "Generate random valid tool ideas.", icon: Sparkles },
    { name: "White Noise Gen", tag: "Audio", desc: "Create focused audio files instantly.", icon: Activity },
    { name: "NaN Remover", tag: "Cleaner", desc: "Cleanup messy datasets in one click.", icon: ShieldCheck },
  ];

  return (
    <section ref={sectionRef} className="py-20 md:py-40 bg-white relative overflow-hidden">
      <motion.span
        style={{ y: backgroundY }}
        className="absolute top-10 md:top-20 -right-8 md:right-8 text-[8rem] md:text-[18rem] font-bold text-neutral-50 tracking-tighter select-none pointer-events-none"
      >
        02
      </motion.span>

      <div className="max-w-7xl mx-auto px-5 sm:px-6 relative z-10">
        <div className="flex flex-col md:flex-row md:items-end justify-between mb-10 md:mb-16 gap-6 md:gap-8">
          <SectionTitle
            subtitle={
              isDev
                ? "Don't know what to build? Try running these tools instantly."
                : "Don't know where to start? Try these tools and see how Functory can speed up your work."
            }
          >
            Start in seconds
          </SectionTitle>
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
            className="md:mb-24"
          >
            <Link to="/catalog">
              <motion.button
                whileHover={{ scale: 1.02, y: -2 }}
                whileTap={{ scale: 0.96 }}
                className="w-full md:w-auto rounded-2xl md:rounded-full px-8 py-4 text-base bg-black text-white transition-all flex items-center justify-center gap-2 shadow-[0_10px_40px_-10px_rgba(0,0,0,0.4)] active:shadow-[0_5px_20px_-5px_rgba(0,0,0,0.4)]"
              >
                Browse Catalog <ArrowRight size={18} />
              </motion.button>
            </Link>
          </motion.div>
        </div>

        {/* Horizontal scroll on mobile */}
        <div className="md:grid md:grid-cols-2 lg:grid-cols-4 md:gap-5">
          {/* Mobile: horizontal scroll */}
          <div className="flex md:hidden gap-4 overflow-x-auto pb-4 -mx-5 px-5 snap-x snap-mandatory scrollbar-hide">
            {items.map((it, i) => (
              <Link
                key={i}
                to="/catalog"
                className="group block no-underline hover:no-underline focus:outline-none snap-start shrink-0 w-[280px]"
              >
                <motion.div
                  initial={{ opacity: 0, scale: 0.9 }}
                  whileInView={{ opacity: 1, scale: 1 }}
                  viewport={{ once: true, margin: "0%" }}
                  transition={{ duration: 0.4, delay: i * 0.05, ease: EASE_OUT_EXPO }}
                  whileTap={{ scale: 0.97 }}
                  className="flex flex-col justify-between p-5 rounded-2xl border border-neutral-200 bg-white active:border-neutral-300 active:shadow-lg transition-all duration-300 cursor-pointer h-full"
                >
                  <div>
                    <div className="flex justify-between items-start mb-4">
                      <motion.div
                        className="p-3 bg-neutral-100 rounded-xl border border-neutral-200/50 text-black"
                      >
                        <it.icon size={20} strokeWidth={1.5} />
                      </motion.div>
                      <Tag className="bg-white border-neutral-200 text-neutral-500 font-mono text-[10px] uppercase tracking-wider">
                        {it.tag}
                      </Tag>
                    </div>
                    <h4 className="font-semibold text-base text-black leading-tight mb-2">
                      {it.name}
                    </h4>
                    <p className="text-sm text-neutral-500 leading-relaxed">
                      {it.desc}
                    </p>
                  </div>
                  <div className="mt-4 pt-4 border-t border-neutral-100 flex items-center text-sm font-medium text-black">
                    {isDev ? "Run now" : "Try it"}{" "}
                    <ArrowRight size={14} className="ml-2" />
                  </div>
                </motion.div>
              </Link>
            ))}
          </div>

          {/* Desktop: grid */}
          {items.map((it, i) => (
            <Link
              key={i}
              to="/catalog"
              className="hidden md:block group no-underline hover:no-underline focus:outline-none"
            >
              <motion.div
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, margin: "-10%" }}
                transition={{ duration: 0.5, delay: i * 0.1, ease: EASE_OUT_EXPO }}
                whileHover={{ y: -8 }}
                className="flex flex-col justify-between p-6 rounded-2xl border border-neutral-200 bg-white hover:border-neutral-300 hover:shadow-[0_20px_60px_-15px_rgba(0,0,0,0.1)] transition-all duration-400 cursor-pointer h-full"
              >
                <div>
                  <div className="flex justify-between items-start mb-6">
                    <motion.div
                      whileHover={{ scale: 1.1, rotate: -5 }}
                      className="p-3 bg-neutral-100 rounded-xl border border-neutral-200/50 text-black group-hover:bg-black group-hover:text-white group-hover:border-transparent transition-all duration-300"
                    >
                      <it.icon size={20} strokeWidth={1.5} />
                    </motion.div>
                    <Tag className="bg-white border-neutral-200 text-neutral-500 font-mono text-xs uppercase tracking-wider">
                      {it.tag}
                    </Tag>
                  </div>
                  <h4 className="font-semibold text-lg text-black leading-tight mb-2">
                    {it.name}
                  </h4>
                  <p className="text-sm text-neutral-500 leading-relaxed">
                    {it.desc}
                  </p>
                </div>
                <div className="mt-6 pt-5 border-t border-neutral-100 flex items-center text-sm font-medium text-black opacity-0 group-hover:opacity-100 transition-all duration-300 translate-y-2 group-hover:translate-y-0">
                  {isDev ? "Run now" : "Preview this tool"}{" "}
                  <ArrowRight
                    size={14}
                    className="ml-2 group-hover:translate-x-1 transition-transform duration-300"
                  />
                </div>
              </motion.div>
            </Link>
          ))}
        </div>

        {/* Mobile scroll hint */}
        <motion.div
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true }}
          className="flex md:hidden items-center justify-center gap-2 mt-4 text-neutral-400"
        >
          <motion.div
            animate={{ x: [0, 5, 0] }}
            transition={{ duration: 1.5, repeat: Infinity }}
          >
            <ArrowRight size={14} />
          </motion.div>
          <span className="text-xs uppercase tracking-widest">Swipe to explore</span>
        </motion.div>
      </div>
    </section>
  );
}

/* -------------------- Roadmap Component -------------------- */
function AnimatedRoadmap() {
  const items = [
    {
      title: "Private Beta & Core Runtime",
      status: "Completed",
      desc: "Foundations: FastAPI backend, Serverless rails, Token metering, v0 API.",
      done: true
    },
    {
      title: "Public Beta & Scale",
      status: "In Progress",
      desc: "Horizontally scalable infra, Cascade calls, Distributed billing, Market V1.",
      current: true
    },
    {
      title: "Polyglot & Security",
      status: "Q1 2026",
      desc: "Sandboxed micro-VMs per run. Support for TypeScript, Go, Rust.",
      done: false
    },
    {
      title: "Teams & Enterprise",
      status: "Q2 2026",
      desc: "Org roles, shared billing, GPU pools, Enterprise SSO.",
      done: false
    }
  ];

  return (
    <div className="relative pl-4 md:pl-0 space-y-16">
      <motion.div
        initial={{ height: 0 }}
        whileInView={{ height: "100%" }}
        viewport={{ once: true }}
        transition={{ duration: 1.2, ease: EASE_OUT_EXPO }}
        className="absolute left-6 md:left-0 top-2 w-px bg-gradient-to-b from-black via-neutral-300 to-transparent"
      />

      {items.map((item, idx) => (
        <motion.div
          key={idx}
          initial={{ opacity: 0, x: -20 }}
          whileInView={{ opacity: 1, x: 0 }}
          viewport={{ once: true, margin: "-10%" }}
          transition={{ delay: idx * 0.15, duration: 0.6, ease: EASE_OUT_EXPO }}
          className="relative pl-12 md:pl-8"
        >
          {/* Dot */}
          <span className={cls(
            "absolute left-[15px] md:-left-[9px] top-1 h-5 w-5 rounded-full border-4 border-neutral-50 shadow-sm z-10 transition-all duration-300",
            item.done ? "bg-black" : item.current ? "bg-black" : "bg-neutral-200"
          )}>
            {item.current && (
              <span className="absolute inset-0 rounded-full bg-black animate-ping opacity-30" />
            )}
          </span>

          <div className="flex flex-col sm:flex-row sm:items-center gap-3 mb-2">
            <h3 className={cls(
              "text-xl font-semibold tracking-tight transition-colors",
              item.done || item.current ? "text-black" : "text-neutral-400"
            )}>
              {item.title}
            </h3>
            {item.current && (
              <span className="bg-black text-white text-[10px] uppercase font-bold px-3 py-1 rounded-full tracking-widest w-fit">
                Current Focus
              </span>
            )}
          </div>
          <p className="text-neutral-500 text-base max-w-lg leading-relaxed">{item.desc}</p>
        </motion.div>
      ))}
    </div>
  );
}

/* -------------------- Pricing Section -------------------- */
function PricingSection({ isDev }) {
  const sectionRef = React.useRef(null);
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start end", "end start"]
  });

  const backgroundY = useTransform(scrollYProgress, [0, 1], [0, -100]);

  const bulletsDev = [
    "Pay-per-use (billed in $)",
    "Transparent metering on every run",
    "Set your own margins",
    "Free tier for testing"
  ];

  const bulletsUser = [
    "No subscription: you pay only when a tool runs",
    "Clear price before you launch a tool",
    "Most tools cost only a few cents",
    "Perfect to test and see if it helps you"
  ];

  const bullets = isDev ? bulletsDev : bulletsUser;

  return (
    <section ref={sectionRef} className="py-32 md:py-40 border-t border-neutral-100 bg-white relative overflow-hidden">
      <motion.span
        style={{ y: backgroundY }}
        className="absolute top-20 left-4 md:left-8 text-[12rem] md:text-[18rem] font-bold text-neutral-50 select-none pointer-events-none"
      >
        03
      </motion.span>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10">
        <div className="grid md:grid-cols-2 gap-16 items-center">
          <div>
            {isDev ? (
              <SectionTitle subtitle="No monthly fees for developers. You pay for what you run. You earn when others run your tools.">
                Fair Pricing Model
              </SectionTitle>
            ) : (
              <SectionTitle subtitle="Simple, safe pricing: you only pay for the tools you actually use.">
                {/* no big title for non-dev */}
              </SectionTitle>
            )}

            <motion.ul
              initial="hidden"
              whileInView="visible"
              viewport={{ once: true }}
              variants={STAGGER_SLOW}
              className="space-y-5 mt-8"
            >
              {bullets.map((txt, i) => (
                <motion.li
                  key={i}
                  variants={FADE_UP_FAST}
                  className="flex items-center gap-4 text-black text-lg"
                >
                  <div className="rounded-full bg-black/5 p-1.5 shrink-0">
                    <CheckCircle2 size={16} className="text-black" />
                  </div>
                  {txt}
                </motion.li>
              ))}
            </motion.ul>
          </div>

          {/* Pricing Card Visual */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 40 }}
            whileInView={{ opacity: 1, scale: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
            className="relative group"
          >
            <motion.div
              whileHover={{ y: -8, rotateY: 2, rotateX: -2 }}
              transition={{ duration: 0.4 }}
              className="bg-white rounded-3xl p-8 border border-neutral-200 shadow-[0_20px_60px_-15px_rgba(0,0,0,0.1)] relative overflow-hidden"
              style={{ transformStyle: "preserve-3d", perspective: 1000 }}
            >
              {/* Subtle animated background */}
              <motion.div
                animate={{
                  background: [
                    "radial-gradient(circle at 0% 0%, rgba(0,0,0,0.02) 0%, transparent 50%)",
                    "radial-gradient(circle at 100% 100%, rgba(0,0,0,0.02) 0%, transparent 50%)",
                    "radial-gradient(circle at 0% 0%, rgba(0,0,0,0.02) 0%, transparent 50%)"
                  ]
                }}
                transition={{ duration: 8, repeat: Infinity, ease: "linear" }}
                className="absolute inset-0 pointer-events-none"
              />

              <div className="flex justify-between items-center mb-10 border-b border-neutral-100 pb-6 relative z-10">
                <div>
                  <div className="text-xs font-medium text-neutral-400 uppercase tracking-widest mb-1">
                    Current Balance
                  </div>
                  <div className="font-mono text-3xl font-bold text-black tracking-tight">
                    $ <AnimatedCounter value={124.50} duration={2.5} decimals={2} />
                  </div>
                </div>
                <div className="h-12 w-12 bg-black rounded-xl flex items-center justify-center text-white shadow-[0_10px_30px_-10px_rgba(0,0,0,0.3)]">
                  <Box size={20} />
                </div>
              </div>

              <div className="space-y-3 relative z-10">
                <motion.div
                  whileHover={{ scale: 1.02 }}
                  className="flex justify-between items-center text-sm p-4 rounded-xl bg-neutral-50 border border-neutral-100"
                >
                  <div className="flex items-center gap-3">
                    <div className="h-2 w-2 rounded-full bg-black"></div>
                    <span className="text-neutral-700 font-medium">Tool Run</span>
                  </div>
                  <span className="text-black font-mono font-semibold">- $0.12</span>
                </motion.div>

                <motion.div
                  whileHover={{ scale: 1.02 }}
                  className="flex justify-between items-center text-sm p-4 rounded-xl bg-black text-white shadow-[0_10px_30px_-10px_rgba(0,0,0,0.3)] transform scale-[1.02]"
                >
                  <div className="flex items-center gap-3">
                    <div className="h-2 w-2 rounded-full bg-white animate-pulse"></div>
                    <span className="font-medium">Earnings</span>
                  </div>
                  <span className="font-mono font-semibold text-white">+ $4.50</span>
                </motion.div>

                <motion.div
                  whileHover={{ scale: 1.02 }}
                  className="flex justify-between items-center text-sm p-4 rounded-xl bg-neutral-50 border border-neutral-100"
                >
                  <div className="flex items-center gap-3">
                    <div className="h-2 w-2 rounded-full bg-black"></div>
                    <span className="text-neutral-700 font-medium">API Call</span>
                  </div>
                  <span className="text-black font-mono font-semibold">- $0.02</span>
                </motion.div>
              </div>
            </motion.div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}

/* -------------------- CTA Footer -------------------- */
function BigCTA({ isDev }) {
  const { me } = useAuth();
  const sectionRef = React.useRef(null);
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start end", "end start"]
  });

  const scale = useTransform(scrollYProgress, [0, 0.5], [0.95, 1]);
  const opacity = useTransform(scrollYProgress, [0, 0.3], [0.5, 1]);

  return (
    <motion.section
      ref={sectionRef}
      style={{ scale, opacity }}
      className="py-24 md:py-48 relative overflow-hidden bg-black text-white text-center"
    >
      {/* Animated background elements - enhanced for mobile */}
      <motion.div
        animate={{
          scale: [1, 1.2, 1],
          opacity: [0.08, 0.15, 0.08]
        }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[400px] h-[400px] md:w-[900px] md:h-[900px] bg-white/10 blur-[100px] md:blur-[120px] rounded-full pointer-events-none"
      />

      {/* Second orb for mobile depth */}
      <motion.div
        animate={{
          scale: [1, 1.1, 1],
          x: [0, 30, 0],
          opacity: [0.05, 0.1, 0.05]
        }}
        transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
        className="absolute top-1/4 right-0 w-[200px] h-[200px] md:hidden bg-white/10 blur-[80px] rounded-full pointer-events-none"
      />

      {/* Grid pattern overlay - denser on mobile */}
      <div
        className="absolute inset-0 opacity-[0.04] md:opacity-[0.03]"
        style={{
          backgroundImage: `
            linear-gradient(to right, white 1px, transparent 1px),
            linear-gradient(to bottom, white 1px, transparent 1px)
          `,
          backgroundSize: '40px 40px'
        }}
      />

      <div className="relative z-10 max-w-5xl mx-auto px-5 md:px-6">
        <motion.h2
          initial={{ opacity: 0, y: 50, ...(isFirefox ? {} : { filter: "blur(20px)" }) }}
          whileInView={{ opacity: 1, y: 0, ...(isFirefox ? {} : { filter: "blur(0px)" }) }}
          viewport={{ once: true }}
          transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
          className="text-3xl sm:text-4xl md:text-6xl lg:text-8xl font-bold tracking-tight mb-6 md:mb-8 text-white leading-tight"
        >
          {isDev ? (
            <>
              <motion.span
                initial={{ opacity: 0, x: -20 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 0.1, duration: 0.5 }}
                className="block"
              >
                Ready to monetize
              </motion.span>
              <motion.span
                initial={{ opacity: 0, x: 20 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 0.2, duration: 0.5 }}
                className="text-neutral-500 block"
              >
                your logic?
              </motion.span>
            </>
          ) : (
            <>
              <motion.span
                initial={{ opacity: 0, x: -20 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 0.1, duration: 0.5 }}
                className="block"
              >
                Ready to discover
              </motion.span>
              <motion.span
                initial={{ opacity: 0, x: 20 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 0.2, duration: 0.5 }}
                className="text-neutral-500 block"
              >
                your next favorite tool?
              </motion.span>
            </>
          )}
        </motion.h2>

        <motion.p
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ delay: 0.3, duration: 0.6, ease: EASE_OUT_EXPO }}
          className="text-base md:text-xl text-neutral-400 mb-10 md:mb-12 max-w-xl md:max-w-2xl mx-auto leading-relaxed px-2"
        >
          {isDev
            ? "Join the developers building the next generation of composable software. Deploy in minutes, earn forever."
            : "Create your account, explore the catalog, and start using powerful tools for your everyday work."}
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ delay: 0.5, duration: 0.6, ease: EASE_OUT_EXPO }}
          className="flex flex-col sm:flex-row items-center justify-center gap-4 md:gap-5 px-2"
        >
          {isDev ? (
            <>
              <Link
                to={me ? "/editor" : "/auth"}
                state={me ? undefined : { from: "/editor" }}
                className="w-full sm:w-auto"
              >
                <motion.button
                  whileHover={{ scale: 1.02, y: -2 }}
                  whileTap={{ scale: 0.96 }}
                  className="h-14 md:h-16 px-10 md:px-12 text-base md:text-lg rounded-2xl md:rounded-full w-full font-semibold tracking-tight bg-white text-black active:bg-neutral-200 transition-colors duration-300 shadow-[0_0_60px_-10px_rgba(255,255,255,0.4)]"
                >
                  Start for free
                </motion.button>
              </Link>
              <Link to="/docs/how-to-tool" className="w-full sm:w-auto">
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.96 }}
                  className="px-10 h-14 md:h-16 rounded-2xl md:rounded-full font-medium text-white border border-white/20 bg-white/5 active:bg-white/15 transition-all duration-300 w-full backdrop-blur-sm"
                >
                  Read the docs
                </motion.button>
              </Link>
            </>
          ) : (
            <>
              <Link to="/catalog" className="w-full sm:w-auto">
                <motion.button
                  whileHover={{ scale: 1.02, y: -2 }}
                  whileTap={{ scale: 0.96 }}
                  className="h-14 md:h-16 px-10 md:px-12 text-base md:text-lg rounded-2xl md:rounded-full w-full font-semibold tracking-tight bg-white text-black active:bg-neutral-200 transition-colors duration-300 shadow-[0_0_60px_-10px_rgba(255,255,255,0.4)]"
                >
                  Explore the catalog
                </motion.button>
              </Link>
              {!me && (
                <Link
                  to="/auth"
                  state={{ from: "/catalog" }}
                  className="w-full sm:w-auto"
                >
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.96 }}
                    className="px-10 h-14 md:h-16 rounded-2xl md:rounded-full font-medium text-white border border-white/20 bg-white/5 active:bg-white/15 transition-all duration-300 w-full backdrop-blur-sm"
                  >
                    Create free account
                  </motion.button>
                </Link>
              )}
            </>
          )}
        </motion.div>

        {/* Mobile decoration */}
        <motion.div
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true }}
          transition={{ delay: 0.8 }}
          className="mt-12 md:hidden flex justify-center"
        >
          <motion.div
            animate={{ scale: [1, 1.2, 1], opacity: [0.3, 0.6, 0.3] }}
            transition={{ duration: 2, repeat: Infinity }}
            className="w-2 h-2 rounded-full bg-white"
          />
        </motion.div>
      </div>
    </motion.section>
  );
}

/* -------------------- Main Page Component -------------------- */
export default function Home() {
  const { settings } = useSettings();
  // Developer mode: true or undefined => full dev experience; false => simplified user mode
  const isDev = settings?.["ui.is_developer"] !== false;

  return (
    <div className="w-full min-h-screen bg-white selection:bg-black selection:text-white overflow-x-hidden">
      <Hero isDev={isDev} />

      <Features isDev={isDev} />

      <PricingSection isDev={isDev} />

      <StarterPack isDev={isDev} />

      {isDev && (
        <section className="py-32 md:py-40 bg-neutral-50 border-t border-neutral-100 relative overflow-hidden">
          <div className="max-w-4xl mx-auto px-6 relative z-10">
            <SectionTitle subtitle="We are building in public. Here is what's coming next.">
              Roadmap
            </SectionTitle>
            <AnimatedRoadmap />
          </div>
          {/* Background Decoration */}
          <motion.div
            initial={{ opacity: 0 }}
            whileInView={{ opacity: 0.02 }}
            viewport={{ once: true }}
            className="absolute -right-20 -bottom-20 pointer-events-none rotate-12"
          >
            <Code2 size={300} className="md:w-[500px] md:h-[500px]" strokeWidth={1} />
          </motion.div>
        </section>
      )}

      <BigCTA isDev={isDev} />
    </div>
  );
}
