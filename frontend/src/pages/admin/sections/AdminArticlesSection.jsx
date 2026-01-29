// src/pages/admin/sections/AdminArticlesSection.jsx
import React, { useState } from "react";
import { Section, Table, Badge } from "../AdminUI";
import { Button } from "@/App";
import { apiFetch, useAuth } from "@/app-ctx";

export function AdminArticlesSection() {
  const { jwt } = useAuth();
  const [rawJson, setRawJson] = useState("");
  const [status, setStatus] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  // --- Debug / analyse d'erreur ---
  const [analyzing, setAnalyzing] = useState(false);
  const [debugInfo, setDebugInfo] = useState(null);

  const sleep = (ms) => new Promise((res) => setTimeout(res, ms));

  async function analyzeError(err) {
    setAnalyzing(true);
    setDebugInfo({
      steps: [],
      httpStatus: err?.status ?? null,
      rawMessage: err?.message ?? null,
      backendDetail: err?.data?.detail ?? null,
    });

    // Pour ne pas freeze : on découpe l'analyse avec des petits timeouts
    const pushStep = async (label) => {
      setDebugInfo((prev) => ({
        ...(prev || { steps: [] }),
        steps: [...(prev?.steps || []), label],
      }));
      await sleep(200);
    };

    try {
      await pushStep("✅ JSON saisi valide (parse OK côté client).");

      if (err?.status) {
        await pushStep(`📡 Requête envoyée, HTTP status: ${err.status}.`);

        if (err.status === 401 || err.status === 403) {
          await pushStep("🔐 Problème d'auth (JWT expiré/manquant ?).");
        } else if (err.status === 422) {
          await pushStep(
            "📦 Erreur de validation côté backend (schéma Pydantic / champs manquants)."
          );
        } else if (err.status >= 500) {
          await pushStep(
            "🔥 Erreur interne serveur (bug dans la route /admin/articles/import ?)."
          );
        }
      } else {
        await pushStep(
          "🌐 Pas de status HTTP → probable erreur réseau / CORS / fetch."
        );
      }

      if (err?.data?.detail) {
        await pushStep("🧩 Le backend a renvoyé un `detail` (voir ci-dessous).");
      } else {
        await pushStep(
          "ℹ️ Le backend n'a pas renvoyé de `detail` → message générique `Unexpected error`."
        );
      }

      await pushStep("🛠️ Ouvre la console (F12) pour voir l'erreur complète.");
    } finally {
      setAnalyzing(false);
    }
  }

  const handleImport = async () => {
    setStatus(null);
    setResult(null);
    setDebugInfo(null);

    let parsed;
    try {
      parsed = JSON.parse(rawJson || "[]");
      if (!Array.isArray(parsed)) {
        throw new Error("JSON root must be an array");
      }
    } catch (err) {
      setStatus({
        kind: "error",
        message: `Invalid JSON: ${err.message}`,
      });
      return;
    }

    if (!parsed.length) {
      setStatus({
        kind: "error",
        message: "No items found in JSON array.",
      });
      return;
    }

    setLoading(true);
    try {
      const resp = await apiFetch("/admin/articles/import", {
        method: "POST",
        json: parsed,
        jwt,
      });

      setResult(resp);
      setStatus({
        kind: "success",
        message: `Imported ${resp.created || 0} articles.`,
      });
    } catch (err) {
      console.error("Import error /admin/articles/import", err);
      setStatus({
        kind: "error",
        message: err?.message || "Import failed.",
      });
      analyzeError(err);
    } finally {
      setLoading(false);
    }
  };

  const articles = result?.articles || [];

  return (
    <Section
      title="Articles import"
      subtitle="Paste generated JSON and schedule 3 articles per day, spaced by 8 hours."
      actions={
        <Button size="sm" onClick={handleImport} disabled={loading}>
          {loading ? "Importing..." : "Import articles"}
        </Button>
      }
    >
      <div className="space-y-4">
        <div className="space-y-1 text-xs text-neutral-600">
          <p>
            Expected format: an array of objects like{" "}
            <code className="rounded bg-neutral-100 px-1 py-0.5">
              {"{ title, slug, html, category, meta_description, model, ... }"}
            </code>
            .
          </p>
          <p>
            <strong>Scheduling:</strong> first article is published now, then
            each next one is +8h (3 per day).
          </p>
        </div>

        <textarea
          className="h-48 w-full rounded-xl border border-neutral-200 bg-white px-3 py-2 text-sm font-mono"
          placeholder='[{"title": "...", "slug": "...", "html": "...", "category": "...", "meta_description": "...", "model": "gpt-4o-mini"}]'
          value={rawJson}
          onChange={(e) => setRawJson(e.target.value)}
        />

        {status && (
          <div
            className={
              "rounded-lg px-3 py-2 text-sm " +
              (status.kind === "success"
                ? "border border-emerald-100 bg-emerald-50 text-emerald-700"
                : "border border-rose-100 bg-rose-50 text-rose-700")
            }
          >
            {status.message}
          </div>
        )}

        {(analyzing || (debugInfo && debugInfo.steps?.length)) && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs space-y-2">
            <div className="flex items-center gap-2">
              {analyzing && (
                <span
                  className="inline-block h-3 w-3 animate-spin rounded-full border border-amber-500 border-t-transparent"
                  aria-hidden="true"
                />
              )}
              <span className="font-semibold text-amber-900">
                {analyzing
                  ? "Analyse de l'erreur en cours..."
                  : "Analyse de la dernière erreur"}
              </span>
            </div>

            {debugInfo?.httpStatus && (
              <p className="text-amber-900">
                <strong>HTTP status:</strong> {debugInfo.httpStatus}
              </p>
            )}

            {debugInfo?.backendDetail && (
              <p className="text-amber-900">
                <strong>Backend detail:</strong>{" "}
                {typeof debugInfo.backendDetail === "string"
                  ? debugInfo.backendDetail
                  : JSON.stringify(debugInfo.backendDetail)}
              </p>
            )}

            <ul className="list-disc pl-4 text-amber-900 space-y-1">
              {debugInfo?.steps?.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ul>

            <p className="text-[11px] text-amber-800">
              Astuce: garde la console ouverte pour voir la stack et le payload d'erreur complet.
            </p>
          </div>
        )}

        {articles.length > 0 && (
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <p className="text-[11px] uppercase tracking-wide text-neutral-500">
                Imported articles (preview)
              </p>
              <Badge>{articles.length}</Badge>
            </div>
            <Table
              columns={[
                {
                  key: "slug",
                  header: "Slug",
                  render: (r) => (
                    <code className="break-all text-xs">{r.slug}</code>
                  ),
                },
                {
                  key: "published_at",
                  header: "Published at (UTC)",
                  render: (r) => (
                    <span className="text-xs">{r.published_at || "—"}</span>
                  ),
                },
                {
                  key: "id",
                  header: "ID",
                  render: (r) => (
                    <code className="text-xs">
                      {(r.id || "").slice(0, 8) || "—"}
                    </code>
                  ),
                },
              ]}
              rows={articles}
              empty="No articles imported yet."
            />
          </div>
        )}
      </div>
    </Section>
  );
}
