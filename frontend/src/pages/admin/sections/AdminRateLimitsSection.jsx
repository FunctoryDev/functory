// src/pages/admin/sections/AdminRateLimitsSection.jsx
import React from "react";
import { useApi, fmtInt, cls } from "@/App";
import { Section, MetricCard, Table, Badge, StatusBadge, Card, ProgressMini } from "../AdminUI";

export function AdminRateLimitsSection() {
  const { data, loading } = useApi("/admin/rate-limits");

  if (loading) {
    return (
      <Section
        title="Rate Limits & Quotas"
        subtitle="Usage des clés API, limites AI et alertes."
      >
        <div className="grid gap-4 md:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div
              key={i}
              className="h-24 md:h-28 rounded-2xl bg-neutral-100 animate-pulse"
            />
          ))}
        </div>
      </Section>
    );
  }

  const apiKeys = data?.api_keys || {};
  const aiLimits = data?.ai_limits || {};
  const aiAlerts = data?.ai_alerts || {};
  const aiUsage = data?.ai_usage || {};

  const formatSeconds = (s) => {
    if (!s) return "0s";
    if (s < 60) return `${s}s`;
    if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`;
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    return `${h}h ${m}m`;
  };

  return (
    <div className="space-y-6">
      {/* Section API Keys Quotas */}
      <Section
        title="Quotas API Keys"
        subtitle="Usage des secondes mensuelles par clé API."
      >
        <div className="grid gap-4 md:grid-cols-4">
          <MetricCard
            label="Clés actives"
            value={apiKeys.total_active}
            hint="Total des clés API actives"
          />
          <MetricCard
            label="Avec usage ce mois"
            value={apiKeys.with_usage_this_month}
            hint="Clés ayant consommé du quota"
          />
          <MetricCard
            label="Secondes totales"
            value={formatSeconds(apiKeys.total_seconds_this_month)}
            hint="Consommation totale ce mois"
          />
          <MetricCard
            label="Proches limite"
            value={apiKeys.near_limit_count}
            hint={`${apiKeys.over_limit_count || 0} au-dessus de 100%`}
          />
        </div>

        {/* Top clés par usage */}
        <div className="mt-6">
          <h3 className="text-sm font-medium mb-3">Top clés par usage ce mois</h3>
          <Table
            columns={[
              {
                key: "user",
                header: "Utilisateur",
                render: (r) => (
                  <div>
                    <div className="font-medium text-xs">
                      {r.username || r.user_email?.split("@")[0] || "—"}
                    </div>
                    <div className="text-[10px] text-neutral-500 truncate max-w-[150px]">
                      {r.user_email || "No user"}
                    </div>
                  </div>
                ),
              },
              {
                key: "key",
                header: "Clé API",
                render: (r) => (
                  <div>
                    <div className="font-mono text-xs">{r.api_key_prefix}...</div>
                    <div className="text-[10px] text-neutral-500">{r.api_key_name}</div>
                  </div>
                ),
              },
              {
                key: "usage",
                header: "Usage",
                render: (r) => (
                  <div className="space-y-1">
                    <div className="text-xs">
                      {formatSeconds(r.used_seconds)} / {formatSeconds(r.allowed_seconds)}
                    </div>
                    <ProgressMini value={r.usage_pct} max={100} />
                  </div>
                ),
              },
              {
                key: "pct",
                header: "%",
                render: (r) => (
                  <span
                    className={cls(
                      "text-xs font-medium",
                      r.over_limit
                        ? "text-rose-600"
                        : r.near_limit
                        ? "text-amber-600"
                        : "text-neutral-600"
                    )}
                  >
                    {r.usage_pct}%
                  </span>
                ),
              },
              {
                key: "status",
                header: "Statut",
                render: (r) =>
                  r.over_limit ? (
                    <Badge>OVER</Badge>
                  ) : r.near_limit ? (
                    <span className="text-[10px] text-amber-600 font-medium">PROCHE</span>
                  ) : (
                    <span className="text-[10px] text-emerald-600">OK</span>
                  ),
              },
            ]}
            rows={apiKeys.top_by_usage || []}
            empty="Aucune clé avec usage ce mois."
          />
        </div>
      </Section>

      {/* Section AI Usage */}
      <Section
        title="Usage AI"
        subtitle="Requêtes AI, coûts et rate limiting."
      >
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-6">
          <MetricCard
            label="Requêtes (24h)"
            value={aiUsage.requests?.["24h"]}
          />
          <MetricCard
            label="Requêtes (7j)"
            value={aiUsage.requests?.["7d"]}
          />
          <MetricCard
            label="Requêtes (30j)"
            value={aiUsage.requests?.["30d"]}
          />
          <MetricCard
            label="Coût (24h)"
            value={`$${aiUsage.cost_usd?.["24h"]?.toFixed(2) || "0.00"}`}
          />
          <MetricCard
            label="Coût (7j)"
            value={`$${aiUsage.cost_usd?.["7d"]?.toFixed(2) || "0.00"}`}
          />
          <MetricCard
            label="Coût (30j)"
            value={`$${aiUsage.cost_usd?.["30d"]?.toFixed(2) || "0.00"}`}
          />
        </div>

        {/* Rate limited */}
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <Card hover={false} className="p-4 border-rose-100 bg-rose-50/30">
            <div className="space-y-1">
              <p className="text-xs text-rose-600 font-medium">Rate Limited (24h)</p>
              <p className="text-xl font-semibold text-rose-700">
                {fmtInt(aiUsage.rate_limited?.["24h"])}
              </p>
            </div>
          </Card>
          <Card hover={false} className="p-4 border-rose-100 bg-rose-50/30">
            <div className="space-y-1">
              <p className="text-xs text-rose-600 font-medium">Rate Limited (7j)</p>
              <p className="text-xl font-semibold text-rose-700">
                {fmtInt(aiUsage.rate_limited?.["7d"])}
              </p>
            </div>
          </Card>
          <Card hover={false} className="p-4 border-rose-100 bg-rose-50/30">
            <div className="space-y-1">
              <p className="text-xs text-rose-600 font-medium">Rate Limited (30j)</p>
              <p className="text-xl font-semibold text-rose-700">
                {fmtInt(aiUsage.rate_limited?.["30d"])}
              </p>
            </div>
          </Card>
        </div>

        {/* Top users AI */}
        <div className="mt-6">
          <h3 className="text-sm font-medium mb-3">Top utilisateurs AI (30j)</h3>
          <Table
            columns={[
              {
                key: "user",
                header: "Utilisateur",
                render: (r) => (
                  <div>
                    <div className="font-medium text-xs">
                      {r.username || r.email?.split("@")[0] || "—"}
                    </div>
                    <div className="text-[10px] text-neutral-500 truncate max-w-[150px]">
                      {r.email || "—"}
                    </div>
                  </div>
                ),
              },
              {
                key: "requests",
                header: "Requêtes",
                render: (r) => fmtInt(r.requests),
              },
              {
                key: "tokens",
                header: "Tokens",
                render: (r) => fmtInt(r.tokens),
              },
              {
                key: "cost",
                header: "Coût",
                render: (r) => `$${r.cost_usd?.toFixed(4) || "0.00"}`,
              },
            ]}
            rows={aiUsage.top_users || []}
            empty="Aucun usage AI."
          />
        </div>

        {/* Usage par feature */}
        <div className="mt-6">
          <h3 className="text-sm font-medium mb-3">Usage par feature (30j)</h3>
          <Table
            columns={[
              {
                key: "feature_key",
                header: "Feature",
                render: (r) => <span className="font-mono text-xs">{r.feature_key}</span>,
              },
              {
                key: "requests",
                header: "Requêtes",
                render: (r) => fmtInt(r.requests),
              },
              {
                key: "cost",
                header: "Coût",
                render: (r) => `$${r.cost_usd?.toFixed(4) || "0.00"}`,
              },
            ]}
            rows={aiUsage.by_feature || []}
            empty="Aucun usage par feature."
          />
        </div>
      </Section>

      {/* Section AI Limits */}
      <Section
        title="Limites AI Configurées"
        subtitle="Rate limits actifs par scope et feature."
      >
        <div className="grid gap-4 md:grid-cols-4">
          <MetricCard
            label="Limites actives"
            value={aiLimits.active_count}
          />
          <MetricCard
            label="Globales"
            value={aiLimits.by_scope?.global || 0}
          />
          <MetricCard
            label="Par utilisateur"
            value={aiLimits.by_scope?.user || 0}
          />
          <MetricCard
            label="Par feature"
            value={aiLimits.by_scope?.feature || 0}
          />
        </div>

        <div className="mt-6">
          <Table
            columns={[
              {
                key: "scope",
                header: "Scope",
                render: (r) => <Badge>{r.scope}</Badge>,
              },
              {
                key: "feature",
                header: "Feature",
                render: (r) => (
                  <span className="font-mono text-xs">{r.feature_key || "—"}</span>
                ),
              },
              {
                key: "limit",
                header: "Limite",
                render: (r) => (
                  <span className="text-xs">
                    {fmtInt(r.limit_value)} {r.limit_type}/{r.period}
                  </span>
                ),
              },
              {
                key: "action",
                header: "Action",
                render: (r) => (
                  <StatusBadge
                    status={
                      r.action_on_limit === "block"
                        ? "failed"
                        : r.action_on_limit === "warn"
                        ? "running"
                        : "completed"
                    }
                  />
                ),
              },
              {
                key: "threshold",
                header: "Alerte à",
                render: (r) => `${r.alert_threshold_pct}%`,
              },
            ]}
            rows={aiLimits.limits || []}
            empty="Aucune limite configurée."
          />
        </div>
      </Section>

      {/* Section Alertes */}
      <Section
        title="Alertes Rate Limit"
        subtitle="Alertes actives et récentes."
      >
        <div className="grid gap-4 md:grid-cols-4">
          <MetricCard
            label="Alertes actives"
            value={aiAlerts.active_count}
          />
          <MetricCard
            label="Critical"
            value={aiAlerts.by_severity?.critical || 0}
          />
          <MetricCard
            label="Warning"
            value={aiAlerts.by_severity?.warning || 0}
          />
          <MetricCard
            label="Info"
            value={aiAlerts.by_severity?.info || 0}
          />
        </div>

        <div className="mt-6">
          <h3 className="text-sm font-medium mb-3">Alertes récentes</h3>
          <Table
            columns={[
              {
                key: "severity",
                header: "Sévérité",
                render: (r) => (
                  <span
                    className={cls(
                      "inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase",
                      r.severity === "critical"
                        ? "bg-rose-100 text-rose-700"
                        : r.severity === "warning"
                        ? "bg-amber-100 text-amber-700"
                        : "bg-sky-100 text-sky-700"
                    )}
                  >
                    {r.severity}
                  </span>
                ),
              },
              {
                key: "type",
                header: "Type",
                render: (r) => <span className="text-xs">{r.alert_type}</span>,
              },
              {
                key: "feature",
                header: "Feature",
                render: (r) => (
                  <span className="font-mono text-xs">{r.feature_key || "—"}</span>
                ),
              },
              {
                key: "message",
                header: "Message",
                render: (r) => (
                  <span className="text-xs text-neutral-600 truncate max-w-[200px] block">
                    {r.message}
                  </span>
                ),
              },
              {
                key: "status",
                header: "Statut",
                render: (r) => <StatusBadge status={r.status} />,
              },
              {
                key: "created",
                header: "Date",
                render: (r) =>
                  r.created_at
                    ? new Date(r.created_at).toLocaleDateString("fr-FR", {
                        day: "2-digit",
                        month: "short",
                        hour: "2-digit",
                        minute: "2-digit",
                      })
                    : "—",
              },
            ]}
            rows={aiAlerts.recent || []}
            empty="Aucune alerte récente."
          />
        </div>
      </Section>
    </div>
  );
}
