// src/pages/NotFoundPage.jsx
import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Home, Search, ArrowRight, Sparkles } from "lucide-react";

const REDIRECT_DELAY = 8; // seconds

// Floating particles component - monochrome
const FloatingParticles = () => {
  const particles = Array.from({ length: 20 }, (_, i) => ({
    id: i,
    x: Math.random() * 100,
    y: Math.random() * 100,
    size: Math.random() * 4 + 2,
    duration: Math.random() * 3 + 2,
    delay: Math.random() * 2,
  }));

  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none">
      {particles.map((p) => (
        <motion.div
          key={p.id}
          className="absolute rounded-full bg-slate-900/20"
          style={{
            left: `${p.x}%`,
            top: `${p.y}%`,
            width: p.size,
            height: p.size,
          }}
          animate={{
            y: [0, -30, 0],
            opacity: [0.1, 0.4, 0.1],
            scale: [1, 1.2, 1],
          }}
          transition={{
            duration: p.duration,
            delay: p.delay,
            repeat: Infinity,
            ease: "easeInOut",
          }}
        />
      ))}
    </div>
  );
};

// Animated 404 number with glitch effect - monochrome
const Glitch404 = () => {
  return (
    <div className="relative">
      {/* Shadow layers for depth - monochrome */}
      <motion.div
        className="absolute inset-0 text-[12rem] sm:text-[16rem] md:text-[20rem] font-black text-slate-300/50 select-none"
        animate={{ x: [0, -4, 4, 0], y: [0, 2, -2, 0] }}
        transition={{ duration: 0.3, repeat: Infinity, repeatDelay: 3 }}
      >
        404
      </motion.div>
      <motion.div
        className="absolute inset-0 text-[12rem] sm:text-[16rem] md:text-[20rem] font-black text-slate-400/30 select-none"
        animate={{ x: [0, 4, -4, 0], y: [0, -2, 2, 0] }}
        transition={{ duration: 0.3, repeat: Infinity, repeatDelay: 3, delay: 0.05 }}
      >
        404
      </motion.div>

      {/* Main number - monochrome gradient */}
      <motion.h1
        className="relative text-[12rem] sm:text-[16rem] md:text-[20rem] font-black leading-none select-none"
        style={{
          background: "linear-gradient(135deg, #1e293b 0%, #475569 50%, #0f172a 100%)",
          WebkitBackgroundClip: "text",
          WebkitTextFillColor: "transparent",
          backgroundClip: "text",
        }}
        initial={{ opacity: 0, scale: 0.5, rotateX: -90 }}
        animate={{ opacity: 1, scale: 1, rotateX: 0 }}
        transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
      >
        404
      </motion.h1>

      {/* Shine effect */}
      <motion.div
        className="absolute inset-0 bg-gradient-to-r from-transparent via-white/30 to-transparent -skew-x-12"
        initial={{ x: "-100%" }}
        animate={{ x: "200%" }}
        transition={{ duration: 1.5, repeat: Infinity, repeatDelay: 4, ease: "easeInOut" }}
      />
    </div>
  );
};

// Progress ring for countdown - monochrome
const CountdownRing = ({ progress, seconds }) => {
  const radius = 28;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference * (1 - progress);

  return (
    <div className="relative inline-flex items-center justify-center">
      <svg width="72" height="72" className="-rotate-90">
        {/* Background circle */}
        <circle
          cx="36"
          cy="36"
          r={radius}
          stroke="currentColor"
          strokeWidth="4"
          fill="none"
          className="text-slate-200"
        />
        {/* Progress circle - monochrome */}
        <motion.circle
          cx="36"
          cy="36"
          r={radius}
          stroke="url(#gradient-mono)"
          strokeWidth="4"
          fill="none"
          strokeLinecap="round"
          style={{
            strokeDasharray: circumference,
            strokeDashoffset,
          }}
        />
        <defs>
          <linearGradient id="gradient-mono" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#1e293b" />
            <stop offset="100%" stopColor="#64748b" />
          </linearGradient>
        </defs>
      </svg>
      <span className="absolute text-lg font-bold text-slate-700">{seconds}</span>
    </div>
  );
};

export default function NotFoundPage() {
  const navigate = useNavigate();
  const [countdown, setCountdown] = useState(REDIRECT_DELAY);
  const [isPaused, setIsPaused] = useState(false);

  useEffect(() => {
    if (isPaused || countdown <= 0) return;

    const timer = setInterval(() => {
      setCountdown((prev) => {
        if (prev <= 1) {
          navigate("/catalog");
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, [navigate, isPaused, countdown]);

  const progress = (REDIRECT_DELAY - countdown) / REDIRECT_DELAY;

  return (
    <div
      className="relative min-h-[calc(100vh-8rem)] flex flex-col items-center justify-center px-4 overflow-hidden"
      onMouseEnter={() => setIsPaused(true)}
      onMouseLeave={() => setIsPaused(false)}
    >
      {/* Background effects - monochrome */}
      <div className="absolute inset-0 bg-gradient-to-b from-slate-100 via-white to-slate-50" />
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(15,23,42,0.06),transparent)]" />
      <FloatingParticles />

      {/* Content */}
      <div className="relative z-10 flex flex-col items-center text-center max-w-2xl mx-auto">
        {/* 404 Number */}
        <Glitch404 />

        {/* Message */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3, duration: 0.6 }}
          className="mt-2 space-y-3"
        >
          <h2 className="text-2xl sm:text-3xl font-bold text-slate-800">
            Oops! Page not found
          </h2>
          <p className="text-slate-500 text-lg max-w-md mx-auto">
            This page seems to have gotten lost in the cloud. Don't worry, we'll take you back to the catalog!
          </p>
        </motion.div>

        {/* Countdown */}
        <motion.div
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.5, duration: 0.5 }}
          className="mt-8 flex flex-col items-center gap-3"
        >
          <CountdownRing progress={progress} seconds={countdown} />
          <p className="text-sm text-slate-400">
            {isPaused ? (
              <span className="flex items-center gap-1">
                <Sparkles className="w-4 h-4" />
                Redirect paused
              </span>
            ) : (
              "Redirecting automatically..."
            )}
          </p>
        </motion.div>

        {/* Action buttons - monochrome */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.6, duration: 0.5 }}
          className="mt-8 flex flex-col sm:flex-row gap-3"
        >
          <Link
            to="/catalog"
            className="group inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-semibold text-white bg-slate-900 transition-all duration-300 hover:bg-slate-800 hover:scale-105 hover:shadow-lg hover:shadow-slate-900/25"
          >
            <Search className="w-5 h-5" />
            Explore the catalog
            <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
          </Link>

          <Link
            to="/"
            className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-semibold text-slate-700 bg-white border border-slate-200 transition-all duration-300 hover:bg-slate-50 hover:border-slate-300 hover:scale-105"
          >
            <Home className="w-5 h-5" />
            Back to home
          </Link>
        </motion.div>

        {/* Fun message */}
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1, duration: 0.5 }}
          className="mt-12 text-xs text-slate-400 italic"
        >
          "Even the best get lost sometimes..."
        </motion.p>
      </div>
    </div>
  );
}
