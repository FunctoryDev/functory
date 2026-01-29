// src/pages/DetailFunction/SimpleExecutionSpinner.jsx
// Optimized for Safari - CSS animations only
import React, { useState, useEffect } from "react";
import { Check, X, AlertTriangle, RefreshCw } from "lucide-react";
import ResultViewer from "../editor/ResultViewer";
import { cls } from "@/App";
import Logo from "@/assets/logo.png";

/**
 * SimpleExecutionSpinner - Elegant monochrome execution experience
 * Optimized for Safari with CSS-only animations
 */
export default function SimpleExecutionSpinner({
  running,
  runRes,
  liveLogs,
  onClose
}) {
  const [phase, setPhase] = useState("idle");
  const [progress, setProgress] = useState(0);

  const status = runRes?.status || (running ? "running" : "idle");
  const isCompleted = status === "completed" && !running;
  const isFailed = status === "failed" || !!runRes?.error;
  const isCancelled = status === "cancelled";

  useEffect(() => {
    if (running) {
      setPhase("running");
      setProgress(0);
    }
  }, [running]);

  useEffect(() => {
    if (!running) return;
    const startTime = Date.now();

    const interval = setInterval(() => {
      const elapsed = Date.now() - startTime;
      const tau = 90000;
      const asymptote = 99;
      const newProgress = asymptote * (1 - Math.exp(-elapsed / tau));
      setProgress(newProgress);
    }, 100);

    return () => clearInterval(interval);
  }, [running]);

  useEffect(() => {
    if (isCompleted && !running && phase === "running") {
      setProgress(100);
      setPhase("result");
    }
  }, [isCompleted, running, phase]);

  useEffect(() => {
    if (!running && (isFailed || isCancelled) && phase === "running") {
      setPhase("error");
    }
  }, [running, isFailed, isCancelled, phase]);

  const messages = [
    "Starting up...",
    "Processing your request...",
    "Crunching the numbers...",
    "Almost there...",
    "Finalizing...",
    "Just a moment...",
  ];
  const [msgIndex, setMsgIndex] = useState(0);
  useEffect(() => {
    if (!running) return;
    const interval = setInterval(() => setMsgIndex(prev => (prev + 1) % messages.length), 1500);
    return () => clearInterval(interval);
  }, [running, messages.length]);

  if (phase === "idle" && !running && !runRes) return null;

  return (
    <>
      {/* ========== RUNNING STATE ========== */}
      {phase === "running" && (
        <div className="relative overflow-hidden rounded-3xl bg-white border border-slate-200/80 shadow-2xl shadow-slate-200/50">
          {/* Subtle grid background */}
          <div className="absolute inset-0 -z-10">
            <div
              className="absolute h-full w-full"
              style={{
                backgroundImage: `
                  linear-gradient(to right, rgba(0,0,0,0.03) 1px, transparent 1px),
                  linear-gradient(to bottom, rgba(0,0,0,0.03) 1px, transparent 1px)
                `,
                backgroundSize: '24px 24px',
              }}
            />
            <div className="absolute inset-0 bg-gradient-to-br from-slate-50/80 via-white to-slate-50/50" />
          </div>

          {/* Static decorative orbs */}
          <div className="absolute top-0 right-0 w-[300px] h-[300px] rounded-full bg-gradient-to-br from-slate-200/40 to-transparent opacity-50" />
          <div className="absolute bottom-0 left-0 w-[250px] h-[250px] rounded-full bg-gradient-to-tr from-slate-200/30 to-transparent opacity-40" />

          {/* Content */}
          <div className="relative z-10 px-8 py-12 md:px-12 md:py-16 flex flex-col items-center justify-center min-h-[280px]">

            {/* Spinner with logo */}
            <div className="relative w-24 h-24 mb-8">
              {/* Outer pulsing ring */}
              <div className="absolute inset-0 rounded-full border-2 border-slate-900/20 animate-ping opacity-30" />

              {/* Spinning ring */}
              <div className="absolute inset-0 animate-spin" style={{ animationDuration: '1s' }}>
                <svg className="w-full h-full" viewBox="0 0 100 100">
                  <circle
                    cx="50" cy="50" r="46"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="3"
                    strokeLinecap="round"
                    strokeDasharray="80 200"
                    className="text-slate-900"
                  />
                </svg>
              </div>

              {/* Counter-spinning inner ring */}
              <div className="absolute inset-2 animate-spin" style={{ animationDuration: '1.5s', animationDirection: 'reverse' }}>
                <svg className="w-full h-full" viewBox="0 0 100 100">
                  <circle
                    cx="50" cy="50" r="46"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeDasharray="40 200"
                    className="text-slate-400"
                  />
                </svg>
              </div>

              {/* Center logo */}
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="w-12 h-12 bg-slate-900 rounded-xl flex items-center justify-center shadow-lg shadow-slate-900/30 animate-pulse">
                  <img
                    src={Logo}
                    alt="Loading"
                    className="w-7 h-7 object-contain"
                  />
                </div>
              </div>
            </div>

            {/* Progress bar */}
            <div className="w-48 h-1.5 bg-slate-200 rounded-full overflow-hidden mb-4">
              <div
                className="h-full bg-slate-900 rounded-full transition-all duration-300 ease-out"
                style={{ width: `${progress}%` }}
              />
            </div>

            {/* Message */}
            <p className="text-sm font-medium text-slate-500">
              {messages[msgIndex]}
            </p>

            {/* Percentage */}
            <span className="mt-2 text-xs font-mono text-slate-400 animate-pulse">
              {Math.round(progress)}%
            </span>

          </div>
        </div>
      )}

      {/* ========== RESULT STATE ========== */}
      {phase === "result" && runRes && (
        <div className="relative overflow-hidden rounded-3xl bg-white border border-slate-200/80 shadow-2xl shadow-slate-200/50">
          {/* Subtle grid background */}
          <div className="absolute inset-0 -z-10">
            <div
              className="absolute h-full w-full"
              style={{
                backgroundImage: `
                  linear-gradient(to right, rgba(0,0,0,0.02) 1px, transparent 1px),
                  linear-gradient(to bottom, rgba(0,0,0,0.02) 1px, transparent 1px)
                `,
                backgroundSize: '20px 20px',
              }}
            />
          </div>

          {/* Header */}
          <div className="flex items-center justify-between px-6 py-5 border-b border-slate-100">
            <div className="flex items-center gap-4">
              <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-slate-800 to-slate-900 flex items-center justify-center shadow-lg shadow-slate-900/30">
                <Check size={22} className="text-white" strokeWidth={3} />
              </div>
              <div>
                <h3 className="font-bold text-lg text-slate-900 tracking-tight">Result</h3>
                <p className="text-sm text-slate-400">Execution completed</p>
              </div>
            </div>
            {onClose && (
              <button
                onClick={onClose}
                className="p-2.5 rounded-xl text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-all active:scale-95"
              >
                <X size={18} />
              </button>
            )}
          </div>

          {/* Result content */}
          <div className="p-6">
            <div className="rounded-2xl overflow-hidden border border-slate-200 bg-slate-50/80">
              <div className="max-h-[400px] overflow-auto">
                <ResultViewer
                  value={runRes.result ?? runRes.result_display}
                  mime={runRes.result_mime}
                  theme="light"
                  height="auto"
                />
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ========== ERROR STATE ========== */}
      {phase === "error" && runRes && (
        <div className="relative overflow-hidden rounded-3xl bg-white border border-slate-200/80 shadow-2xl shadow-slate-200/50">
          {/* Subtle grid background */}
          <div className="absolute inset-0 -z-10">
            <div
              className="absolute h-full w-full"
              style={{
                backgroundImage: `
                  linear-gradient(to right, rgba(0,0,0,0.02) 1px, transparent 1px),
                  linear-gradient(to bottom, rgba(0,0,0,0.02) 1px, transparent 1px)
                `,
                backgroundSize: '20px 20px',
              }}
            />
          </div>

          {/* Header */}
          <div className="flex items-center justify-between px-6 py-5 border-b border-slate-100">
            <div className="flex items-center gap-4">
              <div
                className={cls(
                  "w-11 h-11 rounded-xl flex items-center justify-center shadow-lg",
                  isFailed
                    ? "bg-gradient-to-br from-slate-700 to-slate-900 shadow-slate-900/30"
                    : "bg-gradient-to-br from-slate-600 to-slate-800 shadow-slate-800/30"
                )}
              >
                {isFailed ? (
                  <AlertTriangle size={20} className="text-white" />
                ) : (
                  <RefreshCw size={20} className="text-white" />
                )}
              </div>
              <div>
                <h3 className="font-bold text-lg text-slate-900 tracking-tight">
                  {isFailed ? "Error" : "Cancelled"}
                </h3>
                <p className="text-sm text-slate-400">
                  {isFailed ? "Something went wrong" : "Execution was stopped"}
                </p>
              </div>
            </div>
            {onClose && (
              <button
                onClick={onClose}
                className="p-2.5 rounded-xl text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-all active:scale-95"
              >
                <X size={18} />
              </button>
            )}
          </div>

          {/* Error content */}
          <div className="p-6">
            <div className="p-5 rounded-2xl border border-slate-200 bg-slate-50/80">
              <p className="font-medium text-slate-700">
                {runRes.error || (isCancelled ? "The execution was cancelled by the user" : "An unexpected error occurred")}
              </p>
              {runRes.stderr && (
                <pre className="mt-4 text-xs p-4 rounded-xl overflow-auto max-h-40 font-mono bg-slate-100 text-slate-600 border border-slate-200">
                  {runRes.stderr}
                </pre>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
