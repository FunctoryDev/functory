// src/pages/admin/sections/AdminActivationSection.jsx
import React, { useState } from "react";
import { useApi, fmtInt, fmtDate } from "@/App";
import {
  Section,
  Table,
  MetricCard,
  ProgressMini,
  exportCSV,
  Badge,
} from "../AdminUI";
import { Button } from "@/App";

function formatDuration(seconds) {
  if (seconds == null || Number.isNaN(seconds)) return "—";
  const s = Math.max(0, Math.round(seconds));
  const days = Math.floor(s / 86400);
  const hours = Math.floor((s % 86400) / 3600);
  const minutes = Math.floor((s % 3600) / 60);

  if (days >= 1) return `${days}d ${hours}h`;
  if (hours >= 1) return `${hours}h ${minutes}m`;
  return `${minutes}m`;
}

export function AdminActivationSection() {
  const [windowDays, setWindowDays] = useState(60);

  // Cohorte configurable (pour le reste du dashboard)
  const {
    data: activation,
    loading,
    refetch,
  } = useApi(`/admin/activation?signup_window_days=${windowDays}`);

  // Time-to-activation spécifique : 7j & 30j (signups)
  const {
    data: activation7,
    loading: loading7,
    refetch: refetch7,
  } = useApi(`/admin/activation?signup_window_days=7`);

  const {
    data: activation30,
    loading: loading30,
    refetch: refetch30,
  } = useApi(`/admin/activation?signup_window_days=30`);

  const cohort = activation?.cohort || {};
  const rates = cohort.rates || {};
  const med7 = activation7?.median_times_sec || {};
  const med30 = activation30?.median_times_sec || {};
  const histogram = activation?.first_run_histogram || [];
  const activated = activation?.recently_activated_users || [];

  const maxHistUsers =
    histogram.length > 0 ? Math.max(...histogram.map((h) => h.users || 0)) || 1 : 1;

  const handleExportActivated = () => {
    if (!activated?.length) return;
    exportCSV(
      "recent_activated_users.csv",
      activated.map((u) => ({
        user_id: u.user_id,
        email: u.email,
        signup_at: u.signup_at,
        first_api_key_at: u.first_api_key_at,
        first_run_at: u.first_run_at,
        first_function_at: u.first_function_at,
      }))
    );
  };

  const handleRefreshAll = () => {
    refetch?.();
    refetch7?.();
    refetch30?.();
  };

  const anyLoading = loading || loading7 || loading30;

  return (
    <Section
      title="Activation & Onboarding"
      subtitle="From signup to first API key, first run and first function."
      actions={
        <div className="flex items-center gap-2">
          <select
            value={windowDays}
            onChange={(e) => setWindowDays(Number(e.target.value))}
            className="rounded-lg border border-neutral-200 bg-white px-2 py-1 text-xs"
          >
            {[7, 14, 30, 60, 90].map((d) => (
              <option key={d} value={d}>
                Cohort: last {d}d
              </option>
            ))}
          </select>
          <Button size="sm" variant="outline" onClick={handleRefreshAll}>
            Refresh
          </Button>
        </div>
      }
    >
      {anyLoading ? (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <div
                key={i}
                className="h-24 md:h-28 rounded-2xl bg-neutral-100 animate-pulse"
              />
            ))}
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <div
                key={i}
                className="h-24 md:h-28 rounded-2xl bg-neutral-100 animate-pulse"
              />
            ))}
          </div>
          <div className="h-32 rounded-2xl bg-neutral-100 animate-pulse" />
        </div>
      ) : (
        <div className="space-y-8">
          {/* Top metrics – activation rates (fenêtre configurable) */}
          <div>
            <div className="mb-2 flex items-center gap-2">
              <p className="text-xs font-medium uppercase tracking-wide text-neutral-500">
                Signup cohort
              </p>
              <Badge>{activation?.signup_window_days || windowDays}d</Badge>
            </div>
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
              <MetricCard
                label="New users (cohort)"
                value={cohort.new_users || 0}
                hint={`Signed up in last ${activation?.signup_window_days || windowDays} days`}
              />
              <MetricCard
                label="Activation — API key (7d)"
                value={`${Math.round((rates.api_key_7d || 0) * 100)}%`}
                hint={`${fmtInt(cohort.with_api_key_7d || 0)} users created a key`}
              />
              <MetricCard
                label="Activation — run (7d)"
                value={`${Math.round((rates.run_7d || 0) * 100)}%`}
                hint={`${fmtInt(cohort.with_run_7d || 0)} users ran something`}
              />
              <MetricCard
                label="Activation — function (30d)"
                value={`${Math.round((rates.function_30d || 0) * 100)}%`}
                hint={`${fmtInt(cohort.with_function_30d || 0)} users created a function`}
              />
            </div>
          </div>

          {/* Time to activation – toujours basé sur les signups des 7 / 30 derniers jours */}
          <div>
            <div className="mb-2 text-[11px] uppercase tracking-wide text-neutral-500">
              Time to activation (signup cohorts)
            </div>
            <div className="grid gap-6">
              {/* 7 derniers jours */}
              <div>
                <p className="mb-1 text-xs font-medium text-neutral-500">
                  Last 7 days – median time from signup
                </p>
                <div className="grid gap-4 md:grid-cols-3">
                  <MetricCard
                    label="Signup → first API key"
                    value={formatDuration(med7.signup_to_first_api_key)}
                    hint={`${fmtInt(activation7?.cohort?.new_users || 0)} signups (7d)`}
                  />
                  <MetricCard
                    label="Signup → first run"
                    value={formatDuration(med7.signup_to_first_run)}
                    hint={`${fmtInt(activation7?.cohort?.new_users || 0)} signups (7d)`}
                  />
                  <MetricCard
                    label="Signup → first function"
                    value={formatDuration(med7.signup_to_first_function)}
                    hint={`${fmtInt(activation7?.cohort?.new_users || 0)} signups (7d)`}
                  />
                </div>
              </div>

              {/* 30 derniers jours */}
              <div>
                <p className="mb-1 text-xs font-medium text-neutral-500">
                  Last 30 days – median time from signup
                </p>
                <div className="grid gap-4 md:grid-cols-3">
                  <MetricCard
                    label="Signup → first API key"
                    value={formatDuration(med30.signup_to_first_api_key)}
                    hint={`${fmtInt(activation30?.cohort?.new_users || 0)} signups (30d)`}
                  />
                  <MetricCard
                    label="Signup → first run"
                    value={formatDuration(med30.signup_to_first_run)}
                    hint={`${fmtInt(activation30?.cohort?.new_users || 0)} signups (30d)`}
                  />
                  <MetricCard
                    label="Signup → first function"
                    value={formatDuration(med30.signup_to_first_function)}
                    hint={`${fmtInt(activation30?.cohort?.new_users || 0)} signups (30d)`}
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Histogram first runs (fenêtre configurable) */}
          <div>
            <div className="mb-2 flex items-center gap-2">
              <p className="text-[11px] uppercase tracking-wide text-neutral-500">
                First runs per day
              </p>
              <Badge>Activation curve</Badge>
            </div>
            <Table
              columns={[
                {
                  key: "date",
                  header: "Date",
                  render: (r) =>
                    r.date ? <span>{fmtDate(new Date(r.date))}</span> : "—",
                },
                {
                  key: "users",
                  header: "Users",
                  render: (r) => fmtInt(r.users || 0),
                },
                {
                  key: "bar",
                  header: "",
                  render: (r) => (
                    <div className="min-w-[120px]">
                      <ProgressMini value={r.users || 0} max={maxHistUsers || 1} />
                    </div>
                  ),
                },
              ]}
              rows={histogram}
              empty="No first runs yet for this cohort."
            />
          </div>

          {/* Recently activated users (fenêtre configurable) */}
          <div>
            <div className="mb-2 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <p className="text-[11px] uppercase tracking-wide text-neutral-500">
                  Recently activated users
                </p>
                <Badge>Last 10</Badge>
              </div>
              <Button size="sm" onClick={handleExportActivated}>
                Export CSV
              </Button>
            </div>
            <Table
              columns={[
                {
                  key: "user",
                  header: "User",
                  render: (r) => (
                    <div className="flex flex-col">
                      <code className="text-xs">
                        {(r.user_id || "").slice(0, 8)}
                      </code>
                      <span className="text-xs text-neutral-500">
                        {r.email || "—"}
                      </span>
                    </div>
                  ),
                },
                {
                  key: "signup_at",
                  header: "Signed up",
                  render: (r) =>
                    r.signup_at ? fmtDate(new Date(r.signup_at)) : "—",
                },
                {
                  key: "first_api_key_at",
                  header: "First API key",
                  render: (r) =>
                    r.first_api_key_at
                      ? fmtDate(new Date(r.first_api_key_at))
                      : "—",
                },
                {
                  key: "first_run_at",
                  header: "First run",
                  render: (r) =>
                    r.first_run_at ? fmtDate(new Date(r.first_run_at)) : "—",
                },
                {
                  key: "first_function_at",
                  header: "First function",
                  render: (r) =>
                    r.first_function_at
                      ? fmtDate(new Date(r.first_function_at))
                      : "—",
                },
              ]}
              rows={activated}
              empty="No activated users yet for this cohort."
            />
          </div>
        </div>
      )}
    </Section>
  );
}
