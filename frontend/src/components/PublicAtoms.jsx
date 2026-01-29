// src/pages/DetailFunction/PublicAtoms.jsx
import React from "react";
import { cls } from "@/App";

export function Card({ title, subtitle, children, className = "" }) {
  return (
    <section
      className={cls(
        "rounded-2xl p-6 md:p-8 bg-white border border-transparent shadow-sm hover:shadow-md transition-shadow",
        className
      )}
    >
      {(title || subtitle) && (
        <header className="space-y-1 mb-4">
          {title && <h2 className="text-xl font-medium">{title}</h2>}
          {subtitle && <p className="text-sm text-neutral-600">{subtitle}</p>}
        </header>
      )}
      {children}
    </section>
  );
}

export function Tag({ children, className = "" }) {
  return (
    <span
      className={cls(
        "inline-flex items-center rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-700",
        className
      )}
    >
      {children}
    </span>
  );
}

export function Field({ label, hint, error, children, className = "" }) {
  return (
    <label className={cls("block", className)}>
      {label && (
        <div className="mb-1 text-xs font-medium text-neutral-700">{label}</div>
      )}
      <div>{children}</div>
      {error ? (
        <div className="mt-1 text-xs text-red-600">{error}</div>
      ) : hint ? (
        <div className="mt-1 text-xs text-neutral-500">{hint}</div>
      ) : null}
    </label>
  );
}

export function InputShell({ children, invalid = false }) {
  return (
    <div
      className={cls(
        "rounded-2xl border bg-white shadow-xs min-h-[40px] px-3 py-2 flex items-center",
        invalid
          ? "border-red-300 ring-2 ring-red-200"
          : "border-slate-200 focus-within:ring-2 focus-within:ring-slate-200"
      )}
    >
      {children}
    </div>
  );
}

export function TextInput(props) {
  return (
    <input
      {...props}
      className={cls(
        "w-full bg-transparent placeholder:text-slate-400 outline-none text-sm md:text-base",
        props.className
      )}
    />
  );
}

export function TextArea(props) {
  return (
    <textarea
      {...props}
      className={cls(
        "w-full bg-transparent placeholder:text-slate-400 outline-none text-sm md:text-base resize-y min-h-[90px]",
        props.className
      )}
    />
  );
}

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
    <div className="flex items-stretch rounded-2xl border border-slate-200 bg-white shadow-xs overflow-hidden">
      {prefix && (
        <span className="px-2 py-1.5 text-xs text-slate-600 bg-slate-50 border-r border-slate-200 inline-flex items-center">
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
        className="flex-1 px-3 py-2 text-sm md:text-base outline-none bg-transparent"
      />
      {suffix && (
        <span className="px-2 py-1.5 text-xs text-slate-600 bg-slate-50 border-l border-slate-200 inline-flex items-center">
          {suffix}
        </span>
      )}
    </div>
  );
}
