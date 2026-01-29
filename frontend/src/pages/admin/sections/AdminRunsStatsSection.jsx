// src/pages/admin/sections/AdminRunsStatsSection.jsx
import React from "react";
import { useApi, fmtInt } from "@/App";
import { Section, MetricCard, Card } from "../AdminUI";

export function AdminRunsStatsSection() {
  const { data, loading } = useApi("/admin/runs-stats");

  if (loading) {
    return (
      <Section
        title="Runs & Marge Functory"
        subtitle="Volume de runs et marge plateforme sur 24h, 7j, 30j."
      >
        <div className="grid gap-4 md:grid-cols-3">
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

  const runs = data?.runs || {};
  const margin = data?.margin || {};

  // Conversion tokens -> € (1 token = 0.0001€ = 100 micro-tokens)
  const tokensToEur = (tokens) => {
    if (!tokens) return "0.00 €";
    return (tokens / 10000).toFixed(2) + " €";
  };

  return (
    <div className="space-y-6">
      {/* Section Runs */}
      <Section
        title="Volume de Runs"
        subtitle="Nombre de runs soumis et complétés par période."
      >
        <div className="grid gap-4 md:grid-cols-3">
          <MetricCard
            label="Runs (24h)"
            value={runs["24h"]?.total}
            hint={`${fmtInt(runs["24h"]?.completed)} complétés`}
          />
          <MetricCard
            label="Runs (7j)"
            value={runs["7d"]?.total}
            hint={`${fmtInt(runs["7d"]?.completed)} complétés`}
          />
          <MetricCard
            label="Runs (30j)"
            value={runs["30d"]?.total}
            hint={`${fmtInt(runs["30d"]?.completed)} complétés`}
          />
        </div>
      </Section>

      {/* Section Marge Functory */}
      <Section
        title="Marge Functory"
        subtitle="Revenus plateforme (après part créateurs) par période."
      >
        <div className="grid gap-4 md:grid-cols-3">
          {/* 24h */}
          <Card hover={false} className="p-5 md:p-6">
            <div className="space-y-3">
              <p className="text-xs text-neutral-500 font-medium uppercase tracking-wide">
                24 heures
              </p>
              <p className="text-2xl font-semibold text-emerald-600 tabular-nums">
                {tokensToEur(margin["24h"]?.platform_margin)}
              </p>
              <div className="text-xs text-neutral-500 space-y-1">
                <p>
                  Revenus bruts:{" "}
                  <span className="font-medium text-neutral-700">
                    {tokensToEur(margin["24h"]?.total_revenue)}
                  </span>
                </p>
                <p>
                  Part créateurs:{" "}
                  <span className="font-medium text-neutral-700">
                    {tokensToEur(margin["24h"]?.creator_share)}
                  </span>
                </p>
              </div>
            </div>
          </Card>

          {/* 7j */}
          <Card hover={false} className="p-5 md:p-6">
            <div className="space-y-3">
              <p className="text-xs text-neutral-500 font-medium uppercase tracking-wide">
                7 jours
              </p>
              <p className="text-2xl font-semibold text-emerald-600 tabular-nums">
                {tokensToEur(margin["7d"]?.platform_margin)}
              </p>
              <div className="text-xs text-neutral-500 space-y-1">
                <p>
                  Revenus bruts:{" "}
                  <span className="font-medium text-neutral-700">
                    {tokensToEur(margin["7d"]?.total_revenue)}
                  </span>
                </p>
                <p>
                  Part créateurs:{" "}
                  <span className="font-medium text-neutral-700">
                    {tokensToEur(margin["7d"]?.creator_share)}
                  </span>
                </p>
              </div>
            </div>
          </Card>

          {/* 30j */}
          <Card hover={false} className="p-5 md:p-6">
            <div className="space-y-3">
              <p className="text-xs text-neutral-500 font-medium uppercase tracking-wide">
                30 jours
              </p>
              <p className="text-2xl font-semibold text-emerald-600 tabular-nums">
                {tokensToEur(margin["30d"]?.platform_margin)}
              </p>
              <div className="text-xs text-neutral-500 space-y-1">
                <p>
                  Revenus bruts:{" "}
                  <span className="font-medium text-neutral-700">
                    {tokensToEur(margin["30d"]?.total_revenue)}
                  </span>
                </p>
                <p>
                  Part créateurs:{" "}
                  <span className="font-medium text-neutral-700">
                    {tokensToEur(margin["30d"]?.creator_share)}
                  </span>
                </p>
              </div>
            </div>
          </Card>
        </div>

        {/* Tokens bruts pour référence */}
        <div className="mt-4 text-xs text-neutral-500">
          <details>
            <summary className="cursor-pointer hover:text-neutral-700">
              Voir les montants en tokens
            </summary>
            <div className="mt-2 grid gap-2 md:grid-cols-3 text-[11px]">
              <div>
                <strong>24h:</strong> Marge {fmtInt(margin["24h"]?.platform_margin)} tokens
                (Brut: {fmtInt(margin["24h"]?.total_revenue)}, Créateurs: {fmtInt(margin["24h"]?.creator_share)})
              </div>
              <div>
                <strong>7j:</strong> Marge {fmtInt(margin["7d"]?.platform_margin)} tokens
                (Brut: {fmtInt(margin["7d"]?.total_revenue)}, Créateurs: {fmtInt(margin["7d"]?.creator_share)})
              </div>
              <div>
                <strong>30j:</strong> Marge {fmtInt(margin["30d"]?.platform_margin)} tokens
                (Brut: {fmtInt(margin["30d"]?.total_revenue)}, Créateurs: {fmtInt(margin["30d"]?.creator_share)})
              </div>
            </div>
          </details>
        </div>
      </Section>
    </div>
  );
}
