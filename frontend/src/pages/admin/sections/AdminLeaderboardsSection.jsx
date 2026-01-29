// src/pages/admin/sections/AdminLeaderboardsSection.jsx
import React, { useState } from "react";
import { useApi, fmtInt } from "@/App";
import { Section, Table, Badge, exportCSV } from "../AdminUI";
import { Button } from "@/App";
import { Link } from "react-router-dom";

export function AdminLeaderboardsSection() {
  const [windowDays, setWindowDays] = useState(30);
  const [lbLimit, setLbLimit] = useState(10);

  const { data: leader, loading, refetch } = useApi(
    `/admin/leaderboards?window_days=${windowDays}&limit=${lbLimit}`
  );

  const handleExport = () => {
    if (!leader) return;
    exportCSV(`leaderboards_${windowDays}d.csv`, [
      ...(leader?.top_spenders || []).map((x) => ({ type: "spender", ...x })),
      ...(leader?.top_earners || []).map((x) => ({ type: "earner", ...x })),
      ...(leader?.top_functions_by_revenue || []).map((x) => ({
        type: "fn_revenue",
        ...x,
      })),
      ...(leader?.top_functions_by_usage || []).map((x) => ({
        type: "fn_usage",
        ...x,
      })),
    ]);
  };

  return (
    <Section
      title={`Leaderboards — ${windowDays}d`}
      subtitle="Top spenders & earners, functions by revenue and by usage."
      actions={
        <div className="flex items-center gap-2">
          <select
            value={windowDays}
            onChange={(e) => setWindowDays(Number(e.target.value))}
            className="rounded-lg border border-neutral-200 bg-white px-2 py-1 text-xs"
          >
            {[7, 30, 90, 180].map((d) => (
              <option key={d} value={d}>
                Window: {d}d
              </option>
            ))}
          </select>
          <select
            value={lbLimit}
            onChange={(e) => setLbLimit(Number(e.target.value))}
            className="rounded-lg border border-neutral-200 bg-white px-2 py-1 text-xs"
          >
            {[5, 10, 20, 50].map((n) => (
              <option key={n} value={n}>
                Top {n}
              </option>
            ))}
          </select>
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
        <div className="space-y-4">
          {Array.from({ length: 3 }).map((_, i) => (
            <div
              key={i}
              className="h-20 rounded-xl bg-neutral-100 animate-pulse"
            />
          ))}
        </div>
      ) : (
        <div className="space-y-6">
          <div>
            <div className="mb-2 flex items-center gap-2">
              <p className="text-xs font-medium uppercase tracking-wide text-neutral-500">
                Top spenders
              </p>
              <Badge>Economy</Badge>
            </div>
            <Table
              columns={[
                { key: "user_id", header: "User" },
                {
                  key: "tokens_spent",
                  header: "Tokens",
                  render: (r) => fmtInt(r.tokens_spent),
                },
              ]}
              rows={leader?.top_spenders || []}
              empty="No spenders yet."
            />
          </div>

          <div>
            <div className="mb-2 flex items-center gap-2">
              <p className="text-xs font-medium uppercase tracking-wide text-neutral-500">
                Top earners
              </p>
              <Badge>Creators</Badge>
            </div>
            <Table
              columns={[
                { key: "user_id", header: "User" },
                {
                  key: "tokens_earned",
                  header: "Tokens",
                  render: (r) => fmtInt(r.tokens_earned),
                },
              ]}
              rows={leader?.top_earners || []}
              empty="No earners yet."
            />
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <div>
              <div className="mb-2 text-[11px] uppercase tracking-wide text-neutral-500">
                Functions by revenue
              </div>
              <Table
                columns={[
                  {
                    key: "function_id",
                    header: "Function",
                    render: (r) => (
                      <Link
                        className="text-sky-700 hover:underline"
                        to={`/functions/${r.function_id}`}
                      >
                        {r.function_id}
                      </Link>
                    ),
                  },
                  {
                    key: "tokens_billed",
                    header: "Tokens",
                    render: (r) => fmtInt(r.tokens_billed),
                  },
                ]}
                rows={leader?.top_functions_by_revenue || []}
                empty="No revenues yet."
              />
            </div>
            <div>
              <div className="mb-2 text-[11px] uppercase tracking-wide text-neutral-500">
                Functions by usage
              </div>
              <Table
                columns={[
                  {
                    key: "function_id",
                    header: "Function",
                    render: (r) => (
                      <Link
                        className="text-sky-700 hover:underline"
                        to={`/functions/${r.function_id}`}
                      >
                        {r.function_id}
                      </Link>
                    ),
                  },
                  {
                    key: "runs_succeeded",
                    header: "Runs",
                    render: (r) => fmtInt(r.runs_succeeded),
                  },
                ]}
                rows={leader?.top_functions_by_usage || []}
                empty="No runs yet."
              />
            </div>
          </div>
        </div>
      )}
    </Section>
  );
}
