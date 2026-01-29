// src/pages/AdminWaitlistPage.jsx
import React, { useEffect, useMemo, useState } from "react";
import {
  Page, Button, SkeletonCard,
  useApi, useAuth, useToast, apiFetch,
  cls, fmtDate, fmtInt,
} from "@/App";

/* =============================================================================
   UI primitives — alignées sur AdminPage (neutral, soft, modern)
============================================================================= */
function Badge({ children }) {
  return (
    <span className="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide bg-neutral-100 text-neutral-700 ring-1 ring-neutral-200">
      {children}
    </span>
  );
}

function Card({ children, hover = true, className = "" }) {
  return (
    <div className={cls(
      "rounded-2xl p-6 md:p-8 bg-white border border-transparent shadow-sm",
      hover && "hover:shadow-md transition-shadow",
      className
    )}>
      {children}
    </div>
  );
}

function Section({ title, subtitle, actions, children }) {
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

function MetricCard({ label, value, hint }) {
  return (
    <Card hover={false} className="p-5 md:p-6">
      <div className="space-y-1">
        <p className="text-xs text-neutral-500">{label}</p>
        <p className="text-2xl font-semibold tabular-nums">
          {typeof value === "number" ? fmtInt(value) : (value ?? "—")}
        </p>
        {hint && <p className="text-xs text-neutral-500">{hint}</p>}
      </div>
    </Card>
  );
}

function Table({ columns = [], rows = [], empty = "No data." }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-[11px] uppercase tracking-wide text-neutral-500">
            {columns.map((c) => (
              <th key={c.key} className="px-2 pb-2">{c.header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows?.length ? rows.map((r, i) => (
            <tr key={i} className={cls("border-t border-neutral-100", i % 2 ? "bg-neutral-50/40" : "")}>
              {columns.map((c) => (
                <td key={c.key} className="px-2 py-2 align-top">
                  {c.render ? c.render(r) : (r[c.key] ?? "")}
                </td>
              ))}
            </tr>
          )) : (
            <tr><td colSpan={columns.length} className="px-2 py-3 text-neutral-500">{empty}</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

/* =============================================================================
   Utils: CSV export + file download
============================================================================= */
function exportCSV(filename, rows) {
  if (!rows?.length) return;
  const headers = Object.keys(rows[0]);
  const csv = [
    headers.join(","),
    ...rows.map(r => headers.map(h => {
      const v = r[h];
      const s = (v === null || v === undefined) ? "" : String(v);
      return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    }).join(","))
  ].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}

async function downloadTextFile(filename, content) {
  const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

/* =============================================================================
   Page
============================================================================= */
export default function AdminWaitlistPage() {
  const { me } = useAuth();
  const { pushToast } = useToast();

  // --- Filtres & pagination (recherche) ---
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");         // "", "pending", "confirmed", "activated"
  const [developer, setDeveloper] = useState("any"); // "any" | "true" | "false"
  const [order, setOrder] = useState("asc");        // "asc" | "desc"
  const [limit, setLimit] = useState(50);           // 10..500
  const [offset, setOffset] = useState(0);

  // --- Aperçu "next to activate" ---
  const [previewCount, setPreviewCount] = useState(20);
  const [onlyConfirmed, setOnlyConfirmed] = useState(true);

  // Guard
  if (!me?.is_admin) {
    return (
      <Page title="Admin — Waitlist" hideHeader>
        <div className="space-y-8">
          <header className="space-y-3">
            <h1 className="text-3xl md:text-5xl font-semibold tracking-tight">Admin — Waitlist</h1>
            <p className="max-w-2xl text-sm md:text-base text-neutral-600">Restricted area (admins only).</p>
          </header>
          <Card>
            <div className="text-neutral-800"><b>403.</b> This area is restricted to administrators.</div>
          </Card>
        </div>
      </Page>
    );
  }

  // ---------------------- DATA ----------------------
  // Totaux / top referrers
  const { data: wl, loading: L0, refetch: R0 } = useApi("/admin/waitlist");

  // Recherche principale
  const devParam = (developer === "true") ? "true" : (developer === "false") ? "false" : "";
  const statusParam = status || "";
  const searchUrl = useMemo(() => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (statusParam) params.set("status", statusParam);
    if (devParam) params.set("developer", devParam);
    if (order) params.set("order", order);
    params.set("limit", String(limit));
    params.set("offset", String(offset));
    return `/admin/waitlist/search?${params.toString()}`;
  }, [q, statusParam, devParam, order, limit, offset]);

  const { data: results, loading: L1, refetch: R1 } = useApi(searchUrl);

  // Aperçu next
  const nextUrl = useMemo(() => {
    const params = new URLSearchParams();
    params.set("count", String(previewCount));
    params.set("only_confirmed", String(!!onlyConfirmed));
    return `/admin/waitlist/next?${params.toString()}`;
  }, [previewCount, onlyConfirmed]);

  const { data: nextPreview, loading: L2, refetch: R2 } = useApi(nextUrl);

  const loadingAny = L0 || L1 || L2;
  const refreshAll = () => { R0?.(); R1?.(); R2?.(); };

  // ---------------------- ACTIONS ----------------------
  async function handleActivateNext() {
    try {
      const url = `/admin/waitlist/activate-next?count=${previewCount}&only_confirmed=${onlyConfirmed ? "true" : "false"}`;
      const res = await apiFetch(url, { method: "POST" });
      pushToast({
        title: "Activated",
        description: `Activated ${res?.count || 0} entries.`,
        tone: "success",
      });
      refreshAll();
    } catch (e) {
      pushToast({ title: "Activation failed", description: String(e), tone: "error" });
    }
  }

  async function handleActivateOne({ id, email }) {
    try {
      const payload = {};
      if (id) payload.id = id;
      if (email) payload.email = email;
      const res = await apiFetch("/admin/waitlist/activate-one", {
        method: "POST",
        body: JSON.stringify(payload),
        headers: { "Content-Type": "application/json" },
      });
      pushToast({
        title: "Activated",
        description: res?.entry?.email || res?.entry?.id,
        tone: "success",
      });
      refreshAll();
    } catch (e) {
      pushToast({ title: "Activate one failed", description: String(e), tone: "error" });
    }
  }

  async function handleDeactivateOne({ id, email }) {
    try {
      const payload = {};
      if (id) payload.id = id;
      if (email) payload.email = email;
      const res = await apiFetch("/admin/waitlist/deactivate-one", {
        method: "POST",
        body: JSON.stringify(payload),
        headers: { "Content-Type": "application/json" },
      });
      pushToast({
        title: "Deactivated",
        description: res?.entry?.email || res?.entry?.id,
        tone: "success",
      });
      refreshAll();
    } catch (e) {
      pushToast({ title: "Deactivate failed", description: String(e), tone: "error" });
    }
  }

  async function handleExportEmails() {
    try {
      const params = new URLSearchParams();
      if (statusParam) params.set("status", statusParam);
      if (devParam) params.set("developer", devParam);
      // sep=, header=false par défaut
      const txt = await apiFetch(`/admin/waitlist/emails?${params.toString()}`, { method: "GET" });
      await downloadTextFile("waitlist_emails.txt", typeof txt === "string" ? txt : String(txt));
    } catch (e) {
      pushToast({ title: "Export failed", description: String(e), tone: "error" });
    }
  }

  function resetAndSearch() {
    setOffset(0);
    R1?.();
  }

  function onPrevPage() {
    setOffset((o) => Math.max(0, o - limit));
  }

  function onNextPage() {
    if (results?.has_more) setOffset((o) => o + limit);
  }

  // Helpers
  const rows = results?.items || [];
  const showingFrom = rows.length ? offset + 1 : 0;
  const showingTo = offset + rows.length;

  // ---------------------- UI ----------------------
  return (
    <Page title="Admin — Waitlist" hideHeader>
      <div className="text-black space-y-10">
        {/* Hero */}
        <header className="space-y-3">
          <h1 className="text-3xl md:text-5xl font-semibold tracking-tight">Admin — Waitlist</h1>
          <p className="max-w-2xl text-sm md:text-base text-neutral-600">
            Search, review, and activate users from the waitlist. Bulk and single actions supported.
          </p>
        </header>

        {/* KPI grid (totaux) */}
        {L0 ? (
          <div className="grid gap-4 md:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => <SkeletonCard key={i} />)}
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-3">
            <MetricCard label="Total" value={wl?.total} />
            <MetricCard label="Confirmed" value={wl?.confirmed} />
            <MetricCard label="Activated" value={wl?.activated} />
          </div>
        )}

        {/* Filtre & actions haut de page */}
        <Section
          title="Search & filters"
          subtitle="Filter by status and developer profile; sort, paginate, export."
          actions={
            <div className="flex items-center gap-2">
              <Button size="sm" onClick={resetAndSearch}>Search</Button>
              <Button size="sm" variant="secondary" onClick={refreshAll}>Refresh</Button>
            </div>
          }
        >
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <label className="text-xs text-neutral-600">Query</label>
              <input
                value={q}
                onChange={e => setQ(e.target.value)}
                placeholder="email, ref_code, wl_token…"
                className="w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-neutral-200"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs text-neutral-600">Status</label>
              <select
                value={status}
                onChange={e => setStatus(e.target.value)}
                className="w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-sm"
              >
                <option value="">All</option>
                <option value="pending">Pending</option>
                <option value="confirmed">Confirmed</option>
                <option value="activated">Activated</option>
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-xs text-neutral-600">Developer</label>
              <select
                value={developer}
                onChange={e => setDeveloper(e.target.value)}
                className="w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-sm"
              >
                <option value="any">Any</option>
                <option value="true">Dev only</option>
                <option value="false">Non-dev</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="text-xs text-neutral-600">Order</label>
                <select
                  value={order}
                  onChange={e => setOrder(e.target.value)}
                  className="w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-sm"
                >
                  <option value="asc">Oldest first</option>
                  <option value="desc">Newest first</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-xs text-neutral-600">Per page</label>
                <select
                  value={limit}
                  onChange={e => { setLimit(Number(e.target.value)); setOffset(0); }}
                  className="w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-sm"
                >
                  {[10, 25, 50, 100, 200, 500].map(n => <option key={n} value={n}>{n}</option>)}
                </select>
              </div>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            <Button size="sm" onClick={() => results && exportCSV("waitlist_search.csv", rows)}>Export CSV</Button>
            <Button size="sm" onClick={handleExportEmails}>Export Emails (txt)</Button>
            <div className="text-xs text-neutral-600 ml-auto">
              Showing {fmtInt(showingFrom)}–{fmtInt(showingTo)} of {fmtInt(results?.total || 0)}
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" disabled={offset === 0} onClick={onPrevPage}>Prev</Button>
              <Button size="sm" disabled={!results?.has_more} onClick={onNextPage}>Next</Button>
            </div>
          </div>
        </Section>

        {/* Résultats recherche */}
        <Section title="Results" subtitle="Matched entries with quick actions.">
          {L1 ? <SkeletonCard /> : (
            <Table
              columns={[
                { key: "email", header: "Email", render: r => <span className="font-medium">{r.email}</span> },
                { key: "created_at", header: "Created", render: r => r.created_at ? fmtDate(new Date(r.created_at)) : "—" },
                { key: "confirmed_at", header: "Confirmed", render: r => r.confirmed_at ? fmtDate(new Date(r.confirmed_at)) : "—" },
                { key: "activated_at", header: "Activated", render: r => r.activated_at ? fmtDate(new Date(r.activated_at)) : "—" },
                { key: "developer", header: "Dev", render: r => (r.developer === null || r.developer === undefined) ? "—" : (r.developer ? "Yes" : "No") },
                { key: "ref_code", header: "Ref code" },
                { key: "referred_by_code", header: "Referred by" },
                { key: "confirmed_referrals", header: "Referrals", render: r => fmtInt(r.confirmed_referrals) },
                { key: "wl_token", header: "WL token", render: r => r.wl_token ? <code className="text-[11px]">{String(r.wl_token).slice(0,10)}…</code> : "—" },
                {
                  key: "actions", header: "Actions", render: r => (
                    <div className="flex flex-wrap gap-2">
                      {r.activated_at ? (
                        <Button size="xs" variant="secondary" onClick={() => handleDeactivateOne({ id: r.id })}>Deactivate</Button>
                      ) : (
                        <Button size="xs" onClick={() => handleActivateOne({ id: r.id })}>Activate</Button>
                      )}
                      <Button
                        size="xs"
                        variant="ghost"
                        onClick={() => navigator.clipboard?.writeText(r.email || "")}
                      >
                        Copy email
                      </Button>
                    </div>
                  )
                },
              ]}
              rows={rows}
              empty="No entries match your filters."
            />
          )}
        </Section>

        {/* Aperçu & activation en lot */}
        <Section
          title="Next to activate"
          subtitle="Preview the next entries and activate in bulk."
          actions={
            <div className="flex items-center gap-2">
              <Button size="sm" onClick={handleActivateNext}>Activate next {previewCount}</Button>
              <Button size="sm" variant="secondary" onClick={() => R2?.()}>Refresh</Button>
            </div>
          }
        >
          <div className="mb-4 grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="space-y-1">
              <label className="text-xs text-neutral-600">Count</label>
              <input
                type="number"
                min={1}
                max={500}
                value={previewCount}
                onChange={e => setPreviewCount(Math.min(500, Math.max(1, Number(e.target.value) || 1)))}
                className="w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-neutral-200"
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-neutral-600">Only confirmed</label>
              <select
                value={onlyConfirmed ? "1" : "0"}
                onChange={e => setOnlyConfirmed(e.target.value === "1")}
                className="w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-sm"
              >
                <option value="1">Yes</option>
                <option value="0">No (include pending)</option>
              </select>
            </div>
            <div className="flex items-end">
              <Button onClick={() => R2?.()} className="w-full md:w-auto">Preview</Button>
            </div>
          </div>

          {L2 ? <SkeletonCard /> : (
            <Table
              columns={[
                { key: "email", header: "Email", render: r => <span className="font-medium">{r.email}</span> },
                { key: "created_at", header: "Created", render: r => r.created_at ? fmtDate(new Date(r.created_at)) : "—" },
                { key: "confirmed_at", header: "Confirmed", render: r => r.confirmed_at ? fmtDate(new Date(r.confirmed_at)) : "—" },
                { key: "activated_at", header: "Activated", render: r => r.activated_at ? fmtDate(new Date(r.activated_at)) : "—" },
                { key: "ref_code", header: "Ref code" },
                { key: "confirmed_referrals", header: "Referrals", render: r => fmtInt(r.confirmed_referrals) },
              ]}
              rows={nextPreview?.items || []}
              empty="No candidates."
            />
          )}
        </Section>

        {/* Top referrers (rappel des totaux) */}
        <Section title="Top referrers" subtitle="Based on confirmed referrals.">
          {L0 ? <SkeletonCard /> : (
            <Table
              columns={[
                { key: "ref_code", header: "Ref code" },
                { key: "confirmed_referrals", header: "Confirmed", render: r => fmtInt(r.confirmed_referrals) },
              ]}
              rows={wl?.top_referrers || []}
              empty="No referrers yet."
            />
          )}
        </Section>

        <div className="flex items-center gap-2">
          <Button variant="secondary" onClick={refreshAll}>Refresh all</Button>
          {loadingAny && (
            <span className="text-xs text-neutral-500">Refreshing…</span>
          )}
        </div>
      </div>
    </Page>
  );
}
