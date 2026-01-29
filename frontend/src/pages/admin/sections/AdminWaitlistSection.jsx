// src/pages/admin/sections/AdminWaitlistSection.jsx
import React from "react";
import { useApi, fmtInt } from "@/App";
import { Section, Table, MetricCard, exportCSV } from "../AdminUI";
import { Button } from "@/App";

export function AdminWaitlistSection() {
  const { data: wl, loading, refetch } = useApi("/admin/waitlist");

  const handleExport = () => {
    if (!wl?.top_referrers?.length) return;
    exportCSV("waitlist_top_referrers.csv", wl.top_referrers);
  };

  return (
    <Section
      title="Waitlist"
      subtitle="Totals, confirmations, activations, top referrers."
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
            <MetricCard label="Total" value={wl?.total} />
            <MetricCard label="Confirmed" value={wl?.confirmed} />
            <MetricCard label="Activated" value={wl?.activated} />
          </div>

          <div>
            <div className="mb-2 text-[11px] uppercase tracking-wide text-neutral-500">
              Top referrers
            </div>
            <Table
              columns={[
                { key: "ref_code", header: "Ref code" },
                {
                  key: "confirmed_referrals",
                  header: "Confirmed",
                  render: (r) => fmtInt(r.confirmed_referrals),
                },
              ]}
              rows={wl?.top_referrers || []}
              empty="No referrers yet."
            />
          </div>
        </div>
      )}
    </Section>
  );
}
