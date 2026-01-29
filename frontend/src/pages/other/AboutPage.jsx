// src/pages/AboutPage.jsx
import React from "react";
import { cls } from "@/App";
import { motion, useScroll, useTransform, useInView } from "framer-motion";
import {
  Terminal,
  Cpu,
  ShieldCheck,
  Bike,
  Rocket,
  Quote,
  MapPin,
  ArrowDown,
  ChevronRight
} from "lucide-react";

/* -------------------- Animation Constants -------------------- */
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

// Firefox detection - disable blur animations on Firefox for performance
const isFirefox = typeof navigator !== 'undefined' && navigator.userAgent.toLowerCase().includes('firefox');

/* -------------------- Visual Components -------------------- */

// Subtle animated background
const Background = () => {
  const { scrollYProgress } = useScroll();
  const y1 = useTransform(scrollYProgress, [0, 1], [0, -150]);
  const y2 = useTransform(scrollYProgress, [0, 1], [0, -80]);

  return (
    <div className="fixed inset-0 -z-10 overflow-hidden bg-white">
      {/* Subtle grid - fades with scroll */}
      <motion.div
        style={{ opacity: useTransform(scrollYProgress, [0, 0.3], [1, 0]) }}
        className="absolute inset-0"
      >
        <div
          className="absolute h-full w-full"
          style={{
            backgroundImage: `
              linear-gradient(to right, rgba(0,0,0,0.03) 1px, transparent 1px),
              linear-gradient(to bottom, rgba(0,0,0,0.03) 1px, transparent 1px)
            `,
            backgroundSize: '50px 50px',
            maskImage: 'radial-gradient(ellipse 70% 50% at 50% 0%, black 30%, transparent 100%)'
          }}
        />
      </motion.div>

      {/* Floating gradient orbs */}
      <motion.div
        style={{ y: y1 }}
        className="absolute top-[-5%] left-[15%] w-[500px] h-[500px] rounded-full bg-gradient-to-br from-neutral-100/80 to-transparent blur-[100px] pointer-events-none"
      />
      <motion.div
        style={{ y: y2 }}
        className="absolute top-[40%] right-[5%] w-[400px] h-[400px] rounded-full bg-gradient-to-bl from-neutral-100/60 to-transparent blur-[120px] pointer-events-none"
      />

      {/* Bottom fade to white */}
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-white pointer-events-none" />
    </div>
  );
};

// Hero section
const HeroSection = () => {
  const ref = React.useRef(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start start", "end start"]
  });

  const y = useTransform(scrollYProgress, [0, 1], [0, 150]);
  const opacity = useTransform(scrollYProgress, [0, 0.6], [1, 0]);

  return (
    <motion.section
      ref={ref}
      className="relative min-h-[85vh] flex flex-col items-center justify-center px-5 pt-24 pb-16"
    >
      <motion.div style={{ y, opacity }} className="text-center max-w-4xl mx-auto">
        {/* Main title */}
        <motion.h1
          initial={{ opacity: 0, y: 50, ...(isFirefox ? {} : { filter: "blur(15px)" }) }}
          animate={{ opacity: 1, y: 0, ...(isFirefox ? {} : { filter: "blur(0px)" }) }}
          transition={{ duration: 1, ease: EASE_OUT_EXPO }}
          className="text-5xl sm:text-6xl md:text-8xl lg:text-9xl font-bold tracking-tight mb-8"
        >
          <span className="text-black">About</span>
          <span className="text-neutral-200">.</span>
        </motion.h1>

        {/* Subtitle */}
        <motion.p
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.2, ease: EASE_OUT_EXPO }}
          className="text-lg md:text-2xl text-neutral-500 max-w-2xl mx-auto leading-relaxed mb-16"
        >
          I'm <span className="text-black font-semibold">Adrien</span>, a builder from{" "}
          <span className="inline-flex items-center gap-1 text-black font-semibold">
            <MapPin size={18} className="text-neutral-400" />
            Lille
          </span>.
          <br className="hidden sm:block" />
          I'm making <span className="text-black font-semibold">Functory</span> — where code becomes products.
        </motion.p>

        {/* Scroll indicator */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1, duration: 0.8 }}
        >
          <motion.div
            animate={{ y: [0, 8, 0] }}
            transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
            className="flex flex-col items-center gap-2 text-neutral-300"
          >
            <ArrowDown size={20} strokeWidth={1.5} />
          </motion.div>
        </motion.div>
      </motion.div>
    </motion.section>
  );
};

// Chapter card component
const ChapterCard = ({ title, children, index = 0, variant = "light" }) => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-100px" });
  const isDark = variant === "dark";

  return (
    <motion.article
      ref={ref}
      initial={{ opacity: 0, y: 60 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.7, delay: index * 0.05, ease: EASE_OUT_EXPO }}
      className={cls(
        "relative rounded-3xl p-8 md:p-12 transition-all duration-500",
        isDark
          ? "bg-black text-white"
          : "bg-white border border-neutral-100 hover:border-neutral-200 hover:shadow-[0_20px_50px_-20px_rgba(0,0,0,0.08)]"
      )}
    >
      {/* Title */}
      <div className="mb-6">
        <motion.h2
          initial={{ opacity: 0, x: -20 }}
          animate={isInView ? { opacity: 1, x: 0 } : {}}
          transition={{ duration: 0.5, delay: index * 0.05 + 0.1, ease: EASE_OUT_EXPO }}
          className={cls(
            "text-2xl md:text-3xl font-bold tracking-tight",
            isDark ? "text-white" : "text-black"
          )}
        >
          {title}
        </motion.h2>
        <motion.div
          initial={{ scaleX: 0 }}
          animate={isInView ? { scaleX: 1 } : {}}
          transition={{ duration: 0.5, delay: index * 0.05 + 0.2, ease: EASE_OUT_EXPO }}
          className={cls(
            "mt-3 h-px w-12 origin-left",
            isDark ? "bg-white/20" : "bg-neutral-200"
          )}
        />
      </div>

      {/* Content */}
      <div className={cls(
        "space-y-4 leading-relaxed text-base md:text-lg",
        isDark ? "text-neutral-300" : "text-neutral-600"
      )}>
        {children}
      </div>
    </motion.article>
  );
};

// Principle item for the principles chapter
const PrincipleItem = ({ title, description, index }) => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-50px" });

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, x: -30 }}
      animate={isInView ? { opacity: 1, x: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.08, ease: EASE_OUT_EXPO }}
      className="flex gap-4 items-start py-3"
    >
      <div className="mt-2 h-1.5 w-1.5 rounded-full bg-black shrink-0" />
      <div>
        <span className="font-semibold text-black">{title}</span>
        <span className="text-neutral-500"> — {description}</span>
      </div>
    </motion.div>
  );
};

// Quote section
const QuoteSection = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-100px" });

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.7, ease: EASE_OUT_EXPO }}
      className="relative max-w-2xl mx-auto"
    >
      <div className="relative bg-neutral-50 rounded-2xl p-8 md:p-10">
        <Quote size={24} strokeWidth={1} className="absolute top-6 left-6 text-neutral-200" />

        <p className="text-lg md:text-xl text-neutral-600 leading-relaxed pl-8">
          If you're around Lille and into devtools, let's grab a coffee
          and talk about reproducibility.
        </p>

        <motion.div
          initial={{ opacity: 0 }}
          animate={isInView ? { opacity: 1 } : {}}
          transition={{ duration: 0.5, delay: 0.3, ease: EASE_OUT_EXPO }}
          className="mt-6 pl-8 flex items-center gap-2"
        >
          <div className="h-px w-6 bg-neutral-300" />
          <span className="text-sm font-medium text-neutral-400">Adrien</span>
        </motion.div>
      </div>
    </motion.div>
  );
};

/* -------------------- Main Component -------------------- */
export default function AboutPage() {
  return (
    <div className="w-full min-h-screen bg-white selection:bg-black selection:text-white overflow-x-hidden">
      <Background />

      {/* Hero */}
      <HeroSection />

      {/* Chapters */}
      <div className="relative z-10 max-w-3xl mx-auto px-5 md:px-6 pb-32">
        <div className="space-y-6">

          {/* Chapter 1 */}
          <ChapterCard title="The itch" index={0}>
            <p>
              I've always shared tiny scripts with friends and teams: "drop a file here, get magic out there."
              Every time, the same chores showed up — packaging, setup, permissions, "it works on my machine."
            </p>
            <p>
              The script was the easy part; everything around it was exhausting. I wanted a place where
              you can <em className="text-black not-italic font-semibold">rent your logic</em> without giving it away.
              That seed became Functory.
            </p>
          </ChapterCard>

          {/* Chapter 2 */}
          <ChapterCard title="The first builds" index={1}>
            <p>
              I kept things simple and focused on feel: when you hit <strong className="text-black">Run</strong>,
              you should see life instantly. So I built a runner that saves your execution environment
              the first time and safely reuses it after.
            </p>
            <p>
              The result is fast first-byte on subsequent runs, consistent outputs, and no "surprise drift."
              Artifacts are handled for you, logs stream in real time, and your code stays private by default.
            </p>
          </ChapterCard>

          {/* Chapter 3 - Principles */}
          <ChapterCard title="Principles I won't compromise" index={2}>
            <div className="space-y-1">
              <PrincipleItem
                title="Privacy-first"
                description="your code stays yours; only execution is exposed."
                index={0}
              />
              <PrincipleItem
                title="Reproducibility over vibes"
                description="same inputs, same environment, same outputs."
                index={1}
              />
              <PrincipleItem
                title="Fair metering"
                description="simple, transparent usage; creators choose their margins."
                index={2}
              />
              <PrincipleItem
                title="Ownership"
                description="Functory is rails, not a destination. You keep the IP."
                index={3}
              />
            </div>
          </ChapterCard>

          {/* Chapter 4 */}
          <ChapterCard title="The human bits" index={3}>
            <p>
              I've been coding since I was 12. Over the years I've built (and broken) thousands of projects —
              a lot in quantitative finance: backtests, tick-data pipelines, risk dashboards, execution bots.
            </p>
            <p>
              I love technology and I bike a lot — long rides reset my brain and spark ideas.
              I believe that by working together and pooling our knowledge, we can build a wonderful world.
              I'm building for tinkerers: the ones who paste a script and suddenly ship a product.
            </p>
          </ChapterCard>

          {/* Chapter 5 - Dark variant */}
          <ChapterCard title="What's next" index={4} variant="dark">
            <p>
              Short term: smoother run feedback, sturdier downloads, and friendlier onboarding.
              Medium term: team workspaces, better insights for creators, and a playful referral system
              that rewards useful functions.
            </p>
            <p>
              Long term: a world where "I scripted this" instantly becomes "people can use it" — safely,
              privately, and at any scale. If that resonates, you're my people.
            </p>
            <motion.div
              initial={{ opacity: 0 }}
              whileInView={{ opacity: 1 }}
              viewport={{ once: true }}
              transition={{ delay: 0.3, duration: 0.5 }}
              className="mt-8 pt-6 border-t border-white/10"
            >
              <a
                href="/changelog"
                className="inline-flex items-center gap-2 text-white/70 hover:text-white transition-colors duration-300 group"
              >
                <span className="font-medium">See the roadmap</span>
                <ChevronRight size={16} className="group-hover:translate-x-1 transition-transform duration-300" />
              </a>
            </motion.div>
          </ChapterCard>
        </div>

        {/* Quote */}
        <div className="mt-16 md:mt-24">
          <QuoteSection />
        </div>

        {/* Footer dot */}
        <motion.div
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true }}
          transition={{ duration: 0.8 }}
          className="mt-24 flex justify-center"
        >
          <div className="h-1.5 w-1.5 rounded-full bg-neutral-200" />
        </motion.div>
      </div>
    </div>
  );
}
