// src/pages/admin/AdminUI.jsx
import React from "react";
import { cls, fmtInt } from "@/App";

/* =============================================================================
   UI primitives — partagées entre toutes les pages d'admin
============================================================================= */

export function Badge({ children }) {
  return (
    <span className="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide bg-neutral-100 text-neutral-700 ring-1 ring-neutral-200">
      {children}
    </span>
  );
}

export function StatusBadge({ status }) {
  const s = String(status || "").toLowerCase();
  let tone = "bg-neutral-100 text-neutral-700 ring-neutral-200";
  if (["completed", "success", "succeeded"].includes(s)) tone = "bg-emerald-100 text-emerald-700 ring-emerald-200";
  else if (["running", "scheduled"].includes(s)) tone = "bg-sky-100 text-sky-700 ring-sky-200";
  else if (["failed", "crashed", "cancelled", "canceled"].includes(s)) tone = "bg-rose-100 text-rose-700 ring-rose-200";
  return (
    <span className={cls("inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide ring-1", tone)}>
      {status}
    </span>
  );
}

export function Card({ children, hover = true, className = "" }) {
  return (
    <div
      className={cls(
        "rounded-2xl p-6 md:p-8 bg-white border border-transparent shadow-sm",
        hover && "hover:shadow-md transition-shadow",
        className
      )}
    >
      {children}
    </div>
  );
}

export function Section({ title, subtitle, actions, children }) {
  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <h2 className="text-lg md:text-xl font-medium">{title}</h2>
          {subtitle && <p className="text-xs md:text-sm text-neutral-600">{subtitle}</p>}
        </div>
        {actions && <div className="flex items-center gap-2">{actions}</div>}
      </div>
      <div className="mt-5">{children}</div>
    </Card>
  );
}

export function MetricCard({ label, value, hint }) {
  return (
    <Card hover={false} className="p-5 md:p-6">
      <div className="space-y-1">
        <p className="text-xs text-neutral-500">{label}</p>
        <p className="text-2xl font-semibold tabular-nums">
          {typeof value === "number" ? fmtInt(value) : value}
        </p>
        {hint && <p className="text-xs text-neutral-500">{hint}</p>}
      </div>
    </Card>
  );
}

export function ProgressMini({ value, max = 100 }) {
  const pct = Math.min(100, Math.max(0, (Number(value) || 0) / (max || 1) * 100));
  return (
    <div className="h-1.5 w-full rounded-full bg-neutral-100">
      <div className="h-1.5 rounded-full bg-neutral-400" style={{ width: `${pct}%` }} />
    </div>
  );
}

export function Table({ columns = [], rows = [], empty = "No data." }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-[11px] uppercase tracking-wide text-neutral-500">
            {columns.map((c) => (
              <th key={c.key} className="px-2 pb-2">
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows?.length ? (
            rows.map((r, i) => (
              <tr
                key={i}
                className={cls(
                  "border-t border-neutral-100",
                  i % 2 ? "bg-neutral-50/40" : ""
                )}
              >
                {columns.map((c) => (
                  <td key={c.key} className="px-2 py-2 align-top">
                    {c.render ? c.render(r) : (r[c.key] ?? "")}
                  </td>
                ))}
              </tr>
            ))
          ) : (
            <tr>
              <td
                colSpan={columns.length}
                className="px-2 py-3 text-neutral-500"
              >
                {empty}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

/* =============================================================================
   CSV export helper (réutilisable)
============================================================================= */

export function exportCSV(filename, rows) {
  if (!rows?.length) return;
  const headers = Object.keys(rows[0]);
  const csv = [
    headers.join(","),
    ...rows.map((r) =>
      headers
        .map((h) => {
          const v = r[h];
          const s = v === null || v === undefined ? "" : String(v);
          return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
        })
        .join(",")
    ),
  ].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}
