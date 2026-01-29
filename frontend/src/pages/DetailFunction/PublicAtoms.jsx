// src/pages/DetailFunction/PublicAtoms.jsx
import React from "react";
import { cls } from "@/App";

// --- CARD : Style "Bento" interactif ---
export function Card({ title, subtitle, children, className = "" }) {
  return (
    <section
      className={cls(
        "group relative rounded-[1.5rem] p-6 md:p-8 bg-white border border-slate-200",
        // Animation fluide et performante (GPU friendly pour Firefox)
        "transition-all duration-300 ease-out hover:border-black/20 hover:shadow-2xl hover:shadow-slate-200/50 hover:-translate-y-1 will-change-transform",
        className
      )}
    >
      {(title || subtitle) && (
        <header className="space-y-1.5 mb-6">
          {title && (
            <h2 className="text-xl md:text-2xl font-bold tracking-tight text-slate-900">
              {title}
            </h2>
          )}
          {subtitle && (
            <p className="text-sm md:text-base text-slate-500 font-medium leading-relaxed">
              {subtitle}
            </p>
          )}
        </header>
      )}
      <div className="relative z-10">{children}</div>
    </section>
  );
}

// --- TAG : Style "Tech Stack Badge" ---
export function Tag({ children, className = "" }) {
  return (
    <span
      className={cls(
        "inline-flex items-center justify-center rounded-full border border-slate-200 bg-slate-50 px-3 py-1",
        "text-[11px] font-bold uppercase tracking-widest text-slate-500",
        "transition-colors duration-200 hover:border-slate-300 hover:text-slate-800 cursor-default select-none",
        className
      )}
    >
      {children}
    </span>
  );
}

// --- FIELD : Labels propores ---
export function Field({ label, hint, error, children, className = "" }) {
  return (
    <label className={cls("block group", className)}>
      {label && (
        <div className="mb-2 text-xs font-bold text-slate-500 uppercase tracking-wider group-focus-within:text-black transition-colors duration-200 ml-1">
          {label}
        </div>
      )}
      <div className="relative">{children}</div>
      {error ? (
        <div className="mt-2 text-xs font-medium text-red-500 flex items-center gap-1 animate-in slide-in-from-top-1 fade-in duration-200">
          • {error}
        </div>
      ) : hint ? (
        <div className="mt-2 text-xs text-slate-400 font-medium ml-1 leading-relaxed">
          {hint}
        </div>
      ) : null}
    </label>
  );
}

// --- INPUT SHELL : Le conteneur d'input "Stripe-like" ---
export function InputShell({ children, invalid = false }) {
  return (
    <div
      className={cls(
        "relative rounded-xl border bg-white px-3 py-2.5 flex items-center transition-all duration-200 ease-out overflow-hidden",
        // Focus ring sophistiqué sans outline natif
        "focus-within:ring-4 focus-within:ring-slate-100 focus-within:border-black/20",
        invalid
          ? "border-red-300 bg-red-50/30 text-red-900 focus-within:ring-red-100"
          : "border-slate-200 shadow-sm hover:border-slate-300"
      )}
    >
      {children}
    </div>
  );
}

// --- TEXT INPUT : Clean & Minimal ---
export function TextInput(props) {
  return (
    <input
      {...props}
      className={cls(
        "w-full bg-transparent placeholder:text-slate-400 outline-none text-sm md:text-base font-medium text-slate-900",
        "selection:bg-slate-200 selection:text-black",
        props.className
      )}
    />
  );
}

// --- TEXT AREA : Resizable & Clean ---
export function TextArea(props) {
  return (
    <textarea
      {...props}
      className={cls(
        "w-full bg-transparent placeholder:text-slate-400 outline-none text-sm md:text-base font-medium text-slate-900 resize-y min-h-[100px] leading-relaxed",
        "selection:bg-slate-200 selection:text-black scrollbar-thin scrollbar-thumb-slate-200 scrollbar-track-transparent",
        props.className
      )}
    />
  );
}

// --- NUMBER INPUT : Style unifié ---
export function NumberInputWithAddon({
  value,
  onChange,
  min = 0,
  step = 0.000001,
  prefix,
  suffix,
  disabled,
  placeholder,
}) {
  return (
    <div
      className={cls(
        "flex items-stretch rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden transition-all duration-200",
        "focus-within:ring-4 focus-within:ring-slate-100 focus-within:border-black/20 hover:border-slate-300",
        disabled && "opacity-60 bg-slate-50 cursor-not-allowed"
      )}
    >
      {prefix && (
        <span className="px-3 bg-slate-50 border-r border-slate-100 inline-flex items-center text-xs font-bold text-slate-500 uppercase tracking-wider select-none">
          {prefix}
        </span>
      )}
      <input
        type="number"
        step={step}
        min={min}
        value={value}
        onChange={(e) => onChange?.(e.target.value)}
        disabled={disabled}
        placeholder={placeholder}
        className="flex-1 px-3 py-2.5 text-sm md:text-base font-medium outline-none bg-transparent placeholder:text-slate-400 text-slate-900"
      />
      {suffix && (
        <span className="px-3 bg-slate-50 border-l border-slate-100 inline-flex items-center text-xs font-bold text-slate-500 uppercase tracking-wider select-none">
          {suffix}
        </span>
      )}
    </div>
  );
}

// --- INFO TOOLTIP : Plus douce et animée ---
export function InfoI({ text }) {
  if (!text) return null;
  return (
    <span className="group/info relative ml-2 inline-flex h-4 w-4 items-center justify-center rounded-full border border-slate-300 bg-white text-[10px] font-bold text-slate-500 cursor-help select-none hover:border-slate-400 hover:text-black transition-colors">
      i
      <span className="pointer-events-none absolute left-1/2 bottom-full mb-2 -translate-x-1/2 whitespace-nowrap rounded-lg bg-slate-900 px-3 py-1.5 text-[11px] font-medium text-white shadow-xl opacity-0 scale-95 transition-all duration-200 ease-out group-hover/info:opacity-100 group-hover/info:scale-100 z-50 origin-bottom">
        {text}
        {/* Petite flèche CSS */}
        <span className="absolute -bottom-1 left-1/2 -translate-x-1/2 w-2 h-2 bg-slate-900 rotate-45 rounded-[1px]"></span>
      </span>
    </span>
  );
}

// --- COLLAPSIBLE CARD : Accordéon ultra-fluide ---
export function CollapsibleCard({
  title,
  subtitle,
  defaultOpen = true,
  className = "",
  children,
}) {
  const [open, setOpen] = React.useState(!!defaultOpen);
  const panelId = (React.useId && React.useId()) || `cc-${Math.random().toString(36).slice(2)}`;

  return (
    <section
      className={cls(
        "rounded-[1.5rem] bg-white border border-slate-200 shadow-sm transition-all duration-300 ease-out hover:shadow-md overflow-hidden",
        className
      )}
    >
      {/* Header toggle */}
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((o) => !o)}
        className={cls(
          "w-full flex items-center justify-between gap-4 px-6 md:px-8 py-5 text-left",
          "cursor-pointer select-none bg-white hover:bg-slate-50/50 transition-colors duration-200 group"
        )}
      >
        <div className="min-w-0 flex flex-col gap-0.5">
          {title && (
            <h2 className="text-lg md:text-xl font-bold tracking-tight text-slate-900 group-hover:text-black transition-colors">
              {title}
            </h2>
          )}
          {subtitle && (
            <p className="text-sm text-slate-500 font-medium group-hover:text-slate-600 transition-colors">
              {subtitle}
            </p>
          )}
        </div>
        {/* Chevron animé */}
        <div
          className={cls(
            "h-8 w-8 rounded-full border border-slate-200 flex items-center justify-center bg-white shadow-sm text-slate-400 transition-all duration-300 ease-out group-hover:border-slate-300 group-hover:text-black",
            open ? "rotate-180 bg-slate-50" : "rotate-0"
          )}
        >
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M6 9l6 6 6-6" />
          </svg>
        </div>
      </button>

      {/* Contenu animé */}
      <div
        id={panelId}
        className={cls(
          "grid transition-[grid-template-rows,opacity] duration-300 ease-[cubic-bezier(0.25,0.1,0.25,1)]", // Courbe de bezier douce
          open ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0"
        )}
      >
        <div className="overflow-hidden">
          <div className="px-6 md:px-8 pb-6 md:pb-8 pt-2">
            {/* Petit séparateur visuel fin si ouvert */}
            <div className="h-px w-full bg-gradient-to-r from-transparent via-slate-100 to-transparent mb-6" />
            {children}
          </div>
        </div>
      </div>
    </section>
  );
}