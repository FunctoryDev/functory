// src/pages/ProfileDetail/atoms.jsx
import React from "react";
import { Input, fmtInt } from "@/App";

export function TinyLabel({ children }) {
  return (
    <div className="text-[11px] font-medium uppercase tracking-wide text-neutral-500">
      {children}
    </div>
  );
}

// Badge vérifié noir
export function VerifiedBadge({ title = "Verified account" }) {
  return (
    <span
      title={title || "Verified account"}
      aria-label={title || "Verified account"}
      className="inline-flex items-center justify-center align-middle w-5 h-5 rounded-full bg-black text-white shrink-0"
    >
      <svg viewBox="0 0 20 20" className="w-3 h-3" aria-hidden="true">
        <path
          d="M8.143 14.314a1 1 0 0 1-1.414 0L3.9 11.485a1 1 0 1 1 1.414-1.414l2.415 2.415 6.958-6.958a1 1 0 0 1 1.414 1.414l-7.958 7.958z"
          fill="currentColor"
        />
      </svg>
    </span>
  );
}

// Avatar par défaut - carré arrondi pour matcher le nouveau design
export function AvatarCircle({ name = "", size = 84 }) {
  const letter = (name || "").trim().charAt(0)?.toUpperCase() || "U";
  const dim = `${size}px`;

  // Générer une couleur basée sur le nom pour plus de variété
  const colors = [
    "from-neutral-800 to-neutral-600",
    "from-neutral-700 to-neutral-500",
    "from-zinc-800 to-zinc-600",
    "from-stone-800 to-stone-600",
    "from-slate-800 to-slate-600",
  ];

  const colorIndex = (name || "").split("").reduce((acc, char) => acc + char.charCodeAt(0), 0) % colors.length;
  const gradientClass = colors[colorIndex];

  return (
    <div
      className={`rounded-2xl bg-gradient-to-br ${gradientClass} text-white flex items-center justify-center shadow-lg`}
      style={{ width: dim, height: dim }}
      aria-label="avatar-fallback"
    >
      <span
        className="font-bold tracking-tight"
        style={{ fontSize: size * 0.4 }}
      >
        {letter}
      </span>
    </div>
  );
}

export function Stat({ label, value }) {
  return (
    <div className="flex flex-col items-center justify-center p-2">
      <div className="text-lg font-semibold text-black">{fmtInt(value)}</div>
      <div className="text-xs uppercase tracking-wide text-neutral-500">{label}</div>
    </div>
  );
}

export function TextArea({ value, onChange, placeholder }) {
  return (
    <textarea
      value={value ?? ""}
      onChange={(e) => onChange(e.target.value)}
      placeholder={placeholder}
      rows={4}
      className="w-full resize-none rounded-xl bg-neutral-50 p-3 text-sm text-black placeholder:text-neutral-400 outline-none focus:ring-2 focus:ring-black/10 transition-all"
    />
  );
}

export function KVRow({ k, v, onChangeKey, onChangeVal, onRemove }) {
  return (
    <div className="flex gap-2">
      <Input value={k} onChange={(e) => onChangeKey(e.target.value)} placeholder="key (ex: github)" className="w-40" />
      <Input value={v} onChange={(e) => onChangeVal(e.target.value)} placeholder="value (url ou handle)" className="flex-1" />
      <button
        type="button"
        className="rounded-full px-3 py-1 text-sm bg-neutral-100 text-neutral-600 hover:bg-neutral-200 transition-colors"
        onClick={onRemove}
      >
        ✕
      </button>
    </div>
  );
}
