// src/pages/MCPReferencePage.jsx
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
  AlertCircle, ArrowUpRight, RefreshCw,
  Server, Key, Database, Radio, Plug,
  Settings, Shield, Clock, Workflow, Link2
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
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(99,102,241,0.08),transparent)]" />
      <div
        className="absolute h-full w-full"
        style={{
          backgroundImage: `
            linear-gradient(to right, rgba(99,102,241,0.06) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(99,102,241,0.06) 1px, transparent 1px)
          `,
          backgroundSize: "40px 40px",
          maskImage: "radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)"
        }}
      />
      <motion.div
        animate={{ y: [0, -30, 0], opacity: [0.3, 0.5, 0.3], scale: [1, 1.1, 1] }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-[5%] left-[5%] w-[200px] h-[200px] md:w-[400px] md:h-[400px] md:left-[15%] md:top-[10%] rounded-full bg-gradient-to-br from-indigo-500/[0.08] to-transparent blur-3xl"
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

/* -------------------- Feature Card -------------------- */
function FeatureCard({ icon: Icon, title, description, color = "indigo" }) {
  const colorClasses = {
    indigo: "bg-indigo-50 text-indigo-600 border-indigo-100",
    emerald: "bg-emerald-50 text-emerald-600 border-emerald-100",
    amber: "bg-amber-50 text-amber-600 border-amber-100",
    rose: "bg-rose-50 text-rose-600 border-rose-100",
    blue: "bg-blue-50 text-blue-600 border-blue-100",
    purple: "bg-purple-50 text-purple-600 border-purple-100",
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
      className="group p-6 rounded-2xl bg-white border border-neutral-200 hover:border-neutral-300 hover:shadow-lg transition-all duration-300"
    >
      <div className={cls("w-12 h-12 rounded-xl flex items-center justify-center mb-4 border", colorClasses[color])}>
        <Icon size={24} />
      </div>
      <h3 className="text-lg font-semibold text-neutral-900 mb-2">{title}</h3>
      <p className="text-sm text-neutral-500 leading-relaxed">{description}</p>
    </motion.div>
  );
}

/* -------------------- Section Header -------------------- */
function SectionHeader({ badge, title, description }) {
  return (
    <div className="text-center mb-12">
      {badge && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-indigo-50 border border-indigo-100 text-xs font-medium text-indigo-600 mb-4"
        >
          {badge}
        </motion.div>
      )}
      <motion.h2
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        transition={{ delay: 0.1 }}
        className="text-3xl md:text-4xl font-bold text-neutral-900 mb-4"
      >
        {title}
      </motion.h2>
      {description && (
        <motion.p
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ delay: 0.2 }}
          className="text-lg text-neutral-500 max-w-2xl mx-auto"
        >
          {description}
        </motion.p>
      )}
    </div>
  );
}

/* -------------------- Tool Card -------------------- */
function ToolCard({ name, description, parameters, scope, example }) {
  const [isOpen, setIsOpen] = useState(false);
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-5%" });

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.4, ease: EASE_OUT_EXPO }}
      className={cls(
        "rounded-2xl border bg-white overflow-hidden transition-all duration-300",
        isOpen ? "border-indigo-200 shadow-lg shadow-indigo-100/50" : "border-neutral-200 hover:border-neutral-300 hover:shadow-md"
      )}
    >
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full px-5 py-4 flex items-center gap-4 text-left hover:bg-neutral-50/50 transition-colors"
      >
        <div className="w-10 h-10 rounded-xl bg-indigo-50 border border-indigo-100 flex items-center justify-center">
          <Terminal size={18} className="text-indigo-600" />
        </div>
        <div className="flex-1 min-w-0">
          <code className="font-mono text-sm font-bold text-neutral-900">{name}</code>
          <p className="text-sm text-neutral-500 truncate mt-0.5">{description}</p>
        </div>
        <span className="px-2 py-1 bg-neutral-100 text-neutral-500 rounded-md text-[10px] font-mono uppercase">
          {scope}
        </span>
        <motion.div
          animate={{ rotate: isOpen ? 180 : 0 }}
          transition={{ duration: 0.2 }}
        >
          <ChevronDown size={18} className="text-neutral-400" />
        </motion.div>
      </button>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3, ease: EASE_OUT_EXPO }}
            className="overflow-hidden"
          >
            <div className="px-5 pb-5 space-y-4 border-t border-neutral-100 pt-4">
              {/* Parameters */}
              {parameters && parameters.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider">Parameters</h4>
                  <div className="overflow-hidden rounded-xl border border-neutral-200">
                    <table className="w-full text-sm">
                      <thead className="bg-neutral-50 border-b border-neutral-200">
                        <tr>
                          <th className="px-3 py-2 text-left text-xs font-semibold text-neutral-500">Name</th>
                          <th className="px-3 py-2 text-left text-xs font-semibold text-neutral-500">Type</th>
                          <th className="px-3 py-2 text-left text-xs font-semibold text-neutral-500">Required</th>
                          <th className="px-3 py-2 text-left text-xs font-semibold text-neutral-500">Description</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-neutral-100">
                        {parameters.map((param, i) => (
                          <tr key={i} className="hover:bg-neutral-50/50">
                            <td className="px-3 py-2 font-mono text-xs font-semibold text-neutral-900">{param.name}</td>
                            <td className="px-3 py-2">
                              <span className="px-2 py-0.5 bg-purple-50 text-purple-600 rounded text-xs font-mono">
                                {param.type}
                              </span>
                            </td>
                            <td className="px-3 py-2">
                              {param.required ? (
                                <span className="text-rose-500 font-semibold text-xs">Yes</span>
                              ) : (
                                <span className="text-neutral-400 text-xs">No</span>
                              )}
                            </td>
                            <td className="px-3 py-2 text-neutral-600 text-xs">{param.description}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* Example */}
              {example && (
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider">Example</h4>
                  <CodeBlock code={example} label="JSON-RPC Request" language="json" />
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

/* -------------------- Resource Card -------------------- */
function ResourceCard({ uri, name, description, mimeType }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      className="p-4 rounded-xl bg-neutral-50 border border-neutral-200 hover:border-neutral-300 transition-all"
    >
      <div className="flex items-start gap-3">
        <div className="w-8 h-8 rounded-lg bg-emerald-50 border border-emerald-100 flex items-center justify-center shrink-0">
          <Database size={14} className="text-emerald-600" />
        </div>
        <div className="flex-1 min-w-0">
          <code className="text-xs font-mono font-semibold text-neutral-900 bg-white px-2 py-1 rounded border border-neutral-200 inline-block mb-2">
            {uri}
          </code>
          <h4 className="text-sm font-semibold text-neutral-800">{name}</h4>
          <p className="text-xs text-neutral-500 mt-1">{description}</p>
          <span className="inline-block mt-2 px-2 py-0.5 bg-neutral-100 text-neutral-500 rounded text-[10px] font-mono">
            {mimeType}
          </span>
        </div>
      </div>
    </motion.div>
  );
}

/* -------------------- Endpoint Card -------------------- */
function EndpointCard({ method, path, description, auth }) {
  return (
    <motion.div
      initial={{ opacity: 0, x: -10 }}
      whileInView={{ opacity: 1, x: 0 }}
      viewport={{ once: true }}
      className="flex items-center gap-4 p-4 rounded-xl bg-white border border-neutral-200 hover:border-neutral-300 hover:shadow-sm transition-all"
    >
      <MethodBadge method={method} />
      <code className="font-mono text-sm font-semibold text-neutral-900 flex-1">{path}</code>
      {auth && <Lock size={14} className="text-amber-500" />}
      <span className="text-sm text-neutral-500 hidden md:block">{description}</span>
    </motion.div>
  );
}

/* -------------------- Main Page Component -------------------- */
export default function MCPReferencePage() {
  const [activeTab, setActiveTab] = useState("overview");

  // MCP Tools data
  const tools = [
    {
      name: "execute_function",
      description: "Execute a Functory function with the given inputs. Returns a run_id to track execution.",
      scope: "mcp:execute",
      parameters: [
        { name: "function_id", type: "string", required: true, description: "The ID of the function to execute" },
        { name: "inputs", type: "object", required: false, description: "Input parameters for the function" },
        { name: "stream", type: "boolean", required: false, description: "Whether to stream the execution output" },
      ],
      example: `{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "execute_function",
    "arguments": {
      "function_id": "func_abc123",
      "inputs": { "prompt": "Hello world" },
      "stream": false
    }
  }
}`
    },
    {
      name: "list_functions",
      description: "List available Functory functions. Can filter by visibility and search term.",
      scope: "mcp:read",
      parameters: [
        { name: "limit", type: "integer", required: false, description: "Maximum number of functions to return (max 100)" },
        { name: "offset", type: "integer", required: false, description: "Number of functions to skip" },
        { name: "visibility", type: "string", required: false, description: "Filter by visibility (public, private, tenant)" },
        { name: "search", type: "string", required: false, description: "Search term to filter by name or description" },
      ],
      example: `{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "list_functions",
    "arguments": {
      "visibility": "public",
      "limit": 20
    }
  }
}`
    },
    {
      name: "get_function_details",
      description: "Get detailed information about a specific function including its input/output schema.",
      scope: "mcp:read",
      parameters: [
        { name: "function_id", type: "string", required: true, description: "The ID of the function" },
      ],
      example: `{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_function_details",
    "arguments": {
      "function_id": "func_abc123"
    }
  }
}`
    },
    {
      name: "get_run_status",
      description: "Get the current status of a function execution run.",
      scope: "mcp:read",
      parameters: [
        { name: "run_id", type: "string", required: true, description: "The ID of the run" },
      ],
      example: `{
  "jsonrpc": "2.0",
  "id": 4,
  "method": "tools/call",
  "params": {
    "name": "get_run_status",
    "arguments": {
      "run_id": "run_xyz789"
    }
  }
}`
    },
    {
      name: "get_run_logs",
      description: "Get the execution logs from a run.",
      scope: "mcp:read",
      parameters: [
        { name: "run_id", type: "string", required: true, description: "The ID of the run" },
        { name: "limit", type: "integer", required: false, description: "Maximum number of log lines to return" },
        { name: "offset", type: "integer", required: false, description: "Number of log lines to skip" },
      ],
      example: `{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/call",
  "params": {
    "name": "get_run_logs",
    "arguments": {
      "run_id": "run_xyz789",
      "limit": 100
    }
  }
}`
    },
    {
      name: "list_user_runs",
      description: "List the authenticated user's function execution history.",
      scope: "mcp:read",
      parameters: [
        { name: "limit", type: "integer", required: false, description: "Maximum number of runs to return" },
        { name: "offset", type: "integer", required: false, description: "Number of runs to skip" },
        { name: "status", type: "string", required: false, description: "Filter by run status (pending, running, succeeded, failed)" },
        { name: "function_id", type: "string", required: false, description: "Filter by function ID" },
      ],
      example: `{
  "jsonrpc": "2.0",
  "id": 6,
  "method": "tools/call",
  "params": {
    "name": "list_user_runs",
    "arguments": {
      "status": "succeeded",
      "limit": 50
    }
  }
}`
    },
  ];

  // MCP Resources data
  const resources = [
    { uri: "functory://functions/{id}", name: "Function", description: "Details of a Functory function including input/output schema", mimeType: "application/json" },
    { uri: "functory://functions", name: "Functions List", description: "List of available Functory functions", mimeType: "application/json" },
    { uri: "functory://runs/{id}", name: "Run", description: "Details of a function execution run including status and result", mimeType: "application/json" },
    { uri: "functory://runs", name: "Runs List", description: "List of user's function execution runs", mimeType: "application/json" },
    { uri: "functory://datastore/{namespace}/{key}", name: "Datastore Entry", description: "Read a key-value pair from the Functory datastore", mimeType: "application/json" },
    { uri: "functory://datastore/{namespace}", name: "Datastore Namespace", description: "List keys in a Functory datastore namespace", mimeType: "application/json" },
    { uri: "functory://files/{id}", name: "File", description: "File asset metadata and download URL", mimeType: "application/json" },
  ];

  // HTTP Endpoints
  const endpoints = [
    { method: "POST", path: "/mcp/jsonrpc", description: "Main JSON-RPC 2.0 endpoint", auth: true },
    { method: "POST", path: "/mcp/", description: "Alternative JSON-RPC endpoint", auth: true },
    { method: "GET", path: "/mcp/tools", description: "List all available tools", auth: true },
    { method: "GET", path: "/mcp/tools/{name}", description: "Get tool details", auth: true },
    { method: "POST", path: "/mcp/tools/{name}/call", description: "Call a specific tool", auth: true },
    { method: "GET", path: "/mcp/resources", description: "List all resources", auth: true },
    { method: "GET", path: "/mcp/resources/{uri}", description: "Read a resource by URI", auth: true },
    { method: "GET", path: "/mcp/datastore/{namespace}", description: "List keys in namespace", auth: true },
    { method: "GET", path: "/mcp/datastore/{namespace}/{key}", description: "Read value", auth: true },
    { method: "POST", path: "/mcp/datastore/{namespace}/{key}", description: "Write value", auth: true },
    { method: "DELETE", path: "/mcp/datastore/{namespace}/{key}", description: "Delete value", auth: true },
    { method: "GET", path: "/mcp/stream/runs/{run_id}", description: "SSE stream for run events", auth: true },
    { method: "POST", path: "/mcp/execute", description: "Execute a function directly", auth: true },
    { method: "GET", path: "/mcp/health", description: "Health check", auth: false },
  ];

  const tabs = [
    { id: "overview", label: "Overview", icon: Info },
    { id: "tools", label: "Tools", icon: Terminal },
    { id: "resources", label: "Resources", icon: Database },
    { id: "endpoints", label: "HTTP API", icon: Globe },
    { id: "auth", label: "Authentication", icon: Key },
  ];

  return (
    <Page hideHeader fullBleed>
      <div className="relative w-full min-h-screen bg-white selection:bg-indigo-500 selection:text-white overflow-x-hidden">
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
              <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50/80 px-4 py-2 text-xs font-medium text-indigo-600 backdrop-blur-xl shadow-sm">
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-indigo-500 opacity-40"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-indigo-500"></span>
                </span>
                <span className="tracking-wide">Model Context Protocol</span>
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
                  MCP Reference
                </motion.span>
              </motion.h1>

              <motion.p
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: 0.4, ease: EASE_OUT_EXPO }}
                className="text-lg md:text-xl text-neutral-500 leading-relaxed max-w-2xl"
              >
                Connect AI agents to Functory using the Model Context Protocol.
                Execute functions, read resources, and stream results in real-time.
                <span className="ml-2 px-2 py-0.5 bg-indigo-50 border border-indigo-100 rounded text-sm font-mono text-indigo-600">
                  v2025-11-25
                </span>
              </motion.p>
            </div>

            {/* Stats */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.6, ease: EASE_OUT_EXPO }}
              className="mt-10 flex flex-wrap gap-8"
            >
              {[
                { label: "Tools", value: tools.length, icon: Terminal },
                { label: "Resources", value: resources.length, icon: Database },
                { label: "Endpoints", value: endpoints.length, icon: Globe },
              ].map((stat) => (
                <div key={stat.label} className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-neutral-100 flex items-center justify-center">
                    <stat.icon size={18} className="text-neutral-600" />
                  </div>
                  <div>
                    <div className="text-2xl font-bold text-black">{stat.value}</div>
                    <div className="text-sm text-neutral-400">{stat.label}</div>
                  </div>
                </div>
              ))}
            </motion.div>
          </div>
        </section>

        {/* ==================== TAB NAVIGATION ==================== */}
        <div className="sticky top-0 z-40 bg-white/90 backdrop-blur-xl border-b border-neutral-200">
          <div className="max-w-7xl mx-auto px-5 sm:px-6">
            <div className="flex gap-1 overflow-x-auto py-3 -mx-1 px-1">
              {tabs.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={cls(
                    "flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium whitespace-nowrap transition-all",
                    activeTab === tab.id
                      ? "bg-neutral-900 text-white shadow-lg"
                      : "text-neutral-600 hover:text-neutral-900 hover:bg-neutral-100"
                  )}
                >
                  <tab.icon size={16} />
                  {tab.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* ==================== MAIN CONTENT ==================== */}
        <div className="max-w-7xl mx-auto px-5 sm:px-6 py-16 relative z-10">

          {/* OVERVIEW TAB */}
          {activeTab === "overview" && (
            <div className="space-y-20">
              {/* What is MCP */}
              <section>
                <SectionHeader
                  badge="Introduction"
                  title="What is MCP?"
                  description="The Model Context Protocol (MCP) is an open standard for connecting AI systems to external data and tools."
                />

                <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
                  <FeatureCard
                    icon={Plug}
                    title="Universal Connector"
                    description="Connect any MCP-compatible AI client (Claude, ChatGPT, custom agents) to Functory's compute platform."
                    color="indigo"
                  />
                  <FeatureCard
                    icon={Terminal}
                    title="Rich Tool Support"
                    description="6 powerful tools to execute functions, list resources, get run status, and manage your workflow."
                    color="emerald"
                  />
                  <FeatureCard
                    icon={Database}
                    title="Resource Access"
                    description="Read functions, runs, files, and datastore entries through URI-based resource templates."
                    color="amber"
                  />
                  <FeatureCard
                    icon={Radio}
                    title="Real-time Streaming"
                    description="Stream execution logs and results via Server-Sent Events for live monitoring."
                    color="blue"
                  />
                  <FeatureCard
                    icon={Shield}
                    title="Secure by Design"
                    description="Scoped permissions (mcp:read, mcp:execute, mcp:write) with API key and OAuth 2.1 support."
                    color="rose"
                  />
                  <FeatureCard
                    icon={Workflow}
                    title="JSON-RPC 2.0"
                    description="Standard protocol with batch request support, notifications, and comprehensive error handling."
                    color="purple"
                  />
                </div>
              </section>

              {/* Quick Start */}
              <section>
                <SectionHeader
                  badge="Quick Start"
                  title="Connect in Minutes"
                  description="Get your AI agent connected to Functory with just a few lines of configuration."
                />

                <div className="grid lg:grid-cols-2 gap-8">
                  <div className="space-y-4">
                    <h3 className="text-lg font-semibold text-neutral-900 flex items-center gap-2">
                      <span className="w-7 h-7 rounded-full bg-indigo-100 text-indigo-600 flex items-center justify-center text-sm font-bold">1</span>
                      Get your API Key
                    </h3>
                    <p className="text-neutral-600 pl-9">
                      Generate an API key from your <Link to="/account/api-keys" className="text-indigo-600 hover:underline">account settings</Link>.
                      This key will authenticate your MCP client.
                    </p>

                    <h3 className="text-lg font-semibold text-neutral-900 flex items-center gap-2 mt-6">
                      <span className="w-7 h-7 rounded-full bg-indigo-100 text-indigo-600 flex items-center justify-center text-sm font-bold">2</span>
                      Configure your client
                    </h3>
                    <p className="text-neutral-600 pl-9">
                      Add Functory as an MCP server in your AI client's configuration file.
                    </p>

                    <h3 className="text-lg font-semibold text-neutral-900 flex items-center gap-2 mt-6">
                      <span className="w-7 h-7 rounded-full bg-indigo-100 text-indigo-600 flex items-center justify-center text-sm font-bold">3</span>
                      Start using tools
                    </h3>
                    <p className="text-neutral-600 pl-9">
                      Your AI can now list functions, execute them, and access resources through natural language commands.
                    </p>
                  </div>

                  <div>
                    <CodeBlock
                      code={`{
  "mcpServers": {
    "functory": {
      "transport": "http",
      "url": "https://api.functory.dev/mcp",
      "headers": {
        "X-API-Key": "sk_your_api_key_here"
      }
    }
  }
}`}
                      label="Claude Desktop / ChatGPT Config"
                      language="json"
                    />
                  </div>
                </div>
              </section>

              {/* Server Info */}
              <section>
                <SectionHeader
                  badge="Server Info"
                  title="MCP Server Details"
                />

                <div className="bg-neutral-50 rounded-2xl border border-neutral-200 p-6 md:p-8">
                  <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
                    <div>
                      <div className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-1">Name</div>
                      <div className="text-lg font-semibold text-neutral-900">Functory MCP Server</div>
                    </div>
                    <div>
                      <div className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-1">Version</div>
                      <div className="text-lg font-semibold text-neutral-900">1.0.0</div>
                    </div>
                    <div>
                      <div className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-1">Protocol</div>
                      <div className="text-lg font-semibold text-neutral-900">2025-11-25</div>
                    </div>
                    <div>
                      <div className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-1">Transport</div>
                      <div className="text-lg font-semibold text-neutral-900">HTTP + SSE</div>
                    </div>
                  </div>

                  <div className="mt-6 pt-6 border-t border-neutral-200">
                    <div className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-3">Capabilities</div>
                    <div className="flex flex-wrap gap-2">
                      {["tools", "resources", "streaming", "logging"].map((cap) => (
                        <span key={cap} className="px-3 py-1.5 bg-white border border-neutral-200 rounded-lg text-sm font-medium text-neutral-700">
                          {cap}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              </section>
            </div>
          )}

          {/* TOOLS TAB */}
          {activeTab === "tools" && (
            <div className="space-y-8">
              <SectionHeader
                badge="MCP Tools"
                title="Available Tools"
                description="Tools are callable functions that AI agents can invoke to interact with Functory."
              />

              <div className="space-y-4">
                {tools.map((tool) => (
                  <ToolCard key={tool.name} {...tool} />
                ))}
              </div>
            </div>
          )}

          {/* RESOURCES TAB */}
          {activeTab === "resources" && (
            <div className="space-y-8">
              <SectionHeader
                badge="MCP Resources"
                title="Resource Templates"
                description="Resources are data sources that AI agents can read using URI templates."
              />

              <div className="grid md:grid-cols-2 gap-4">
                {resources.map((resource) => (
                  <ResourceCard key={resource.uri} {...resource} />
                ))}
              </div>

              <div className="mt-12 p-6 rounded-2xl bg-indigo-50 border border-indigo-100">
                <h3 className="text-lg font-semibold text-indigo-900 mb-3 flex items-center gap-2">
                  <Info size={18} />
                  Resource URI Format
                </h3>
                <p className="text-indigo-800 mb-4">
                  All resource URIs follow the pattern <code className="px-2 py-0.5 bg-white rounded text-sm">functory://type/identifier</code>
                </p>
                <CodeBlock
                  code={`// Read a specific function
functory://functions/func_abc123

// List all runs
functory://runs

// Read datastore value
functory://datastore/my-namespace/my-key`}
                  label="URI Examples"
                  language="bash"
                />
              </div>
            </div>
          )}

          {/* ENDPOINTS TAB */}
          {activeTab === "endpoints" && (
            <div className="space-y-8">
              <SectionHeader
                badge="HTTP API"
                title="REST Endpoints"
                description="Direct HTTP access to MCP functionality for custom integrations."
              />

              <div className="space-y-3">
                {endpoints.map((endpoint, i) => (
                  <EndpointCard key={i} {...endpoint} />
                ))}
              </div>

              <div className="mt-12">
                <h3 className="text-lg font-semibold text-neutral-900 mb-4">Base URL</h3>
                <div className="p-4 rounded-xl bg-neutral-900 text-white font-mono text-sm">
                  https://api.functory.dev/mcp
                </div>
              </div>
            </div>
          )}

          {/* AUTH TAB */}
          {activeTab === "auth" && (
            <div className="space-y-12">
              <SectionHeader
                badge="Security"
                title="Authentication"
                description="Secure your MCP connections with API keys or OAuth 2.1 tokens."
              />

              <div className="grid lg:grid-cols-2 gap-8">
                {/* API Key */}
                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  className="p-6 rounded-2xl bg-white border border-neutral-200"
                >
                  <div className="flex items-center gap-3 mb-4">
                    <div className="w-10 h-10 rounded-xl bg-emerald-50 border border-emerald-100 flex items-center justify-center">
                      <Key size={20} className="text-emerald-600" />
                    </div>
                    <h3 className="text-lg font-semibold text-neutral-900">API Key</h3>
                  </div>
                  <p className="text-neutral-600 mb-4">
                    The simplest way to authenticate. Include your API key in the request header.
                  </p>
                  <CodeBlock
                    code={`curl -X POST https://api.functory.dev/mcp/jsonrpc \\
  -H "X-API-Key: sk_your_api_key" \\
  -H "Content-Type: application/json" \\
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'`}
                    label="cURL"
                    language="bash"
                  />
                </motion.div>

                {/* Bearer Token */}
                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ delay: 0.1 }}
                  className="p-6 rounded-2xl bg-white border border-neutral-200"
                >
                  <div className="flex items-center gap-3 mb-4">
                    <div className="w-10 h-10 rounded-xl bg-blue-50 border border-blue-100 flex items-center justify-center">
                      <Shield size={20} className="text-blue-600" />
                    </div>
                    <h3 className="text-lg font-semibold text-neutral-900">Bearer Token</h3>
                  </div>
                  <p className="text-neutral-600 mb-4">
                    Use OAuth 2.1 tokens for dynamic authorization with granular scopes.
                  </p>
                  <CodeBlock
                    code={`curl -X POST https://api.functory.dev/mcp/jsonrpc \\
  -H "Authorization: Bearer eyJhbGciOiJSUzI1..." \\
  -H "Content-Type: application/json" \\
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'`}
                    label="cURL"
                    language="bash"
                  />
                </motion.div>
              </div>

              {/* Scopes */}
              <div>
                <h3 className="text-xl font-semibold text-neutral-900 mb-6">Permission Scopes</h3>
                <div className="overflow-hidden rounded-2xl border border-neutral-200">
                  <table className="w-full text-sm">
                    <thead className="bg-neutral-50 border-b border-neutral-200">
                      <tr>
                        <th className="px-5 py-3 text-left text-xs font-semibold text-neutral-500 uppercase">Scope</th>
                        <th className="px-5 py-3 text-left text-xs font-semibold text-neutral-500 uppercase">Description</th>
                        <th className="px-5 py-3 text-left text-xs font-semibold text-neutral-500 uppercase">Allows</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-100">
                      <tr className="hover:bg-neutral-50/50">
                        <td className="px-5 py-4 font-mono text-sm font-semibold text-indigo-600">mcp:read</td>
                        <td className="px-5 py-4 text-neutral-600">Read-only access</td>
                        <td className="px-5 py-4 text-neutral-600">List functions, get run status, read resources</td>
                      </tr>
                      <tr className="hover:bg-neutral-50/50">
                        <td className="px-5 py-4 font-mono text-sm font-semibold text-emerald-600">mcp:execute</td>
                        <td className="px-5 py-4 text-neutral-600">Execute functions</td>
                        <td className="px-5 py-4 text-neutral-600">Run functions, stream results</td>
                      </tr>
                      <tr className="hover:bg-neutral-50/50">
                        <td className="px-5 py-4 font-mono text-sm font-semibold text-amber-600">mcp:write</td>
                        <td className="px-5 py-4 text-neutral-600">Write access</td>
                        <td className="px-5 py-4 text-neutral-600">Write/delete datastore entries</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* Footer CTA - Monochrome Black with Dopamine Animation */}
          <motion.section
            initial={{ opacity: 0, y: 60 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "-100px" }}
            transition={{ duration: 1, ease: EASE_OUT_EXPO }}
            className="mt-32 py-20 md:py-28 px-8 md:px-16 rounded-[2.5rem] bg-neutral-950 text-white text-center relative overflow-hidden"
          >
            {/* Animated gradient orbs */}
            <div className="absolute inset-0 overflow-hidden">
              {/* Main central glow */}
              <motion.div
                animate={{
                  scale: [1, 1.3, 1],
                  opacity: [0.15, 0.25, 0.15],
                }}
                transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
                className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-white/10 blur-[120px] rounded-full"
              />

              {/* Orbiting particles */}
              <motion.div
                animate={{
                  rotate: 360,
                }}
                transition={{ duration: 20, repeat: Infinity, ease: "linear" }}
                className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[400px] h-[400px]"
              >
                <motion.div
                  animate={{ scale: [1, 1.5, 1], opacity: [0.3, 0.6, 0.3] }}
                  transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
                  className="absolute top-0 left-1/2 -translate-x-1/2 w-2 h-2 bg-white rounded-full blur-[2px]"
                />
                <motion.div
                  animate={{ scale: [1.5, 1, 1.5], opacity: [0.4, 0.7, 0.4] }}
                  transition={{ duration: 4, repeat: Infinity, ease: "easeInOut", delay: 0.5 }}
                  className="absolute bottom-0 left-1/2 -translate-x-1/2 w-1.5 h-1.5 bg-white rounded-full blur-[1px]"
                />
                <motion.div
                  animate={{ scale: [1, 1.3, 1], opacity: [0.2, 0.5, 0.2] }}
                  transition={{ duration: 3.5, repeat: Infinity, ease: "easeInOut", delay: 1 }}
                  className="absolute top-1/2 left-0 -translate-y-1/2 w-1 h-1 bg-white rounded-full blur-[1px]"
                />
              </motion.div>

              {/* Floating lines */}
              <motion.div
                animate={{ y: [-20, 20, -20], opacity: [0.05, 0.1, 0.05] }}
                transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
                className="absolute top-[20%] left-[10%] w-32 h-[1px] bg-gradient-to-r from-transparent via-white to-transparent rotate-12"
              />
              <motion.div
                animate={{ y: [20, -20, 20], opacity: [0.05, 0.12, 0.05] }}
                transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
                className="absolute bottom-[25%] right-[15%] w-24 h-[1px] bg-gradient-to-r from-transparent via-white to-transparent -rotate-12"
              />

              {/* Subtle grid pattern */}
              <div
                className="absolute inset-0 opacity-[0.03]"
                style={{
                  backgroundImage: `
                    linear-gradient(to right, white 1px, transparent 1px),
                    linear-gradient(to bottom, white 1px, transparent 1px)
                  `,
                  backgroundSize: '60px 60px',
                }}
              />
            </div>

            {/* Content */}
            <div className="relative z-10">
              {/* Animated icon */}
              <motion.div
                initial={{ scale: 0, rotate: -180 }}
                whileInView={{ scale: 1, rotate: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.8, delay: 0.2, ease: EASE_OUT_EXPO }}
                className="mx-auto mb-8 w-16 h-16 rounded-2xl bg-white/10 backdrop-blur-sm border border-white/10 flex items-center justify-center"
              >
                <motion.div
                  animate={{ rotate: [0, 10, -10, 0] }}
                  transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
                >
                  <Plug size={28} className="text-white" />
                </motion.div>
              </motion.div>

              <motion.h2
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.6, delay: 0.3, ease: EASE_OUT_EXPO }}
                className="text-3xl sm:text-4xl md:text-5xl font-bold tracking-tight mb-5"
              >
                <span className="bg-gradient-to-r from-white via-white to-neutral-400 bg-clip-text text-transparent">
                  Ready to connect your AI?
                </span>
              </motion.h2>

              <motion.p
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.6, delay: 0.4, ease: EASE_OUT_EXPO }}
                className="text-neutral-400 text-lg md:text-xl mb-10 max-w-xl mx-auto leading-relaxed"
              >
                Get your API key and start building powerful AI integrations with Functory's MCP server.
              </motion.p>

              <motion.div
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.6, delay: 0.5, ease: EASE_OUT_EXPO }}
                className="flex flex-col sm:flex-row items-center justify-center gap-4"
              >
                <Link to="/account/api-keys">
                  <motion.button
                    whileHover={{ scale: 1.03, y: -3 }}
                    whileTap={{ scale: 0.97 }}
                    transition={{ type: "spring", stiffness: 400, damping: 17 }}
                    className="group relative h-14 px-8 rounded-full font-semibold bg-white text-neutral-900 transition-all duration-300 flex items-center gap-3 overflow-hidden"
                  >
                    {/* Shine effect on hover */}
                    <motion.div
                      className="absolute inset-0 bg-gradient-to-r from-transparent via-white/40 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700"
                    />
                    <Key size={18} className="relative z-10" />
                    <span className="relative z-10">Get API Key</span>
                    <motion.div
                      animate={{ x: [0, 4, 0] }}
                      transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
                    >
                      <ArrowRight size={16} className="relative z-10 opacity-60" />
                    </motion.div>
                  </motion.button>
                </Link>

                <Link to="/api-doc">
                  <motion.button
                    whileHover={{ scale: 1.03, backgroundColor: "rgba(255,255,255,0.1)" }}
                    whileTap={{ scale: 0.97 }}
                    transition={{ type: "spring", stiffness: 400, damping: 17 }}
                    className="h-14 px-8 rounded-full font-medium text-white border border-white/20 bg-white/5 transition-all duration-300 backdrop-blur-sm flex items-center gap-3"
                  >
                    <Book size={18} className="opacity-70" />
                    <span>REST API Docs</span>
                  </motion.button>
                </Link>
              </motion.div>

              {/* Trust indicators */}
              <motion.div
                initial={{ opacity: 0 }}
                whileInView={{ opacity: 1 }}
                viewport={{ once: true }}
                transition={{ duration: 0.6, delay: 0.7, ease: EASE_OUT_EXPO }}
                className="mt-12 flex items-center justify-center gap-6 text-sm text-neutral-500"
              >
                <div className="flex items-center gap-2">
                  <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  <span>99.9% uptime</span>
                </div>
                <div className="w-1 h-1 rounded-full bg-neutral-700" />
                <div className="flex items-center gap-2">
                  <Shield size={14} className="opacity-60" />
                  <span>Enterprise ready</span>
                </div>
                <div className="w-1 h-1 rounded-full bg-neutral-700 hidden sm:block" />
                <div className="items-center gap-2 hidden sm:flex">
                  <Zap size={14} className="opacity-60" />
                  <span>Sub-100ms latency</span>
                </div>
              </motion.div>
            </div>
          </motion.section>
        </div>
      </div>
    </Page>
  );
}
