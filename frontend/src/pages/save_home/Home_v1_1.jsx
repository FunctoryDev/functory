// src/pages/Home.jsx
import * as React from "react";
import { Link } from "react-router-dom";
import { Page, Button, cls } from "@/App";
import { Tag } from "./DetailFunction/PublicAtoms";

// Icons
import { 
  Terminal, Zap, Coins, Globe, Cpu, 
  ArrowRight, CheckCircle2, Code2, 
  Layers, Lock, Sparkles, TrendingUp,
  Activity, ShieldCheck
} from "lucide-react";

// Tu gardes ton ShinyButton existant
import ShinyButton from "../components/fancy-atoms/ShinyButton";
// On ajoute AnimatePresence pour les transitions de texte fluides
import { motion, useScroll, useTransform, useSpring, AnimatePresence } from "framer-motion";

/* -------------------- Animations Constants -------------------- */
const FADE_UP = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1] } }
};

const STAGGER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.1 } }
};

/* -------------------- Visual Atoms -------------------- */

// Pattern de fond amélioré avec un dégradé radial qui suit le scroll
const GridPattern = () => {
  return (
    <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-white">
       <div className="absolute h-full w-full bg-[linear-gradient(to_right,#80808012_1px,transparent_1px),linear-gradient(to_bottom,#80808012_1px,transparent_1px)] bg-[size:24px_24px] [mask-image:radial-gradient(ellipse_80%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
       <div className="absolute top-0 left-0 right-0 h-[500px] bg-gradient-to-b from-slate-50/80 to-transparent blur-3xl pointer-events-none" />
    </div>
  );
};

const SectionTitle = ({ children, subtitle, align = "left" }) => (
  <motion.div 
    initial="hidden"
    whileInView="visible"
    viewport={{ once: true, margin: "-100px" }}
    variants={FADE_UP}
    className={cls("mb-12 md:mb-20", align === "center" && "text-center flex flex-col items-center")}
  >
    <h2 className="text-4xl md:text-6xl font-bold tracking-tighter text-slate-900 mb-6 bg-clip-text text-transparent bg-gradient-to-b from-slate-900 to-slate-700">
      {children}
    </h2>
    {subtitle && (
      <p className="text-lg md:text-xl text-slate-500 max-w-2xl leading-relaxed font-light">
        {subtitle}
      </p>
    )}
  </motion.div>
);

/* -------------------- Bento Grid Item (Enhanced) -------------------- */
const BentoItem = ({ title, desc, icon: Icon, className, delay = 0 }) => (
  <motion.div 
    variants={{
      hidden: { opacity: 0, scale: 0.95, y: 20 },
      visible: { opacity: 1, scale: 1, y: 0, transition: { duration: 0.5, delay } }
    }}
    className={cls(
      "group relative flex flex-col justify-between overflow-hidden rounded-[2rem] border border-slate-200 bg-white p-8 hover:shadow-2xl hover:shadow-slate-200/50 transition-all duration-500 hover:border-slate-300",
      className
    )}
  >
    {/* Abstract Background Shapes */}
    <div className="absolute -right-10 -top-10 h-64 w-64 rounded-full bg-gradient-to-br from-slate-50 to-slate-100 opacity-0 group-hover:opacity-100 transition-opacity duration-700 blur-3xl" />
    
    <div className="absolute right-6 top-6 opacity-[0.03] group-hover:opacity-10 transition-all transform group-hover:scale-110 group-hover:-rotate-12 duration-700">
      <Icon size={140} strokeWidth={1.5} />
    </div>
    
    <div className="relative z-10 flex flex-col h-full">
      <div className="mb-6 inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-50 text-slate-900 ring-1 ring-slate-200 group-hover:bg-black group-hover:text-white group-hover:ring-black transition-all duration-300 shadow-sm">
        <Icon size={26} />
      </div>
      <div className="mt-auto">
        <h3 className="text-2xl font-bold tracking-tight text-slate-900 mb-3">{title}</h3>
        <p className="text-slate-500 leading-relaxed text-base font-medium">
          {desc}
        </p>
      </div>
    </div>
  </motion.div>
);

/* -------------------- Hero Section -------------------- */
function Hero() {
  const phrases = ["APIs", "Agents", "Micro-SaaS", "Data Pipelines"];
  const [index, setIndex] = React.useState(0);
  
  React.useEffect(() => {
    const interval = setInterval(() => {
      setIndex((prev) => (prev + 1) % phrases.length);
    }, 2500); // Un peu plus lent pour la lisibilité
    return () => clearInterval(interval);
  }, []);

  return (
    <section className="relative pt-24 pb-32 md:pt-40 md:pb-48 overflow-hidden">
      <GridPattern />
      
      {/* Elements flottants décoratifs (Glows) */}
      <div className="absolute top-20 left-10 w-72 h-72 bg-purple-200/30 rounded-full blur-[100px] mix-blend-multiply animate-blob" />
      <div className="absolute top-20 right-10 w-72 h-72 bg-emerald-200/30 rounded-full blur-[100px] mix-blend-multiply animate-blob animation-delay-2000" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10">
        <div className="flex flex-col items-center text-center">
          
          {/* Badge amélioré */}
          <motion.div 
            initial={{ opacity: 0, y: -20, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ duration: 0.5, ease: "easeOut" }}
            className="mb-10 group cursor-pointer"
          >
             <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/80 px-4 py-1.5 text-sm font-medium text-slate-600 backdrop-blur-md shadow-sm hover:bg-white hover:shadow-md transition-all">
                <span className="relative flex h-2.5 w-2.5">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-emerald-500"></span>
                </span>
                <span>Public Beta Live</span>
                <span className="text-slate-300 mx-1">|</span>
                <span className="font-mono text-slate-400 group-hover:text-primary transition-colors">v0.9.0</span>
             </div>
          </motion.div>

          {/* Main Title */}
          <motion.h1 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="text-6xl sm:text-7xl md:text-8xl lg:text-9xl font-bold tracking-tighter text-slate-900 mb-8 text-balance drop-shadow-sm"
          >
            Turn code into <br className="hidden md:block" />
            <span className="relative inline-block text-transparent bg-clip-text bg-gradient-to-r from-slate-900 via-slate-600 to-slate-900 pb-2">
              monetized products
            </span>
            <span className="text-primary animate-pulse">.</span>
          </motion.h1>

          {/* Subtitle with AnimatePresence for smooth text switch */}
          <motion.div 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.2 }}
            className="h-20 md:h-24 max-w-3xl text-xl md:text-2xl text-slate-600 mb-12 text-balance leading-relaxed"
          >
            Functory is the universal compute layer. Ship Python functions instantly. 
            We handle the infra, you get paid when 
            <div className="inline-flex items-center justify-start min-w-[140px] ml-2 align-middle relative h-8 overflow-hidden">
                <AnimatePresence mode="wait">
                    <motion.span
                        key={index}
                        initial={{ y: 20, opacity: 0 }}
                        animate={{ y: 0, opacity: 1 }}
                        exit={{ y: -20, opacity: 0 }}
                        transition={{ duration: 0.3 }}
                        className="absolute left-0 font-bold text-slate-900"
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
            className="flex flex-col sm:flex-row items-center gap-5"
          >
            <Link to="/editor">
              <ShinyButton size="lg" className="h-16 px-10 text-lg rounded-full font-semibold shadow-xl shadow-primary/20 hover:shadow-primary/40 transition-shadow">
                Start Building Now
              </ShinyButton>
            </Link>
            <Link to="/catalog">
              <Button className="h-16 px-10 text-lg rounded-full border border-slate-200 bg-white text-slate-900 hover:bg-slate-50 transition-all hover:scale-105 hover:border-slate-300 shadow-sm">
                Explore Catalog
              </Button>
            </Link>
          </motion.div>

          {/* Tech Stack Hints - Glossy Look */}
          <motion.div 
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 1, duration: 1 }}
            className="mt-20 inline-flex items-center justify-center gap-6 md:gap-8 px-8 py-4 rounded-full border border-slate-100 bg-white/50 backdrop-blur-sm"
          >
             <div className="flex items-center gap-2 text-xs font-bold text-slate-500 uppercase tracking-widest hover:text-slate-900 transition-colors cursor-default">
                <Terminal size={14} className="text-emerald-500" /> Python Native
             </div>
             <div className="h-4 w-px bg-slate-200" />
             <div className="flex items-center gap-2 text-xs font-bold text-slate-500 uppercase tracking-widest hover:text-slate-900 transition-colors cursor-default">
                <Zap size={14} className="text-amber-500" /> Instant Deploy
             </div>
             <div className="h-4 w-px bg-slate-200" />
             <div className="flex items-center gap-2 text-xs font-bold text-slate-500 uppercase tracking-widest hover:text-slate-900 transition-colors cursor-default">
                <Coins size={14} className="text-purple-500" /> Usage Billing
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
      {/* Decorative background number */}
      <span className="absolute top-20 left-4 text-[20rem] font-bold text-slate-100/50 -z-10 select-none pointer-events-none">01</span>

      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <SectionTitle subtitle="Shipping executable code is messy: servers, Docker, scaling, billing... We killed the ops. You just write the function.">
          Why Functory?
        </SectionTitle>

        <motion.div 
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, margin: "-100px" }}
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
          {/* Tall Card */}
          <BentoItem 
            title="Monetization Built-in" 
            desc="Set a price per run. Other users or AI agents pay you in tokens. Withdraw to real money."
            icon={Coins}
            className="md:row-span-2 bg-slate-900 text-white border-slate-800 hover:border-slate-700 hover:shadow-slate-900/20"
          />
          {/* Regular Cards */}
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
    <section className="py-32 bg-white relative">
       <span className="absolute top-20 right-4 text-[20rem] font-bold text-slate-50 -z-10 select-none pointer-events-none">02</span>

      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="flex flex-col md:flex-row md:items-end justify-between mb-16 gap-6">
            <SectionTitle subtitle="Don't know what to build? Try running these functions instantly without signing up.">
                Start in seconds
            </SectionTitle>
            <Link to="/catalog" className="mb-20">
                <Button className="rounded-full px-8 py-6 text-base bg-black text-white hover:bg-slate-800 hover:scale-105 transition-all flex items-center gap-2 shadow-lg hover:shadow-xl">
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
              className="group flex flex-col justify-between p-6 rounded-[1.5rem] border border-slate-100 bg-white shadow-sm hover:shadow-2xl hover:shadow-slate-200/50 hover:border-slate-200 hover:-translate-y-1 transition-all duration-300 cursor-pointer"
            >
              <div>
                <div className="flex justify-between items-start mb-6">
                  <div className="p-3 bg-slate-50 rounded-xl border border-slate-100 group-hover:bg-slate-900 group-hover:text-white transition-colors duration-300">
                    <it.icon size={20} />
                  </div>
                  <Tag className="bg-slate-50 border-slate-100 text-slate-600 font-medium px-3">{it.tag}</Tag>
                </div>
                <h4 className="font-bold text-xl text-slate-900 leading-tight mb-3">{it.name}</h4>
                <p className="text-sm text-slate-500 leading-relaxed">{it.desc}</p>
              </div>
              <div className="mt-6 pt-6 border-t border-slate-100 flex items-center text-sm font-semibold text-primary opacity-60 group-hover:opacity-100 transition-all translate-y-2 group-hover:translate-y-0">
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
    <div className="relative pl-8 ml-4 md:ml-0 space-y-16">
        {/* Ligne verticale animée */}
        <motion.div 
            initial={{ height: 0 }}
            whileInView={{ height: "100%" }}
            viewport={{ once: true }}
            transition={{ duration: 1.5, ease: "easeInOut" }}
            className="absolute left-0 top-2 w-0.5 bg-gradient-to-b from-slate-900 via-slate-300 to-transparent"
        />

        {items.map((item, idx) => (
            <motion.div 
                key={idx} 
                initial={{ opacity: 0, x: -20 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ delay: idx * 0.2 }}
                className="relative"
            >
                {/* Dot */}
                <span className={cls(
                    "absolute -left-[41px] top-1 h-5 w-5 rounded-full border-4 border-white shadow-sm z-10",
                    item.done ? "bg-slate-900" : item.current ? "bg-emerald-500 animate-pulse" : "bg-slate-200"
                )} />
                
                <div className="flex flex-col sm:flex-row sm:items-center gap-3 mb-2">
                    <h3 className={cls("text-xl font-bold tracking-tight", item.done || item.current ? "text-slate-900" : "text-slate-400")}>
                        {item.title}
                    </h3>
                    {item.current && <span className="bg-emerald-50 text-emerald-600 border border-emerald-100 text-[11px] uppercase font-bold px-2 py-0.5 rounded-full tracking-wider">Current Focus</span>}
                </div>
                <p className="text-slate-600 text-base max-w-lg leading-relaxed">{item.desc}</p>
            </motion.div>
        ))}
    </div>
  );
}

/* -------------------- Pricing Section (Glassmorphism) -------------------- */
function PricingSection() {
    return (
        <section className="py-32 border-t border-slate-200 bg-white relative overflow-hidden">
            <span className="absolute top-20 left-4 text-[20rem] font-bold text-slate-50 -z-10 select-none pointer-events-none">03</span>

            <div className="max-w-7xl mx-auto px-4 sm:px-6">
                <div className="grid md:grid-cols-2 gap-16 items-center">
                    <motion.div variants={FADE_UP} initial="hidden" whileInView="visible" viewport={{ once: true }}>
                        <SectionTitle subtitle="No monthly fees for developers. You pay for what you run. You earn when others run your code.">
                            Fair Pricing Model
                        </SectionTitle>
                        <ul className="space-y-6 mt-8">
                            {[
                                "Pay-per-use tokens",
                                "Transparent metering on every run",
                                "Set your own margins",
                                "Free tier for testing"
                            ].map((txt, i) => (
                                <motion.li 
                                    key={i} 
                                    initial={{ opacity: 0, x: -20 }}
                                    whileInView={{ opacity: 1, x: 0 }}
                                    transition={{ delay: i * 0.1 }}
                                    className="flex items-center gap-4 text-slate-700 text-lg font-medium"
                                >
                                    <div className="rounded-full bg-emerald-100 p-1">
                                        <CheckCircle2 size={18} className="text-emerald-600" />
                                    </div>
                                    {txt}
                                </motion.li>
                            ))}
                        </ul>
                    </motion.div>
                    
                    <motion.div 
                        initial={{ opacity: 0, rotateY: 30, scale: 0.9 }}
                        whileInView={{ opacity: 1, rotateY: 0, scale: 1 }}
                        transition={{ duration: 0.8, type: "spring" }}
                        className="relative perspective-1000"
                    >
                        {/* Abstract Representation of Money/Tokens - The Card */}
                        <div className="bg-white/80 backdrop-blur-xl rounded-[2rem] p-8 border border-slate-200 shadow-2xl relative overflow-hidden transform transition-transform hover:scale-[1.02] duration-500">
                            <div className="absolute top-0 right-0 w-64 h-64 bg-emerald-400/10 blur-[80px] rounded-full pointer-events-none" />
                            <div className="absolute bottom-0 left-0 w-64 h-64 bg-purple-400/10 blur-[80px] rounded-full pointer-events-none" />
                            
                            <div className="flex justify-between items-center mb-8 border-b border-slate-100 pb-6 relative z-10">
                                <div>
                                    <div className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-1">Current Balance</div>
                                    <div className="font-mono text-3xl font-bold text-slate-900">12,450 <span className="text-emerald-500">◆</span></div>
                                </div>
                                <div className="h-10 w-10 bg-slate-900 rounded-full flex items-center justify-center text-white">
                                    <TrendingUp size={20} />
                                </div>
                            </div>
                            
                            <div className="space-y-4 relative z-10">
                                <div className="flex justify-between items-center text-base p-3 rounded-xl hover:bg-slate-50 transition-colors cursor-default">
                                    <div className="flex items-center gap-3">
                                        <div className="h-8 w-8 rounded-full bg-red-100 flex items-center justify-center text-red-600"><Cpu size={14} /></div>
                                        <span className="text-slate-700 font-medium">Function Run (img_proc)</span>
                                    </div>
                                    <span className="text-red-500 font-mono font-bold">- 12 ◆</span>
                                </div>
                                <div className="flex justify-between items-center text-base p-3 rounded-xl hover:bg-slate-50 transition-colors cursor-default">
                                    <div className="flex items-center gap-3">
                                        <div className="h-8 w-8 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-600"><Coins size={14} /></div>
                                        <span className="text-slate-700 font-medium">Earnings (daily_digest)</span>
                                    </div>
                                    <span className="text-emerald-600 font-mono font-bold">+ 450 ◆</span>
                                </div>
                                <div className="flex justify-between items-center text-base p-3 rounded-xl hover:bg-slate-50 transition-colors cursor-default">
                                    <div className="flex items-center gap-3">
                                        <div className="h-8 w-8 rounded-full bg-blue-100 flex items-center justify-center text-blue-600"><Globe size={14} /></div>
                                        <span className="text-slate-700 font-medium">API Call (search_v1)</span>
                                    </div>
                                    <span className="text-red-500 font-mono font-bold">- 2 ◆</span>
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
    <section className="py-40 relative overflow-hidden bg-slate-950 text-white text-center">
        {/* Animated Background */}
        <motion.div 
            animate={{ scale: [1, 1.2, 1], opacity: [0.3, 0.5, 0.3] }}
            transition={{ duration: 8, repeat: Infinity }}
            className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[800px] bg-emerald-500/20 blur-[150px] rounded-full pointer-events-none" 
        />
        
        <div className="relative z-10 max-w-5xl mx-auto px-6">
            <motion.h2 
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                className="text-6xl md:text-8xl font-bold tracking-tighter mb-8"
            >
                Ready to monetize <br/> 
                <span className="text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 to-white">
                    your logic?
                </span>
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
                <Link to="/editor">
                    <ShinyButton size="lg" className="h-16 px-12 text-xl rounded-full w-full sm:w-auto font-bold tracking-tight">
                        Start for free
                    </ShinyButton>
                </Link>
                <Link to="/docs/how-to-function">
                     <button className="px-10 h-16 rounded-full font-semibold text-white border border-white/10 bg-white/5 hover:bg-white/10 transition-colors w-full sm:w-auto backdrop-blur-sm">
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
    <div className="w-full min-h-full bg-white selection:bg-emerald-200 selection:text-emerald-900 overflow-hidden">
        
        <Hero />
        
        <Features />

        <PricingSection />

        <StarterPack />

        <section className="py-32 bg-slate-50 border-t border-slate-200 relative">
             <div className="max-w-4xl mx-auto px-6 relative z-10">
                <SectionTitle subtitle="We are building in public. Here is what's coming next.">
                    Roadmap
                </SectionTitle>
                <AnimatedRoadmap />
             </div>
             {/* Background Decoration */}
             <div className="absolute right-0 bottom-0 opacity-5 pointer-events-none">
                 <Code2 size={400} />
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