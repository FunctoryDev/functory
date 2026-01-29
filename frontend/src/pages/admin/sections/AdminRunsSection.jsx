// src/pages/admin/sections/AdminRunsSection.jsx
import React from "react";
import { useApi, fmtInt } from "@/App";
import { Section, Table, StatusBadge, exportCSV } from "../AdminUI";
import { Button } from "@/App";
import { Link } from "react-router-dom";

export function AdminRunsSection() {
  const { data: runs, loading, refetch } = useApi(
    "/admin/runs/recent?limit=50"
  );

  const handleExport = () => {
    if (!runs?.items?.length) return;
    exportCSV("recent_runs.csv", runs.items);
  };

  return (
    <Section
      title="Recent runs"
      subtitle="Latest executions and billing signals."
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
          {Array.from({ length: 4 }).map((_, i) => (
            <div
              key={i}
              className="h-12 rounded-xl bg-neutral-100 animate-pulse"
            />
          ))}
        </div>
      ) : (
        <Table
          columns={[
            {
              key: "run_id",
              header: "Run",
              render: (r) => (
                <code className="text-xs">{(r.run_id || "").slice(0, 8)}</code>
              ),
            },
            {
              key: "status",
              header: "Status",
              render: (r) => <StatusBadge status={r.status} />,
            },
            { key: "deployment", header: "Deployment" },
            {
              key: "duration_sec",
              header: "Duration",
              render: (r) => `${fmtInt(r.duration_sec)}s`,
            },
            {
              key: "billed_seconds",
              header: "Billed s",
              render: (r) => fmtInt(r.billed_seconds),
            },
            {
              key: "billed_tokens",
              header: "Billed tok",
              render: (r) => fmtInt(r.billed_tokens),
            },
            {
              key: "user_id",
              header: "User",
              render: (r) =>
                r.user_id ? (
                  <code className="text-xs">{r.user_id.slice(0, 8)}</code>
                ) : (
                  "—"
                ),
            },
            {
              key: "function_id",
              header: "Function",
              render: (r) =>
                r.function_id ? (
                  <Link
                    className="text-sky-700 hover:underline text-xs"
                    to={`/functions/${r.function_id}`}
                  >
                    {r.function_id.slice(0, 8)}
                  </Link>
                ) : (
                  "—"
                ),
            },
          ]}
          rows={runs?.items || []}
          empty="No recent runs."
        />
      )}
    </Section>
  );
}
