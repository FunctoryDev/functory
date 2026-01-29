// src/pages/Home.jsx
import * as React from "react";
import { Link } from "react-router-dom";
import { Page, Button } from "@/App";
import { UPDATES as CHANGELOG_UPDATES} from "@/content/changelog";
import { Card, Tag } from "./DetailFunction/PublicAtoms";

import ShinyButton from "../components/fancy-atoms/ShinyButton";
import HeroSubtext from "@/components/hero/HeroSubtext";
import CodeShareMonetize from "../components/hero/CodeShareMonetize";

import TogetherBand from "@/components/hero/TogetherBand";

import { motion, useScroll, useTransform, useReducedMotion } from "framer-motion";



/* -------------------- Utils -------------------- */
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
const clamp = (n, min, max) => Math.max(min, Math.min(max, n));
const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);

/* -------------------- Full-bleed on scroll -------------------- */
function useFullBleedOnScroll() {
  const [full, setFull] = React.useState(false);
  const triggerRef = React.useRef(null);
  React.useEffect(() => {
    const el = triggerRef.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => setFull(!entry.isIntersecting),
      {
        root: null,
        threshold: 0,
        rootMargin: "-10% 0px 0px 0px",
      }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return { full, triggerRef };
}

/* -------------------- Roadmap animée -------------------- */
function AnimatedRoadmap() {
  const items = [
  {
    badges: ["Sep–Oct 2025 · Now", "In progress", "Beta", "Self-hosted"],
    title: "Private Beta & Core Runtime",
    desc: "Build the foundation: run functions reliably, prove the model, and validate the core economics.",
    progress: 100,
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
    badges: ["Nov–Dec 2025 · Next", "Marketplace v1", "Dev Experience", "Scaling"],
    title: "Public Beta & Scalable Backend",
    desc: "Go production-grade: cascade function calls, distributed billing, and horizontal scalability.",
    progress: 24,
    bullets: [
      "⚡ Priority #1 Backend scalability: move from PoC → horizontally scalable infra (ASG / ECS / queue orchestration)",
      "⚡ Priority #2 Cascade function calls with distributed billing across sub-functions",
      "Payments & payouts",
      "Verifications, anti-abuse & trust guardrails",
      "Unlisted / public / private function visibility",
      "TypeScript & Python SDKs (run, balance, search)",
      "Multi-language generators with CI smoke tests",
      "Share/Use cards with instant copyable snippets",
      "Improved CLI (publish, test, inspect, link to API)",
    ],
  },
  {
    badges: ["Q1 2026 · Later", "Security", "Polyglot"],
    title: "Security & Polyglot Expansion",
    desc: "Go deeper on isolation, auditing, and support for new runtimes — TypeScript, Go, Julia, Rust.",
    progress: 0,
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
    badges: ["Q2 2026 · Future", "Collaboration", "Scaling"],
    title: "Teams, Analytics & Compute Marketplace",
    desc: "Grow from solo devs to teams and enterprises. Metrics, scaling, and marketplace-level visibility.",
    progress: 0,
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

  return (
    <>
      <div className="relative">
        <span aria-hidden className="absolute left-3 top-0 bottom-0 w-px bg-black/10" />
        <ol className="relative pl-10 space-y-6">
          {items.map((it, idx) => (
            <RoadmapItem key={idx} item={it} index={idx} />
          ))}
        </ol>
      </div>
      <p className="text-xs text-black/50 mt-6 text-center md:text-left">
        Heads up: plans may change as we learn from users.
      </p>
    </>
  );
}

function RoadmapItem({ item, index }) {
  const reduced = usePrefersReducedMotion();
  const ref = React.useRef(null);
  const dotRef = React.useRef(null);
  const [style, setStyle] = React.useState({});
  const [dotStyle, setDotStyle] = React.useState({});

  React.useEffect(() => {
    if (reduced) return;
    let raf = 0;
    const update = () => {
      const el = ref.current;
      const dot = dotRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const vh = window.innerHeight || 1;

      const start = vh * 0.95;
      const end = vh * 0.2;

      let p = (start - rect.top) / (start - end);
      p = clamp(p, 0, 1);

      const eased = easeOutCubic(p);
      const settle = clamp(eased / 0.6, 0, 1);

      const dir = index % 2 === 0 ? 1 : -1;
      const maxTiltX = 18;
      const maxTiltY = 6;
      const maxTY = 36;
      const minScale = 0.96;

      const rotX = (1 - settle) * maxTiltX;
      const rotY = (1 - settle) * maxTiltY * dir;
      const ty = (1 - settle) * maxTY;
      const sc = minScale + settle * (1 - minScale);
      const op = 0.25 + settle * 0.75;

      setStyle({
        transform:
          `perspective(1200px) translateY(${ty}px) rotateX(${rotX}deg) rotateY(${rotY}deg) scale(${sc})`,
        transformOrigin: "50% 100%",
        opacity: op,
        transition: "transform 0.04s linear, opacity 0.12s ease-out",
        willChange: "transform, opacity",
        boxShadow:
          settle < 1
            ? `0 12px 40px -20px rgba(0,0,0,${0.35 * (1 - settle)})`
            : "0 8px 24px -18px rgba(0,0,0,0.15)",
      });

      const dotScale = 0.75 + settle * 0.35;
      const dotOpacity = 0.35 + settle * 0.65;
      setDotStyle({
        transform: `scale(${dotScale})`,
        opacity: dotOpacity,
      });
    };

    const onScroll = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [index, reduced]);

  return (
    <li className="relative">
      {/* Dot de jalon */}
      <span
        ref={dotRef}
        aria-hidden
        className="absolute left-3 -translate-x-1/2 top-4 h-2 w-2 rounded-full bg-black/40 opacity-0 transition-opacity duration-300"
        style={dotStyle}
      />
      <section
        ref={ref}
        className="rounded-xl border border-black/10 p-4 bg-white/60 backdrop-blur-sm hover:shadow-[0_8px_36px_-18px_rgba(0,0,0,0.25)] transition-shadow"
        style={style}
      >
        <div className="mb-2 flex flex-wrap items-center gap-2 justify-center md:justify-start text-xs text-black/70">
          {item.badges.map((b, j) => (
            <Tag key={j} className="border-black/20 text-black/70">{b}</Tag>
          ))}
        </div>
        <h3 className="text-sm font-semibold text-black">{item.title}</h3>
        <p className="mt-1 text-sm text-black/70">{item.desc}</p>
        <ProgressBar value={item.progress} className="mt-3" />
        <ul className="mt-3 space-y-1 text-sm text-black/70 list-disc pl-5">
          {item.bullets.map((t, k) => <li key={k}>{t}</li>)}
        </ul>
      </section>
    </li>
  );
}

/* -------------------- Progress (B&W) -------------------- */
function ProgressBar({ value = 0, className = "" }) {
  const v = clamp(Number(value) || 0, 0, 100);
  return (
    <div className={`w-full ${className}`}>
      <div className="flex items-center justify-between text-xs mb-1 text-black/60">
        <span className="font-medium">Progress</span>
        <span className="tabular-nums">{v}%</span>
      </div>
      <div className="h-2 rounded-full bg-black/10 overflow-hidden">
        <div className="h-2 rounded-full bg-black" style={{ width: `${v}%` }} />
      </div>
    </div>
  );
}

/* -------------------- Micro-components -------------------- */
function Kicker({ children }) {
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-black/10 bg-white/60 px-3 py-1 backdrop-blur text-xs text-black/60">
      {children}
    </span>
  );
}

function StarterPack() {
  const items = [
    {
      name: "Clean Your Data: Easy Remove Duplicates Instantly",
      tag: "Duplicate",
      desc: "Smartly detect and clean duplicates from your dataset (CSV or Excel). Finds exact and fuzzy duplicates with typos or spacing differences.",
    },
    {
      name: "Function Idea Generator",
      tag: "Generator",
      desc: "Generate randomized function ideas as CSV with columns: id, idea_name, description, category, and tags.",
    },
    {
      name: "Clean Your Data: Remove Duplicates Instantly",
      tag: "Cleaner",
      desc: "Detect and clean duplicates (exact or fuzzy) from CSV/Excel. Outputs a ZIP with cleaned data and duplicate reports.",
    },
    {
      name: "NaN Row Remover (File Cleaner)",
      tag: "Data",
      desc: "Remove rows containing NaN values from a CSV or Excel file and return a clean version in the same format.",
    },
    {
      name: "NaN File Generator (Example)",
      tag: "Example",
      desc: "Generate a synthetic CSV file with random data and some NaN values. Control rows and NaN ratio.",
    },
    {
      name: "10 Random White Noises Generator",
      tag: "Audio",
      desc: "Generate 10 random white noise WAV files with fade-in/out, packaged as a ZIP. Customizable duration and amplitude.",
    },
    {
      name: "Simple White Noise Generator",
      tag: "Sound",
      desc: "Generate a single white noise WAV file with adjustable duration, sample rate, and loudness.",
    },
    {
      name: "Generate Random Example Dataset",
      tag: "Example",
      desc: "Generate and download a random dataset to use as test input for other functions.",
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
      {items.map((it, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, y: 8 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: "-10% 0px -10% 0px" }}
          transition={{ duration: 0.25, delay: i * 0.03 }}
          className="rounded-lg border border-black/10 p-3 bg-white/60 hover:bg-white transition-colors"
        >
          <div className="flex items-center justify-between gap-2">
            <strong className="text-sm text-black">{it.name}</strong>
            <Tag className="border-black/20 text-black/70">{it.tag}</Tag>
          </div>
          <p className="mt-1 text-xs text-black/70">{it.desc}</p>
        </motion.div>
      ))}
    </div>
  );
}



function PriceLegend() {
  return (
    <div className="text-xs text-black/70 space-y-1">
      <div className="flex items-center gap-2">
        <span className="inline-block h-2 w-2 rounded-full bg-black" />
        <span>
          <strong className="text-black">Public price</strong> — tokens paid by any caller.
        </span>
      </div>
      <div className="flex items-center gap-2">
        <span className="inline-block h-2 w-2 rounded-full bg-black/40" />
        <span>
          <strong className="text-black">Private price</strong> — 1 token / second when running your own function in dev or prod.
        </span>
      </div>
      <p className="text-[11px] text-black/50">
        Pay-per-use in tokens; platform fee applies on public runs. Transparent meters on each run.
      </p>
    </div>
  );
}

/* -------------------- Page -------------------- */
export default function Home() {
  const phrases = [
    "Plug-and-play.",
    "API-ready.",
    "AI-agent compatible.",
    "NoOps platform.",
    "Monetized by compute time.",
    "Tiny jobs to supercompute.",
    "Every function goes polyglot.",
    "Built for anything.",
  ];
  const [i, setI] = React.useState(0);
  const [txt, setTxt] = React.useState(phrases[0]);
  const [del, setDel] = React.useState(false);
  const reduced = usePrefersReducedMotion();
  const { full, triggerRef } = useFullBleedOnScroll();

  // Dernière date d’update du changelog (format ISO YYYY-MM-DD)
  const lastUpdateDate = React.useMemo(() => {
    if (!Array.isArray(CHANGELOG_UPDATES) || CHANGELOG_UPDATES.length === 0) return null;
    return CHANGELOG_UPDATES.reduce(
      (max, u) => (max > u.date ? max : u.date),
      CHANGELOG_UPDATES[0].date
    );
  }, []);

  // Typewriter — sobre et accessible
  React.useEffect(() => {
    if (reduced) return;
    const fullText = phrases[i];
    const speed = del ? 12 : 48;

    if (!del && txt === fullText) {
      const hold = setTimeout(() => setDel(true), 1500);
      return () => clearTimeout(hold);
    }
    if (del && txt === "") {
      setDel(false);
      setI((p) => (p + 1) % phrases.length);
      return;
    }
    const step = setTimeout(() => {
      const next = del ? fullText.slice(0, txt.length - 1) : fullText.slice(0, txt.length + 1);
      setTxt(next);
    }, speed);
    return () => clearTimeout(step);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [txt, del, i, reduced]);

  return (
    <Page hideHeader>
      {/* ====================== HERO (B&W) ====================== */}
      <section className="relative overflow-hidden">
        <div
          className={[
            "mx-auto transition-[max-width,padding] duration-500 ease-out",
            full ? "max-w-[100vw] px-0" : "max-w-7xl px-4 sm:px-6 lg:px-8",
          ].join(" ")}
          aria-live="polite"
        >
          <div className="min-h-[72vh] flex flex-col items-center justify-center text-center gap-6 py-14">
            {/* Badges contextuels */}
            <div className="flex flex-wrap justify-center gap-2 text-xs">
              <Tag className="border-black/20 text-black/70">Self-hosted Beta · be indulgent :)</Tag>
              <Tag className="border-black/20 text-black/70">v0 API stable enough</Tag>
            </div>

            {/* Titre massif animé */}
            <div className="text-balance text-black">
              <CodeShareMonetize className="text-5xl sm:text-6xl md:text-7xl" />
            </div>

            {/* Sous-titre animé & ornement élégant */}
            <HeroSubtext
              primary="Functory turns your code into a monetizable product."
              secondary="Ship your logic. Not your secrets. Get paid every time it runs."
              align="center"
              underlineWidth={300}
            />

            {/* Capabilities (typewriter) */}
            <p className="mt-1 text-base sm:text-lg text-black/90 flex items-center justify-center">
              <span
                className="inline-flex items-center gap-2 min-h-[1.5em]"
                aria-live="polite"
              >
                <span className="inline-block leading-none">
                  {txt || "\u00A0"}
                </span>
                <span
                  aria-hidden
                  className={`inline-block h-[1.1em] w-[2px] bg-black/80 ${
                    reduced ? "" : "animate-caret"
                  }`}
                />
              </span>
            </p>

            {/* CTAs */}
            <div className="mt-4 flex flex-wrap justify-center gap-3">
              {/* Hide on mobile (visible from sm breakpoint) */}
              <Link to="/editor" className="hidden sm:inline-block">
                <ShinyButton
                  type="button"
                  loading={false}
                  disabled={false}
                  size="lg"
                  aria-live="polite"
                  aria-busy={false}
                  fullWidth={false}
                  className="inline-flex align-middle"
                  textStyle="small"
                >
                  Open Editor
                </ShinyButton>
              </Link>
              <Link to="/catalog">
                <Button className="rounded-full px-6 py-3 text-base bg-white text-black border border-black/15 hover:bg-black/5 btn">
                  Explore Catalog
                </Button>
              </Link>
              <a href="/changelog">
                <Button className="rounded-full px-6 py-3 text-base bg-white text-black border border-black/15 hover:bg-black/5 btn">
                  {(() => {
                    if (!lastUpdateDate) return <span>What’s new</span>;
                    const d = new Date(lastUpdateDate);
                    const now = new Date();
                    const diffDays = Math.floor((now - d) / (1000 * 60 * 60 * 24));
                    let labelDate;
                    if (diffDays === 0) labelDate = "🚀 Today";
                    else if (diffDays === 1) labelDate = "🔥 Yesterday";
                    else if (diffDays === 2) labelDate = "⚡ 2 days ago";
                    else if (diffDays === 3) labelDate = "🎯 3 days ago";
                    else if (diffDays <= 4) labelDate = "☀️ This week";
                    else return <span>📰 Last updates</span>;
                    return (
                      <>
                        <span>What’s new</span>
                        <span className="ml-2 text-xs opacity-70 tabular-nums">{labelDate}</span>
                      </>
                    );
                  })()}
                </Button>
              </a>
            </div>

            {/* Bandeau info */}
            <div className="mt-6">
              <Kicker>
                <span aria-hidden>⚡</span> HPC • API & MCP • Pay-as-you-compute
              </Kicker>
            </div>
          </div>
        </div>
        {/* Sentinel pour le mode full-bleed */}
        
        <div ref={triggerRef} aria-hidden className="h-px w-full" />
      </section>

      {/* === BAND - Together: stronger, faster and cheaper than AI === */}
        

      {/* ====================== CONTENU ====================== */}
      <div className="max-w-5xl mx-auto space-y-10 text-black px-4 sm:px-6 lg:px-8">

        {/* Why (mise à jour) */}
        <Card title="Why Functory?">
          <div className="space-y-3 text-sm text-black/70">
            <p>
              Shipping <b>executable</b> code is messy: servers, dependencies, scaling, billing, security…  
              With <span className="font-semibold text-black">Functory</span>, you publish a function in one click. It becomes:
            </p>
            <ul className="list-disc pl-5">
              <li>Executable on Functory website (with auto UI)</li>
              <li>Executable on Functory API</li>
              <li>Executable on Functory SDKs (coming very soon)</li>
              <li>Executable by LLMs (MCP compatibility)</li>
              <li>Executable in other Functory's functions</li>
            </ul>
            <p>
              Solo devs, teams, and even AI agents get a <span className="font-semibold text-black">global catalog</span> of functions they can trust, version, and pay only when they get value.
            </p>
          </div>
        </Card>

        {/* How it works (mise à jour) */}
        <Card title="How it works">
          <ol className="list-decimal pl-5 space-y-1 text-sm text-black/70">
            <li><strong className="text-black">Publish</strong> — Push your function (Python today; more soon). Frontend and backend are auto-generated and managed for you.</li>
            <li><strong className="text-black">Run</strong> — Call through API-Key or MCP/Actions; Functory executes, isolates, and streams logs.</li>
            <li><strong className="text-black">Earn</strong> — Each execution consumes tokens; paid runs appear in your earnings.</li>
          </ol>
        </Card>

        {/* Starter Pack (démo claire pour testeurs) */}
        <Card title="Starter pack — try these now">
          <p className="text-sm text-black/70 mb-3">
            Quick demos to understand the platform. Open the catalog to run them with 1-click or via cURL/SDK.
          </p>
          <StarterPack />
          <div className="mt-4">
            <Link to="/catalog">
              <Button className="rounded-full px-5 py-2 text-sm bg-white text-black border border-black/15 hover:bg-black/5">
                Open Catalog
              </Button>
            </Link>
          </div>
        </Card>

        

        <br/>

        {/* Pricing (public vs owner price) */}
        <Card title="Pricing — tokens that make sense">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="text-sm text-black/70 space-y-2">
              <p>
                Prices are shown <b>per run</b> or <b>per second</b> for long jobs.
              </p>
              <ul className="list-disc pl-5">
                <li>Transparent meter on each run (tokens spent)</li>
                <li>Rate limits & quotas to keep costs predictable</li>
                <li>USD/EUR display via Settings</li>
              </ul>
            </div>
            <PriceLegend />
          </div>
        </Card>

        {/* Dev Experience & SDKs */}
        <Card title="Developer experience — from cURL to SDKs">
          <div className="text-sm text-black/70 space-y-2">
            <p>
              Start with cURL/Postman in <strong>10 minutes</strong>. Then switch to the SDKs: TypeScript & Python first, others generated from OpenAPI with CI smoke tests.
            </p>
            <ul className="list-disc pl-5">
              <li>v0 endpoints: tokens, search, manifest, run, reviews (eligibility-gated)</li>
              <li>Share/Use cards: copy cURL/JS snippets instantly</li>
              <li>MCP / OpenAI Actions integration for agents</li>
            </ul>
          </div>
        </Card>

        {/* Trust & Safety */}
        <Card title="Trust & safety">
          <ul className="list-disc pl-5 text-sm text-black/70 space-y-1">
            <li>Isolation per run, minimal logs, signed S3 URLs for files</li>
            <li>Rate limits, quotas, and kill-switches per API key</li>
            <li>Function reviews & verification levels (rolling out)</li>
          </ul>
        </Card>

        {/* Vision */}
        <Card title="Vision">
          <div className="space-y-3 text-sm text-black/70">
            <p>
              We believe <span className="font-semibold text-black">compute is a universal resource</span>.
              Functory is the missing layer that turns code into atomic, paid-per-use functions that anyone (or any agent) can call.
            </p>
            <p>
              A dev in Paris publishes an algorithm; an AI in New York calls it in seconds: with versioning, pricing clarity, and fair payouts.
            </p>
          </div>
        </Card>

        {/* Alpha Pledge */}
        <Card title="Public beta: Our pledge">
          <div className="text-sm text-black/70 space-y-2">
            <p>
              You’ll hit rough edges: tell us and we’ll fix fast. In return, you get credits, a lifetime discount, and a badge as a founding tester.
            </p>
            <ul className="list-disc pl-5">
              <li>Time-to-first-run &lt; 10 minutes</li>
              <li>Clear errors, actionable logs, stable v0 semantics</li>
              <li>Weekly changelog & breaking changes called out</li>
            </ul>
            <div className="mt-3 flex flex-wrap gap-2">
              <Kicker>Founding testers: lifetime discount</Kicker>
              <Kicker>Weekly changelog</Kicker>
            </div>
          </div>
        </Card>

        {/* Roadmap */}
        <Card id="roadmap" title="Roadmap">
          <AnimatedRoadmap />
        </Card>
      </div>
    </Page>
  );
}










