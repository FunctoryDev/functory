// src/pages/other/HowToFunctionPage.jsx
import React, { useState, useMemo, useEffect, useRef } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Page, Button, cls } from "@/App";
import LLM_PROMPT from "@/content/functory_llm_prompt.txt?raw";
import "@css/landing.css";

// Syntax Highlighting
import hljs from 'highlight.js/lib/core';
import python from 'highlight.js/lib/languages/python';
import 'highlight.js/styles/atom-one-dark.css';

hljs.registerLanguage('python', python);

// Framer Motion
import { motion, useScroll, useTransform, useInView } from "framer-motion";

// Icons
import {
  Terminal, FileCode, CheckCircle2, Play,
  Download, ArrowRight, Cpu, Layers, Box,
  Copy, Check, Info, Code2, Zap, Globe,
  ChevronRight, ChevronDown, Rocket, FileText, Hash,
  Type, Upload, Sparkles, Lock, Plus, Trash2, AlertCircle
} from "lucide-react";

/* -------------------- Animation Constants -------------------- */
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

// Firefox detection - blur animations kill perf on Firefox
const isFirefox = typeof navigator !== 'undefined' && navigator.userAgent.toLowerCase().includes('firefox');

const FADE_UP = {
  hidden: { opacity: 0, y: 40, ...(isFirefox ? {} : { filter: "blur(10px)" }) },
  visible: {
    opacity: 1,
    y: 0,
    ...(isFirefox ? {} : { filter: "blur(0px)" }),
    transition: { duration: 0.8, ease: EASE_OUT_EXPO }
  }
};

const FADE_UP_FAST = {
  hidden: { opacity: 0, y: 20 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.5, ease: EASE_OUT_EXPO }
  }
};

const SCALE_IN = {
  hidden: { opacity: 0, scale: 0.9 },
  visible: {
    opacity: 1,
    scale: 1,
    transition: { duration: 0.6, ease: EASE_OUT_EXPO }
  }
};

const STAGGER = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.08 } }
};

/* -------------------- Visual Atoms -------------------- */

// Modern grid pattern with subtle animation (from Home.jsx)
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
          backgroundSize: '40px 40px',
          maskImage: 'radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)'
        }}
      />

      <motion.div
        animate={{
          y: [0, -30, 0],
          opacity: [0.3, 0.5, 0.3],
          scale: [1, 1.1, 1]
        }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-[5%] left-[5%] w-[200px] h-[200px] md:w-[400px] md:h-[400px] md:left-[15%] md:top-[10%] rounded-full bg-gradient-to-br from-black/[0.03] to-transparent blur-3xl"
      />
      <motion.div
        animate={{
          y: [0, 20, 0],
          opacity: [0.2, 0.4, 0.2],
          scale: [1, 1.05, 1]
        }}
        transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
        className="absolute top-[20%] right-[5%] w-[150px] h-[150px] md:w-[300px] md:h-[300px] md:right-[10%] md:top-[30%] rounded-full bg-gradient-to-bl from-black/[0.03] to-transparent blur-3xl"
      />
    </motion.div>
  );
};

// Section title component (from Home.jsx)
const SectionTitle = ({ children, subtitle, align = "left", number }) => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-15%" });

  return (
    <div
      ref={ref}
      className={cls(
        "mb-12 md:mb-20 relative z-10",
        align === "center" && "text-center flex flex-col items-center"
      )}
    >
      {number && (
        <motion.span
          initial={{ opacity: 0, x: -20 }}
          animate={isInView ? { opacity: 1, x: 0 } : {}}
          transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
          className="text-xs font-bold text-neutral-400 uppercase tracking-widest mb-4 flex items-center gap-2"
        >
          <span className="w-8 h-px bg-neutral-300" />
          Step {number}
        </motion.span>
      )}
      {children && (
        <motion.h2
          initial={{ opacity: 0, y: 30, ...(isFirefox ? {} : { filter: "blur(10px)" }) }}
          animate={isInView ? { opacity: 1, y: 0, ...(isFirefox ? {} : { filter: "blur(0px)" }) } : {}}
          transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
          className="text-3xl md:text-5xl lg:text-6xl font-bold tracking-tight text-black mb-4"
        >
          {children}
        </motion.h2>
      )}
      {subtitle && (
        <motion.p
          initial={{ opacity: 0, y: 20 }}
          animate={isInView ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.6, delay: 0.2, ease: EASE_OUT_EXPO }}
          className="text-lg md:text-xl text-neutral-500 max-w-2xl leading-relaxed"
        >
          {subtitle}
        </motion.p>
      )}
    </div>
  );
};

/* -------------------- Animated Infographics -------------------- */

// Workflow Pipeline Animation
const WorkflowPipelineGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  const steps = [
    { icon: FileCode, label: "Code", sub: "main()", color: "bg-neutral-100" },
    { icon: Box, label: "Params", sub: "UI Inputs", color: "bg-neutral-100" },
    { icon: Play, label: "Run", sub: "Serverless", color: "bg-black text-white" },
    { icon: Terminal, label: "Logs", sub: "Output", color: "bg-neutral-100" },
    { icon: Download, label: "Result", sub: "File/Data", color: "bg-neutral-100" },
  ];

  return (
    <div ref={ref} className="w-full py-8">
      <div className="flex items-center justify-between max-w-3xl mx-auto px-4">
        {steps.map((step, i) => (
          <React.Fragment key={step.label}>
            <motion.div
              initial={{ opacity: 0, y: 30, scale: 0.8 }}
              animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
              transition={{ delay: i * 0.1, duration: 0.5, ease: EASE_OUT_EXPO }}
              className="flex flex-col items-center gap-2"
            >
              <motion.div
                whileHover={{ scale: 1.1, rotate: -5 }}
                transition={{ duration: 0.3 }}
                className={cls(
                  "w-12 h-12 md:w-16 md:h-16 rounded-2xl flex items-center justify-center shadow-sm border border-neutral-200",
                  step.color
                )}
              >
                <step.icon size={20} strokeWidth={1.5} className="md:w-6 md:h-6" />
              </motion.div>
              <div className="text-center">
                <div className="text-xs md:text-sm font-semibold text-black">{step.label}</div>
                <div className="text-[10px] md:text-xs text-neutral-400">{step.sub}</div>
              </div>
            </motion.div>

            {i < steps.length - 1 && (
              <motion.div
                initial={{ scaleX: 0, opacity: 0 }}
                animate={isInView ? { scaleX: 1, opacity: 1 } : {}}
                transition={{ delay: 0.3 + i * 0.1, duration: 0.4, ease: EASE_OUT_EXPO }}
                className="flex-1 h-[2px] bg-gradient-to-r from-neutral-200 via-neutral-300 to-neutral-200 mx-2 md:mx-4 relative"
                style={{ transformOrigin: "left" }}
              >
                <motion.div
                  animate={isInView ? { x: ["0%", "100%"] } : {}}
                  transition={{ delay: 0.8 + i * 0.2, duration: 1, repeat: Infinity, repeatDelay: 2 }}
                  className="absolute top-1/2 -translate-y-1/2 w-2 h-2 rounded-full bg-black"
                />
              </motion.div>
            )}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
};

// Interactive Input Demo - Shows EXACT UI fields from SchemaRunner
const MockInputsDemo = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });
  const [activeType, setActiveType] = useState("str");
  const [demoValues, setDemoValues] = useState({
    str: "",
    int: "",
    float: "",
    path: ""
  });
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadStats, setUploadStats] = useState({ loaded: 0, total: 2457600, speed: 0 });

  // Exact CSS classes from SchemaRunner.jsx
  const inputFieldCls = "w-full rounded-lg border border-slate-300/80 bg-white px-3 py-2 text-[15px] placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-300/60 focus:border-slate-400 transition";
  const inputFieldSmCls = "w-full rounded-lg border border-slate-300/80 bg-white px-2.5 py-1.5 text-[14px] placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-300/60 focus:border-slate-400 transition";
  const labelCls = "block text-[12px] font-medium text-slate-600 mb-1 flex items-center gap-1";

  const types = [
    { key: "str", label: "str", icon: Type, paramName: "name", color: "text-purple-600", bg: "bg-purple-500" },
    { key: "int", label: "int", icon: Hash, paramName: "count", color: "text-blue-600", bg: "bg-blue-500" },
    { key: "float", label: "float", icon: Sparkles, paramName: "price", color: "text-cyan-600", bg: "bg-cyan-500" },
    { key: "path", label: "Path", icon: Upload, paramName: "csv_file", color: "text-emerald-600", bg: "bg-emerald-500" },
  ];

  const activeTypeData = types.find(t => t.key === activeType);

  // Helpers from SchemaRunner
  const prettyBytes = (n) => {
    const units = ["B", "KB", "MB", "GB"];
    let i = 0, v = Math.max(0, n);
    while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
    return `${v.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
  };
  const fmtETA = (s) => s == null ? "—" : `${Math.floor(s/60)}m${String(Math.floor(s%60)).padStart(2, "0")}s`;

  // Simulate file upload with realistic progress
  const simulateUpload = () => {
    setIsUploading(true);
    setUploadProgress(0);
    setUploadStats({ loaded: 0, total: 2457600, speed: 0 });

    let loaded = 0;
    const total = 2457600; // 2.4 MB
    const interval = setInterval(() => {
      const increment = Math.random() * 300000 + 100000; // 100-400 KB per tick
      loaded = Math.min(loaded + increment, total);
      const percent = (loaded / total) * 100;
      const speed = increment * 5; // speed per second
      const remaining = (total - loaded) / speed;

      setUploadProgress(percent);
      setUploadStats({ loaded, total, speed, eta: remaining });

      if (loaded >= total) {
        clearInterval(interval);
        setTimeout(() => {
          setIsUploading(false);
          setDemoValues(v => ({ ...v, path: "uploads/data_2024.csv" }));
        }, 300);
      }
    }, 200);
  };

  const resetUpload = () => {
    setDemoValues(v => ({ ...v, path: "" }));
    setUploadProgress(0);
    setIsUploading(false);
  };

  return (
    <div ref={ref} className="w-full">
      <motion.div
        initial={{ opacity: 0, y: 30 }}
        animate={isInView ? { opacity: 1, y: 0 } : {}}
        transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
        className="bg-white rounded-2xl border border-neutral-200 shadow-xl shadow-black/5 overflow-hidden"
      >
        {/* Type Selector Tabs */}
        <div className="flex border-b border-neutral-100 bg-neutral-50/50 p-2 gap-1">
          {types.map((t, i) => (
            <motion.button
              key={t.key}
              initial={{ opacity: 0, y: -10 }}
              animate={isInView ? { opacity: 1, y: 0 } : {}}
              transition={{ delay: i * 0.05, duration: 0.3 }}
              onClick={() => setActiveType(t.key)}
              className={cls(
                "flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-sm font-semibold transition-all duration-300",
                activeType === t.key
                  ? `${t.bg} text-white shadow-lg`
                  : "text-neutral-500 hover:bg-neutral-100"
              )}
            >
              <t.icon size={16} />
              <span className="font-mono">{t.label}</span>
            </motion.button>
          ))}
        </div>

        <div className="grid lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-neutral-100">
          {/* Left: Code */}
          <div className="p-6">
            <div className="text-[10px] font-bold text-neutral-400 uppercase tracking-wider mb-3">Python Code</div>
            <motion.div
              key={`code-${activeType}`}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.3 }}
              className="p-4 rounded-xl bg-[#282c34] font-mono text-sm leading-relaxed"
            >
              <div>
                <span className="text-[#c678dd]">from</span>
                <span className="text-[#abb2bf]"> pathlib </span>
                <span className="text-[#c678dd]">import</span>
                <span className="text-[#e5c07b]"> Path</span>
              </div>
              <div className="mt-2">
                <span className="text-[#c678dd]">def</span>
                <span className="text-[#61afef]"> main</span>
                <span className="text-[#abb2bf]">(</span>
                <span className="text-[#e06c75]">{activeTypeData?.paramName}</span>
                <span className="text-[#abb2bf]">: </span>
                <span className="text-[#e5c07b]">{activeTypeData?.label}</span>
                <span className="text-[#abb2bf]">):</span>
              </div>
              <div className="text-[#5c6370] ml-4">"""Process input."""</div>
              <div className="ml-4">
                <span className="text-[#c678dd]">print</span>
                <span className="text-[#abb2bf]">(</span>
                <span className="text-[#98c379]">f"Received: </span>
                <span className="text-[#abb2bf]">{"{"}</span>
                <span className="text-[#e06c75]">{activeTypeData?.paramName}</span>
                <span className="text-[#abb2bf]">{"}"}</span>
                <span className="text-[#98c379]">"</span>
                <span className="text-[#abb2bf]">)</span>
              </div>
            </motion.div>
          </div>

          {/* Right: Generated UI - EXACT SchemaRunner styles */}
          <div className="p-6">
            <div className="text-[10px] font-bold text-neutral-400 uppercase tracking-wider mb-3">Generated UI</div>

            <motion.div
              key={`field-${activeType}`}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3 }}
              className="space-y-4 p-4 rounded-lg bg-white border border-slate-200"
            >
              {/* String Input - EXACT from SchemaRunner */}
              {activeType === "str" && (
                <div>
                  <label className={labelCls}>
                    <span>name</span>
                    <span className="group relative ml-1 inline-flex h-4 w-4 items-center justify-center rounded-full border border-slate-300 text-[10px] leading-none text-slate-600 cursor-help select-none">
                      i
                    </span>
                  </label>
                  <input
                    type="text"
                    value={demoValues.str}
                    onChange={(e) => setDemoValues(v => ({ ...v, str: e.target.value }))}
                    placeholder=""
                    className={inputFieldCls}
                  />
                </div>
              )}

              {/* Integer Input - EXACT from SchemaRunner */}
              {activeType === "int" && (
                <div>
                  <label className={labelCls}>
                    <span>count</span>
                    <span className="group relative ml-1 inline-flex h-4 w-4 items-center justify-center rounded-full border border-slate-300 text-[10px] leading-none text-slate-600 cursor-help select-none">
                      i
                    </span>
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    pattern="^-?\d*$"
                    value={demoValues.int}
                    onChange={(e) => {
                      const val = e.target.value.replace(/\s+/g, "");
                      if (val === "" || /^-?\d*$/.test(val)) {
                        setDemoValues(v => ({ ...v, int: val }));
                      }
                    }}
                    placeholder="Ex: 0, 42, -3"
                    className={inputFieldSmCls}
                  />
                </div>
              )}

              {/* Float Input - EXACT from SchemaRunner */}
              {activeType === "float" && (
                <div>
                  <label className={labelCls}>
                    <span>price</span>
                    <span className="group relative ml-1 inline-flex h-4 w-4 items-center justify-center rounded-full border border-slate-300 text-[10px] leading-none text-slate-600 cursor-help select-none">
                      i
                    </span>
                  </label>
                  <input
                    type="text"
                    inputMode="decimal"
                    pattern="^-?\d*(?:[.,]\d*)?$"
                    value={demoValues.float}
                    onChange={(e) => {
                      const val = e.target.value.replace(/\s+/g, "");
                      if (val === "" || /^-?\d*$/.test(val) || /^-?\d*(?:[.,]\d*)?$/.test(val)) {
                        setDemoValues(v => ({ ...v, float: val }));
                      }
                    }}
                    placeholder="Ex: 3,14 ou 3.14"
                    className={inputFieldSmCls}
                  />
                </div>
              )}

              {/* FilePath Input - EXACT from SchemaRunner */}
              {activeType === "path" && (
                <div>
                  <label className={labelCls}>
                    <span>csv_file</span>
                    <span className="group relative ml-1 inline-flex h-4 w-4 items-center justify-center rounded-full border border-slate-300 text-[10px] leading-none text-slate-600 cursor-help select-none">
                      i
                    </span>
                  </label>
                  <div className="space-y-2">
                    {/* File input */}
                    <input
                      type="file"
                      className="block w-full text-sm file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-medium file:bg-slate-100 file:text-slate-700 hover:file:bg-slate-200 cursor-pointer"
                      onClick={(e) => {
                        e.preventDefault();
                        if (!isUploading && !demoValues.path) simulateUpload();
                      }}
                    />

                    {/* Progress bar - EXACT from SchemaRunner */}
                    {isUploading && (
                      <div className="space-y-1">
                        <div className="h-2 w-full bg-slate-200 rounded overflow-hidden">
                          <motion.div
                            className="h-2 bg-blue-500 transition-all"
                            style={{ width: `${Math.min(100, uploadProgress)}%` }}
                          />
                        </div>
                        <div className="flex items-center justify-between">
                          <div className="text-[11px] text-slate-600">
                            {prettyBytes(uploadStats.loaded)} / {prettyBytes(uploadStats.total)} • {prettyBytes(uploadStats.speed)}/s • ETA {fmtETA(uploadStats.eta)}
                          </div>
                          <button
                            type="button"
                            onClick={resetUpload}
                            className="px-2 py-0.5 text-[11px] font-medium text-red-600 bg-red-50 hover:bg-red-100 rounded transition-colors"
                          >
                            Stop
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Success state - EXACT from SchemaRunner */}
                    <div className="text-xs text-slate-500">
                      {demoValues.path ? (
                        <span className="flex items-center gap-2">
                          <span>Uploaded and usable ✓</span>
                          <button onClick={resetUpload} className="text-red-500 hover:underline">Clear</button>
                        </span>
                      ) : !isUploading ? (
                        <span className="text-slate-400">No file selected.</span>
                      ) : null}
                    </div>
                  </div>
                </div>
              )}
            </motion.div>

            {/* Type description */}
            <motion.div
              key={`desc-${activeType}`}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.3, delay: 0.15 }}
              className="mt-4 p-3 rounded-lg bg-slate-50 border border-slate-100"
            >
              <div className="flex items-center gap-2 text-xs text-slate-600">
                <activeTypeData.icon size={14} className={activeTypeData?.color} />
                <span className="font-mono font-semibold">{activeTypeData?.label}</span>
                <span className="text-slate-400">→</span>
                <span>
                  {activeType === "str" && "Text input field"}
                  {activeType === "int" && "Integer with numeric keyboard"}
                  {activeType === "float" && "Decimal (. or , separator)"}
                  {activeType === "path" && "File upload with progress"}
                </span>
              </div>
            </motion.div>
          </div>
        </div>
      </motion.div>
    </div>
  );
};

// Code to API Animation
const CodeToAPIGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  return (
    <div ref={ref} className="relative h-40 w-full flex items-center justify-center gap-6 md:gap-10">
      {/* Code block */}
      <motion.div
        initial={{ opacity: 0, x: -30, scale: 0.9 }}
        animate={isInView ? { opacity: 1, x: 0, scale: 1 } : {}}
        transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
        className="relative"
      >
        <div className="w-28 h-28 md:w-32 md:h-32 rounded-2xl bg-neutral-100 border border-neutral-200 p-3 font-mono text-[9px] md:text-[10px] leading-tight text-neutral-500 overflow-hidden shadow-sm">
          <motion.div
            animate={isInView ? { opacity: [0.6, 1, 0.6] } : {}}
            transition={{ duration: 2.5, repeat: Infinity }}
          >
            <span className="text-black font-semibold">def</span> main(x):<br />
            &nbsp;&nbsp;<span className="text-neutral-400">"""Process"""</span><br />
            &nbsp;&nbsp;<span className="text-black">return</span> result
          </motion.div>
        </div>
        <motion.div
          initial={{ scale: 0 }}
          animate={isInView ? { scale: 1 } : {}}
          transition={{ delay: 0.4, duration: 0.3, type: "spring" }}
          className="absolute -top-2 -right-2 w-6 h-6 rounded-full bg-black flex items-center justify-center shadow-lg"
        >
          <Terminal size={12} className="text-white" />
        </motion.div>
      </motion.div>

      {/* Arrow with animated dots */}
      <div className="flex items-center gap-2">
        {[0, 1, 2].map((i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, scale: 0 }}
            animate={isInView ? { opacity: [0.3, 1, 0.3], scale: 1 } : {}}
            transition={{ delay: 0.6 + i * 0.1, duration: 1.2, repeat: Infinity, repeatDelay: 0.5 }}
            className="w-2 h-2 rounded-full bg-black"
          />
        ))}
      </div>

      {/* Results */}
      <motion.div
        initial={{ opacity: 0, x: 30, scale: 0.9 }}
        animate={isInView ? { opacity: 1, x: 0, scale: 1 } : {}}
        transition={{ delay: 0.3, duration: 0.6, ease: EASE_OUT_EXPO }}
        className="flex flex-col gap-2"
      >
        <motion.div
          whileHover={{ scale: 1.05, x: 5 }}
          className="h-10 md:h-12 w-24 md:w-28 rounded-xl bg-black text-white text-xs font-bold flex items-center justify-center gap-2 shadow-lg"
        >
          <Globe size={14} /> API
        </motion.div>
        <motion.div
          whileHover={{ scale: 1.05, x: 5 }}
          className="h-10 md:h-12 w-24 md:w-28 rounded-xl bg-white border border-neutral-200 text-xs font-bold flex items-center justify-center gap-2 text-black shadow-sm"
        >
          <Layers size={14} /> UI
        </motion.div>
        <motion.div
          whileHover={{ scale: 1.05, x: 5 }}
          className="h-10 md:h-12 w-24 md:w-28 rounded-xl bg-neutral-100 border border-neutral-200 text-xs font-bold flex items-center justify-center gap-2 text-neutral-600"
        >
          <Code2 size={14} /> SDKs
        </motion.div>
      </motion.div>
    </div>
  );
};

// Output File Animation
const OutputFileGraphic = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  return (
    <div ref={ref} className="relative h-32 w-full flex items-center justify-center">
      <motion.div
        initial={{ opacity: 0, scale: 0.8 }}
        animate={isInView ? { opacity: 1, scale: 1 } : {}}
        transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
        className="relative"
      >
        {/* File icon */}
        <motion.div
          animate={isInView ? { y: [0, -5, 0] } : {}}
          transition={{ duration: 2, repeat: Infinity }}
          className="w-20 h-24 bg-white rounded-xl border border-neutral-200 shadow-lg relative overflow-hidden"
        >
          <div className="absolute top-0 right-0 w-6 h-6 bg-neutral-100 border-l border-b border-neutral-200" />
          <div className="p-3 pt-8 space-y-1.5">
            <div className="h-1.5 w-full bg-neutral-100 rounded" />
            <div className="h-1.5 w-3/4 bg-neutral-100 rounded" />
            <div className="h-1.5 w-full bg-neutral-100 rounded" />
            <div className="h-1.5 w-1/2 bg-neutral-100 rounded" />
          </div>
        </motion.div>

        {/* Download arrow */}
        <motion.div
          initial={{ y: -20, opacity: 0 }}
          animate={isInView ? { y: [0, 5, 0], opacity: 1 } : {}}
          transition={{ delay: 0.5, duration: 1.5, repeat: Infinity }}
          className="absolute -bottom-4 left-1/2 -translate-x-1/2"
        >
          <Download size={20} className="text-black" />
        </motion.div>

        {/* Checkmark */}
        <motion.div
          initial={{ scale: 0 }}
          animate={isInView ? { scale: 1 } : {}}
          transition={{ delay: 0.6, type: "spring", stiffness: 500 }}
          className="absolute -top-2 -right-2 w-6 h-6 rounded-full bg-black flex items-center justify-center shadow-md"
        >
          <Check size={12} className="text-white" />
        </motion.div>
      </motion.div>
    </div>
  );
};

// Mock Requirements Panel - Illustration of the editor panel
const MockRequirementsPanel = () => {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });
  const [step, setStep] = useState(0);

  // Auto-advance steps for demo
  useEffect(() => {
    if (!isInView) return;
    const timer = setInterval(() => {
      setStep(s => (s + 1) % 4);
    }, 2500);
    return () => clearInterval(timer);
  }, [isInView]);

  const packages = [
    { name: "numpy", version: "2.1.1", valid: true },
    { name: "pandas", version: "2.2.3", valid: true },
    { name: step >= 2 ? "requests" : "", version: step >= 3 ? "2.32.3" : "", valid: step >= 3, typing: step === 2 || step === 3 },
  ];

  return (
    <div ref={ref} className="w-full max-w-md mx-auto">
      <motion.div
        initial={{ opacity: 0, y: 30, scale: 0.95 }}
        animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
        transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
        className="bg-white rounded-2xl border border-neutral-200 shadow-xl shadow-black/5 overflow-hidden"
      >
        {/* Panel Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-neutral-100 bg-white">
          <div className="flex items-center gap-2">
            <Box size={18} className="text-neutral-900" />
            <h3 className="text-sm font-bold tracking-tight text-neutral-900">Project Requirements</h3>
          </div>
          <ChevronDown size={18} className="text-neutral-400" />
        </div>

        <div className="p-5 space-y-5">
          {/* Python Runtime */}
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Terminal size={14} className="text-neutral-400" />
              <label className="text-[10px] font-bold uppercase tracking-wider text-neutral-500">Runtime</label>
            </div>
            <div className="relative">
              <input
                type="text"
                readOnly
                value="3.11.9"
                className="w-full bg-emerald-50/50 border border-emerald-500 ring-1 ring-emerald-500/20 text-neutral-900 rounded-lg px-3 py-2 pl-9 text-sm font-mono font-medium"
              />
              <div className="absolute left-3 top-2.5 text-neutral-400 pointer-events-none text-xs font-mono">py</div>
              <div className="absolute right-3 top-2.5 text-emerald-500">
                <CheckCircle2 size={16} />
              </div>
            </div>
          </div>

          <div className="h-px bg-neutral-100 w-full" />

          {/* Dependencies */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <label className="text-[10px] font-bold uppercase tracking-wider text-neutral-500">Dependencies</label>
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                className="flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold bg-neutral-50 hover:bg-black text-neutral-600 hover:text-white transition-all border border-neutral-200 hover:border-black"
              >
                <Plus size={10} /> Add Package
              </motion.button>
            </div>

            <div className="space-y-2">
              {packages.map((pkg, idx) => (
                <motion.div
                  key={idx}
                  initial={idx === 2 && step < 2 ? { opacity: 0, height: 0 } : { opacity: 1 }}
                  animate={idx === 2 && step < 2 ? { opacity: 0, height: 0 } : { opacity: 1, height: "auto" }}
                  className="flex gap-2 items-center"
                >
                  {/* Package name input */}
                  <div className="relative flex-1">
                    <input
                      type="text"
                      readOnly
                      value={pkg.name}
                      placeholder="package"
                      className={`w-full bg-neutral-50 border text-neutral-900 rounded-lg px-3 py-2 text-sm font-medium transition-all ${
                        pkg.name && pkg.valid ? "border-emerald-500 ring-1 ring-emerald-500/20 bg-emerald-50/50" :
                        pkg.name ? "border-neutral-300" : "border-neutral-200"
                      } ${pkg.typing && step === 2 ? "border-black ring-1 ring-black" : ""}`}
                    />
                    {pkg.name && pkg.valid && (
                      <div className="absolute right-2.5 top-2.5 text-emerald-500">
                        <CheckCircle2 size={14} />
                      </div>
                    )}
                  </div>

                  {/* Version input */}
                  <div className="relative w-24">
                    <input
                      type="text"
                      readOnly
                      value={pkg.version}
                      placeholder="version"
                      className={`w-full bg-neutral-50 border text-neutral-900 rounded-lg px-3 py-2 text-sm font-medium transition-all ${
                        pkg.version && pkg.valid ? "border-emerald-500 ring-1 ring-emerald-500/20 bg-emerald-50/50" :
                        pkg.version ? "border-neutral-300" : "border-neutral-200"
                      } ${pkg.typing && step === 3 ? "border-black ring-1 ring-black" : ""}`}
                    />
                  </div>

                  {/* Delete button */}
                  <button className="text-neutral-300 hover:text-rose-500 transition-colors p-1">
                    <Trash2 size={14} />
                  </button>
                </motion.div>
              ))}
            </div>

            {/* Typing indicator */}
            {(step === 2 || step === 3) && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="mt-3 flex items-center gap-2 text-xs text-neutral-500"
              >
                <motion.div
                  animate={{ opacity: [0.3, 1, 0.3] }}
                  transition={{ duration: 1, repeat: Infinity }}
                  className="w-1.5 h-4 bg-black rounded-full"
                />
                <span>{step === 2 ? "Typing package name..." : "Typing version..."}</span>
              </motion.div>
            )}
          </div>
        </div>

        {/* Bottom gradient */}
        <div className="h-1.5 w-full bg-gradient-to-r from-neutral-100 via-white to-neutral-100" />
      </motion.div>

      {/* Feature callouts */}
      <div className="mt-6 grid grid-cols-3 gap-3">
        {[
          { icon: CheckCircle2, label: "Auto-validation", color: "text-emerald-500" },
          { icon: Zap, label: "PyPI lookup", color: "text-amber-500" },
          { icon: Lock, label: "Version lock", color: "text-blue-500" },
        ].map((item, i) => (
          <motion.div
            key={item.label}
            initial={{ opacity: 0, y: 10 }}
            animate={isInView ? { opacity: 1, y: 0 } : {}}
            transition={{ delay: 0.4 + i * 0.1, duration: 0.4 }}
            className="flex flex-col items-center gap-1.5 p-3 rounded-xl bg-neutral-50 border border-neutral-100"
          >
            <item.icon size={16} className={item.color} />
            <span className="text-[10px] font-semibold text-neutral-600">{item.label}</span>
          </motion.div>
        ))}
      </div>
    </div>
  );
};

/* -------------------- UI Components -------------------- */

function CodeBlock({ code, label = "CODE", language = "python" }) {
  const [copied, setCopied] = useState(false);
  const containerRef = React.useRef(null);
  const codeRef = React.useRef(null);
  const isInView = useInView(containerRef, { once: true, margin: "-5%" });
  const [highlighted, setHighlighted] = useState("");

  // Highlight code on mount/change
  useEffect(() => {
    if (code) {
      // For plaintext, just escape HTML and return
      if (language === "plaintext" || language === "text") {
        const escaped = code
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;");
        setHighlighted(escaped);
        return;
      }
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
    <motion.div
      ref={containerRef}
      initial={{ opacity: 0, y: 20, scale: 0.98 }}
      animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
      transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
      className="group relative overflow-hidden rounded-2xl border border-neutral-800 bg-[#282c34] shadow-xl shadow-black/20 transition-all duration-300 hover:shadow-2xl hover:shadow-black/30 hover:border-neutral-700"
    >
      {/* Header - Dark theme */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-neutral-700/50 bg-[#21252b]">
        <div className="flex items-center gap-3">
          <div className="flex gap-1.5">
            <div className="w-3 h-3 rounded-full bg-[#ff5f56] shadow-sm shadow-red-500/30" />
            <div className="w-3 h-3 rounded-full bg-[#ffbd2e] shadow-sm shadow-yellow-500/30" />
            <div className="w-3 h-3 rounded-full bg-[#27ca40] shadow-sm shadow-green-500/30" />
          </div>
          <span className="text-[11px] font-mono font-semibold text-neutral-400 uppercase tracking-wider">{label}</span>
        </div>
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={doCopy}
          className="flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg text-neutral-400 hover:bg-white/10 hover:text-white transition-all"
        >
          {copied ? <Check size={14} className="text-emerald-400" /> : <Copy size={14} />}
          {copied ? "Copied!" : "Copy"}
        </motion.button>
      </div>

      {/* Code content with syntax highlighting */}
      <pre className="overflow-x-auto p-5 text-[13px] md:text-sm leading-relaxed">
        <code
          ref={codeRef}
          className="font-mono hljs"
          dangerouslySetInnerHTML={{ __html: highlighted }}
        />
      </pre>
    </motion.div>
  );
}

function FeatureCard({ title, children, icon: Icon, index = 0 }) {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40, scale: 0.95 }}
      animate={isInView ? { opacity: 1, y: 0, scale: 1 } : {}}
      transition={{ duration: 0.6, delay: index * 0.1, ease: EASE_OUT_EXPO }}
      className="group relative rounded-3xl border border-neutral-200 bg-white p-6 md:p-8 transition-all duration-500 hover:border-neutral-300 hover:shadow-[0_20px_60px_-15px_rgba(0,0,0,0.1)]"
    >
      {/* Background decoration */}
      <div className="absolute inset-0 bg-gradient-to-br from-neutral-50 to-white opacity-0 group-hover:opacity-100 transition-opacity duration-500 rounded-3xl" />

      {/* Large background icon */}
      {Icon && (
        <div className="absolute right-4 top-4 opacity-[0.03] group-hover:opacity-[0.06] transition-all duration-700 transform group-hover:scale-110 group-hover:-rotate-6 pointer-events-none">
          <Icon size={100} strokeWidth={1} />
        </div>
      )}

      <div className="relative z-10">
        {Icon && (
          <motion.div
            whileHover={{ scale: 1.05, rotate: -5 }}
            className="mb-5 inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-neutral-100 text-black ring-1 ring-neutral-200/50 group-hover:bg-black group-hover:text-white group-hover:ring-0 transition-all duration-400"
          >
            <Icon size={22} strokeWidth={1.5} />
          </motion.div>
        )}

        <h3 className="text-xl md:text-2xl font-semibold tracking-tight text-black mb-4">
          {title}
        </h3>
        <div className="text-neutral-500 leading-relaxed">
          {children}
        </div>
      </div>
    </motion.div>
  );
}

// Code Pattern Example - Shows code + generated inputs side by side
function CodePatternExample({ title, description, code, inputs, templateLink, isFilePath = false }) {
  const ref = React.useRef(null);
  const isInView = useInView(ref, { once: true, margin: "-10%" });
  const [highlighted, setHighlighted] = useState("");

  // CSS classes from SchemaRunner
  const inputFieldCls = "w-full rounded-lg border border-slate-300/80 bg-white px-3 py-2 text-[15px] placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-300/60 focus:border-slate-400 transition";
  const inputFieldSmCls = "w-full rounded-lg border border-slate-300/80 bg-white px-2.5 py-1.5 text-[14px] placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-300/60 focus:border-slate-400 transition";
  const labelCls = "block text-[12px] font-medium text-slate-600 mb-1 flex items-center gap-1";

  useEffect(() => {
    if (code) {
      try {
        const result = hljs.highlight(code, { language: "python" });
        setHighlighted(result.value);
      } catch {
        setHighlighted(code);
      }
    }
  }, [code]);

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 30 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
      className="rounded-2xl border border-neutral-200 bg-white overflow-hidden shadow-sm hover:shadow-lg transition-shadow duration-300"
    >
      {/* Header */}
      <div className="px-6 py-4 border-b border-neutral-100 bg-neutral-50/50">
        <h4 className="font-semibold text-black">{title}</h4>
        <p className="text-sm text-neutral-500 mt-0.5">{description}</p>
      </div>

      <div className="grid lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-neutral-100">
        {/* Left: Code */}
        <div className="p-5">
          <div className="flex items-center gap-2 mb-3">
            <FileCode size={14} className="text-neutral-400" />
            <span className="text-[10px] font-bold text-neutral-400 uppercase tracking-wider">Python Code</span>
          </div>
          <div className="rounded-xl bg-[#282c34] overflow-hidden">
            <div className="flex items-center gap-1.5 px-4 py-2.5 border-b border-neutral-700/30">
              <div className="w-2.5 h-2.5 rounded-full bg-[#ff5f56]" />
              <div className="w-2.5 h-2.5 rounded-full bg-[#ffbd2e]" />
              <div className="w-2.5 h-2.5 rounded-full bg-[#27ca40]" />
            </div>
            <pre className="p-4 text-[13px] leading-relaxed overflow-x-auto">
              <code className="font-mono hljs" dangerouslySetInnerHTML={{ __html: highlighted }} />
            </pre>
          </div>
        </div>

        {/* Right: Generated UI */}
        <div className="p-5">
          <div className="flex items-center gap-2 mb-3">
            <Layers size={14} className="text-neutral-400" />
            <span className="text-[10px] font-bold text-neutral-400 uppercase tracking-wider">Generated UI</span>
          </div>

          <div className="space-y-4 p-4 rounded-xl bg-white border border-slate-200">
            {inputs.map((input, idx) => (
              <div key={idx}>
                <label className={labelCls}>
                  <span>{input.name}</span>
                  {input.description && (
                    <span
                      className="group relative ml-1 inline-flex h-4 w-4 items-center justify-center rounded-full border border-slate-300 text-[10px] leading-none text-slate-600 cursor-help select-none"
                      title={input.description}
                    >
                      i
                    </span>
                  )}
                </label>

                {/* String input */}
                {input.type === "str" && (
                  <input
                    type="text"
                    readOnly
                    placeholder={input.placeholder}
                    className={inputFieldCls}
                  />
                )}

                {/* Integer input */}
                {input.type === "int" && (
                  <input
                    type="text"
                    readOnly
                    placeholder={input.placeholder}
                    className={inputFieldSmCls}
                  />
                )}

                {/* Float input */}
                {input.type === "float" && (
                  <input
                    type="text"
                    readOnly
                    placeholder={input.placeholder}
                    className={inputFieldSmCls}
                  />
                )}

                {/* Path/File input */}
                {input.type === "Path" && (
                  <div className="space-y-2">
                    <input
                      type="file"
                      className="block w-full text-sm file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-medium file:bg-slate-100 file:text-slate-700 hover:file:bg-slate-200 cursor-pointer"
                      onClick={(e) => e.preventDefault()}
                    />
                    <div className="text-xs text-slate-400">No file selected.</div>
                  </div>
                )}
              </div>
            ))}

            {/* Run button preview */}
            <div className="pt-2 border-t border-slate-100">
              <button className="w-full py-2.5 px-4 bg-black text-white text-sm font-semibold rounded-lg opacity-50 cursor-not-allowed">
                Run Function
              </button>
            </div>
          </div>

          {/* Mapping explanation */}
          <div className="mt-3 flex items-center gap-2 text-xs text-neutral-500">
            <ArrowRight size={12} className="text-neutral-400" />
            <span>
              <code className="px-1 py-0.5 bg-neutral-100 rounded font-mono text-[10px]">{inputs[0]?.name}: {inputs[0]?.type}</code>
              {" → "}
              {inputs[0]?.type === "str" && "Text input"}
              {inputs[0]?.type === "int" && "Numeric input"}
              {inputs[0]?.type === "float" && "Decimal input"}
              {inputs[0]?.type === "Path" && "File upload"}
            </span>
          </div>
        </div>
      </div>

      {/* Footer with CTA */}
      <div className="px-6 py-4 border-t border-neutral-100 bg-neutral-50/30 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs text-neutral-500">
          <CheckCircle2 size={14} className="text-emerald-500" />
          <span>Ready to use</span>
        </div>
        <Link to={templateLink}>
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="px-4 py-2 rounded-full bg-black text-white text-sm font-medium hover:bg-neutral-800 transition-colors flex items-center gap-2"
          >
            Load Template
            <ArrowRight size={14} />
          </motion.button>
        </Link>
      </div>
    </motion.div>
  );
}

function ExampleTabs({ tabs }) {
  const [active, setActive] = useState(tabs[0].key);
  const current = useMemo(() => tabs.find(t => t.key === active), [tabs, active]);

  return (
    <div>
      {/* Tab buttons */}
      <div className="flex flex-wrap gap-2 mb-6 p-1.5 bg-neutral-100/50 rounded-full w-fit border border-neutral-200/60">
        {tabs.map(t => (
          <motion.button
            key={t.key}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => setActive(t.key)}
            className={cls(
              "px-4 py-2 text-sm font-medium rounded-full transition-all duration-300",
              active === t.key
                ? "bg-white text-black shadow-sm ring-1 ring-black/5"
                : "text-neutral-500 hover:text-neutral-700 hover:bg-neutral-200/50"
            )}
          >
            {t.label}
          </motion.button>
        ))}
      </div>

      {/* Tab content */}
      <motion.div
        key={active}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: EASE_OUT_EXPO }}
        className="min-h-[200px]"
      >
        {current?.description && (
          <div className="flex items-start gap-3 mb-5 text-neutral-600 bg-neutral-50 p-4 rounded-xl border border-neutral-100">
            <Terminal size={16} className="text-neutral-400 mt-0.5 shrink-0" />
            <p className="text-sm leading-relaxed">{current.description}</p>
          </div>
        )}
        <CodeBlock code={current.code} label={`${current.label}.py`} />
        {current.cta && (
          <div className="mt-5 flex justify-end">
            {current.cta}
          </div>
        )}
      </motion.div>
    </div>
  );
}

function RightNav({ items }) {
  return (
    <nav className="hidden xl:block sticky top-24 h-fit">
      <motion.div
        initial={{ opacity: 0, x: 20 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ delay: 0.3, duration: 0.5, ease: EASE_OUT_EXPO }}
        className="rounded-2xl border border-neutral-200 bg-white/80 backdrop-blur-sm p-5 shadow-sm"
      >
        <div className="text-xs font-bold text-neutral-400 uppercase tracking-widest mb-4 flex items-center gap-2">
          <Layers size={14} /> On this page
        </div>
        <ul className="space-y-1">
          {items.map((it, i) => (
            <motion.li
              key={it.href}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.4 + i * 0.05, duration: 0.3 }}
            >
              <a
                href={it.href}
                className="block rounded-lg px-3 py-2 text-sm text-neutral-600 transition-all hover:bg-neutral-50 hover:text-black hover:pl-4 border-l-2 border-transparent hover:border-black"
              >
                {it.label}
              </a>
            </motion.li>
          ))}
        </ul>
      </motion.div>
    </nav>
  );
}

function ShinyLLMCopyButton({ text }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy"); } catch {}
      document.body.removeChild(ta);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <motion.button
      whileHover={{ scale: 1.02, y: -2 }}
      whileTap={{ scale: 0.96 }}
      onClick={copy}
      className="relative overflow-hidden inline-flex items-center justify-center gap-2 px-5 py-3 rounded-full bg-black text-white font-semibold text-sm shadow-[0_10px_40px_-10px_rgba(0,0,0,0.4)] transition-all btn-ripple"
    >
      {copied ? <CheckCircle2 size={16} className="text-emerald-400" /> : <Cpu size={16} />}
      <span>{copied ? "Prompt Copied!" : "Copy LLM Context"}</span>
    </motion.button>
  );
}

/* -------------------- Main Page Component -------------------- */

export default function HowToFunctionPage() {
  const navigate = useNavigate();

  // Code examples
  const quickstart = `def main(name: str):
    print(f"Hello {name}!")`;

  const exStr = `def main(url: str):
    """Print the URL."""
    print(f"Received URL: {url}")`;

  const exInt = `def main(count: int):
    """Repeat a message 'count' times."""
    for i in range(count):
        print(f"Hello number {i + 1}")`;

  const exFloat = `def main(price: float):
    """Apply a 20% tax to a price."""
    total = price * 1.2
    print(f"Price with tax: {total:.2f}")`;

  const exFile = `import csv
from pathlib import Path

def main(csv_path: Path):
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    size = csv_path.stat().st_size
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)

    print(f"File: {csv_path.name}")
    print(f"Size: {size} bytes")
    print(f"Number of rows: {len(rows)}")`;

  const exReturnFile = `import csv, random, os, tempfile

def main():
    """Generate a small random CSV file and return its path."""
    tmp_path = os.path.join(tempfile.gettempdir(), "random_data.csv")
    with open(tmp_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "value"])
        for i in range(10):
            writer.writerow([i + 1, random.randint(0, 100)])

    print(f"Generated CSV: {tmp_path}")
    return tmp_path`;

  // Advanced fields() examples
  const exFieldsStatic = `def fields():
    return {
        "language": {
            "type": "select",
            "options": ["English", "French", "Spanish", "German"],
            "description": "Output language for translation"
        }
    }

def main(text: str, language: str):
    """Translate text to the selected language."""
    print(f"Translating to {language}...")
    # Your translation logic here
    return f"[{language}] {text}"`;

  const exFieldsDynamic = `def fields():
    return {
        "category": {
            "type": "select",
            "options": ["Fruits", "Vegetables", "Meats"],
            "description": "Select a food category"
        },
        "product": {
            "type": "select",
            "dependsOn": "category",  # Options depend on category
            "options": {
                "Fruits": ["Apple", "Banana", "Orange", "Mango"],
                "Vegetables": ["Carrot", "Tomato", "Onion", "Lettuce"],
                "Meats": ["Beef", "Chicken", "Pork", "Fish"]
            },
            "description": "Select a product"
        }
    }

def main(category: str, product: str):
    """Process the selected product."""
    print(f"Processing {product} from {category}")
    return f"{product} is in category {category}"`;

  // State for collapsible advanced fields section
  const [advancedFieldsOpen, setAdvancedFieldsOpen] = useState(false);

  const sections = [
    { href: "#quickstart", label: "QuickStart" },
    { href: "#how-it-works", label: "How it works" },
    { href: "#python-version", label: "Python version" },
    { href: "#requirements", label: "Requirements" },
    { href: "#types", label: "Parameter types" },
    { href: "#examples", label: "Examples" },
    { href: "#return-files", label: "Returning files" },
    { href: "#advanced-fields", label: "Advanced fields" },
  ];

  return (
    <Page hideHeader fullBleed>
      <div className="relative w-full min-h-screen bg-white selection:bg-black selection:text-white overflow-x-hidden">
        <GridPattern />

        {/* ==================== HERO ==================== */}
        <section className="relative min-h-[70vh] flex items-center pt-20 pb-16 md:pt-24 md:pb-24 overflow-hidden">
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
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-40"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                </span>
                <span className="tracking-wide">Documentation</span>
              </div>
            </motion.div>

            <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-10 lg:gap-16">
              {/* Title */}
              <div className="max-w-3xl">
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
                    How to Build on
                  </motion.span>
                  <motion.span
                    initial={{ opacity: 0, x: 20 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: 0.4, duration: 0.6 }}
                    className="relative inline-block"
                  >
                    <span className="text-shimmer">Functory</span>
                    <motion.span
                      initial={{ scaleX: 0 }}
                      animate={{ scaleX: 1 }}
                      transition={{ delay: 0.8, duration: 0.6, ease: EASE_OUT_EXPO }}
                      className="absolute -bottom-1 md:-bottom-2 left-0 right-0 h-1 md:h-1.5 bg-black origin-left"
                    />
                  </motion.span>
                </motion.h1>

                <motion.p
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.6, delay: 0.5, ease: EASE_OUT_EXPO }}
                  className="text-lg md:text-xl text-neutral-500 leading-relaxed max-w-2xl"
                >
                  Turn a simple Python script into a fully deployed API with a beautiful UI.
                  Follow these standards to ship instantly on our serverless infrastructure.
                </motion.p>
              </div>

              {/* LLM Copy Button */}
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: 0.7, ease: EASE_OUT_EXPO }}
                className="flex flex-col items-start lg:items-end gap-3"
              >
                <span className="text-xs text-neutral-400 font-medium">Building with AI?</span>
                <ShinyLLMCopyButton text={LLM_PROMPT} />
              </motion.div>
            </div>

            {/* Tags */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.9, ease: EASE_OUT_EXPO }}
              className="mt-12 flex flex-wrap gap-2"
            >
              {["Python Native", "v3.9+", "StdOut Logging", "FilePath I/O", "Auto SDK Gen"].map((tag, i) => (
                <motion.span
                  key={tag}
                  initial={{ opacity: 0, scale: 0.9 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: 1 + i * 0.05, duration: 0.3 }}
                  className="px-3 py-1.5 rounded-full border border-neutral-200 bg-white text-xs font-medium text-neutral-600 shadow-sm"
                >
                  {tag}
                </motion.span>
              ))}
            </motion.div>
          </div>
        </section>

        {/* ==================== MAIN CONTENT ==================== */}
        <div className="max-w-7xl mx-auto px-5 sm:px-6 pb-24 relative z-10">
          <div className="grid grid-cols-1 xl:grid-cols-[1fr,260px] gap-12 xl:gap-16">

            {/* Main content column */}
            <div className="space-y-24 md:space-y-32 min-w-0">

              {/* ========== SECTION: QuickStart ========== */}
              <section id="quickstart" className="scroll-mt-24 relative">
                <motion.span
                  initial={{ opacity: 0 }}
                  whileInView={{ opacity: 0.03 }}
                  viewport={{ once: true }}
                  className="absolute -top-16 -left-8 text-[12rem] md:text-[18rem] font-bold text-black tracking-tighter select-none pointer-events-none"
                >
                  01
                </motion.span>

                <SectionTitle
                  subtitle="Paste this code into the editor and you're live. Functory parses your function signature automatically."
                >
                  QuickStart
                </SectionTitle>

                <div className="relative z-10 space-y-8">
                  <WorkflowPipelineGraphic />
                  <CodeBlock code={quickstart} label="hello.py" />

                  <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true }}
                    transition={{ delay: 0.2, duration: 0.5, ease: EASE_OUT_EXPO }}
                    className="flex justify-end"
                  >
                    <Link to={`/create?template=${encodeURIComponent(quickstart)}`}>
                      <motion.button
                        whileHover={{ scale: 1.02, y: -2 }}
                        whileTap={{ scale: 0.96 }}
                        className="h-12 md:h-14 px-8 rounded-full font-semibold bg-black text-white shadow-[0_10px_40px_-10px_rgba(0,0,0,0.4)] transition-all flex items-center gap-2"
                      >
                        <Rocket size={18} />
                        Open in Editor
                      </motion.button>
                    </Link>
                  </motion.div>
                </div>
              </section>

              {/* ========== SECTION: How It Works ========== */}
              <section id="how-it-works" className="scroll-mt-24 relative">
                <motion.span
                  initial={{ opacity: 0 }}
                  whileInView={{ opacity: 0.03 }}
                  viewport={{ once: true }}
                  className="absolute -top-16 -right-8 text-[12rem] md:text-[18rem] font-bold text-black tracking-tighter select-none pointer-events-none"
                >
                  02
                </motion.span>

                <SectionTitle
                  subtitle="Write Python code once. We generate an API, a UI, and SDKs for every major language."
                >
                  How It Works
                </SectionTitle>

                <div className="relative z-10">
                  <motion.div
                    initial={{ opacity: 0, y: 40, scale: 0.95 }}
                    whileInView={{ opacity: 1, y: 0, scale: 1 }}
                    viewport={{ once: true }}
                    transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
                    className="p-6 md:p-10 rounded-3xl bg-neutral-50 border border-neutral-200"
                  >
                    <CodeToAPIGraphic />
                  </motion.div>

                  {/* Features grid */}
                  <div className="grid md:grid-cols-3 gap-5 mt-8">
                    {[
                      { icon: Terminal, title: "No Boilerplate", desc: "Just write main(). No Flask, no FastAPI, no configs." },
                      { icon: Zap, title: "Instant Deploy", desc: "Push code, get a production URL in seconds." },
                      { icon: Lock, title: "Secure Sandbox", desc: "Each run is isolated in its own micro-VM." },
                    ].map((item, i) => (
                      <FeatureCard key={item.title} title={item.title} icon={item.icon} index={i}>
                        <p className="text-sm">{item.desc}</p>
                      </FeatureCard>
                    ))}
                  </div>
                </div>
              </section>

              {/* ========== SECTION: Python Version ========== */}
              <section id="python-version" className="scroll-mt-24">
                <SectionTitle
                  number="1"
                  subtitle="We support modern Python versions for maximum compatibility."
                >
                  Python Version
                </SectionTitle>

                <motion.div
                  initial={{ opacity: 0, y: 30 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
                  className="flex flex-col md:flex-row items-start gap-4 p-6 rounded-2xl bg-blue-50 border border-blue-100"
                >
                  <div className="w-10 h-10 rounded-xl bg-blue-100 flex items-center justify-center shrink-0">
                    <Info size={20} className="text-blue-600" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-blue-900 mb-2">Supported Versions</p>
                    <p className="text-sm text-blue-800/80 leading-relaxed">
                      All modern Python 3.x versions from <strong>3.9</strong> to <strong>3.13</strong>.
                      Specify your target version in the configuration panel.
                    </p>
                    <div className="flex flex-wrap gap-2 mt-4">
                      {["3.9", "3.10", "3.11", "3.12", "3.13"].map(v => (
                        <span key={v} className="px-3 py-1 rounded-lg bg-blue-100 text-blue-700 text-xs font-mono font-semibold">
                          {v}
                        </span>
                      ))}
                    </div>
                  </div>
                </motion.div>
              </section>

              {/* ========== SECTION: Requirements ========== */}
              <section id="requirements" className="scroll-mt-24">
                <SectionTitle
                  number="2"
                  subtitle="Use the Requirements panel in the editor to manage your Python packages with smart validation."
                >
                  Dependencies
                </SectionTitle>

                <div className="relative z-10 space-y-10">
                  {/* Main grid: Explanation + Mock Panel */}
                  <div className="grid lg:grid-cols-2 gap-10 items-start">
                    {/* Left: Explanation */}
                    <motion.div
                      initial={{ opacity: 0, x: -20 }}
                      whileInView={{ opacity: 1, x: 0 }}
                      viewport={{ once: true }}
                      transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
                      className="space-y-6"
                    >
                      <div className="p-5 rounded-2xl bg-neutral-50 border border-neutral-200">
                        <h4 className="font-semibold text-black mb-3 flex items-center gap-2">
                          <Box size={18} className="text-neutral-600" />
                          Project Requirements Panel
                        </h4>
                        <p className="text-sm text-neutral-600 leading-relaxed mb-4">
                          In the editor, open the <strong>Project Requirements</strong> panel to configure your runtime and dependencies. The panel validates everything in real-time.
                        </p>
                        <div className="space-y-3">
                          {[
                            { label: "Runtime", desc: "Choose your Python version (3.9 - 3.13)" },
                            { label: "Package Name", desc: "Type a package name — we check PyPI instantly" },
                            { label: "Version", desc: "Pin a specific version for reproducibility" },
                          ].map((item, i) => (
                            <motion.div
                              key={item.label}
                              initial={{ opacity: 0, x: -10 }}
                              whileInView={{ opacity: 1, x: 0 }}
                              viewport={{ once: true }}
                              transition={{ delay: i * 0.1, duration: 0.3 }}
                              className="flex items-start gap-3"
                            >
                              <div className="w-6 h-6 rounded-lg bg-black text-white flex items-center justify-center text-xs font-bold shrink-0 mt-0.5">
                                {i + 1}
                              </div>
                              <div>
                                <span className="text-sm font-semibold text-black">{item.label}</span>
                                <p className="text-xs text-neutral-500">{item.desc}</p>
                              </div>
                            </motion.div>
                          ))}
                        </div>
                      </div>

                      {/* Validation features */}
                      <div className="grid grid-cols-2 gap-3">
                        {[
                          { icon: CheckCircle2, title: "Real-time Validation", desc: "Green border = valid package", color: "text-emerald-500", bg: "bg-emerald-50 border-emerald-100" },
                          { icon: AlertCircle, title: "Error Detection", desc: "Red border = issue found", color: "text-rose-500", bg: "bg-rose-50 border-rose-100" },
                          { icon: Sparkles, title: "Version Hints", desc: "Suggests latest compatible", color: "text-amber-500", bg: "bg-amber-50 border-amber-100" },
                          { icon: Lock, title: "Locked Versions", desc: "Pinned for reproducibility", color: "text-blue-500", bg: "bg-blue-50 border-blue-100" },
                        ].map((item, i) => (
                          <motion.div
                            key={item.title}
                            initial={{ opacity: 0, y: 10 }}
                            whileInView={{ opacity: 1, y: 0 }}
                            viewport={{ once: true }}
                            transition={{ delay: 0.2 + i * 0.05, duration: 0.4 }}
                            className={`p-3 rounded-xl border ${item.bg}`}
                          >
                            <item.icon size={16} className={`${item.color} mb-1.5`} />
                            <div className="text-xs font-semibold text-neutral-800">{item.title}</div>
                            <div className="text-[10px] text-neutral-500">{item.desc}</div>
                          </motion.div>
                        ))}
                      </div>
                    </motion.div>

                    {/* Right: Interactive Mock Panel */}
                    <MockRequirementsPanel />
                  </div>

                  {/* Pro tips */}
                  <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true }}
                    transition={{ delay: 0.3, duration: 0.5, ease: EASE_OUT_EXPO }}
                    className="p-5 rounded-2xl bg-gradient-to-br from-neutral-900 to-neutral-800 text-white"
                  >
                    <div className="flex items-start gap-4">
                      <div className="p-2 rounded-xl bg-white/10">
                        <Info size={20} className="text-white" />
                      </div>
                      <div className="flex-1">
                        <h4 className="font-semibold mb-2">Pro Tips</h4>
                        <ul className="space-y-2 text-sm text-neutral-300">
                          <li className="flex items-start gap-2">
                            <ChevronRight size={14} className="text-emerald-400 mt-0.5 shrink-0" />
                            <span>Always pin exact versions (e.g., <code className="px-1.5 py-0.5 bg-white/10 rounded text-xs font-mono">2.1.1</code>) for consistent builds</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <ChevronRight size={14} className="text-emerald-400 mt-0.5 shrink-0" />
                            <span>Standard library packages (json, os, sys) don't need to be listed</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <ChevronRight size={14} className="text-emerald-400 mt-0.5 shrink-0" />
                            <span>The panel auto-checks Python compatibility for each package version</span>
                          </li>
                        </ul>
                      </div>
                    </div>
                  </motion.div>
                </div>
              </section>

              {/* ========== SECTION: Parameter Types ========== */}
              <section id="types" className="scroll-mt-24 relative">
                <motion.span
                  initial={{ opacity: 0 }}
                  whileInView={{ opacity: 0.03 }}
                  viewport={{ once: true }}
                  className="absolute -top-16 -left-8 text-[12rem] md:text-[18rem] font-bold text-black tracking-tighter select-none pointer-events-none"
                >
                  03
                </motion.span>

                <SectionTitle
                  number="3"
                  subtitle="Type hints in your function signature automatically generate the right UI inputs."
                >
                  Parameter Types
                </SectionTitle>

                <div className="relative z-10 space-y-10">
                  {/* Interactive Demo */}
                  <MockInputsDemo />

                  {/* Explanation Cards */}
                  <div className="grid md:grid-cols-2 gap-6">
                    <motion.div
                      initial={{ opacity: 0, x: -20 }}
                      whileInView={{ opacity: 1, x: 0 }}
                      viewport={{ once: true }}
                      transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
                      className="p-6 rounded-2xl bg-neutral-50 border border-neutral-200"
                    >
                      <h4 className="font-semibold text-black mb-4 flex items-center gap-2">
                        <Code2 size={18} className="text-neutral-600" />
                        How it works
                      </h4>
                      <div className="space-y-3">
                        {[
                          { step: "1", text: "Declare parameter with type hint" },
                          { step: "2", text: "Functory parses your signature" },
                          { step: "3", text: "UI generates the right input field" },
                          { step: "4", text: "Values are validated & passed to main()" },
                        ].map((item, i) => (
                          <motion.div
                            key={item.step}
                            initial={{ opacity: 0, x: -10 }}
                            whileInView={{ opacity: 1, x: 0 }}
                            viewport={{ once: true }}
                            transition={{ delay: i * 0.1, duration: 0.3 }}
                            className="flex items-center gap-3"
                          >
                            <div className="w-6 h-6 rounded-full bg-black text-white flex items-center justify-center text-xs font-bold">
                              {item.step}
                            </div>
                            <span className="text-sm text-neutral-600">{item.text}</span>
                          </motion.div>
                        ))}
                      </div>
                    </motion.div>

                    <motion.div
                      initial={{ opacity: 0, x: 20 }}
                      whileInView={{ opacity: 1, x: 0 }}
                      viewport={{ once: true }}
                      transition={{ duration: 0.5, ease: EASE_OUT_EXPO, delay: 0.1 }}
                      className="p-6 rounded-2xl bg-gradient-to-br from-neutral-900 to-neutral-800 text-white"
                    >
                      <h4 className="font-semibold mb-4 flex items-center gap-2">
                        <Terminal size={18} />
                        Supported types
                      </h4>
                      <div className="space-y-2">
                        {[
                          { type: "str", ui: "Text input", color: "bg-purple-500" },
                          { type: "int", ui: "Number field (integers)", color: "bg-blue-500" },
                          { type: "float", ui: "Decimal field", color: "bg-cyan-500" },
                          { type: "Path", ui: "File upload + progress", color: "bg-emerald-500" },
                          { type: "bool", ui: "Checkbox toggle", color: "bg-amber-500" },
                        ].map((item) => (
                          <div key={item.type} className="flex items-center gap-3 text-sm">
                            <div className={cls("w-2 h-2 rounded-full", item.color)} />
                            <code className="font-mono text-neutral-300">{item.type}</code>
                            <span className="text-neutral-500">→</span>
                            <span className="text-neutral-400">{item.ui}</span>
                          </div>
                        ))}
                      </div>
                    </motion.div>
                  </div>

                  {/* Import note */}
                  <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true }}
                    transition={{ delay: 0.2, duration: 0.5, ease: EASE_OUT_EXPO }}
                    className="flex items-start gap-4 p-5 rounded-2xl bg-amber-50 border border-amber-200"
                  >
                    <div className="p-2 rounded-xl bg-amber-100">
                      <Info size={20} className="text-amber-600" />
                    </div>
                    <div>
                      <h4 className="font-semibold text-amber-800 mb-1">Using Path type</h4>
                      <p className="text-sm text-amber-700">
                        To use file uploads, import Path from pathlib:
                        <code className="ml-2 px-2 py-0.5 bg-amber-100 rounded text-xs font-mono">from pathlib import Path</code>
                      </p>
                    </div>
                  </motion.div>
                </div>
              </section>

              {/* ========== SECTION: Examples ========== */}
              <section id="examples" className="scroll-mt-24">
                <SectionTitle
                  number="4"
                  subtitle="Each argument in your function signature automatically generates a UI input field."
                >
                  Code Patterns
                </SectionTitle>

                {/* Key insight banner */}
                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
                  className="mb-10 p-5 rounded-2xl bg-gradient-to-r from-black to-neutral-800 text-white"
                >
                  <div className="flex items-center gap-4">
                    <div className="p-3 rounded-xl bg-white/10">
                      <Zap size={24} />
                    </div>
                    <div>
                      <h4 className="font-semibold text-lg mb-1">One argument = One input</h4>
                      <p className="text-neutral-300 text-sm">
                        Simply add a typed argument to <code className="px-1.5 py-0.5 bg-white/10 rounded font-mono text-xs">main()</code> and Functory generates the corresponding UI field. No configuration needed.
                      </p>
                    </div>
                  </div>
                </motion.div>

                {/* Examples with generated inputs */}
                <div className="space-y-8">
                  {/* Example 1: String */}
                  <CodePatternExample
                    title="Text Input"
                    description="A string argument creates a text input field."
                    code={exStr}
                    inputs={[
                      { name: "url", type: "str", placeholder: "", description: "Print the URL." }
                    ]}
                    templateLink={`/create?template=${encodeURIComponent(exStr)}`}
                  />

                  {/* Example 2: Integer */}
                  <CodePatternExample
                    title="Number Input (Integer)"
                    description="An integer argument creates a numeric field with validation."
                    code={exInt}
                    inputs={[
                      { name: "count", type: "int", placeholder: "Ex: 0, 42, -3", description: "Repeat a message 'count' times." }
                    ]}
                    templateLink={`/create?template=${encodeURIComponent(exInt)}`}
                  />

                  {/* Example 3: Float */}
                  <CodePatternExample
                    title="Decimal Input (Float)"
                    description="A float argument accepts decimal numbers with . or , separator."
                    code={exFloat}
                    inputs={[
                      { name: "price", type: "float", placeholder: "Ex: 3,14 ou 3.14", description: "Apply a 20% tax to a price." }
                    ]}
                    templateLink={`/create?template=${encodeURIComponent(exFloat)}`}
                  />

                  {/* Example 4: File Path */}
                  <CodePatternExample
                    title="File Upload (Path)"
                    description="A Path argument creates a file upload with progress tracking."
                    code={exFile}
                    inputs={[
                      { name: "csv_path", type: "Path", placeholder: "Choose file...", description: "Upload a CSV file to process." }
                    ]}
                    templateLink={`/create?template=${encodeURIComponent(exFile)}`}
                    isFilePath
                  />
                </div>

                {/* Multiple arguments example */}
                <motion.div
                  initial={{ opacity: 0, y: 30 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ delay: 0.2, duration: 0.6, ease: EASE_OUT_EXPO }}
                  className="mt-12 p-6 rounded-2xl border border-neutral-200 bg-white"
                >
                  <h4 className="font-semibold text-black mb-4 flex items-center gap-2">
                    <Layers size={18} className="text-neutral-600" />
                    Multiple Arguments = Multiple Inputs
                  </h4>
                  <div className="grid lg:grid-cols-2 gap-6">
                    {/* Code */}
                    <div className="p-4 rounded-xl bg-[#282c34] font-mono text-sm leading-relaxed">
                      <div>
                        <span className="text-[#c678dd]">def</span>
                        <span className="text-[#61afef]"> main</span>
                        <span className="text-[#abb2bf]">(</span>
                      </div>
                      <div className="ml-4">
                        <span className="text-[#e06c75]">name</span>
                        <span className="text-[#abb2bf]">: </span>
                        <span className="text-[#e5c07b]">str</span>
                        <span className="text-[#abb2bf]">,</span>
                      </div>
                      <div className="ml-4">
                        <span className="text-[#e06c75]">age</span>
                        <span className="text-[#abb2bf]">: </span>
                        <span className="text-[#e5c07b]">int</span>
                        <span className="text-[#abb2bf]">,</span>
                      </div>
                      <div className="ml-4">
                        <span className="text-[#e06c75]">score</span>
                        <span className="text-[#abb2bf]">: </span>
                        <span className="text-[#e5c07b]">float</span>
                      </div>
                      <div>
                        <span className="text-[#abb2bf]">):</span>
                      </div>
                      <div className="ml-4 text-[#5c6370]">...</div>
                    </div>

                    {/* Generated inputs */}
                    <div className="space-y-3 p-4 rounded-xl bg-white border border-slate-200">
                      <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-2">Generated Form</div>
                      {[
                        { name: "name", type: "str" },
                        { name: "age", type: "int", placeholder: "Ex: 0, 42, -3" },
                        { name: "score", type: "float", placeholder: "Ex: 3,14 ou 3.14" }
                      ].map((input) => (
                        <div key={input.name}>
                          <label className="block text-[12px] font-medium text-slate-600 mb-1">{input.name}</label>
                          <input
                            type="text"
                            readOnly
                            placeholder={input.placeholder || ""}
                            className={cls(
                              "w-full rounded-lg border border-slate-300/80 bg-white text-[14px] placeholder-slate-400 transition",
                              input.type === "str" ? "px-3 py-2" : "px-2.5 py-1.5"
                            )}
                          />
                        </div>
                      ))}
                    </div>
                  </div>
                  <p className="mt-4 text-sm text-neutral-500">
                    <strong className="text-black">3 arguments</strong> in the signature = <strong className="text-black">3 input fields</strong> in the UI. It's that simple.
                  </p>
                </motion.div>
              </section>

              {/* ========== SECTION: Return Files ========== */}
              <section id="return-files" className="scroll-mt-24 relative">
                <motion.span
                  initial={{ opacity: 0 }}
                  whileInView={{ opacity: 0.03 }}
                  viewport={{ once: true }}
                  className="absolute -top-16 -right-8 text-[12rem] md:text-[18rem] font-bold text-black tracking-tighter select-none pointer-events-none"
                >
                  04
                </motion.span>

                <SectionTitle
                  number="5"
                  subtitle="Return a file path and the UI creates a download link automatically."
                >
                  Output Files
                </SectionTitle>

                <div className="relative z-10 space-y-8">
                  <div className="grid md:grid-cols-2 gap-8 items-center">
                    <motion.div
                      initial={{ opacity: 0, x: -20 }}
                      whileInView={{ opacity: 1, x: 0 }}
                      viewport={{ once: true }}
                      transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
                      className="p-6 rounded-2xl bg-sky-50 border border-sky-100"
                    >
                      <div className="flex items-start gap-4">
                        <div className="w-10 h-10 rounded-xl bg-sky-100 flex items-center justify-center shrink-0">
                          <Download size={20} className="text-sky-600" />
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-sky-900 mb-2">Return a Path</p>
                          <p className="text-sm text-sky-800/80 leading-relaxed">
                            When your function returns a file path (string or Path object),
                            the UI generates a secure download link for users.
                          </p>
                        </div>
                      </div>
                    </motion.div>

                    <motion.div
                      initial={{ opacity: 0, scale: 0.95 }}
                      whileInView={{ opacity: 1, scale: 1 }}
                      viewport={{ once: true }}
                      transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
                      className="p-8 rounded-2xl bg-neutral-50 border border-neutral-200"
                    >
                      <OutputFileGraphic />
                    </motion.div>
                  </div>

                  <CodeBlock code={exReturnFile} label="generate_csv.py" />

                  <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true }}
                    transition={{ delay: 0.2, duration: 0.5, ease: EASE_OUT_EXPO }}
                    className="flex justify-end"
                  >
                    <Link to={`/create?template=${encodeURIComponent(exReturnFile)}`}>
                      <motion.button
                        whileHover={{ scale: 1.02, y: -2 }}
                        whileTap={{ scale: 0.96 }}
                        className="h-12 md:h-14 px-8 rounded-full font-semibold bg-black text-white shadow-[0_10px_40px_-10px_rgba(0,0,0,0.4)] transition-all flex items-center gap-2"
                      >
                        Try Generator Template
                        <ArrowRight size={18} />
                      </motion.button>
                    </Link>
                  </motion.div>
                </div>
              </section>

              {/* ========== SECTION: Advanced Fields (Optional, Collapsible) ========== */}
              <section id="advanced-fields" className="scroll-mt-24 relative">
                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.6, ease: EASE_OUT_EXPO }}
                >
                  {/* Collapsible Header */}
                  <button
                    onClick={() => setAdvancedFieldsOpen(!advancedFieldsOpen)}
                    className="w-full flex items-center justify-between p-6 rounded-2xl bg-gradient-to-r from-amber-50 to-orange-50 border border-amber-200 hover:border-amber-300 transition-colors group"
                  >
                    <div className="flex items-center gap-4">
                      <div className="w-12 h-12 rounded-xl bg-amber-100 flex items-center justify-center">
                        <Sparkles size={24} className="text-amber-600" />
                      </div>
                      <div className="text-left">
                        <div className="flex items-center gap-2">
                          <h3 className="text-xl font-bold text-black">Advanced Fields Configuration</h3>
                          <span className="px-2 py-0.5 text-xs font-medium bg-amber-200 text-amber-800 rounded-full">
                            Optional
                          </span>
                        </div>
                        <p className="text-sm text-neutral-600 mt-1">
                          Create dropdowns, dependent selects, and more with <code className="px-1.5 py-0.5 bg-amber-100 rounded text-amber-800 font-mono text-xs">fields()</code>
                        </p>
                      </div>
                    </div>
                    <motion.div
                      animate={{ rotate: advancedFieldsOpen ? 180 : 0 }}
                      transition={{ duration: 0.3 }}
                      className="w-10 h-10 rounded-full bg-amber-100 flex items-center justify-center group-hover:bg-amber-200 transition-colors"
                    >
                      <ChevronDown size={20} className="text-amber-700" />
                    </motion.div>
                  </button>

                  {/* Collapsible Content */}
                  <motion.div
                    initial={false}
                    animate={{
                      height: advancedFieldsOpen ? "auto" : 0,
                      opacity: advancedFieldsOpen ? 1 : 0,
                    }}
                    transition={{ duration: 0.4, ease: EASE_OUT_EXPO }}
                    className="overflow-hidden"
                  >
                    <div className="pt-8 space-y-8">
                      {/* When to use */}
                      <div className="p-6 rounded-2xl bg-neutral-50 border border-neutral-200">
                        <h4 className="font-semibold text-black mb-4 flex items-center gap-2">
                          <Info size={18} className="text-amber-600" />
                          When to use fields()
                        </h4>
                        <ul className="space-y-2 text-sm text-neutral-600">
                          <li className="flex items-start gap-2">
                            <CheckCircle2 size={16} className="text-emerald-500 mt-0.5 shrink-0" />
                            <span>Dropdown menus with predefined options</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <CheckCircle2 size={16} className="text-emerald-500 mt-0.5 shrink-0" />
                            <span>Dependent dropdowns (list B options depend on list A selection)</span>
                          </li>
                          <li className="flex items-start gap-2">
                            <CheckCircle2 size={16} className="text-emerald-500 mt-0.5 shrink-0" />
                            <span>Custom labels, descriptions, or placeholders</span>
                          </li>
                        </ul>
                        <p className="mt-4 text-xs text-neutral-500 bg-neutral-100 rounded-lg p-3">
                          <strong>Note:</strong> For simple text/number inputs, just use regular <code className="bg-neutral-200 px-1 rounded">main()</code> parameters with type hints. No <code className="bg-neutral-200 px-1 rounded">fields()</code> needed.
                        </p>
                      </div>

                      {/* Configuration Options Table */}
                      <div className="overflow-x-auto">
                        <table className="w-full text-sm border border-neutral-200 rounded-xl overflow-hidden">
                          <thead className="bg-neutral-100">
                            <tr>
                              <th className="text-left p-3 font-semibold text-black border-b border-neutral-200">Property</th>
                              <th className="text-left p-3 font-semibold text-black border-b border-neutral-200">Type</th>
                              <th className="text-left p-3 font-semibold text-black border-b border-neutral-200">Description</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-neutral-100">
                            <tr className="hover:bg-neutral-50">
                              <td className="p-3 font-mono text-xs text-amber-700">type</td>
                              <td className="p-3 text-neutral-600">"select"</td>
                              <td className="p-3 text-neutral-600">Makes the field a dropdown menu</td>
                            </tr>
                            <tr className="hover:bg-neutral-50">
                              <td className="p-3 font-mono text-xs text-amber-700">options</td>
                              <td className="p-3 text-neutral-600">list | dict</td>
                              <td className="p-3 text-neutral-600">Static options list OR dynamic options by parent value</td>
                            </tr>
                            <tr className="hover:bg-neutral-50">
                              <td className="p-3 font-mono text-xs text-amber-700">dependsOn</td>
                              <td className="p-3 text-neutral-600">str</td>
                              <td className="p-3 text-neutral-600">Name of parent field for dependent dropdowns</td>
                            </tr>
                            <tr className="hover:bg-neutral-50">
                              <td className="p-3 font-mono text-xs text-amber-700">description</td>
                              <td className="p-3 text-neutral-600">str</td>
                              <td className="p-3 text-neutral-600">Help text displayed as tooltip</td>
                            </tr>
                            <tr className="hover:bg-neutral-50">
                              <td className="p-3 font-mono text-xs text-amber-700">title / label</td>
                              <td className="p-3 text-neutral-600">str</td>
                              <td className="p-3 text-neutral-600">Custom field label</td>
                            </tr>
                            <tr className="hover:bg-neutral-50">
                              <td className="p-3 font-mono text-xs text-amber-700">default</td>
                              <td className="p-3 text-neutral-600">any</td>
                              <td className="p-3 text-neutral-600">Default value override</td>
                            </tr>
                          </tbody>
                        </table>
                      </div>

                      {/* Example 1: Static Dropdown */}
                      <div>
                        <h4 className="font-semibold text-black mb-4 flex items-center gap-2">
                          <Code2 size={18} className="text-amber-600" />
                          Example: Static Dropdown
                        </h4>
                        <CodeBlock code={exFieldsStatic} label="translator.py" />
                      </div>

                      {/* Example 2: Dependent Dropdowns */}
                      <div>
                        <h4 className="font-semibold text-black mb-4 flex items-center gap-2">
                          <Layers size={18} className="text-amber-600" />
                          Example: Dependent Dropdowns
                        </h4>
                        <p className="text-sm text-neutral-600 mb-4">
                          When user selects "Fruits", the product dropdown shows Apple, Banana, Orange, Mango. When "Vegetables" is selected, it shows Carrot, Tomato, etc.
                        </p>
                        <CodeBlock code={exFieldsDynamic} label="product_selector.py" />
                      </div>

                      {/* Visual demo of how it works */}
                      <div className="p-6 rounded-2xl bg-gradient-to-br from-amber-50 to-orange-50 border border-amber-200">
                        <h4 className="font-semibold text-black mb-4">How it looks in the UI</h4>
                        <div className="grid md:grid-cols-2 gap-4">
                          <div className="space-y-2">
                            <label className="text-xs font-medium text-neutral-600">Category</label>
                            <div className="relative">
                              <select className="w-full p-3 rounded-lg border border-amber-300 bg-white text-sm appearance-none cursor-pointer">
                                <option>Fruits</option>
                                <option>Vegetables</option>
                                <option>Meats</option>
                              </select>
                              <ChevronDown size={16} className="absolute right-3 top-1/2 -translate-y-1/2 text-neutral-400 pointer-events-none" />
                            </div>
                          </div>
                          <div className="space-y-2">
                            <label className="text-xs font-medium text-neutral-600">Product <span className="text-amber-600">(depends on Category)</span></label>
                            <div className="relative">
                              <select className="w-full p-3 rounded-lg border border-amber-300 bg-white text-sm appearance-none cursor-pointer">
                                <option>Apple</option>
                                <option>Banana</option>
                                <option>Orange</option>
                                <option>Mango</option>
                              </select>
                              <ChevronDown size={16} className="absolute right-3 top-1/2 -translate-y-1/2 text-neutral-400 pointer-events-none" />
                            </div>
                          </div>
                        </div>
                        <p className="text-xs text-amber-700 mt-4 flex items-center gap-1">
                          <Sparkles size={12} />
                          Product options update automatically when Category changes
                        </p>
                      </div>
                    </div>
                  </motion.div>
                </motion.div>
              </section>

            </div>

            {/* Right sticky nav */}
            <RightNav items={sections} />
          </div>

          {/* ==================== FOOTER CTA ==================== */}
          <motion.section
            initial={{ opacity: 0, y: 40 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.8, ease: EASE_OUT_EXPO }}
            className="mt-32 py-16 md:py-24 px-8 md:px-16 rounded-3xl bg-black text-white text-center relative overflow-hidden"
          >
            {/* Background decoration */}
            <motion.div
              animate={{ scale: [1, 1.2, 1], opacity: [0.08, 0.15, 0.08] }}
              transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
              className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[500px] bg-white/10 blur-[100px] rounded-full pointer-events-none"
            />

            <div className="relative z-10">
              <motion.h2
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 0.1, duration: 0.6 }}
                className="text-3xl md:text-5xl font-bold tracking-tight mb-4"
              >
                Ready to build?
              </motion.h2>
              <motion.p
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 0.2, duration: 0.6 }}
                className="text-neutral-400 text-lg mb-8 max-w-xl mx-auto"
              >
                Turn your Python scripts into production-ready tools in minutes.
              </motion.p>
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 0.3, duration: 0.6 }}
                className="flex flex-col sm:flex-row items-center justify-center gap-4"
              >
                <Link to="/editor">
                  <motion.button
                    whileHover={{ scale: 1.02, y: -2 }}
                    whileTap={{ scale: 0.96 }}
                    className="h-14 px-10 rounded-full font-semibold bg-white text-black transition-all shadow-[0_0_60px_-10px_rgba(255,255,255,0.4)] flex items-center gap-2"
                  >
                    <Rocket size={18} />
                    Start Building
                  </motion.button>
                </Link>
                <Link to="/catalog">
                  <motion.button
                    whileHover={{ scale: 1.02 }}
                    whileTap={{ scale: 0.96 }}
                    className="h-14 px-10 rounded-full font-medium text-white border border-white/20 bg-white/5 transition-all backdrop-blur-sm"
                  >
                    Browse Examples
                  </motion.button>
                </Link>
              </motion.div>
            </div>
          </motion.section>

          {/* Footer note */}
          <motion.div
            initial={{ opacity: 0 }}
            whileInView={{ opacity: 1 }}
            viewport={{ once: true }}
            className="mt-16 text-center text-neutral-400 text-sm"
          >
            Functory Documentation — Designed for Builders.
          </motion.div>
        </div>
      </div>
    </Page>
  );
}
