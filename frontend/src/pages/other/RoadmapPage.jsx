// src/pages/Roadmap.jsx
import * as React from "react";
import { Link } from "react-router-dom";
import { cls, useAuth } from "@/App";
import { SEO, makeCanonical } from "@/lib/seo";
import { 
  CheckCircle2, CircleDashed, Clock, 
  ShieldCheck, Zap, Rocket, Users, 
  ArrowRight, LayoutDashboard, Terminal 
} from "lucide-react";
import { motion } from "framer-motion";
import ShinyButton from "../../components/fancy-atoms/ShinyButton"; // Assuming path

/* -------------------- Data Source -------------------- */
const ROADMAP_DATA = [
  {
    id: "phase-1",
    icon: Rocket,
    badges: ["Sep–Oct 2025 · Now", "In progress", "Beta", "Self-hosted"],
    title: "Private Beta & Core Runtime",
    desc: "Build the foundation: run functions reliably, prove the model, and validate the core economics.",
    progress: 100,
    status: "completed",
    bullets: [
      "Homemade backend PoC for function execution (FastAPI + async workers)",
      "Serverless rails (execution queue, async runners, S3 storage)",
      "Token metering (public vs owner price)",
      "v0 API: tokens, run, search, manifest",
      "Reviews (eligibility after ≥1 run)",
      "Settings: currency, timezone, formats",
      "Public catalog & ratings foundation",
    ],
  },
  {
    id: "phase-2",
    icon: Zap,
    badges: ["Nov–Dec 2025 · Next", "Marketplace v1", "Dev Experience", "Scaling"],
    title: "Public Beta & Scalable Backend",
    desc: "Go production-grade: cascade function calls, distributed billing, and horizontal scalability.",
    progress: 24,
    status: "active",
    bullets: [
      "⚡ Priority #1 Backend scalability: move from PoC → horizontally scalable infra",
      "⚡ Priority #2 Cascade function calls with distributed billing",
      "Payments & payouts implementation",
      "Verifications, anti-abuse & trust guardrails",
      "Unlisted / public / private function visibility",
      "TypeScript & Python SDKs (run, balance, search)",
      "Multi-language generators with CI smoke tests",
      "Share/Use cards with instant copyable snippets",
      "Improved CLI (publish, test, inspect, link to API)",
    ],
  },
  {
    id: "phase-3",
    icon: ShieldCheck,
    badges: ["Q1 2026 · Later", "Security", "Polyglot"],
    title: "Security & Polyglot Expansion",
    desc: "Go deeper on isolation, auditing, and support for new runtimes — TypeScript, Go, Julia, Rust.",
    progress: 0,
    status: "upcoming",
    bullets: [
      "Full sandboxed execution (per-run micro-VMs)",
      "Function audit levels & provenance tracking",
      "Cryptographic signatures on published code",
      "Runtime support: TypeScript, Go, Julia, Rust",
      "MCP / Actions hardening & scoped permissions",
      "Private S3 buckets + signed URL lifecycle control",
      "Encrypted environment variables & secret mounts",
      "Billing security (tamper-proof ledger)",
    ],
  },
  {
    id: "phase-4",
    icon: Users,
    badges: ["Q2 2026 · Future", "Collaboration", "Scaling"],
    title: "Teams, Analytics & Compute Marketplace",
    desc: "Grow from solo devs to teams and enterprises. Metrics, scaling, and marketplace-level visibility.",
    progress: 0,
    status: "future",
    bullets: [
      "Team spaces, shared billing, and org roles",
      "Usage analytics dashboards & cost insights",
      "Function-level metrics (TTFR, p95 latency, success rate)",
      "Public compute marketplace & leaderboards",
      "Usage-based recommendations (trending functions)",
      "Autoscaling pools for heavier jobs (GPU-ready)",
      "Enterprise keys, SSO & rate-tiered pricing",
      "Agent-to-agent transactions via tokens",
    ],
  },
];

/* -------------------- Visual Atoms -------------------- */
const FADE_UP = {
  hidden: { opacity: 0, y: 30 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1] } }
};

const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-white">
     <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
     <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/50 to-white pointer-events-none" />
  </div>
);

/* -------------------- Component: Progress Bar -------------------- */
const ProgressBar = ({ progress, status }) => {
  return (
    <div className="w-full">
      <div className="flex justify-between items-end mb-2">
        <span className="text-xs font-bold uppercase tracking-widest text-slate-400">Completion</span>
        <span className="font-mono text-sm font-bold text-black">{progress}%</span>
      </div>
      <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
        <motion.div 
          initial={{ width: 0 }}
          whileInView={{ width: `${progress}%` }}
          viewport={{ once: true }}
          transition={{ duration: 1.5, ease: "circOut" }}
          className={cls(
            "h-full rounded-full transition-colors duration-500",
            status === 'completed' ? "bg-emerald-500" :
            status === 'active' ? "bg-black" :
            "bg-slate-300"
          )}
        />
      </div>
    </div>
  );
};

/* -------------------- Component: Roadmap Card -------------------- */
const RoadmapCard = ({ item, index }) => {
  const isLeft = index % 2 === 0; // Can be used for zigzag layout if needed, currently using center spine
  const Icon = item.icon;

  return (
    <motion.div 
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-100px" }}
      transition={{ delay: index * 0.1, duration: 0.5 }}
      className="relative flex gap-8 md:gap-12"
    >
      {/* Timeline Spine */}
      <div className="flex flex-col items-center">
        <div className={cls(
          "relative flex items-center justify-center w-12 h-12 rounded-full border-2 z-10 bg-white transition-colors duration-500",
          item.status === 'completed' ? "border-emerald-500 text-emerald-600" :
          item.status === 'active' ? "border-black text-black shadow-[0_0_15px_rgba(0,0,0,0.3)]" :
          "border-slate-200 text-slate-300"
        )}>
          {item.status === 'completed' ? <CheckCircle2 size={20} /> :
           item.status === 'active' ? <Zap size={20} className="fill-current" /> :
           <CircleDashed size={20} />}
        </div>
        {/* Connector Line */}
        {index !== ROADMAP_DATA.length - 1 && (
            <div className="w-[2px] h-full bg-gradient-to-b from-slate-200 via-slate-200 to-transparent my-2" />
        )}
      </div>

      {/* Content Card */}
      <div className="flex-1 pb-16">
         <div className="group relative overflow-hidden rounded-[2rem] border border-slate-200 bg-white p-6 md:p-8 hover:border-black/20 hover:shadow-2xl hover:shadow-slate-200 transition-all duration-500">
            
            {/* Background Decoration */}
            <div className="absolute -right-10 -top-10 h-40 w-40 rounded-full bg-slate-50 opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" />
            
            {/* Header: Badges & Icon */}
            <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 mb-6 relative z-10">
               <div className="flex flex-wrap gap-2">
                 {item.badges.map((badge, i) => (
                   <span key={i} className={cls(
                     "px-3 py-1 rounded-full text-xs font-bold border backdrop-blur-md",
                     i === 0 ? "bg-black text-white border-black" : 
                     "bg-slate-50 text-slate-600 border-slate-200"
                   )}>
                     {badge}
                   </span>
                 ))}
               </div>
               <div className="hidden md:block text-slate-200 group-hover:text-slate-100 transition-colors">
                  <Icon size={48} strokeWidth={1} />
               </div>
            </div>

            {/* Title & Desc */}
            <div className="mb-8 relative z-10">
              <h3 className="text-2xl md:text-3xl font-bold tracking-tight text-black mb-3">
                {item.title}
              </h3>
              <p className="text-slate-500 text-lg leading-relaxed">
                {item.desc}
              </p>
            </div>

            {/* Progress Bar */}
            <div className="mb-8 relative z-10">
               <ProgressBar progress={item.progress} status={item.status} />
            </div>

            {/* Bullets */}
            <ul className="grid grid-cols-1 gap-3 relative z-10">
              {item.bullets.map((bullet, i) => (
                <li key={i} className="flex items-start gap-3 text-slate-700 font-medium">
                  <div className="mt-1.5 min-w-[6px] h-1.5 rounded-full bg-slate-300" />
                  <span className="leading-relaxed">
                    {bullet.includes("⚡") ? (
                      <span className="text-black font-bold">{bullet.replace("⚡", "⚡")}</span>
                    ) : (
                      bullet
                    )}
                  </span>
                </li>
              ))}
            </ul>

         </div>
      </div>
    </motion.div>
  );
};

/* -------------------- Main Page -------------------- */
export default function Roadmap() {
  const { me: user } = useAuth();
  const canonical = makeCanonical("https://functory.dev", "/roadmap", "");

  return (
    <div className="w-full min-h-screen bg-white selection:bg-sky-500 selection:text-white overflow-x-hidden">
      <SEO
        title="Roadmap — Functory"
        description="See what we're building next. Our public roadmap shows the path from private beta to a global compute marketplace."
        canonical={canonical}
      />

      {/* --- Header Section --- */}
      <section className="relative pt-32 pb-20 md:pt-48 md:pb-32 overflow-hidden">
        <GridPattern />
        
        {/* Glow Effects */}
        <div className="absolute top-[-20%] right-[10%] w-[500px] h-[500px] bg-sky-500/10 rounded-full blur-[120px] pointer-events-none mix-blend-multiply" />
        
        <div className="max-w-7xl mx-auto px-4 sm:px-6 relative z-10">
          <motion.div 
             initial="hidden" animate="visible" variants={FADE_UP}
             className="flex flex-col items-center text-center"
          >
            <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/60 px-4 py-1.5 text-sm font-bold text-slate-600 backdrop-blur-md mb-8 shadow-sm">
                <LayoutDashboard size={14} className="text-black" />
                <span className="tracking-wide uppercase">Public Master Plan</span>
            </div>

            <h1 className="text-5xl md:text-8xl font-bold tracking-tighter text-black mb-8 text-balance">
              Building the <br className="hidden md:block"/>
              <span className="bg-clip-text text-transparent bg-gradient-to-r from-black via-slate-600 to-black">
                Universal Compute Layer
              </span>
            </h1>
            
            <p className="max-w-2xl text-xl text-slate-500 leading-relaxed font-light mb-12">
              From local scripts to a global network of monetized logic. 
              We are building in public. Here is exactly where we are going.
            </p>
          </motion.div>
        </div>
      </section>

      {/* --- Roadmap Loop Section --- */}
      <section className="relative pb-32">
        <div className="max-w-4xl mx-auto px-4 sm:px-6">
           <div className="relative">
              {/* Vertical line background for the spine (optional visual reinforcement) */}
              <div className="absolute left-[23px] top-0 bottom-0 w-px bg-slate-100 -z-10" />

              {ROADMAP_DATA.map((item, index) => (
                <RoadmapCard key={item.id} item={item} index={index} />
              ))}
           </div>
        </div>
      </section>

      {/* --- Footer CTA --- */}
      <section className="py-24 bg-slate-50 border-t border-slate-200 relative overflow-hidden">
        <div className="max-w-7xl mx-auto px-6 text-center relative z-10">
           <h2 className="text-4xl md:text-5xl font-bold tracking-tighter mb-6 text-black">
              Want to speed this up?
           </h2>
           <p className="text-slate-500 text-lg mb-10 max-w-xl mx-auto">
             The best way to support the roadmap is to build functions and provide feedback on the runtime.
           </p>
           <div className="flex justify-center gap-4">
             <Link to={user ? "/editor" : "/auth"}>
               <span className="flex items-center gap-2 px-8 py-4 rounded-full font-bold border border-slate-200 bg-white text-black hover:bg-slate-100 transition-colors">
                 <Terminal size={18} /> {user ? "Contribute code" : "Register & contribute code"}
               </span>
             </Link>

           </div>
        </div>
        
        {/* Background Numbers */}
        <span className="absolute -bottom-20 left-10 text-[15rem] font-bold text-white tracking-tighter select-none pointer-events-none drop-shadow-sm rotate-12">
            2026
        </span>
      </section>

    </div>
  );
}