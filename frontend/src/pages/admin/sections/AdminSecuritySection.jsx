// src/pages/admin/sections/AdminSecuritySection.jsx
import React from "react";
import { useApi, fmtInt } from "@/App";
import { Section, Table, MetricCard } from "../AdminUI";
import { Button } from "@/App";

export function AdminSecuritySection() {
  const { data: security, loading, refetch } = useApi("/admin/security");

  return (
    <Section
      title="Security & abuse signals"
      subtitle="IP allowances, demo tokens, revoked JWTs."
      actions={
        <Button size="sm" variant="outline" onClick={() => refetch?.()}>
          Refresh
        </Button>
      }
    >
      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <div
              key={i}
              className="h-16 rounded-xl bg-neutral-100 animate-pulse"
            />
          ))}
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <MetricCard
              label="Demo tokens — total"
              value={security?.demo_tokens_counts?.total}
            />
            <MetricCard
              label="Demo tokens — revoked"
              value={security?.demo_tokens_counts?.revoked}
            />
            <MetricCard
              label="Demo tokens — expired"
              value={security?.demo_tokens_counts?.expired}
            />
          </div>

          <div>
            <div className="mb-2 text-[11px] uppercase tracking-wide text-neutral-500">
              Top IP allowances
            </div>
            <Table
              columns={[
                { key: "ip_hash", header: "IP (hash)" },
                {
                  key: "granted_total",
                  header: "Tokens granted",
                  render: (r) => fmtInt(r.granted_total),
                },
                {
                  key: "claims",
                  header: "Claims",
                  render: (r) => fmtInt(r.claims),
                },
              ]}
              rows={security?.top_ip_allowances || []}
              empty="No allowances."
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <MetricCard
              label="Revoked tokens (JWT)"
              value={security?.revoked_tokens}
            />
          </div>
        </div>
      )}
    </Section>
  );
}
