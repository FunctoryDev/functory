// src/pages/admin/sections/AdminCatalogQualitySection.jsx
import React from "react";
import { useApi, fmtInt } from "@/App";
import { Section, Table, Badge } from "../AdminUI";
import { Button } from "@/App";
import { Link } from "react-router-dom";

export function AdminCatalogQualitySection() {
  const { data: qual, loading, refetch } = useApi("/admin/functions/quality");

  return (
    <Section
      title="Catalog quality"
      subtitle="Missing metadata & private functions with activity."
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
          <div>
            <div className="mb-2 flex items-center gap-2">
              <p className="text-[11px] uppercase tracking-wide text-neutral-500">
                Missing metadata
              </p>
              <Badge>Docs</Badge>
            </div>
            <Table
              columns={[
                {
                  key: "function",
                  header: "Function",
                  render: (r) => (
                    <div className="flex flex-col">
                      <Link
                        to={`/functions/${r.function_id}`}
                        className="text-sky-700 hover:underline"
                      >
                        {r.ns}/{r.name}
                      </Link>
                      <span className="text-xs text-neutral-500">
                        {r.visibility}
                      </span>
                    </div>
                  ),
                },
              ]}
              rows={(qual?.missing_metadata || []).map((x) => ({
                ...x,
                function: `${x.ns}/${x.name}`,
              }))}
              empty="All functions look documented. 🎉"
            />
          </div>

          <div>
            <div className="mb-2 text-[11px] uppercase tracking-wide text-neutral-500">
              Private with usage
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
              rows={qual?.private_with_usage || []}
              empty="No private functions with activity."
            />
          </div>
        </div>
      )}
    </Section>
  );
}
