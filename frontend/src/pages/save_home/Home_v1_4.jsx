// src/pages/Home.jsx
import * as React from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button, cls } from "@/App";
import { useAuth } from "@/app-ctx";
import { Tag } from "./DetailFunction/PublicAtoms";

// Icons
import { 
  Terminal, Zap, Coins, Globe, Cpu, 
  ArrowRight, CheckCircle2, Code2, 
  Layers, Lock, Sparkles, TrendingUp,
  Activity, ShieldCheck, Box, DollarSign
} from "lucide-react";

import ShinyButton from "../components/fancy-atoms/ShinyButton";
import { motion, AnimatePresence } from "framer-motion";

/* -------------------- Animations Constants -------------------- */
const FADE_UP = {
  hidden: { opacity: 0, y: 30 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.8, ease: [0.22, 1, 0.36, 1] } }
};

const STAGGER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.15 } }
};

/* -------------------- Visual Atoms -------------------- */

// Pattern de fond : Clean et pro
const GridPattern = () => {
  return (
    <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-white">
       <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
       <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/50 to-white pointer-events-none" />
    </div>
  );
};

// Titre de section
const SectionTitle = ({ children, subtitle, align = "left" }) => (
  <motion.div 
    initial="hidden"
    whileInView="visible"
    viewport={{ once: true, margin: "-100px" }}
    variants={FADE_UP}
    className={cls("mb-16 md:mb-24 relative z-10", align === "center" && "text-center flex flex-col items-center")}
  >
    <h2 className="text-4xl md:text-6xl font-bold tracking-tighter text-black mb-6">
      {children}
    </h2>
    {subtitle && (
      <p className="text-lg md:text-xl text-slate-500 max-w-2xl leading-relaxed font-normal">
        {subtitle}
      </p>
    )}
  </motion.div>
);

/* -------------------- Bento Grid Item -------------------- */
const BentoItem = ({ title, desc, icon: Icon, className, delay = 0 }) => (
  <motion.div 
    variants={{
      hidden: { opacity: 0, scale: 0.95, y: 20 },
      visible: { opacity: 1, scale: 1, y: 0, transition: { duration: 0.5, delay } }
    }}
    className={cls(
      "group relative flex flex-col justify-between overflow-hidden rounded-[2rem] border border-slate-200 bg-white p-8 transition-all duration-500 hover:border-black/20 hover:shadow-2xl hover:shadow-slate-200",
      className
    )}
  >
    {/* Glow effect */}
    <div className="absolute -right-20 -top-20 h-80 w-80 rounded-full bg-slate-100 opacity-0 group-hover:opacity-100 transition-opacity duration-700 blur-3xl pointer-events-none" />
    
    <div className="absolute right-6 top-6 opacity-[0.05] group-hover:opacity-[0.08] transition-all transform group-hover:scale-110 group-hover:-rotate-12 duration-700 pointer-events-none">
      <Icon size={160} strokeWidth={1} />
    </div>
    
    <div className="relative z-10 flex flex-col h-full">
      <div className="mb-6 inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-50 text-black ring-1 ring-slate-200 group-hover:bg-black group-hover:text-white group-hover:ring-black transition-all duration-300 shadow-sm">
        <Icon size={26} strokeWidth={2} />
      </div>
      <div className="mt-auto">
        <h3 className="text-2xl font-bold tracking-tight text-black mb-3">{title}</h3>
        <p className="text-slate-500 leading-relaxed text-base font-medium">
          {desc}
        </p>
      </div>
    </div>
  </motion.div>
);

/* -------------------- Hero Section -------------------- */
function Hero() {
  const { me } = useAuth();
  const phrases = ["APIs", "Agents", "Micro-SaaS", "Pipelines"];
  const [index, setIndex] = React.useState(0);
  
  React.useEffect(() => {
    const interval = setInterval(() => {
      setIndex((prev) => (prev + 1) % phrases.length);
    }, 2500);
    return () => clearInterval(interval);
  }, []);

  return (
    <section className="relative pt-32 pb-32 md:pt-48 md:pb-48 overflow-hidden w-full">
      <GridPattern />
      
      {/* Decorative Gradients */}
      <div className="absolute top-[-10%] left-[-10%] w-[40%] h-[40%] bg-emerald-500/5 rounded-full blur-[120px] pointer-events-none mix-blend-multiply" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[40%] h-[40%] bg-slate-200/40 rounded-full blur-[120px] pointer-events-none mix-blend-multiply" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10">
        <div className="flex flex-col items-center text-center">
          
          {/* Badge Beta : RETOUR AU VERT + Animation Hover qui monte */}
          <motion.div 
            initial={{ opacity: 0, y: -20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ duration: 0.6, ease: "easeOut" }}
            className="mb-10 group cursor-pointer"
          >
             <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/60 px-4 py-1.5 text-sm font-medium text-slate-600 backdrop-blur-md hover:bg-white hover:border-slate-300 hover:text-black transition-all shadow-sm transform group-hover:-translate-y-1 duration-300">
                <span className="relative flex h-2.5 w-2.5">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-emerald-500"></span>
                </span>
                <span className="tracking-wide">Public Beta v0.9</span>
                <span className="text-slate-300 mx-1">|</span>
                <span className="font-bold group-hover:underline decoration-slate-300 underline-offset-4">What's new?</span>
             </div>
          </motion.div>

          {/* Main Title */}
          <motion.h1 
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.1, ease: [0.16, 1, 0.3, 1] }}
            className="text-6xl sm:text-7xl md:text-8xl lg:text-9xl font-bold tracking-tighter text-black mb-10 text-balance"
          >
            Turn code into <br className="hidden md:block" />
            <span className="bg-clip-text text-transparent bg-gradient-to-r from-black via-slate-700 to-black">
              monetized products
            </span>
            <span>.</span>
          </motion.h1>

          {/* Subtitle */}
          <motion.div 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.2 }}
            className="h-24 md:h-28 max-w-3xl text-xl md:text-2xl text-slate-500 mb-12 text-balance leading-relaxed font-light"
          >
            Functory is the universal compute layer. Ship Python functions instantly. 
            We handle the infra, you get paid when 
            <div className="inline-flex items-center justify-start min-w-[150px] ml-2 align-middle relative h-8 overflow-hidden">
                <AnimatePresence mode="wait">
                    <motion.span
                        key={index}
                        initial={{ y: 30, opacity: 0, filter: "blur(4px)" }}
                        animate={{ y: 0, opacity: 1, filter: "blur(0px)" }}
                        exit={{ y: -30, opacity: 0, filter: "blur(4px)" }}
                        transition={{ duration: 0.4, ease: "backOut" }}
                        className="absolute left-0 font-bold text-black border-b-2 border-emerald-500/30"
                    >
                        {phrases[index]}
                    </motion.span>
                </AnimatePresence>
            </div>
            use them.
          </motion.div>

          {/* CTAs */}
          <motion.div 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
            className="flex flex-col sm:flex-row items-center gap-5 w-full sm:w-auto"
          >
            <Link
              to={me ? "/editor" : "/waitlist"}
              state={me ? undefined : { from: "/editor" }}
              className="w-full sm:w-auto"
            >
              <ShinyButton size="lg" className="h-16 px-10 w-full sm:w-auto text-lg rounded-full font-bold bg-black text-white hover:bg-slate-900 shadow-xl shadow-slate-200">
                Start Building Now
              </ShinyButton>
            </Link>
            <Link to="/catalog" className="w-full sm:w-auto">
              <Button className="h-16 px-10 w-full sm:w-auto text-lg rounded-full border border-slate-200 bg-white text-black hover:bg-slate-50 hover:border-slate-300 transition-all shadow-sm">
                Explore Catalog
              </Button>
            </Link>
          </motion.div>

          {/* Tech Stack Hints */}
          <motion.div 
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 1, duration: 1 }}
            className="mt-24 inline-flex items-center justify-center gap-6 md:gap-10 px-8 py-5 rounded-full border border-slate-100 bg-white/50 backdrop-blur-md"
          >
             <div className="flex items-center gap-2 text-xs font-bold text-slate-400 uppercase tracking-widest hover:text-black transition-colors cursor-default">
                <Terminal size={14} className="text-black" /> Python Native
             </div>
             <div className="h-4 w-px bg-slate-200" />
             <div className="flex items-center gap-2 text-xs font-bold text-slate-400 uppercase tracking-widest hover:text-black transition-colors cursor-default">
                <Zap size={14} className="text-black" /> Instant Deploy
             </div>
             <div className="h-4 w-px bg-slate-200" />
             <div className="flex items-center gap-2 text-xs font-bold text-slate-400 uppercase tracking-widest hover:text-black transition-colors cursor-default">
                <DollarSign size={14} className="text-black" /> Usage Billing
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
    <section className="py-32 bg-slate-50 border-t border-slate-200 relative overflow-hidden">
      {/* Grand Numéro décoratif en fond */}
      <span className="absolute top-20 left-0 -translate-x-1/2 md:translate-x-0 md:left-4 text-[15rem] md:text-[20rem] font-bold text-white tracking-tighter -z-10 select-none pointer-events-none drop-shadow-sm">01</span>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 relative">
        <SectionTitle subtitle="Shipping executable code is messy: servers, Docker, scaling, billing... We killed the ops. You just write the function.">
          Why Functory?
        </SectionTitle>

        <motion.div 
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, margin: "-50px" }}
          variants={STAGGER}
          className="grid grid-cols-1 md:grid-cols-3 gap-6 auto-rows-[minmax(280px,auto)]"
        >
          {/* Large Card */}
          <BentoItem 
            title="Instant API & UI" 
            desc="Push your Python code. We automatically generate a Swagger API, a React UI, and client SDKs. Zero config."
            icon={Globe}
            className="md:col-span-2 bg-gradient-to-br from-white via-white to-slate-100"
          />
          {/* Monetization Card - FOND NOIR CONFIRMÉ */}
          <motion.div 
             variants={{
                hidden: { opacity: 0, scale: 0.95, y: 20 },
                visible: { opacity: 1, scale: 1, y: 0, transition: { duration: 0.5, delay: 0.2 } }
              }}
            className="group relative flex flex-col justify-between overflow-hidden rounded-[2rem] bg-black p-8 text-white shadow-2xl md:row-span-2 border border-slate-800"
          >
             <div className="absolute right-4 top-4 opacity-20 group-hover:opacity-30 transition-opacity transform group-hover:scale-110 duration-500">
                <DollarSign size={120} strokeWidth={1} />
             </div>
             <div className="relative z-10 h-full flex flex-col">
                <div className="mb-6 inline-flex h-12 w-12 items-center justify-center rounded-full bg-white/10 border border-white/10 backdrop-blur-sm">
                    <DollarSign size={24} className="text-white" />
                </div>
                <div className="mt-auto">
                    <h3 className="text-2xl font-bold tracking-tight mb-3 text-white">Monetization Built-in</h3>
                    <p className="text-slate-400 leading-relaxed">
                        Set a price per run. Other users or AI agents pay you in <strong>Dollars ($)</strong>. Withdraw to real money.
                    </p>
                </div>
             </div>
          </motion.div>

          <BentoItem 
            title="Agent Ready (MCP)" 
            desc="Your functions are instantly compatible with Claude, OpenAI and LangChain agents."
            icon={Cpu}
          />
          <BentoItem 
            title="Secure Sandbox" 
            desc="Code runs in isolated Firecracker micro-VMs. No shared state, total security."
            icon={Lock}
          />
        </motion.div>
      </div>
    </section>
  );
}

/* -------------------- Interactive Starter Pack -------------------- */
function StarterPack() {
  const items = [
    { name: "Clean Duplicates", tag: "Data", desc: "Smart fuzzy deduplication for CSV/Excel.", icon: Layers },
    { name: "Function Idea Gen", tag: "AI", desc: "Generate random valid function ideas.", icon: Sparkles },
    { name: "White Noise Gen", tag: "Audio", desc: "Create focused audio files instantly.", icon: Activity },
    { name: "NaN Remover", tag: "Cleaner", desc: "Cleanup messy datasets in one click.", icon: ShieldCheck },
  ];

  return (
    <section className="py-32 bg-white relative overflow-hidden">
       <span className="absolute top-20 right-0 translate-x-1/2 md:translate-x-0 md:right-4 text-[15rem] md:text-[20rem] font-bold text-slate-50 tracking-tighter -z-10 select-none pointer-events-none">02</span>

      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="flex flex-col md:flex-row md:items-end justify-between mb-16 gap-8">
            <SectionTitle subtitle="Don't know what to build? Try running these functions instantly without signing up.">
                Start in seconds
            </SectionTitle>
            <Link to="/catalog" className="md:mb-24">
                <Button className="w-full md:w-auto rounded-full px-8 py-6 text-base bg-black text-white hover:bg-slate-800 transition-all flex items-center justify-center gap-2 shadow-lg hover:shadow-xl hover:-translate-y-1">
                    Browse Catalog <ArrowRight size={18} />
                </Button>
            </Link>
        </div>

        <motion.div 
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true }}
            variants={STAGGER}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6"
        >
          {items.map((it, i) => (
            <motion.div
              key={i}
              variants={FADE_UP}
              className="group flex flex-col justify-between p-6 rounded-[1.5rem] border border-slate-200 bg-white hover:border-black/50 hover:shadow-2xl hover:shadow-slate-200 hover:-translate-y-1 transition-all duration-300 cursor-pointer"
            >
              <div>
                <div className="flex justify-between items-start mb-6">
                  <div className="p-3 bg-slate-50 rounded-xl border border-slate-100 group-hover:bg-black group-hover:text-white transition-colors duration-300">
                    <it.icon size={20} />
                  </div>
                  <Tag className="bg-white border-slate-200 text-slate-600 font-mono text-xs uppercase tracking-wider">{it.tag}</Tag>
                </div>
                <h4 className="font-bold text-xl text-black leading-tight mb-3">{it.name}</h4>
                <p className="text-sm text-slate-500 leading-relaxed font-medium">{it.desc}</p>
              </div>
              <div className="mt-6 pt-6 border-t border-slate-100 flex items-center text-sm font-bold text-black opacity-0 group-hover:opacity-100 transition-all translate-y-2 group-hover:translate-y-0">
                Run now <ArrowRight size={14} className="ml-2 group-hover:translate-x-1 transition-transform" />
              </div>
            </motion.div>
          ))}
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
            transition={{ duration: 1.5, ease: "easeInOut" }}
            className="absolute left-6 md:left-0 top-2 w-0.5 bg-gradient-to-b from-black via-slate-400 to-transparent"
        />

        {items.map((item, idx) => (
            <motion.div 
                key={idx} 
                initial={{ opacity: 0, x: -20 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ delay: idx * 0.2 }}
                className="relative pl-12 md:pl-8"
            >
                {/* Dot */}
                <span className={cls(
                    "absolute left-[15px] md:-left-[9px] top-1 h-5 w-5 rounded-full border-4 border-white shadow-md z-10",
                    item.done ? "bg-black" : item.current ? "bg-black animate-pulse" : "bg-slate-200"
                )} />
                
                <div className="flex flex-col sm:flex-row sm:items-center gap-3 mb-2">
                    <h3 className={cls("text-xl font-bold tracking-tight", item.done || item.current ? "text-black" : "text-slate-400")}>
                        {item.title}
                    </h3>
                    {item.current && <span className="bg-black text-white text-[10px] uppercase font-bold px-2 py-0.5 rounded-sm tracking-widest">Current Focus</span>}
                </div>
                <p className="text-slate-600 text-base max-w-lg leading-relaxed">{item.desc}</p>
            </motion.div>
        ))}
    </div>
  );
}

/* -------------------- Pricing Section (Dollars $) -------------------- */
function PricingSection() {
    return (
        <section className="py-32 border-t border-slate-200 bg-white relative overflow-hidden">
            <span className="absolute top-20 left-0 -translate-x-1/2 md:translate-x-0 md:left-4 text-[15rem] md:text-[20rem] font-bold text-slate-50 -z-10 select-none pointer-events-none">03</span>

            <div className="max-w-7xl mx-auto px-4 sm:px-6">
                <div className="grid md:grid-cols-2 gap-16 items-center">
                    <motion.div variants={FADE_UP} initial="hidden" whileInView="visible" viewport={{ once: true }}>
                        <SectionTitle subtitle="No monthly fees for developers. You pay for what you run. You earn when others run your code.">
                            Fair Pricing Model
                        </SectionTitle>
                        <ul className="space-y-6 mt-8">
                            {[
                                "Pay-per-use (billed in $)",
                                "Transparent metering on every run",
                                "Set your own margins",
                                "Free tier for testing"
                            ].map((txt, i) => (
                                <motion.li 
                                    key={i} 
                                    initial={{ opacity: 0, x: -20 }}
                                    whileInView={{ opacity: 1, x: 0 }}
                                    transition={{ delay: i * 0.1 }}
                                    className="flex items-center gap-4 text-black text-lg font-medium"
                                >
                                    <div className="rounded-full bg-black/5 p-1">
                                        <CheckCircle2 size={18} className="text-black" />
                                    </div>
                                    {txt}
                                </motion.li>
                            ))}
                        </ul>
                    </motion.div>
                    
                    <motion.div 
                        initial={{ opacity: 0, scale: 0.9 }}
                        whileInView={{ opacity: 1, scale: 1 }}
                        transition={{ duration: 0.8, type: "spring" }}
                        className="relative perspective-1000 group"
                    >
                        {/* La Carte : Style Premium Black & White avec $ */}
                        <div className="bg-white rounded-[2rem] p-8 border border-slate-200 shadow-2xl relative overflow-hidden transform transition-transform group-hover:rotate-1 duration-500">
                            {/* Decorative Blobs */}
                            <div className="absolute top-0 right-0 w-64 h-64 bg-slate-100 blur-[80px] rounded-full pointer-events-none" />
                            <div className="absolute bottom-0 left-0 w-64 h-64 bg-slate-100 blur-[80px] rounded-full pointer-events-none" />
                            
                            <div className="flex justify-between items-center mb-10 border-b border-slate-100 pb-6 relative z-10">
                                <div>
                                    <div className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-1">Current Balance</div>
                                    <div className="font-mono text-3xl font-bold text-black tracking-tight">$ 124.50</div>
                                </div>
                                <div className="h-12 w-12 bg-black rounded-full flex items-center justify-center text-white shadow-lg shadow-black/20">
                                    <Box size={22} />
                                </div>
                            </div>
                            
                            <div className="space-y-3 relative z-10">
                                <div className="flex justify-between items-center text-sm p-4 rounded-xl bg-slate-50 border border-slate-100">
                                    <div className="flex items-center gap-3">
                                        <div className="h-2 w-2 rounded-full bg-black"></div>
                                        <span className="text-slate-700 font-semibold">Function Run</span>
                                    </div>
                                    <span className="text-slate-900 font-mono font-bold">- $0.12</span>
                                </div>
                                <div className="flex justify-between items-center text-sm p-4 rounded-xl bg-black text-white shadow-lg shadow-black/10 transform scale-105">
                                    <div className="flex items-center gap-3">
                                        <div className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse"></div>
                                        <span className="font-semibold">Earnings</span>
                                    </div>
                                    {/* Garde le vert pour l'argent gagné, c'est positif */}
                                    <span className="font-mono font-bold text-emerald-400">+ $4.50</span>
                                </div>
                                <div className="flex justify-between items-center text-sm p-4 rounded-xl bg-slate-50 border border-slate-100">
                                    <div className="flex items-center gap-3">
                                        <div className="h-2 w-2 rounded-full bg-black"></div>
                                        <span className="text-slate-700 font-semibold">API Call</span>
                                    </div>
                                    <span className="text-slate-900 font-mono font-bold">- $0.02</span>
                                </div>
                            </div>
                        </div>
                    </motion.div>
                </div>
            </div>
        </section>
    );
}

/* -------------------- CTA Footer -------------------- */
function BigCTA() {
  return (
    <section className="py-40 relative overflow-hidden bg-black text-white text-center">
        {/* Animated Background - Subtle Grey Glows */}
        <motion.div 
            animate={{ scale: [1, 1.1, 1], opacity: [0.2, 0.3, 0.2] }}
            transition={{ duration: 10, repeat: Infinity }}
            className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[800px] bg-white/10 blur-[150px] rounded-full pointer-events-none" 
        />
        
        <div className="relative z-10 max-w-5xl mx-auto px-6">
            <motion.h2 
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                className="text-6xl md:text-8xl font-bold tracking-tighter mb-8 text-white"
            >
                Ready to monetize <br/> 
                <span className="text-slate-400">your logic?</span>
            </motion.h2>
            <motion.p 
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 0.1 }}
                className="text-xl text-slate-400 mb-12 max-w-2xl mx-auto leading-relaxed"
            >
                Join the developers who are building the next generation of composable software. 
                Deploy in minutes, earn forever.
            </motion.p>
            <motion.div 
                initial={{ opacity: 0, scale: 0.9 }}
                whileInView={{ opacity: 1, scale: 1 }}
                viewport={{ once: true }}
                transition={{ delay: 0.2 }}
                className="flex flex-col sm:flex-row items-center justify-center gap-6"
            >
                <Link to="/editor" className="w-full sm:w-auto">
                    <ShinyButton size="lg" className="h-16 px-12 text-xl rounded-full w-full sm:w-auto font-bold tracking-tight bg-white text-black hover:bg-slate-200">
                        Start for free
                    </ShinyButton>
                </Link>
                <Link to="/docs/how-to-function" className="w-full sm:w-auto">
                     <button className="px-10 h-16 rounded-full font-semibold text-white border border-white/20 bg-white/5 hover:bg-white/10 transition-colors w-full sm:w-auto backdrop-blur-sm">
                        Read the docs
                     </button>
                </Link>
            </motion.div>
        </div>
    </section>
  )
}

/* -------------------- Main Page Component -------------------- */
export default function Home() {
  const { full, triggerRef } = useFullBleedOnScroll();

  return (
    <div className="w-full min-h-screen bg-white selection:bg-black selection:text-white overflow-x-hidden">
        
        <Hero />
        
        <Features />

        <PricingSection />

        <StarterPack />

        <section className="py-32 bg-slate-50 border-t border-slate-200 relative overflow-hidden">
             <div className="max-w-4xl mx-auto px-6 relative z-10">
                <SectionTitle subtitle="We are building in public. Here is what's coming next.">
                    Roadmap
                </SectionTitle>
                <AnimatedRoadmap />
             </div>
             {/* Background Decoration */}
             <div className="absolute -right-20 -bottom-20 opacity-[0.03] pointer-events-none rotate-12">
                 <Code2 size={500} />
             </div>
        </section>

        <BigCTA />

        <div ref={triggerRef} className="h-px w-full" aria-hidden />
        
      </div>
  );
}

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