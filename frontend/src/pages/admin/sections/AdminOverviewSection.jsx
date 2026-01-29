// src/pages/admin/sections/AdminOverviewSection.jsx
import React from "react";
import { useApi, fmtInt } from "@/App";
import { Section, MetricCard, Table, Badge } from "../AdminUI";

export function AdminOverviewSection() {
  const { data: overview, loading } = useApi("/admin/overview");

  if (loading) {
    return (
      <Section
        title="Overview"
        subtitle="Users, keys, tokens & functions — last 30 days."
      >
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <div
              key={i}
              className="h-24 md:h-28 rounded-2xl bg-neutral-100 animate-pulse"
            />
          ))}
        </div>
      </Section>
    );
  }

  const runsStatuses = overview?.runs_24h_by_status || {};
  const runs24hTotal = Object.values(runsStatuses).reduce(
    (a, b) => a + (b || 0),
    0
  );

  return (
    <div className="space-y-6">
      <Section
        title="Overview"
        subtitle="High-level view of users, usage and token economy."
      >
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-6">
          <MetricCard
            label="Users"
            value={overview?.users?.total}
            hint={`+${fmtInt(overview?.users?.new_7d)} in 7 days`}
          />
          <MetricCard
            label="New (30d)"
            value={overview?.users?.new_30d}
            hint="Sign-ups last 30 days"
          />
          <MetricCard
            label="Active API keys"
            value={overview?.api_keys?.active}
            hint={`${fmtInt(
              overview?.api_keys?.expiring_7d
            )} expiring in < 7d`}
          />
          <MetricCard
            label="Runs (24h)"
            value={runs24hTotal}
            hint="Submitted in last 24h"
          />
          <MetricCard
            label="Avg run duration (30d)"
            value={`${fmtInt(overview?.avg_run_duration_sec_30d)}s`}
          />
          <MetricCard
            label="Tokens net (30d)"
            value={overview?.tokens_30d?.net}
            hint={`Debits: ${fmtInt(
              overview?.tokens_30d?.debits
            )} • Creator: ${fmtInt(
              overview?.tokens_30d?.creator_credits
            )}`}
          />
        </div>
      </Section>

      <Section
        title="Runs by status — last 24h"
        subtitle="Distribution of runs across statuses."
      >
        <Table
          columns={[
            { key: "status", header: "Status" },
            {
              key: "count",
              header: "Count",
              render: (r) => fmtInt(r.count),
            },
          ]}
          rows={Object.entries(runsStatuses).map(([status, count]) => ({
            status,
            count: count || 0,
          }))}
          empty="No recent runs."
        />
      </Section>

      <Section
        title="Functions health"
        subtitle="How many functions are published and documented."
      >
        <div className="grid gap-4 md:grid-cols-3">
          <MetricCard
            label="Functions — total"
            value={overview?.functions?.total}
          />
          <MetricCard
            label="Monetized"
            value={overview?.functions?.monetized}
          />
          <MetricCard
            label="Missing metadata"
            value={overview?.functions?.missing_metadata}
            hint="No description and/or keywords"
          />
        </div>
        <div className="mt-4 text-xs text-neutral-500 flex items-center gap-2">
          <Badge>Docs</Badge>
          <span>
            Missing metadata = functions without proper description or keywords.
          </span>
        </div>
      </Section>
    </div>
  );
}
