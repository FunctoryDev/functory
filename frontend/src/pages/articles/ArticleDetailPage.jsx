// src/pages/ArticleDetailPage.jsx
import React from "react";
import { useParams, Link } from "react-router-dom";
import { usePageProps } from "@/App";
import { SEO, makeCanonical } from "@/lib/seo";
import { fetchArticleBySlug } from "@/lib/articles";
import { motion, useScroll, useSpring } from "framer-motion";
import { 
  ArrowLeft, Calendar, Clock, User, 
  AlignLeft, Copy, ChevronUp 
} from "lucide-react";

// --- CONFIGURATION HIGHLIGHT.JS (VS CODE STYLE) ---
import hljs from 'highlight.js/lib/core';
import python from 'highlight.js/lib/languages/python';
import javascript from 'highlight.js/lib/languages/javascript';
import bash from 'highlight.js/lib/languages/bash';

// Style "Atom One Dark" (Le plus proche de VS Code Dark Modern)
import 'highlight.js/styles/atom-one-dark.css';

// On enregistre les langages pour être sûr que la détection fonctionne
hljs.registerLanguage('python', python);
hljs.registerLanguage('javascript', javascript);
hljs.registerLanguage('bash', bash);

/* --------------------------- Visual Atoms --------------------------- */

const GridPattern = () => {
  return (
    <div className="fixed inset-0 -z-10 h-full w-full overflow-hidden bg-white pointer-events-none">
       <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
       <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/50 to-white" />
       {/* Decorative Blobs */}
       <div className="absolute top-[-10%] right-[-10%] w-[40%] h-[40%] bg-sky-500/5 rounded-full blur-[120px] mix-blend-multiply" />
       <div className="absolute bottom-[20%] left-[-10%] w-[30%] h-[30%] bg-slate-200/40 rounded-full blur-[100px] mix-blend-multiply" />
    </div>
  );
};

/* --------------------------- Helpers --------------------------- */

function slugify(text) {
  return (text || "")
    .toString()
    .trim()
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "") 
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "section";
}

function textOnly(html) {
  if (!html) return "";
  return html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

/**
 * Enhanced HTML Processing
 */
function enhanceHtml(html, isHydrated) {
  if (!html) {
    return { html: "", toc: [], excerpt: "", wordCount: 0, readingMinutes: 0 };
  }

  // 🔹 SSR + 1er render client (avant hydratation) :
  // on utilise la version "string only" qui marche côté serveur ET côté client.
  if (!isHydrated || typeof document === "undefined") {
    const htmlNoH1 = (html || "").replace(/<h1[^>]*>[\s\S]*?<\/h1>/gi, "");
    let idx = 0;
    const toc = [];
    const htmlWithIds = htmlNoH1.replace(/<(h2|h3)>([^<]+)<\/\1>/gi, (_, tag, txt) => {
      const id = slugify(txt) || `sec-${++idx}`;
      toc.push({ id, text: txt, level: tag.toLowerCase() === "h2" ? 2 : 3 });
      return `<${tag} id="${id}">${txt}</${tag}>`;
    });

    const wc = textOnly(htmlWithIds).split(/\s+/).filter(Boolean).length;
    const readingMinutes = Math.max(1, Math.round(wc / 200));

    return { html: htmlWithIds, toc, excerpt: "", wordCount: wc, readingMinutes };
  }

  // 🔹 Une fois hydraté (client only) : on peut utiliser le DOM et enrichir à fond
  const container = document.createElement("div");
  container.innerHTML = html;

  // --- TOC Generation ---
  const toc = [];
  const headings = container.querySelectorAll("h2, h3");
  headings.forEach((h) => {
    if (!h.id) h.id = slugify(h.textContent || h.innerText || "");
    toc.push({
      id: h.id,
      text: h.textContent || h.innerText || "",
      level: h.tagName.toLowerCase() === "h2" ? 2 : 3,
    });
  });

  // --- Styling Content ---

  // 1. Layout & Typography
  container.querySelectorAll("section").forEach((s) => s.classList.add("mt-12"));
  container.querySelectorAll("p").forEach((p) =>
    p.classList.add("my-6", "leading-relaxed", "text-slate-700", "text-lg")
  );

  // 2. Lists
  container.querySelectorAll("ul").forEach((ul) =>
    ul.classList.add(
      "list-disc",
      "pl-6",
      "my-6",
      "space-y-2",
      "text-slate-700",
      "marker:text-sky-500"
    )
  );
  container.querySelectorAll("ol").forEach((ol) =>
    ol.classList.add(
      "list-decimal",
      "pl-6",
      "my-6",
      "space-y-2",
      "text-slate-700",
      "marker:font-bold",
      "marker:text-slate-900"
    )
  );

  // 3. Blockquotes
  container.querySelectorAll("blockquote").forEach((bq) => {
    bq.classList.add(
      "relative",
      "my-8",
      "p-8",
      "rounded-[1.5rem]",
      "bg-sky-50/50",
      "border",
      "border-sky-100",
      "text-xl",
      "font-medium",
      "italic",
      "text-slate-800",
      "shadow-sm",
      "backdrop-blur-sm"
    );
  });

  // 4. Code Blocks (Mac Window Style & Python Force)
  container.querySelectorAll("pre").forEach((pre) => {
    const wrapper = document.createElement("div");
    wrapper.className =
      "not-prose group my-8 rounded-xl bg-[#282c34] shadow-2xl shadow-slate-300/50 overflow-hidden border border-slate-800";

    const header = document.createElement("div");
    header.className =
      "flex items-center justify-between px-4 py-3 bg-[#21252b] border-b border-white/5 select-none";
    header.innerHTML = `
      <div class="flex items-center gap-2">
          <div class="w-3 h-3 rounded-full bg-[#ff5f56] shadow-sm"></div>
          <div class="w-3 h-3 rounded-full bg-[#ffbd2e] shadow-sm"></div>
          <div class="w-3 h-3 rounded-full bg-[#27c93f] shadow-sm"></div>
      </div>
      <div class="text-[10px] font-mono font-bold text-slate-500 uppercase tracking-widest opacity-50">Python</div>
    `;
    wrapper.appendChild(header);

    pre.classList.add(
      "p-5",
      "overflow-x-auto",
      "text-[15px]",
      "font-mono",
      "leading-relaxed",
      "bg-transparent",
      "m-0"
    );

    const code = pre.querySelector("code");
    if (code) {
      code.classList.add("language-python", "hljs");
      code.style.background = "transparent";
      code.style.padding = "0";
    }

    pre.parentNode.insertBefore(wrapper, pre);
    wrapper.appendChild(pre);
  });

  // Inline code (Non-block)
  container.querySelectorAll(":not(pre) > code").forEach((code) => {
    code.classList.add(
      "px-1.5",
      "py-0.5",
      "rounded-md",
      "bg-slate-100",
      "text-pink-600",
      "font-mono",
      "text-sm",
      "font-semibold",
      "border",
      "border-slate-200"
    );
  });

  // 5. Images
  container.querySelectorAll("img").forEach((img) => {
    img.classList.add(
      "rounded-[1.5rem]",
      "shadow-xl",
      "my-8",
      "border",
      "border-slate-100",
      "w-full",
      "object-cover"
    );
  });

  // Remove internal H1
  container.querySelectorAll("h1").forEach((h1) => h1.remove());

  // 6. Headings
  container.querySelectorAll("h2").forEach((h2) => {
    h2.classList.add(
      "group",
      "relative",
      "mt-16",
      "mb-6",
      "text-3xl",
      "font-bold",
      "tracking-tighter",
      "text-slate-900",
      "scroll-mt-32"
    );
    injectAnchor(h2, "h2");
  });

  container.querySelectorAll("h3").forEach((h3) => {
    h3.classList.add(
      "group",
      "relative",
      "mt-10",
      "mb-4",
      "text-xl",
      "font-bold",
      "tracking-tight",
      "text-slate-800",
      "scroll-mt-32"
    );
    injectAnchor(h3, "h3");
  });

  // 7. Aside / "Did You Know"
  container.querySelectorAll("section aside, aside").forEach((aside) => {
    const txt = (aside.textContent || "").toLowerCase();
    const isFact =
      aside.classList.contains("fact-box") ||
      txt.includes("did you know") ||
      txt.includes("saviez");
    if (!isFact) return;
    if (aside.dataset.enhanced === "fact") return;
    aside.dataset.enhanced = "fact";

    aside.className =
      "my-10 p-6 rounded-[1.5rem] bg-white border border-slate-200 shadow-xl shadow-slate-200/50 flex flex-col sm:flex-row gap-6 relative overflow-hidden group hover:border-sky-200 transition-colors duration-300";

    const original = aside.innerHTML;
    aside.innerHTML = "";

    const left = document.createElement("div");
    left.className = "flex-shrink-0";
    left.innerHTML = `
      <div class="w-12 h-12 rounded-2xl bg-sky-100 flex items-center justify-center text-sky-600 group-hover:scale-110 transition-transform duration-300">
        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>
      </div>
    `;

    const right = document.createElement("div");
    right.className = "flex-1";
    right.innerHTML = `
      <h4 class="text-sm font-bold uppercase tracking-widest text-slate-400 mb-2">Insight</h4>
      <div class="text-slate-700 leading-relaxed">${original.replace(
        /did you know\??[:]?/gi,
        ""
      ).trim()}</div>
    `;
    right.querySelectorAll("strong").forEach((s) =>
      s.classList.add("text-slate-900", "font-bold")
    );

    aside.appendChild(left);
    aside.appendChild(right);

    const decor = document.createElement("div");
    decor.className =
      "absolute -right-6 -bottom-6 w-24 h-24 bg-sky-50 rounded-full blur-2xl -z-10";
    aside.appendChild(decor);
  });

  // Excerpt & Metrics
  let excerpt = "";
  const firstP = container.querySelector("p");
  if (firstP) {
    excerpt = (firstP.textContent || "").replace(/\s+/g, " ").trim();
    if (excerpt.length > 240) excerpt = excerpt.slice(0, 237) + "…";
  }

  const wc = textOnly(container.innerHTML).split(/\s+/).filter(Boolean).length;
  const readingMinutes = Math.max(1, Math.round(wc / 200));

  return { html: container.innerHTML, toc, excerpt, wordCount: wc, readingMinutes };
}

function injectAnchor(el, tagType) {
    if (el.querySelector(".anchor-link")) return;
    
    const text = el.innerHTML;
    el.innerHTML = "";
    
    const a = document.createElement("a");
    a.href = `#${el.id}`;
    a.setAttribute("data-copy-anchor", el.id);
    const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-slate-300 hover:text-sky-500 transition-colors">
        <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path>
        <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path>
    </svg>`;
    
    a.innerHTML = `<span class="sr-only">Copy link</span>${svg}`;
    a.className = "anchor-link absolute -left-8 top-1/2 -translate-y-1/2 opacity-0 group-hover:opacity-100 transition-opacity p-1";
    
    el.appendChild(a);
    el.insertAdjacentHTML('beforeend', text);
}


/* --------------------------- Page Component --------------------------- */

export default function ArticleDetailPage() {
  const { slug } = useParams();
  const pageProps = usePageProps();
  
  // Data Logic
  const ssrArticle =
    pageProps?.articlePage &&
    pageProps.articlePage.slug === slug &&
    !pageProps.articlePage.notFound
      ? pageProps.articlePage.article
      : null;

  const [state, setState] = React.useState({
    loading: !ssrArticle,
    article: ssrArticle,
  });

  React.useEffect(() => {
    if (!slug || (ssrArticle && ssrArticle.slug === slug)) return;
    (async () => {
      try {
        const a = await fetchArticleBySlug(slug);
        setState({ loading: false, article: a });
      } catch {
        setState({ loading: false, article: null });
      }
    })();
  }, [slug, ssrArticle]);

  const [isHydrated, setIsHydrated] = React.useState(false);
  React.useEffect(() => {
    setIsHydrated(true);
  }, []);

  // Enhanced HTML Memo
  const a = state.article;
  const htmlSrc = a?.html ?? "";
  const enhanced = React.useMemo(
   () => enhanceHtml(htmlSrc, isHydrated),
   [htmlSrc, isHydrated]
 );

  // --- EFFECT: TRIGGER HIGHLIGHT.JS ---
  const contentRef = React.useRef(null);
  React.useEffect(() => {
      if (contentRef.current) {
          // Select all code blocks. hljs.highlightElement will check the class
          // We already added 'language-python' in enhanceHtml so it WILL find it.
          contentRef.current.querySelectorAll('pre code').forEach((block) => {
              // Reset incase of re-render
              block.removeAttribute('data-highlighted'); 
              hljs.highlightElement(block);
          });
      }
  }, [enhanced.html]);

  // Scroll Spy Logic
  const [activeId, setActiveId] = React.useState(enhanced.toc?.[0]?.id || null);
  
  // Smooth Progress Bar
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, {
    stiffness: 100,
    damping: 30,
    restDelta: 0.001
  });

  React.useEffect(() => {
    if (!contentRef.current || enhanced.toc.length === 0 || typeof IntersectionObserver === "undefined") return;
    const headings = Array.from(contentRef.current.querySelectorAll("h2[id], h3[id]"));
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (visible[0]?.target?.id) setActiveId(visible[0].target.id);
      },
      { rootMargin: "0px 0px -60% 0px", threshold: [0.1, 1] }
    );
    headings.forEach((h) => observer.observe(h));
    return () => observer.disconnect();
  }, [enhanced.html]);

  // Anchor Click Logic
  React.useEffect(() => {
    const handler = async (e) => {
      const a = e.target.closest("a[data-copy-anchor]");
      if (!a) return;
      e.preventDefault();
      const id = a.getAttribute("data-copy-anchor");
      const url = `${location.origin}${location.pathname}#${id}`;
      try {
        await navigator.clipboard.writeText(url);
      } catch {}
      scrollToId(id);
    };
    document.addEventListener("click", handler);
    return () => document.removeEventListener("click", handler);
  }, []);

  const scrollToId = (id) => {
    const el = document.getElementById(id);
    if (!el) return;
    const y = el.getBoundingClientRect().top + window.scrollY - 100; // Offset for header
    window.scrollTo({ top: y, behavior: "smooth" });
    try { history.pushState(null, "", `#${id}`); } catch {}
  };

  /* ---------------- Loading State ---------------- */
  if (state.loading) {
    return (
      <div className="w-full min-h-screen bg-white selection:bg-sky-500 selection:text-white overflow-x-hidden relative">
        <GridPattern />
        <div className="max-w-4xl mx-auto pt-32 px-6 space-y-12 relative z-10">
          <div className="space-y-6 animate-pulse">
            <div className="h-4 w-32 bg-slate-200 rounded-full" />
            <div className="h-16 w-3/4 bg-slate-200 rounded-3xl" />
            <div className="flex gap-4">
               <div className="h-10 w-32 bg-slate-200 rounded-full" />
               <div className="h-10 w-32 bg-slate-200 rounded-full" />
            </div>
          </div>
          <div className="grid lg:grid-cols-12 gap-10">
             <div className="lg:col-span-8 space-y-4 animate-pulse">
                <div className="h-4 w-full bg-slate-100 rounded" />
                <div className="h-4 w-5/6 bg-slate-100 rounded" />
                <div className="h-4 w-full bg-slate-100 rounded" />
                <div className="h-64 w-full bg-slate-50 rounded-2xl mt-8" />
             </div>
          </div>
        </div>
      </div>
    );
  }

  /* ---------------- Not Found ---------------- */
  if (!a) {
    return (
      <div className="w-full min-h-screen bg-white selection:bg-sky-500 selection:text-white overflow-x-hidden relative">
        <GridPattern />
        <div className="min-h-screen flex flex-col items-center justify-center text-center px-4 relative z-10">
          <h1 className="text-4xl font-bold tracking-tighter text-black mb-4">404</h1>
          <p className="text-slate-500 mb-8">This article seems to have vanished.</p>
          <Link to="/b/ideas" className="px-6 py-3 bg-black text-white rounded-full font-bold hover:bg-slate-800 transition">
            Back to Articles
          </Link>
        </div>
      </div>
    );
  }

  /* ---------------- Main Content ---------------- */
  const w = typeof window !== "undefined" ? window : null;
  const canonical = makeCanonical(w ? w.location.origin : "https://functory.dev", `/b/ideas/${a.slug}`, "");
  const published = a.published_at && new Date(a.published_at).toLocaleDateString("en-US", { year: 'numeric', month: 'long', day: 'numeric' });
  
  // JSON-LD
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Article",
    headline: a.title,
    datePublished: a.published_at,
    author: a.author ? { "@type": "Person", name: a.author } : undefined,
    description: a.meta_description || enhanced.excerpt || undefined,
    wordCount: enhanced.wordCount || undefined,
    timeRequired: enhanced.readingMinutes ? `PT${enhanced.readingMinutes}M` : undefined,
    keywords: Array.isArray(a.tags) && a.tags.length ? a.tags.join(", ") : undefined,
    mainEntityOfPage: canonical,
  };

  // --- LOGIC: DYNAMIC SIZING & WIDTH BASED ON TITLE LENGTH ---
  const titleLength = a.title ? a.title.length : 0;
  
  // Default (Short)
  let titleSizeClass = "text-5xl md:text-7xl lg:text-8xl"; 
  let containerMaxWidth = "max-w-5xl";

  if (titleLength > 80) {
    // Very long title -> Smallest font, Narrower container
    titleSizeClass = "text-3xl md:text-5xl lg:text-6xl";
    containerMaxWidth = "max-w-3xl"; 
  } else if (titleLength > 50) {
    // Medium long title -> Medium font, Medium container
    titleSizeClass = "text-4xl md:text-6xl lg:text-7xl";
    containerMaxWidth = "max-w-4xl";
  }

  return (
    <div className="w-full min-h-screen bg-white selection:bg-sky-500 selection:text-white overflow-x-hidden relative">
      <SEO
        title={a.title}
        description={a.meta_description || enhanced.excerpt}
        canonical={canonical}
        jsonLd={[jsonLd]}
      />
      
      {/* Background */}
      <GridPattern />

      {/* Progress Bar (Fixed Top) */}
      <motion.div 
        className="fixed top-0 left-0 right-0 h-1.5 bg-gradient-to-r from-sky-400 to-blue-600 origin-left z-50"
        style={{ scaleX }}
      />

      <div className="w-full relative">
        {/* ---- HERO SECTION (Dynamic Width) ---- */}
        <section className={`pt-32 pb-16 md:pt-48 md:pb-24 px-4 sm:px-6 ${containerMaxWidth} mx-auto text-center relative z-10`}>
             
             {/* Nav Back */}
             <div className="absolute top-8 left-6 md:top-12 md:left-0">
                <Link to="/b/ideas" className="group flex items-center gap-2 text-sm font-bold text-slate-400 hover:text-black transition-colors">
                    <div className="p-2 rounded-full bg-white border border-slate-200 shadow-sm group-hover:shadow-md transition-all">
                        <ArrowLeft size={16} />
                    </div>
                    <span>All Articles</span>
                </Link>
             </div>

             {/* Meta Pills */}
             <motion.div 
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6 }}
                className="flex flex-wrap items-center justify-center gap-3 mb-8"
             >
                {published && (
                    <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-slate-200 text-xs font-mono text-slate-500 shadow-sm">
                        <Calendar size={12} /> {published}
                    </div>
                )}
                <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-slate-200 text-xs font-mono text-slate-500 shadow-sm">
                    <Clock size={12} /> {enhanced.readingMinutes} min read
                </div>
                {a.author && (
                     <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-slate-200 text-xs font-mono text-slate-500 shadow-sm">
                        <User size={12} /> {a.author}
                    </div>
                )}
             </motion.div>

             {/* Main Title (Dynamic Size) */}
             <motion.h1 
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ duration: 0.6, delay: 0.1 }}
                className={`${titleSizeClass} font-bold tracking-tighter text-black mb-10 text-balance leading-[1.1]`}
             >
                {a.title}
             </motion.h1>

             {/* Tags */}
             {(a.tags?.length || 0) > 0 && (
                <motion.div 
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ delay: 0.3 }}
                    className="flex flex-wrap justify-center gap-2"
                >
                  {a.tags.map((tag) => (
                    <span
                      key={tag}
                      className="px-3 py-1.5 rounded-lg border border-slate-100 bg-slate-50/50 text-xs font-bold uppercase tracking-wider text-slate-600 hover:bg-slate-100 transition-colors cursor-default"
                    >
                      #{tag}
                    </span>
                  ))}
                </motion.div>
              )}
        </section>

        {/* ---- CONTENT GRID ---- */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 pb-32">
            <div className="grid lg:grid-cols-12 gap-12">
                
                {/* Main Content */}
                <motion.div 
                    initial={{ opacity: 0, y: 30 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.8, delay: 0.2 }}
                    className="lg:col-span-8 lg:col-start-2 xl:col-span-7 xl:col-start-2 order-2 lg:order-1"
                >
                    {/* The ref allows us to select code blocks inside */}
                    <div ref={contentRef} className="prose prose-lg prose-slate max-w-none prose-headings:font-bold prose-headings:text-black">
                         {/* HTML content is safe/purified before this point */}
                        <div dangerouslySetInnerHTML={{ __html: enhanced.html }} />
                    </div>
                    
                    {/* Footer / Share / Up */}
                    <div className="mt-20 pt-10 border-t border-slate-200 flex justify-between items-center">
                        <p className="text-slate-400 text-sm font-medium">Thanks for reading.</p>
                        <button 
                            onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
                            className="flex items-center gap-2 text-sm font-bold text-black hover:text-sky-600 transition"
                        >
                            Back to Top <ChevronUp size={16} />
                        </button>
                    </div>
                </motion.div>

                {/* Sidebar (TOC) - Sticky */}
                <aside className="hidden lg:block lg:col-span-3 xl:col-span-3 lg:col-start-10 order-1 lg:order-2">
                    {enhanced.toc.length > 0 && (
                         <div className="sticky top-32">
                            <motion.div 
                                initial={{ opacity: 0, x: 20 }}
                                animate={{ opacity: 1, x: 0 }}
                                transition={{ delay: 0.5 }}
                                className="rounded-2xl border border-slate-200 bg-white/70 backdrop-blur-xl p-6 shadow-xl shadow-slate-200/50"
                            >
                                <div className="flex items-center gap-2 mb-6 text-xs font-bold uppercase tracking-widest text-slate-400">
                                    <AlignLeft size={14} className="text-black" /> 
                                    Table of Contents
                                </div>
                                <ul className="space-y-1 relative">
                                    {/* Active Indicator Line */}
                                    <div className="absolute left-0 top-0 bottom-0 w-px bg-slate-200" />
                                    
                                    {enhanced.toc.map((t) => {
                                        const isActive = activeId === t.id;
                                        return (
                                            <li key={t.id} className={`relative pl-4 ${t.level === 3 ? "ml-4" : ""}`}>
                                                {isActive && (
                                                    <motion.div 
                                                        layoutId="toc-indicator"
                                                        className="absolute left-0 top-1.5 bottom-1.5 w-0.5 bg-black"
                                                    />
                                                )}
                                                <button
                                                    onClick={() => scrollToId(t.id)}
                                                    className={`text-sm text-left transition-all duration-300 py-1 leading-snug ${
                                                        isActive 
                                                        ? "text-black font-bold translate-x-1" 
                                                        : "text-slate-500 hover:text-slate-800 hover:translate-x-1"
                                                    }`}
                                                >
                                                    {t.text}
                                                </button>
                                            </li>
                                        );
                                    })}
                                </ul>
                            </motion.div>

                             {/* Quick Actions */}
                             <div className="mt-6 flex justify-end gap-2">
                                <button 
                                    onClick={() => {
                                        navigator.clipboard.writeText(window.location.href);
                                    }}
                                    className="p-2 rounded-full bg-white border border-slate-200 text-slate-500 hover:text-black hover:border-black transition-all shadow-sm tooltip"
                                    title="Copy Page URL"
                                >
                                    <Copy size={16} />
                                </button>
                             </div>
                         </div>
                    )}
                </aside>
            </div>
        </div>
      </div>
    </div>
  );
}