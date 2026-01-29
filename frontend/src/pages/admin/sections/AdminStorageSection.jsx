// src/pages/admin/sections/AdminStorageSection.jsx
import React from "react";
import { useApi, fmtInt, fmtDate } from "@/App";
import { Section, Table, ProgressMini, exportCSV } from "../AdminUI";
import { Button } from "@/App";

export function AdminStorageSection() {
  const { data: storage, loading, refetch } = useApi("/admin/storage");

  const handleExportBuckets = () => {
    if (!storage?.by_bucket?.length) return;
    exportCSV(
      "storage_buckets.csv",
      (storage.by_bucket || []).map((x) => ({
        bucket: x.bucket,
        count: x.count,
        bytes: x.bytes,
      }))
    );
  };

  const maxBytes = Math.max(
    ...((storage?.by_bucket || []).map((b) => b.bytes || 1)),
    1
  );

  return (
    <Section
      title="Storage"
      subtitle="Usage by bucket, largest files, stale uploads."
      actions={
        <div className="flex items-center gap-2">
          <Button size="sm" onClick={handleExportBuckets}>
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
              className="h-16 rounded-xl bg-neutral-100 animate-pulse"
            />
          ))}
        </div>
      ) : (
        <div className="space-y-6">
          <div className="space-y-3">
            {(storage?.by_bucket || []).map((b, i) => (
              <div key={i} className="space-y-1">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium">{b.bucket}</span>
                  <span className="text-neutral-500">
                    {fmtInt(b.count)} files
                  </span>
                </div>
                <ProgressMini value={b.bytes} max={maxBytes} />
                <div className="text-[11px] text-neutral-500">
                  {fmtInt(b.bytes)} bytes
                </div>
              </div>
            ))}
          </div>

          <div>
            <div className="mb-2 text-[11px] uppercase tracking-wide text-neutral-500">
              Largest files
            </div>
            <Table
              columns={[
                {
                  key: "id",
                  header: "ID",
                  render: (r) => (
                    <code className="text-xs">{r.id.slice(0, 8)}</code>
                  ),
                },
                { key: "bucket", header: "Bucket" },
                {
                  key: "key",
                  header: "Key",
                  render: (r) => (
                    <span className="break-all">{r.key || r.object_key}</span>
                  ),
                },
                {
                  key: "bytes",
                  header: "Bytes",
                  render: (r) => fmtInt(r.bytes),
                },
                {
                  key: "created_at",
                  header: "Created",
                  render: (r) =>
                    r.created_at
                      ? fmtDate(new Date(r.created_at))
                      : "—",
                },
              ]}
              rows={storage?.largest || []}
              empty="No files."
            />
          </div>

          <div>
            <div className="mb-2 text-[11px] uppercase tracking-wide text-neutral-500">
              Stale uploads
            </div>
            <Table
              columns={[
                {
                  key: "id",
                  header: "Upload",
                  render: (r) => (
                    <code className="text-xs">{r.id.slice(0, 8)}</code>
                  ),
                },
                { key: "status", header: "Status" },
                {
                  key: "key",
                  header: "Key",
                  render: (r) => (
                    <span className="break-all">{r.key || r.object_key}</span>
                  ),
                },
                {
                  key: "expires_at",
                  header: "Expired",
                  render: (r) =>
                    r.expires_at ? fmtDate(new Date(r.expires_at)) : "—",
                },
              ]}
              rows={storage?.stale_uploads || []}
              empty="No stale uploads."
            />
          </div>
        </div>
      )}
    </Section>
  );
}
