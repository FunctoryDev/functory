// src/pages/admin/sections/AdminSignupsSection.jsx
import React from "react";
import { useApi, fmtInt, fmtDate } from "@/App";
import { Section, Table, MetricCard, Badge, exportCSV } from "../AdminUI";
import { Button } from "@/App";

export function AdminSignupsSection() {
  const { data: signups, loading, refetch } = useApi("/admin/signups");

  const stats = signups?.stats || {};

  const handleExport = () => {
    if (!signups?.latest?.length) return;
    exportCSV("signups_latest.csv", signups.latest);
  };

  return (
    <Section
      title="Signups"
      subtitle="Recent registrations and signup velocity over multiple windows."
      actions={
        <div className="flex items-center gap-2">
          <Button size="sm" onClick={handleExport}>
            Export CSV
          </Button>
          <Button size="sm" variant="outline" onClick={() => refetch?.()}>
            Refresh
          </Button>
        </div>
      }
    >
      {loading ? (
        <div className="space-y-6">
          <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-5">
            {Array.from({ length: 5 }).map((_, i) => (
              <div
                key={i}
                className="h-24 md:h-28 rounded-2xl bg-neutral-100 animate-pulse"
              />
            ))}
          </div>
          <div className="space-y-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <div
                key={i}
                className="h-10 rounded-xl bg-neutral-100 animate-pulse"
              />
            ))}
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Metrics */}
          <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-5">
            <MetricCard
              label="Users — total"
              value={stats.total ?? 0}
              hint="All registered users"
            />
            <MetricCard
              label="Signups — 24h"
              value={stats.last_24h ?? 0}
              hint="Created in the last 24h"
            />
            <MetricCard
              label="Signups — 7d"
              value={stats.last_7d ?? 0}
              hint="Created in the last 7 days"
            />
            <MetricCard
              label="Signups — 30d"
              value={stats.last_30d ?? 0}
              hint="Created in the last 30 days"
            />
            <MetricCard
              label="Signups — 365d"
              value={stats.last_365d ?? 0}
              hint="Created in the last 365 days"
            />
          </div>

          {/* Dernières inscriptions */}
          <div>
            <div className="mb-2 flex items-center gap-2">
              <p className="text-[11px] uppercase tracking-wide text-neutral-500">
                Latest 10 signups
              </p>
              <Badge>Users</Badge>
              <span className="text-[11px] text-neutral-500">
                Most recent user accounts.
              </span>
            </div>
            <Table
              columns={[
                {
                  key: "email",
                  header: "Email",
                  render: (r) => (
                    <span className="text-sm break-all">
                      {r.email || "—"}
                    </span>
                  ),
                },
                {
                  key: "created_at",
                  header: "Created at",
                  render: (r) =>
                    r.created_at
                      ? fmtDate(new Date(r.created_at))
                      : "—",
                },
                {
                  key: "is_admin",
                  header: "Role",
                  render: (r) =>
                    r.is_admin ? (
                      <Badge>Admin</Badge>
                    ) : (
                      <span className="text-xs text-neutral-500">User</span>
                    ),
                },
                {
                  key: "id",
                  header: "User ID",
                  render: (r) =>
                    r.id ? (
                      <code className="text-xs">
                        {String(r.id).slice(0, 8)}
                      </code>
                    ) : (
                      "—"
                    ),
                },
              ]}
              rows={signups?.latest || []}
              empty="No signups yet."
            />
          </div>
        </div>
      )}
    </Section>
  );
}
