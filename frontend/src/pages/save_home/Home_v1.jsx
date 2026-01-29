// src/pages/Home.jsx
import * as React from "react";
import { Link } from "react-router-dom";
import { Page, Button, cls } from "@/App";
import { UPDATES as CHANGELOG_UPDATES } from "@/content/changelog";
import { Tag } from "./DetailFunction/PublicAtoms";

// Icons
import { 
  Terminal, Zap, Coins, Globe, Cpu, 
  ArrowRight, CheckCircle2, Code2, 
  Layers, Lock, Sparkles 
} from "lucide-react";

import ShinyButton from "../components/fancy-atoms/ShinyButton";
import { motion, useScroll, useTransform, useSpring } from "framer-motion";

/* -------------------- Assets & Utils -------------------- */
const clamp = (n, min, max) => Math.max(min, Math.min(max, n));
const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);

function usePrefersReducedMotion() {
  const [reduced, setReduced] = React.useState(false);
  React.useEffect(() => {
    const mq = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    const handler = () => setReduced(!!mq?.matches);
    handler();
    mq?.addEventListener?.("change", handler);
    return () => mq?.removeEventListener?.("change", handler);
  }, []);
  return reduced;
}

/* -------------------- Visual Atoms -------------------- */

// Un fond de grille subtil pour donner de la texture
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full bg-[linear-gradient(to_right,#80808012_1px,transparent_1px),linear-gradient(to_bottom,#80808012_1px,transparent_1px)] bg-[size:24px_24px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
);

// Un titre section ultra bold
const SectionTitle = ({ children, subtitle }) => (
  <div className="mb-10 md:mb-16">
    <h2 className="text-3xl md:text-5xl font-bold tracking-tighter text-slate-900 mb-4">
      {children}
    </h2>
    {subtitle && (
      <p className="text-lg text-slate-600 max-w-2xl leading-relaxed">
        {subtitle}
      </p>
    )}
  </div>
);

/* -------------------- Bento Grid Item -------------------- */
const BentoItem = ({ title, desc, icon: Icon, className, delay = 0 }) => (
  <motion.div 
    initial={{ opacity: 0, y: 20 }}
    whileInView={{ opacity: 1, y: 0 }}
    viewport={{ once: true }}
    transition={{ duration: 0.5, delay }}
    className={cls(
      "group relative flex flex-col justify-between overflow-hidden rounded-3xl border border-slate-200 bg-white p-6 md:p-8 hover:shadow-xl transition-all duration-300 hover:border-slate-300",
      className
    )}
  >
    <div className="absolute right-4 top-4 opacity-10 group-hover:opacity-20 transition-opacity transform group-hover:scale-110 duration-500">
      <Icon size={120} strokeWidth={1} />
    </div>
    
    <div className="relative z-10">
      <div className="mb-4 inline-flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-900 group-hover:bg-black group-hover:text-white transition-colors">
        <Icon size={24} />
      </div>
      <h3 className="text-xl font-bold tracking-tight text-slate-900 mb-2">{title}</h3>
      <p className="text-slate-500 leading-relaxed text-sm md:text-base">
        {desc}
      </p>
    </div>
  </motion.div>
);

/* -------------------- Hero Section -------------------- */
function Hero() {
  const phrases = ["APIs.", "Agents.", "Micro-SaaS.", "Data Pipelines."];
  const [index, setIndex] = React.useState(0);
  
  React.useEffect(() => {
    const interval = setInterval(() => {
      setIndex((prev) => (prev + 1) % phrases.length);
    }, 2000);
    return () => clearInterval(interval);
  }, []);

  return (
    <section className="relative pt-20 pb-20 md:pt-32 md:pb-32 overflow-hidden">
      <GridPattern />
      
      <div className="max-w-6xl mx-auto px-4 sm:px-6 relative z-10">
        <div className="flex flex-col items-center text-center">
          
          {/* Badge */}
          <motion.div 
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mb-8 inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/50 px-3 py-1 text-sm text-slate-600 backdrop-blur transition-colors hover:bg-white hover:text-black"
          >
            <span className="flex h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></span>
            <span>Public Beta Live</span>
            <span className="text-slate-300">|</span>
            <span className="font-medium">v0.9.0</span>
          </motion.div>

          {/* Main Title */}
          <motion.h1 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.1 }}
            className="text-5xl sm:text-7xl md:text-8xl font-bold tracking-tighter text-slate-900 mb-6 text-balance"
          >
            Turn your code into <br className="hidden md:block" />
            <span className="relative inline-block text-transparent bg-clip-text bg-gradient-to-r from-slate-900 via-slate-700 to-slate-900">
              monetized products
            </span>
            <span className="text-primary">.</span>
          </motion.h1>

          {/* Subtitle with dynamic text */}
          <motion.p 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
            className="max-w-2xl text-lg md:text-xl text-slate-600 mb-10 text-balance leading-relaxed"
          >
            Functory is the universal compute layer. 
            Ship Python functions instantly. <br/>
            We handle the infra, you get paid when people or 
            <span className="font-semibold text-slate-900 mx-1.5 inline-block min-w-[80px] text-left">
               {phrases[index]}
            </span>
            use them.
          </motion.p>

          {/* CTAs */}
          <motion.div 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
            className="flex flex-col sm:flex-row items-center gap-4"
          >
            <Link to="/editor">
              <ShinyButton size="lg" className="h-14 px-8 text-lg rounded-full">
                Start Building Now
              </ShinyButton>
            </Link>
            <Link to="/catalog">
              <Button className="h-14 px-8 text-lg rounded-full border border-slate-200 bg-white text-slate-900 hover:bg-slate-50 transition-all hover:scale-105">
                Explore Catalog
              </Button>
            </Link>
          </motion.div>

          {/* Tech Stack Hints */}
          <motion.div 
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.8, duration: 1 }}
            className="mt-16 flex items-center justify-center gap-6 text-slate-400 grayscale opacity-70"
          >
             <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-widest">
                <Terminal size={14} /> Python Native
             </div>
             <div className="h-1 w-1 rounded-full bg-slate-300" />
             <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-widest">
                <Zap size={14} /> Instant Deploy
             </div>
             <div className="h-1 w-1 rounded-full bg-slate-300" />
             <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-widest">
                <Coins size={14} /> Usage Billing
             </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}

/* -------------------- Features (Bento Grid) -------------------- */
function Features() {
  return (
    <section className="py-24 bg-slate-50 border-t border-slate-200">
      <div className="max-w-6xl mx-auto px-4 sm:px-6">
        <SectionTitle subtitle="Shipping executable code is messy: servers, Docker, scaling, billing... We killed the ops. You just write the function.">
          Why Functory?
        </SectionTitle>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 auto-rows-[minmax(250px,auto)]">
          {/* Large Card */}
          <BentoItem 
            title="Instant API & UI" 
            desc="Push your Python code. We automatically generate a Swagger API, a React UI, and client SDKs. Zero config."
            icon={Globe}
            className="md:col-span-2 bg-gradient-to-br from-white to-slate-50"
            delay={0.1}
          />
          {/* Tall Card */}
          <BentoItem 
            title="Monetization Built-in" 
            desc="Set a price per run. Other users or AI agents pay you in tokens. Withdraw to real money."
            icon={Coins}
            className="md:row-span-2 bg-slate-900 text-white border-slate-800 hover:border-slate-700"
            delay={0.2}
          />
          {/* Regular Cards */}
          <BentoItem 
            title="Agent Ready (MCP)" 
            desc="Your functions are instantly compatible with Claude, OpenAI and LangChain agents."
            icon={Cpu}
            delay={0.3}
          />
          <BentoItem 
            title="Secure Sandbox" 
            desc="Code runs in isolated Firecracker micro-VMs. No shared state, total security."
            icon={Lock}
            delay={0.4}
          />
        </div>
      </div>
    </section>
  );
}

/* -------------------- Interactive Starter Pack -------------------- */
function StarterPack() {
  const items = [
    { name: "Clean Duplicates", tag: "Data", desc: "Smart fuzzy deduplication for CSV/Excel." },
    { name: "Function Idea Gen", tag: "AI", desc: "Generate random valid function ideas." },
    { name: "White Noise Gen", tag: "Audio", desc: "Create focused audio files instantly." },
    { name: "NaN Remover", tag: "Cleaner", desc: "Cleanup messy datasets in one click." },
  ];

  return (
    <section className="py-24 bg-white">
      <div className="max-w-6xl mx-auto px-4 sm:px-6">
        <div className="flex flex-col md:flex-row md:items-end justify-between mb-12 gap-6">
            <SectionTitle subtitle="Don't know what to build? Try running these functions instantly without signing up.">
                Start in seconds
            </SectionTitle>
            <Link to="/catalog" className="mb-14">
                <Button className="rounded-full px-6 bg-black text-white hover:bg-slate-800 flex items-center gap-2">
                    Browse All <ArrowRight size={16} />
                </Button>
            </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {items.map((it, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, scale: 0.95 }}
              whileInView={{ opacity: 1, scale: 1 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.1 }}
              className="group flex flex-col justify-between p-5 rounded-2xl border border-slate-200 bg-slate-50 hover:bg-white hover:shadow-lg hover:border-slate-300 transition-all cursor-default"
            >
              <div>
                <div className="flex justify-between items-start mb-3">
                  <div className="p-2 bg-white rounded-lg border border-slate-100 shadow-sm">
                    <Layers size={18} className="text-slate-700" />
                  </div>
                  <Tag className="bg-white border-slate-200 text-slate-600">{it.tag}</Tag>
                </div>
                <h4 className="font-bold text-slate-900 leading-tight mb-2">{it.name}</h4>
                <p className="text-xs text-slate-500 leading-relaxed">{it.desc}</p>
              </div>
              <div className="mt-4 pt-4 border-t border-slate-200/60 flex items-center text-xs font-semibold text-primary opacity-0 group-hover:opacity-100 transition-opacity translate-y-2 group-hover:translate-y-0">
                Run now <ArrowRight size={12} className="ml-1" />
              </div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}

/* -------------------- Roadmap Component (Preserved Logic, New Style) -------------------- */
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
    <div className="relative border-l-2 border-slate-200 pl-8 ml-4 md:ml-0 space-y-12">
        {items.map((item, idx) => (
            <div key={idx} className="relative">
                <span className={cls(
                    "absolute -left-[41px] top-1 h-5 w-5 rounded-full border-4 border-white",
                    item.done ? "bg-slate-900" : item.current ? "bg-primary animate-pulse" : "bg-slate-300"
                )} />
                <div className="flex flex-col sm:flex-row sm:items-center gap-2 mb-2">
                    <h3 className={cls("text-lg font-bold tracking-tight", item.done || item.current ? "text-slate-900" : "text-slate-400")}>
                        {item.title}
                    </h3>
                    {item.current && <span className="bg-primary/10 text-primary text-[10px] uppercase font-bold px-2 py-0.5 rounded-full tracking-wider">Current Focus</span>}
                </div>
                <p className="text-slate-600 text-sm max-w-lg">{item.desc}</p>
            </div>
        ))}
    </div>
  );
}


/* -------------------- CTA Footer -------------------- */
function BigCTA() {
  return (
    <section className="py-32 relative overflow-hidden bg-slate-900 text-white text-center">
        {/* Background glow */}
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-primary/20 blur-[120px] rounded-full pointer-events-none" />
        
        <div className="relative z-10 max-w-4xl mx-auto px-6">
            <h2 className="text-5xl md:text-7xl font-bold tracking-tighter mb-8">
                Ready to monetize <br/> your logic?
            </h2>
            <p className="text-lg text-slate-400 mb-10 max-w-2xl mx-auto">
                Join the developers who are building the next generation of composable software. 
                Deploy in minutes, earn forever.
            </p>
            <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
                <Link to="/editor">
                    <ShinyButton size="lg" className="h-16 px-10 text-xl rounded-full w-full sm:w-auto">
                        Start for free
                    </ShinyButton>
                </Link>
                <Link to="/docs/how-to-function">
                     <button className="px-8 h-16 rounded-full font-semibold text-white border border-white/20 hover:bg-white/10 transition-colors w-full sm:w-auto">
                        Read the docs
                     </button>
                </Link>
            </div>
        </div>
    </section>
  )
}

/* -------------------- Main Page Component -------------------- */
export default function Home() {
  const { full, triggerRef } = useFullBleedOnScroll(); // Gardé pour compatibilité mais non utilisé dans ce nouveau design

  return (
    <div className="w-full min-h-full bg-white selection:bg-primary/20 selection:text-primary-900">
        
        <Hero />
        
        <Features />

        {/* Pricing Mini-Section */}
        <section className="py-20 border-t border-slate-200">
            <div className="max-w-6xl mx-auto px-4 sm:px-6">
                <div className="grid md:grid-cols-2 gap-12 items-center">
                    <div>
                        <SectionTitle subtitle="No monthly fees for developers. You pay for what you run. You earn when others run your code.">
                            Fair Pricing Model
                        </SectionTitle>
                        <ul className="space-y-4">
                            {[
                                "Pay-per-use tokens",
                                "Transparent metering on every run",
                                "Set your own margins",
                                "Free tier for testing"
                            ].map((txt, i) => (
                                <li key={i} className="flex items-center gap-3 text-slate-700">
                                    <CheckCircle2 size={20} className="text-emerald-500" />
                                    {txt}
                                </li>
                            ))}
                        </ul>
                    </div>
                    <div className="relative">
                        {/* Abstract Representation of Money/Tokens */}
                        <div className="bg-slate-50 rounded-3xl p-8 border border-slate-200 shadow-xl relative overflow-hidden">
                            <div className="absolute top-0 right-0 p-32 bg-emerald-500/5 blur-3xl rounded-full" />
                            <div className="flex justify-between items-center mb-6 border-b border-slate-200 pb-4">
                                <span className="font-mono text-sm text-slate-500">TOKENS_BALANCE</span>
                                <span className="font-mono text-xl font-bold">12,450 ◆</span>
                            </div>
                            <div className="space-y-3">
                                <div className="flex justify-between text-sm">
                                    <span className="text-slate-600">Function Run (img_proc)</span>
                                    <span className="text-red-500 font-mono">- 12 ◆</span>
                                </div>
                                <div className="flex justify-between text-sm">
                                    <span className="text-slate-600">Earnings (daily_digest)</span>
                                    <span className="text-emerald-600 font-mono">+ 450 ◆</span>
                                </div>
                                <div className="flex justify-between text-sm">
                                    <span className="text-slate-600">API Call (search_v1)</span>
                                    <span className="text-red-500 font-mono">- 2 ◆</span>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </section>

        <StarterPack />

        <section className="py-24 bg-slate-50 border-t border-slate-200">
             <div className="max-w-4xl mx-auto px-6">
                <SectionTitle subtitle="We are building in public. Here is what's coming next.">
                    Roadmap
                </SectionTitle>
                <AnimatedRoadmap />
             </div>
        </section>

        <BigCTA />

      
      {/* Sentinel pour full bleed scroll si nécessaire ailleurs */}
        <div ref={triggerRef} className="h-px w-full" aria-hidden />
        
      </div>
  );
}

// Utils manquants si besoin (copiés de ton fichier original)
function useFullBleedOnScroll() {
  const [full, setFull] = React.useState(false);
  const triggerRef = React.useRef(null);
  React.useEffect(() => {
    const el = triggerRef.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => setFull(!entry.isIntersecting),
      { root: null, threshold: 0, rootMargin: "-10% 0px 0px 0px" }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return { full, triggerRef };
}