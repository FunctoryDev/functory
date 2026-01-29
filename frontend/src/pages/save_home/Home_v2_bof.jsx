// src/pages/Home.jsx
import * as React from "react";
import { Link } from "react-router-dom";
import { Page, Button, cls } from "@/App";
import { Tag } from "./DetailFunction/PublicAtoms";

// Icons
import { 
  Terminal, Zap, Coins, Globe, Cpu, 
  ArrowRight, CheckCircle2, Layers, Lock, 
  Code, Command, Sparkles, Activity
} from "lucide-react";

import ShinyButton from "../components/fancy-atoms/ShinyButton";
import { motion, useScroll, useTransform, useMotionTemplate, useMotionValue } from "framer-motion";

/* -------------------- Utils -------------------- */
const clamp = (n, min, max) => Math.max(min, Math.min(max, n));

/* -------------------- Visual Atoms & Effects -------------------- */

// Effet de fond "Noise" pour donner de la texture
const NoiseOverlay = () => (
  <div className="pointer-events-none absolute inset-0 z-0 opacity-[0.03]" 
       style={{ backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noiseFilter'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noiseFilter)'/%3E%3C/svg%3E")` }}>
  </div>
);

// Grille d'arrière plan animée
const AnimatedGridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full bg-white bg-[linear-gradient(to_right,#8080800a_1px,transparent_1px),linear-gradient(to_bottom,#8080800a_1px,transparent_1px)] bg-[size:14px_24px]">
    <div className="absolute left-0 right-0 top-0 -z-10 m-auto h-[310px] w-[310px] rounded-full bg-primary/20 opacity-20 blur-[100px]" />
    <div className="absolute right-0 bottom-0 -z-10 h-[400px] w-[400px] rounded-full bg-purple-500/10 opacity-30 blur-[120px]" />
  </div>
);

// Titre de section
const SectionTitle = ({ children, subtitle, align = "left" }) => (
  <div className={cls("mb-12 md:mb-20", align === "center" ? "text-center flex flex-col items-center" : "")}>
    <h2 className="text-3xl md:text-5xl font-bold tracking-tighter text-slate-900 mb-6">
      {children}
    </h2>
    {subtitle && (
      <p className="text-lg text-slate-500 max-w-2xl leading-relaxed font-medium">
        {subtitle}
      </p>
    )}
  </div>
);

/* -------------------- Spotlight Card (Interactive Hover) -------------------- */
function SpotlightCard({ title, desc, icon: Icon, className, delay = 0 }) {
  let mouseX = useMotionValue(0);
  let mouseY = useMotionValue(0);

  function handleMouseMove({ currentTarget, clientX, clientY }) {
    let { left, top } = currentTarget.getBoundingClientRect();
    mouseX.set(clientX - left);
    mouseY.set(clientY - top);
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, delay }}
      className={cls(
        "group relative border border-slate-200 bg-slate-50 overflow-hidden rounded-3xl p-8 hover:shadow-2xl transition-shadow duration-500",
        className
      )}
      onMouseMove={handleMouseMove}
    >
      {/* Spotlight Effect */}
      <motion.div
        className="pointer-events-none absolute -inset-px rounded-3xl opacity-0 transition duration-300 group-hover:opacity-100"
        style={{
          background: useMotionTemplate`
            radial-gradient(
              650px circle at ${mouseX}px ${mouseY}px,
              rgba(14, 165, 233, 0.10),
              transparent 80%
            )
          `,
        }}
      />
      
      {/* Content */}
      <div className="relative z-10">
        <div className="mb-6 inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-white shadow-sm ring-1 ring-slate-900/5 transition-transform group-hover:scale-110 group-hover:rotate-3 duration-300">
          <Icon size={28} className="text-slate-900" strokeWidth={1.5} />
        </div>
        <h3 className="text-xl font-bold tracking-tight text-slate-900 mb-3 group-hover:text-primary transition-colors">{title}</h3>
        <p className="text-slate-500 leading-relaxed text-base font-medium">
          {desc}
        </p>
      </div>

      {/* Decorative Icon Background */}
      <div className="absolute -right-6 -top-6 text-slate-900/5 group-hover:text-primary/5 transition-colors transform rotate-12 scale-150 pointer-events-none">
         <Icon size={180} strokeWidth={0.5} />
      </div>
    </motion.div>
  );
}

/* -------------------- Terminal Simulation -------------------- */
const TerminalWindow = () => {
  return (
    <div className="w-full max-w-lg mx-auto rounded-xl overflow-hidden bg-[#0F172A] shadow-2xl border border-slate-700 font-mono text-sm relative group hover:scale-[1.02] transition-transform duration-500">
      {/* Header */}
      <div className="bg-[#1E293B] px-4 py-2 flex items-center gap-2 border-b border-slate-700">
        <div className="flex gap-1.5">
          <div className="w-3 h-3 rounded-full bg-red-500/80" />
          <div className="w-3 h-3 rounded-full bg-amber-500/80" />
          <div className="w-3 h-3 rounded-full bg-emerald-500/80" />
        </div>
        <div className="ml-2 text-xs text-slate-400">bash — functory-cli</div>
      </div>
      
      {/* Body */}
      <div className="p-4 text-slate-300 space-y-2 h-[220px] overflow-hidden relative">
         <div className="absolute top-0 left-0 w-full h-full bg-gradient-to-b from-transparent to-[#0F172A] pointer-events-none z-10" />
         
         <div className="flex">
            <span className="text-emerald-400 mr-2">➜</span>
            <span className="text-blue-400 mr-2">~</span>
            <span>functory run <span className="text-amber-300">img_resize</span> --input ./photo.jpg</span>
         </div>
         
         <div className="text-slate-500 animate-pulse">Running function... (Cold Start: 120ms)</div>
         
         <div className="opacity-0 animate-fade-in" style={{ animationDelay: '1s', animationFillMode: 'forwards' }}>
            <span className="text-emerald-400">✔ Success</span> <span className="text-slate-500">Duration: 0.8s</span>
         </div>

         <div className="opacity-0 animate-fade-in space-y-1 pl-2 border-l-2 border-slate-700" style={{ animationDelay: '1.5s', animationFillMode: 'forwards' }}>
            <div className="text-xs text-slate-500">OUTPUT:</div>
            <div className="text-slate-300">"url": "https://s3.functory.dev/signed/..."</div>
            <div className="text-slate-300">"tokens_cost": 4</div>
            <div className="text-slate-300">"balance_remaining": 12,446</div>
         </div>

         <div className="flex opacity-0 animate-fade-in" style={{ animationDelay: '3s', animationFillMode: 'forwards' }}>
            <span className="text-emerald-400 mr-2">➜</span>
            <span className="text-blue-400 mr-2">~</span>
            <span className="w-2 h-4 bg-slate-400 animate-pulse block" />
         </div>
      </div>
    </div>
  )
}

/* -------------------- Hero Section -------------------- */
function Hero() {
  const phrases = ["APIs", "AI Agents", "Micro-SaaS", "Pipelines"];
  const [index, setIndex] = React.useState(0);
  
  React.useEffect(() => {
    const interval = setInterval(() => {
      setIndex((prev) => (prev + 1) % phrases.length);
    }, 2000);
    return () => clearInterval(interval);
  }, []);

  return (
    <section className="relative pt-24 pb-32 md:pt-40 md:pb-48 overflow-hidden">
      <AnimatedGridPattern />
      <NoiseOverlay />
      
      <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10">
        <div className="flex flex-col items-center text-center">
          
          {/* Badge Dynamique */}
          <motion.div 
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ type: "spring", stiffness: 300, damping: 20 }}
            className="group mb-10 cursor-pointer inline-flex items-center gap-2 rounded-full border border-black/5 bg-white/80 px-4 py-1.5 text-sm font-medium text-slate-600 shadow-sm backdrop-blur-md transition-all hover:bg-white hover:shadow-md hover:scale-105"
          >
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
            </span>
            <span>Public Beta Live</span>
            <span className="text-slate-300">|</span>
            <span className="text-slate-900 group-hover:text-primary transition-colors">What's new in v0.9 &rarr;</span>
          </motion.div>

          {/* Main Title with Gradient Animation */}
          <motion.h1 
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
            className="text-5xl sm:text-7xl md:text-8xl lg:text-9xl font-bold tracking-tighter text-slate-900 mb-8 text-balance"
          >
            Turn code into <br />
            <span className="bg-gradient-to-r from-slate-900 via-slate-600 to-slate-900 bg-clip-text text-transparent bg-[length:200%_auto] animate-gradient">
              revenue
            </span>
            <span className="text-primary">.</span>
          </motion.h1>

          {/* Subtitle */}
          <motion.p 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.2, ease: [0.16, 1, 0.3, 1] }}
            className="max-w-2xl text-lg md:text-xl text-slate-500 mb-12 text-balance leading-relaxed font-medium"
          >
            Functory handles the infra. You define the function. <br className="hidden md:block"/>
            Get paid instantly when 
            <span className="relative inline-flex flex-col h-[1.2em] overflow-hidden align-bottom mx-2 w-[120px] text-left">
                <motion.span 
                    key={index}
                    initial={{ y: "100%" }}
                    animate={{ y: "0%" }}
                    exit={{ y: "-100%" }}
                    transition={{ duration: 0.5, ease: "backOut" }}
                    className="absolute font-bold text-slate-900"
                >
                    {phrases[index]}
                </motion.span>
            </span>
            call it.
          </motion.p>

          {/* CTAs */}
          <motion.div 
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.4 }}
            className="flex flex-col sm:flex-row items-center gap-5"
          >
            <Link to="/editor">
              <ShinyButton size="lg" className="h-14 px-10 text-lg rounded-full shadow-xl shadow-primary/20">
                Start Building Now
              </ShinyButton>
            </Link>
            <Link to="/catalog">
              <Button className="h-14 px-8 text-lg rounded-full border border-slate-200 bg-white text-slate-900 hover:bg-slate-50 transition-all hover:scale-105 hover:border-slate-300">
                Explore Catalog
              </Button>
            </Link>
          </motion.div>

          {/* Floating Elements (Tech Stack) */}
          <motion.div 
             initial={{ opacity: 0 }}
             animate={{ opacity: 1 }}
             transition={{ delay: 1, duration: 1.5 }}
             className="absolute bottom-10 md:bottom-20 left-0 w-full overflow-hidden pointer-events-none opacity-40 grayscale"
          >
             <div className="flex justify-center gap-12 animate-float">
                {/* Just decorative tech icons or dots */}
                <div className="w-2 h-2 rounded-full bg-slate-400" />
                <div className="w-2 h-2 rounded-full bg-slate-400" />
                <div className="w-2 h-2 rounded-full bg-slate-400" />
             </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}

/* -------------------- Features (Spotlight Grid) -------------------- */
function Features() {
  return (
    <section className="py-32 bg-slate-50 border-t border-slate-200 relative overflow-hidden">
      {/* Background decoration */}
      <div className="absolute top-0 left-0 w-full h-px bg-gradient-to-r from-transparent via-slate-300 to-transparent" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10">
        <SectionTitle 
            subtitle="Forget Docker, Kubernetes, and Stripe integration. We killed the ops. You just write the python function."
            align="left"
        >
          Why Functory?
        </SectionTitle>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 auto-rows-[minmax(280px,auto)]">
          {/* Large Card */}
          <SpotlightCard 
            title="Instant API & UI" 
            desc="Push your Python code. We automatically generate a Swagger API, a React UI, and client SDKs in seconds."
            icon={Globe}
            className="md:col-span-2 bg-white"
            delay={0.1}
          />
          {/* Tall Card */}
          <SpotlightCard 
            title="Monetization" 
            desc="Set a price per run. Withdraw to real money. Economics built-in."
            icon={Coins}
            className="md:row-span-2 bg-slate-900 text-white border-slate-800"
            delay={0.2}
          />
          {/* Regular Cards */}
          <SpotlightCard 
            title="Agent Ready (MCP)" 
            desc="Compatible with Claude, OpenAI and LangChain agents out of the box."
            icon={Cpu}
            className="bg-white"
            delay={0.3}
          />
          <SpotlightCard 
            title="Micro-VM Sandbox" 
            desc="Code runs in isolated Firecracker micro-VMs. Total security."
            icon={Lock}
            className="bg-white"
            delay={0.4}
          />
        </div>
      </div>
    </section>
  );
}

/* -------------------- Pricing / Terminal Section -------------------- */
function PricingSection() {
    return (
        <section className="py-32 bg-white relative">
            <div className="max-w-7xl mx-auto px-4 sm:px-6">
                <div className="grid lg:grid-cols-2 gap-16 items-center">
                    
                    {/* Left: Content */}
                    <div>
                        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-bold uppercase tracking-wide mb-6">
                            <Zap size={14} className="fill-current" />
                            Fair Economics
                        </div>
                        <h2 className="text-4xl md:text-5xl font-bold tracking-tighter text-slate-900 mb-6">
                            You pay for compute. <br/>
                            <span className="text-slate-400">Others pay for your code.</span>
                        </h2>
                        <p className="text-lg text-slate-500 mb-8 leading-relaxed">
                            No monthly fees. No hidden costs. Just a transparent token economy where creators get paid for every execution.
                        </p>
                        
                        <div className="space-y-4">
                            {[
                                "Pay-per-use tokens only",
                                "Real-time cost metering",
                                "Set your own profit margins",
                                "Free tier for development"
                            ].map((txt, i) => (
                                <div key={i} className="flex items-center gap-4 group">
                                    <div className="h-8 w-8 rounded-full bg-slate-50 border border-slate-200 flex items-center justify-center group-hover:bg-primary group-hover:border-primary transition-colors">
                                        <CheckCircle2 size={16} className="text-slate-400 group-hover:text-white transition-colors" />
                                    </div>
                                    <span className="text-slate-700 font-medium">{txt}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Right: Terminal Visual */}
                    <div className="relative">
                        <div className="absolute -inset-4 bg-gradient-to-r from-blue-500 to-purple-600 rounded-2xl opacity-20 blur-2xl animate-pulse" />
                        <TerminalWindow />
                    </div>
                </div>
            </div>
        </section>
    )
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
    <section className="py-32 bg-slate-50 border-t border-slate-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="flex flex-col md:flex-row md:items-end justify-between mb-16 gap-6">
            <SectionTitle subtitle="Don't know what to build? Run these instantly without signing up." align="left">
                Start in seconds
            </SectionTitle>
            <Link to="/catalog" className="mb-20">
                <Button className="rounded-full h-12 px-6 bg-slate-900 text-white hover:bg-slate-800 flex items-center gap-2 hover:scale-105 transition-transform">
                    Browse Catalog <ArrowRight size={16} />
                </Button>
            </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {items.map((it, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.1 }}
              className="group flex flex-col justify-between p-6 rounded-3xl bg-white border border-slate-200 hover:border-primary/50 hover:shadow-xl hover:shadow-primary/5 transition-all cursor-pointer"
            >
              <div>
                <div className="flex justify-between items-start mb-4">
                  <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-100 group-hover:bg-primary/10 group-hover:text-primary transition-colors">
                    <Activity size={20} />
                  </div>
                  <Tag className="bg-slate-50 border-slate-200 text-slate-600">{it.tag}</Tag>
                </div>
                <h4 className="font-bold text-lg text-slate-900 leading-tight mb-2 group-hover:text-primary transition-colors">{it.name}</h4>
                <p className="text-sm text-slate-500 leading-relaxed">{it.desc}</p>
              </div>
              <div className="mt-6 flex items-center text-sm font-bold text-primary opacity-0 -translate-x-2 group-hover:opacity-100 group-hover:translate-x-0 transition-all duration-300">
                Run Function <ArrowRight size={14} className="ml-1" />
              </div>
            </motion.div>
          ))}
        </div>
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
    <div className="relative pl-8 ml-4 md:ml-0 space-y-12 before:absolute before:left-[11px] before:top-2 before:h-full before:w-[2px] before:bg-slate-200">
        {items.map((item, idx) => (
            <motion.div 
                key={idx} 
                initial={{ opacity: 0, x: -20 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ delay: idx * 0.1 }}
                className="relative"
            >
                <span className={cls(
                    "absolute -left-[30px] top-1.5 h-3 w-3 rounded-full ring-4 ring-white",
                    item.done ? "bg-slate-900" : item.current ? "bg-primary animate-pulse shadow-[0_0_10px_rgba(14,165,233,0.5)]" : "bg-slate-300"
                )} />
                <div className="flex flex-col sm:flex-row sm:items-center gap-3 mb-2">
                    <h3 className={cls("text-lg font-bold tracking-tight", item.done || item.current ? "text-slate-900" : "text-slate-400")}>
                        {item.title}
                    </h3>
                    {item.current && <span className="bg-primary/10 text-primary text-[10px] uppercase font-extrabold px-2 py-0.5 rounded-full tracking-wider border border-primary/20">Current Focus</span>}
                </div>
                <p className="text-slate-600 text-base max-w-lg leading-relaxed">{item.desc}</p>
            </motion.div>
        ))}
    </div>
  );
}


/* -------------------- CTA Footer -------------------- */
function BigCTA() {
  return (
    <section className="py-32 relative overflow-hidden bg-[#020617] text-white text-center isolate">
        {/* Background glow effects */}
        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-full h-full max-w-4xl opacity-40 pointer-events-none">
             <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-purple-500 rounded-full mix-blend-screen filter blur-[100px] animate-blob" />
             <div className="absolute top-1/4 right-1/4 w-96 h-96 bg-blue-500 rounded-full mix-blend-screen filter blur-[100px] animate-blob animation-delay-2000" />
        </div>
        
        {/* Grid Overlay */}
        <div className="absolute inset-0 bg-[linear-gradient(rgba(255,255,255,0.05)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.05)_1px,transparent_1px)] bg-[size:40px_40px] [mask-image:radial-gradient(ellipse_at_center,black_40%,transparent_80%)] -z-10" />

        <div className="relative z-10 max-w-3xl mx-auto px-6">
            <h2 className="text-5xl md:text-7xl font-bold tracking-tighter mb-8 bg-gradient-to-b from-white to-slate-400 bg-clip-text text-transparent">
                Ship your first function <br/> in 5 minutes.
            </h2>
            <p className="text-xl text-slate-400 mb-12 max-w-xl mx-auto font-light">
                Join the developers who are monetizing their code. 
                Deploy instantly, earn perpetually.
            </p>
            <div className="flex flex-col sm:flex-row items-center justify-center gap-6">
                <Link to="/editor">
                    <ShinyButton size="lg" className="h-16 px-12 text-xl rounded-full w-full sm:w-auto font-bold tracking-tight">
                        Start for free
                    </ShinyButton>
                </Link>
                <Link to="/docs/how-to-function">
                     <button className="px-8 h-16 rounded-full font-semibold text-slate-300 hover:text-white border border-white/10 hover:bg-white/5 transition-all w-full sm:w-auto">
                        Read documentation
                     </button>
                </Link>
            </div>
        </div>
    </section>
  )
}

/* -------------------- Main Page Component -------------------- */
export default function Home() {
  const { full, triggerRef } = useFullBleedOnScroll(); 

  return (
    <div className="w-full min-h-full bg-white selection:bg-primary/20 selection:text-primary-900 font-sans">
        
        <Hero />
        
        <Features />

        <PricingSection />

        <StarterPack />

        <section className="py-24 bg-white relative">
             <div className="max-w-4xl mx-auto px-6">
                <SectionTitle subtitle="Transparent development. We are building in public.">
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

// Utils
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