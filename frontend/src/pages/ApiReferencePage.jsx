// src/pages/ApiReferencePage.jsx
import React, { useState, useEffect, useMemo, useRef } from "react";
import { Link } from "react-router-dom";
import { Page, cls } from "@/App";
import "@css/landing.css";

// Syntax Highlighting
import hljs from "highlight.js/lib/core";
import json from "highlight.js/lib/languages/json";
import bash from "highlight.js/lib/languages/bash";
import python from "highlight.js/lib/languages/python";
import "highlight.js/styles/atom-one-dark.css";

hljs.registerLanguage("json", json);
hljs.registerLanguage("bash", bash);
hljs.registerLanguage("python", python);

// Framer Motion
import { motion, useScroll, useTransform, useInView, AnimatePresence } from "framer-motion";

// Icons
import {
  Terminal, FileCode, CheckCircle2, Play,
  ArrowRight, Cpu, Layers, Box,
  Copy, Check, Info, Code2, Zap, Globe,
  ChevronRight, ChevronDown, Rocket, FileText,
  Search, Lock, Unlock, ExternalLink, Hash,
  Send, FileJson, List, Filter, X, Book,
  AlertCircle, ArrowUpRight, RefreshCw
} from "lucide-react";

/* -------------------- Animation Constants -------------------- */
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];
const isFirefox = typeof navigator !== "undefined" && navigator.userAgent.toLowerCase().includes("firefox");

/* -------------------- Visual Components -------------------- */

const GridPattern = () => {
  const { scrollYProgress } = useScroll();
  const opacity = useTransform(scrollYProgress, [0, 0.3], [1, 0]);

  return (
    <motion.div style={{ opacity }} className="absolute inset-0 -z-10 h-full w-full overflow-hidden">
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(0,0,0,0.03),transparent)]" />
      <div
        className="absolute h-full w-full"
        style={{
          backgroundImage: `
            linear-gradient(to right, rgba(0,0,0,0.04) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(0,0,0,0.04) 1px, transparent 1px)
          `,
          backgroundSize: "40px 40px",
          maskImage: "radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)"
        }}
      />
      <motion.div
        animate={{ y: [0, -30, 0], opacity: [0.3, 0.5, 0.3], scale: [1, 1.1, 1] }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-[5%] left-[5%] w-[200px] h-[200px] md:w-[400px] md:h-[400px] md:left-[15%] md:top-[10%] rounded-full bg-gradient-to-br from-black/[0.03] to-transparent blur-3xl"
      />
    </motion.div>
  );
};

/* -------------------- HTTP Method Badge -------------------- */
const methodColors = {
  GET: "bg-emerald-500 text-white",
  POST: "bg-blue-500 text-white",
  PUT: "bg-amber-500 text-white",
  PATCH: "bg-orange-500 text-white",
  DELETE: "bg-rose-500 text-white",
  OPTIONS: "bg-purple-500 text-white",
  HEAD: "bg-neutral-500 text-white",
};

function MethodBadge({ method }) {
  return (
    <span className={cls(
      "px-2.5 py-1 rounded-md text-[11px] font-bold uppercase tracking-wide",
      methodColors[method] || "bg-neutral-500 text-white"
    )}>
      {method}
    </span>
  );
}

/* -------------------- Code Block -------------------- */
function CodeBlock({ code, label = "CODE", language = "json" }) {
  const [copied, setCopied] = useState(false);
  const [highlighted, setHighlighted] = useState("");

  useEffect(() => {
    if (code) {
      try {
        const result = hljs.highlight(code, { language });
        setHighlighted(result.value);
      } catch {
        setHighlighted(code);
      }
    }
  }, [code, language]);

  const doCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = code;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy"); } catch {}
      document.body.removeChild(ta);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="group relative overflow-hidden rounded-xl border border-neutral-800 bg-[#282c34] shadow-lg">
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-neutral-700/50 bg-[#21252b]">
        <div className="flex items-center gap-3">
          <div className="flex gap-1.5">
            <div className="w-2.5 h-2.5 rounded-full bg-[#ff5f56]" />
            <div className="w-2.5 h-2.5 rounded-full bg-[#ffbd2e]" />
            <div className="w-2.5 h-2.5 rounded-full bg-[#27ca40]" />
          </div>
          <span className="text-[10px] font-mono font-semibold text-neutral-400 uppercase tracking-wider">{label}</span>
        </div>
        <button
          onClick={doCopy}
          className="flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-md text-neutral-400 hover:bg-white/10 hover:text-white transition-all"
        >
          {copied ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
          {copied ? "Copied!" : "Copy"}
        </button>
      </div>
      <pre className="overflow-x-auto p-4 text-[12px] leading-relaxed max-h-[400px]">
        <code className="font-mono hljs" dangerouslySetInnerHTML={{ __html: highlighted }} />
      </pre>
    </div>
  );
}

/* -------------------- Parameter Table -------------------- */
function ParameterTable({ parameters }) {
  if (!parameters || parameters.length === 0) return null;

  return (
    <div className="overflow-hidden rounded-xl border border-neutral-200 bg-white">
      <table className="w-full text-sm">
        <thead className="bg-neutral-50 border-b border-neutral-200">
          <tr>
            <th className="px-4 py-3 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">Name</th>
            <th className="px-4 py-3 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">Type</th>
            <th className="px-4 py-3 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">In</th>
            <th className="px-4 py-3 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">Required</th>
            <th className="px-4 py-3 text-left text-xs font-semibold text-neutral-500 uppercase tracking-wider">Description</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-neutral-100">
          {parameters.map((param, i) => (
            <tr key={i} className="hover:bg-neutral-50/50 transition-colors">
              <td className="px-4 py-3 font-mono text-sm font-semibold text-neutral-900">{param.name}</td>
              <td className="px-4 py-3">
                <span className="px-2 py-0.5 bg-purple-50 text-purple-600 rounded text-xs font-mono">
                  {param.schema?.type || "any"}
                </span>
              </td>
              <td className="px-4 py-3">
                <span className="px-2 py-0.5 bg-neutral-100 text-neutral-600 rounded text-xs">
                  {param.in}
                </span>
              </td>
              <td className="px-4 py-3">
                {param.required ? (
                  <span className="text-rose-500 font-semibold text-xs">Required</span>
                ) : (
                  <span className="text-neutral-400 text-xs">Optional</span>
                )}
              </td>
              <td className="px-4 py-3 text-neutral-600 text-sm">{param.description || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* -------------------- Request Body -------------------- */
function RequestBody({ requestBody }) {
  if (!requestBody) return null;

  const content = requestBody.content?.["application/json"];
  if (!content) return null;

  const schema = content.schema;
  const example = content.example || schema?.example;

  return (
    <div className="space-y-3">
      <h4 className="text-sm font-semibold text-neutral-700 flex items-center gap-2">
        <Send size={14} className="text-neutral-400" />
        Request Body
        {requestBody.required && <span className="text-rose-500 text-xs">(Required)</span>}
      </h4>
      {requestBody.description && (
        <p className="text-sm text-neutral-500">{requestBody.description}</p>
      )}
      {example && (
        <CodeBlock
          code={JSON.stringify(example, null, 2)}
          label="Example"
          language="json"
        />
      )}
      {schema?.properties && !example && (
        <CodeBlock
          code={JSON.stringify(schema.properties, null, 2)}
          label="Schema"
          language="json"
        />
      )}
    </div>
  );
}

/* -------------------- Response Section -------------------- */
function ResponseSection({ responses }) {
  if (!responses) return null;

  const [activeCode, setActiveCode] = useState(Object.keys(responses)[0]);

  return (
    <div className="space-y-3">
      <h4 className="text-sm font-semibold text-neutral-700 flex items-center gap-2">
        <FileJson size={14} className="text-neutral-400" />
        Responses
      </h4>
      <div className="flex flex-wrap gap-2 mb-3">
        {Object.keys(responses).map((code) => (
          <button
            key={code}
            onClick={() => setActiveCode(code)}
            className={cls(
              "px-3 py-1.5 rounded-lg text-xs font-semibold transition-all",
              activeCode === code
                ? code.startsWith("2") ? "bg-emerald-500 text-white" :
                  code.startsWith("4") ? "bg-amber-500 text-white" :
                  code.startsWith("5") ? "bg-rose-500 text-white" : "bg-neutral-900 text-white"
                : "bg-neutral-100 text-neutral-600 hover:bg-neutral-200"
            )}
          >
            {code}
          </button>
        ))}
      </div>
      {responses[activeCode] && (
        <div className="p-4 rounded-xl bg-neutral-50 border border-neutral-200">
          <p className="text-sm text-neutral-600 mb-3">{responses[activeCode].description || "No description"}</p>
          {responses[activeCode].content?.["application/json"]?.schema && (
            <CodeBlock
              code={JSON.stringify(responses[activeCode].content["application/json"].schema, null, 2)}
              label={`Response ${activeCode}`}
              language="json"
            />
          )}
        </div>
      )}
    </div>
  );
}

/* -------------------- Endpoint Card -------------------- */
function EndpointCard({ method, path, operation, isOpen, onToggle }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-5%" });

  const curlExample = useMemo(() => {
    let curl = `curl -X ${method} "${path}"`;
    if (operation.security?.length) {
      curl += ` \\\n  -H "Authorization: Bearer YOUR_TOKEN"`;
    }
    if (operation.requestBody) {
      curl += ` \\\n  -H "Content-Type: application/json"`;
      curl += ` \\\n  -d '{ ... }'`;
    }
    return curl;
  }, [method, path, operation]);

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, ease: EASE_OUT_EXPO }}
      className={cls(
        "rounded-2xl border bg-white overflow-hidden transition-all duration-300",
        isOpen ? "border-neutral-300 shadow-lg" : "border-neutral-200 hover:border-neutral-300 hover:shadow-md"
      )}
    >
      {/* Header */}
      <button
        onClick={onToggle}
        className="w-full px-5 py-4 flex items-center gap-4 text-left hover:bg-neutral-50/50 transition-colors"
      >
        <MethodBadge method={method} />
        <code className="font-mono text-sm font-semibold text-neutral-900 flex-1 truncate">{path}</code>
        {operation.security?.length > 0 && (
          <Lock size={14} className="text-amber-500 shrink-0" />
        )}
        <motion.div
          animate={{ rotate: isOpen ? 180 : 0 }}
          transition={{ duration: 0.2 }}
        >
          <ChevronDown size={18} className="text-neutral-400" />
        </motion.div>
      </button>

      {/* Summary */}
      {operation.summary && (
        <div className="px-5 pb-3 -mt-1">
          <p className="text-sm text-neutral-500">{operation.summary}</p>
        </div>
      )}

      {/* Expanded Content */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3, ease: EASE_OUT_EXPO }}
            className="overflow-hidden"
          >
            <div className="px-5 pb-5 space-y-6 border-t border-neutral-100 pt-5">
              {/* Description */}
              {operation.description && (
                <div className="p-4 rounded-xl bg-blue-50 border border-blue-100">
                  <p className="text-sm text-blue-800">{operation.description}</p>
                </div>
              )}

              {/* Tags */}
              {operation.tags?.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {operation.tags.map((tag) => (
                    <span key={tag} className="px-2.5 py-1 bg-neutral-100 rounded-full text-xs font-medium text-neutral-600">
                      {tag}
                    </span>
                  ))}
                </div>
              )}

              {/* cURL Example */}
              <div className="space-y-2">
                <h4 className="text-sm font-semibold text-neutral-700 flex items-center gap-2">
                  <Terminal size={14} className="text-neutral-400" />
                  cURL Example
                </h4>
                <CodeBlock code={curlExample} label="bash" language="bash" />
              </div>

              {/* Parameters */}
              {operation.parameters?.length > 0 && (
                <div className="space-y-3">
                  <h4 className="text-sm font-semibold text-neutral-700 flex items-center gap-2">
                    <List size={14} className="text-neutral-400" />
                    Parameters
                  </h4>
                  <ParameterTable parameters={operation.parameters} />
                </div>
              )}

              {/* Request Body */}
              <RequestBody requestBody={operation.requestBody} />

              {/* Responses */}
              <ResponseSection responses={operation.responses} />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

/* -------------------- Tag Group -------------------- */
function TagGroup({ tag, endpoints, openEndpoints, toggleEndpoint }) {
  const [isCollapsed, setIsCollapsed] = useState(false);

  return (
    <div className="space-y-4">
      <button
        onClick={() => setIsCollapsed(!isCollapsed)}
        className="flex items-center gap-3 group"
      >
        <motion.div
          animate={{ rotate: isCollapsed ? -90 : 0 }}
          transition={{ duration: 0.2 }}
        >
          <ChevronDown size={18} className="text-neutral-400" />
        </motion.div>
        <h3 className="text-xl font-bold text-neutral-900 capitalize group-hover:text-neutral-600 transition-colors">
          {tag}
        </h3>
        <span className="px-2 py-0.5 bg-neutral-100 rounded-full text-xs font-medium text-neutral-500">
          {endpoints.length}
        </span>
      </button>

      <AnimatePresence>
        {!isCollapsed && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3 }}
            className="space-y-3 pl-7"
          >
            {endpoints.map(({ method, path, operation }) => {
              const key = `${method}-${path}`;
              return (
                <EndpointCard
                  key={key}
                  method={method}
                  path={path}
                  operation={operation}
                  isOpen={openEndpoints.has(key)}
                  onToggle={() => toggleEndpoint(key)}
                />
              );
            })}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/* -------------------- Main Page Component -------------------- */
export default function ApiReferencePage() {
  const [spec, setSpec] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [selectedTags, setSelectedTags] = useState(new Set());
  const [openEndpoints, setOpenEndpoints] = useState(new Set());

  // Fetch OpenAPI spec
  useEffect(() => {
    const fetchSpec = async () => {
      try {
        const API_BASE = import.meta.env.VITE_API_BASE || "";
        const response = await fetch(`${API_BASE}/openapi.json`);
        if (!response.ok) throw new Error("Failed to fetch API spec");
        const data = await response.json();
        setSpec(data);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    };
    fetchSpec();
  }, []);

  // Parse endpoints grouped by tags
  const groupedEndpoints = useMemo(() => {
    if (!spec?.paths) return {};

    const groups = {};
    const searchLower = search.toLowerCase();

    Object.entries(spec.paths).forEach(([path, methods]) => {
      Object.entries(methods).forEach(([method, operation]) => {
        if (typeof operation !== "object") return;

        // Filter by search
        if (search) {
          const matchesSearch =
            path.toLowerCase().includes(searchLower) ||
            (operation.summary || "").toLowerCase().includes(searchLower) ||
            (operation.description || "").toLowerCase().includes(searchLower) ||
            (operation.tags || []).some(t => t.toLowerCase().includes(searchLower));

          if (!matchesSearch) return;
        }

        // Filter by selected tags
        if (selectedTags.size > 0) {
          const hasTags = (operation.tags || []).some(t => selectedTags.has(t));
          if (!hasTags) return;
        }

        const tags = operation.tags?.length ? operation.tags : ["Other"];
        tags.forEach((tag) => {
          if (!groups[tag]) groups[tag] = [];
          groups[tag].push({ method: method.toUpperCase(), path, operation });
        });
      });
    });

    // Sort tags alphabetically, but put "Other" at the end
    return Object.fromEntries(
      Object.entries(groups).sort(([a], [b]) => {
        if (a === "Other") return 1;
        if (b === "Other") return -1;
        return a.localeCompare(b);
      })
    );
  }, [spec, search, selectedTags]);

  // Get all unique tags
  const allTags = useMemo(() => {
    if (!spec?.paths) return [];
    const tags = new Set();
    Object.values(spec.paths).forEach((methods) => {
      Object.values(methods).forEach((operation) => {
        if (typeof operation === "object" && operation.tags) {
          operation.tags.forEach((t) => tags.add(t));
        }
      });
    });
    return Array.from(tags).sort();
  }, [spec]);

  const toggleEndpoint = (key) => {
    setOpenEndpoints((prev) => {
      const next = new Set(prev);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  };

  const toggleTag = (tag) => {
    setSelectedTags((prev) => {
      const next = new Set(prev);
      if (next.has(tag)) {
        next.delete(tag);
      } else {
        next.add(tag);
      }
      return next;
    });
  };

  const totalEndpoints = Object.values(groupedEndpoints).reduce((acc, arr) => acc + arr.length, 0);

  return (
    <Page hideHeader fullBleed>
      <div className="relative w-full min-h-screen bg-white selection:bg-black selection:text-white overflow-x-hidden">
        <GridPattern />

        {/* ==================== HERO ==================== */}
        <section className="relative min-h-[50vh] flex items-center pt-20 pb-12 md:pt-24 md:pb-16 overflow-hidden">
          <div className="max-w-7xl mx-auto px-5 sm:px-6 relative z-10 w-full">

            {/* Badge */}
            <motion.div
              initial={{ opacity: 0, y: -20, scale: 0.9 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={{ duration: 0.6, delay: 0.1, ease: EASE_OUT_EXPO }}
              className="mb-8"
            >
              <div className="inline-flex items-center gap-2 rounded-full border border-neutral-200 bg-white/80 px-4 py-2 text-xs font-medium text-neutral-600 backdrop-blur-xl shadow-sm">
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-500 opacity-40"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-blue-500"></span>
                </span>
                <span className="tracking-wide">API Documentation</span>
              </div>
            </motion.div>

            {/* Title */}
            <div className="max-w-4xl">
              <motion.h1
                initial={{ opacity: 0, y: 50, ...(isFirefox ? {} : { filter: "blur(20px)" }) }}
                animate={{ opacity: 1, y: 0, ...(isFirefox ? {} : { filter: "blur(0px)" }) }}
                transition={{ duration: 1, ease: EASE_OUT_EXPO }}
                className="text-4xl sm:text-5xl md:text-6xl lg:text-7xl font-bold tracking-tight text-black mb-6"
              >
                <motion.span
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.2, duration: 0.6 }}
                  className="block"
                >
                  API Reference
                </motion.span>
              </motion.h1>

              <motion.p
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: 0.4, ease: EASE_OUT_EXPO }}
                className="text-lg md:text-xl text-neutral-500 leading-relaxed max-w-2xl"
              >
                Explore all available endpoints, parameters, and responses.
                {spec?.info?.version && (
                  <span className="ml-2 px-2 py-0.5 bg-neutral-100 rounded text-sm font-mono">
                    v{spec.info.version}
                  </span>
                )}
              </motion.p>
            </div>

            {/* Stats */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.6, ease: EASE_OUT_EXPO }}
              className="mt-10 flex flex-wrap gap-6"
            >
              {[
                { label: "Endpoints", value: loading ? "..." : totalEndpoints },
                { label: "Tags", value: loading ? "..." : allTags.length },
                { label: "OpenAPI", value: spec?.openapi || "3.x" },
              ].map((stat) => (
                <div key={stat.label} className="flex items-center gap-3">
                  <div className="text-2xl font-bold text-black">{stat.value}</div>
                  <div className="text-sm text-neutral-400">{stat.label}</div>
                </div>
              ))}
            </motion.div>
          </div>
        </section>

        {/* ==================== MAIN CONTENT ==================== */}
        <div className="max-w-7xl mx-auto px-5 sm:px-6 pb-24 relative z-10">

          {loading ? (
            <div className="flex items-center justify-center py-32">
              <RefreshCw size={32} className="animate-spin text-neutral-400" />
            </div>
          ) : error ? (
            <div className="flex flex-col items-center justify-center py-32 text-center">
              <AlertCircle size={48} className="text-rose-400 mb-4" />
              <h3 className="text-xl font-semibold text-neutral-900 mb-2">Failed to load API spec</h3>
              <p className="text-neutral-500">{error}</p>
            </div>
          ) : (
            <>
              {/* Search & Filters */}
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: 0.2, ease: EASE_OUT_EXPO }}
                className="sticky top-4 z-30 mb-8"
              >
                <div className="bg-white/90 backdrop-blur-xl rounded-2xl border border-neutral-200 shadow-lg p-4">
                  <div className="flex flex-col lg:flex-row gap-4">
                    {/* Search */}
                    <div className="relative flex-1">
                      <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400" />
                      <input
                        type="text"
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        placeholder="Search endpoints, descriptions..."
                        className="w-full pl-11 pr-4 py-3 border border-neutral-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-neutral-900 focus:border-transparent"
                      />
                      {search && (
                        <button
                          onClick={() => setSearch("")}
                          className="absolute right-3 top-1/2 -translate-y-1/2 p-1 hover:bg-neutral-100 rounded-full"
                        >
                          <X size={16} className="text-neutral-400" />
                        </button>
                      )}
                    </div>

                    {/* Tag filters */}
                    <div className="flex items-center gap-2 overflow-x-auto pb-1 lg:pb-0">
                      <Filter size={16} className="text-neutral-400 shrink-0" />
                      {allTags.slice(0, 8).map((tag) => (
                        <button
                          key={tag}
                          onClick={() => toggleTag(tag)}
                          className={cls(
                            "px-3 py-1.5 rounded-full text-xs font-medium whitespace-nowrap transition-all",
                            selectedTags.has(tag)
                              ? "bg-neutral-900 text-white"
                              : "bg-neutral-100 text-neutral-600 hover:bg-neutral-200"
                          )}
                        >
                          {tag}
                        </button>
                      ))}
                      {selectedTags.size > 0 && (
                        <button
                          onClick={() => setSelectedTags(new Set())}
                          className="px-3 py-1.5 rounded-full text-xs font-medium text-rose-600 bg-rose-50 hover:bg-rose-100 transition-colors"
                        >
                          Clear
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Results count */}
                  <div className="mt-3 text-xs text-neutral-400">
                    Showing {totalEndpoints} endpoint{totalEndpoints !== 1 ? "s" : ""}
                    {search && ` matching "${search}"`}
                    {selectedTags.size > 0 && ` in ${selectedTags.size} tag${selectedTags.size !== 1 ? "s" : ""}`}
                  </div>
                </div>
              </motion.div>

              {/* Endpoints by Tag */}
              <div className="space-y-12">
                {Object.entries(groupedEndpoints).map(([tag, endpoints]) => (
                  <TagGroup
                    key={tag}
                    tag={tag}
                    endpoints={endpoints}
                    openEndpoints={openEndpoints}
                    toggleEndpoint={toggleEndpoint}
                  />
                ))}

                {Object.keys(groupedEndpoints).length === 0 && (
                  <div className="text-center py-20">
                    <Search size={48} className="mx-auto text-neutral-300 mb-4" />
                    <h3 className="text-lg font-semibold text-neutral-900 mb-2">No endpoints found</h3>
                    <p className="text-neutral-500">Try adjusting your search or filters</p>
                  </div>
                )}
              </div>
            </>
          )}

          {/* Footer CTA */}
          <motion.section
            initial={{ opacity: 0, y: 40 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
            className="mt-32 py-16 md:py-20 px-8 md:px-16 rounded-3xl bg-black text-white text-center relative overflow-hidden"
          >
            <motion.div
              animate={{ scale: [1, 1.2, 1], opacity: [0.08, 0.15, 0.08] }}
              transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
              className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[500px] bg-white/10 blur-[100px] rounded-full pointer-events-none"
            />

            <div className="relative z-10">
              <h2 className="text-3xl md:text-4xl font-bold tracking-tight mb-4">
                Ready to integrate?
              </h2>
              <p className="text-neutral-400 text-lg mb-8 max-w-xl mx-auto">
                Get your API key and start building with our powerful endpoints.
              </p>
              <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
                <Link to="/account/api-keys">
                  <motion.button
                    whileHover={{ scale: 1.02, y: -2 }}
                    whileTap={{ scale: 0.96 }}
                    className="h-14 px-10 rounded-full font-semibold bg-white text-black transition-all shadow-[0_0_60px_-10px_rgba(255,255,255,0.4)] flex items-center gap-2"
                  >
                    <Zap size={18} />
                    Get API Key
                  </motion.button>
                </Link>
                <Link to="/docs/how-to-function">
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.96 }}
                    className="h-14 px-10 rounded-full font-medium text-white border border-white/20 bg-white/5 transition-all backdrop-blur-sm flex items-center gap-2"
                  >
                    <Book size={18} />
                    Read Docs
                  </motion.button>
                </Link>
              </div>
            </div>
          </motion.section>
        </div>
      </div>
    </Page>
  );
}
