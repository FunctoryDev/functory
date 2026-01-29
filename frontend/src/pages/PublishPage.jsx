import React, { useEffect, useMemo, useRef, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { runPythonInBrowser, ensurePyodide } from "../lib/pyRunner";
import { materializeFilesToPyFS } from "../lib/fileBridge";
import CodeMirror from "@uiw/react-codemirror";
import { python } from "@codemirror/lang-python";
import { keymap } from "@codemirror/view";
import { indentWithTab } from "@codemirror/commands";

import {
  useAuth, useToast, useLocalStorage,
  Page, Button, Input, Select, CopyButton,
  SchemaRunner, apiFetch, TERMINAL_STATUSES,
  extractMainSignatureFromCode, normalizeSignature,
  parsePythonSignature, inputsSchemaFromArgs,
  fmtDate, fmtInt, RunsHistory
} from "../App";

// Helper: parse requirements-style text into an array of package specs
function parseRequirementsText(text) {
  if (!text) return [];
  return text
    .split(/\r?\n/)
    .map((line) => line.replace(/#.*/, "").trim())
    .filter(Boolean);
}

// --- NEW: helpers mots-clefs (frontend ≈ backend) ---
function normalizeKeywords(input) {
  if (!input) return [];
  const arr = Array.isArray(input) ? input : String(input).split(/[,\n;]+|(?:\s{2,})/g);
  const out = [];
  for (const raw of arr) {
    if (typeof raw !== "string") continue;
    const s = raw.trim().toLowerCase();
    if (!s) continue;
    if (!out.includes(s)) out.push(s);
  }
  return out;
}
function kwArrayToText(arr) {
  const xs = normalizeKeywords(arr);
  return xs.join(", ");
}

export default function PublishPage() {
  const { jwt, apiKey } = useAuth();
  const { push } = useToast();
  const nav = useNavigate();
  const [publishing, setPublishing] = useState(false);

  // --- Form state (augmented with description + keywords) ---
  const initialManifest = JSON.stringify(
    {
      inputs_schema: {
        type: "object",
        properties: {
          file: {
            type: "object",
            title: "Upload PDF",
            "x-ui": "file",
            properties: {
              file_b64: { type: "string", contentEncoding: "base64" },
              filename: { type: "string" },
              mimetype: { type: "string", enum: ["application/pdf"] }
            },
            required: ["file_b64", "filename", "mimetype"]
          }
        },
        required: ["file"]
      },
      outputs_schema: { type: "object", properties: {} },
      artifacts_in: [],
      artifacts_out: [],
      resources: { seconds_hint: 5, runtime: "python" },
      notes: "Function description.",      // <- sera tenue en sync avec description
      kind: "function"
    },
    null,
    2
  );

  const [form, setForm] = useState({
    namespace: "demo",
    name: "hello-world",
    visibility: "private",
    version: "1.0.0",
    manifestText: initialManifest,
    // --- NEW: metadata champs UI (source de vérité côté page) ---
    description: "",        // vide par défaut -> l’utilisateur doit remplir
    keywordsText: "",       // string éditable (ex: "pdf, parsing, demo")
  });
  const handleChange = (key, value) => setForm((f) => ({ ...f, [key]: value }));

  // Initialise description depuis le manifest initial (notes)
  useEffect(() => {
    try {
      const m = JSON.parse(initialManifest);
      if ((m?.notes || "").trim() && !form.description) {
        setForm((f) => ({ ...f, description: m.notes }));
      }
    } catch {}
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const normalizedKeywords = useMemo(
    () => normalizeKeywords(form.keywordsText),
    [form.keywordsText]
  );

  const [autoFromCode, setAutoFromCode] = useLocalStorage("publish_auto_from_code", true);

  const [localCode, setLocalCode] = useLocalStorage(
    "publish_local_code",
`# Dev-only: test locally with Pyodide
# Implement main(inputs) -> any
def main(inputs):
    print("Inputs:", inputs)
    return {"ok": True, "echo": inputs}`
  );

  // Requirements.txt textarea (pure-Python recommended)
  const [localPkgs, setLocalPkgs] = useLocalStorage(
    "publish_local_pkgs",
    "" // example: "packaging\npydantic==2.*"
  );

  const [localOut, setLocalOut] = useState({ stdout: "", stderr: "", result: null, error: null });

  const liveSignature = useMemo(() => {
    const raw = extractMainSignatureFromCode(localCode || "");
    return normalizeSignature(raw);
  }, [localCode]);

  const parsedInputsSchema = useMemo(() => {
    if (liveSignature) {
      const args = parsePythonSignature(liveSignature);
      if (args.length) return inputsSchemaFromArgs(args);
    }
    try {
      const m = JSON.parse(form.manifestText || "{}");
      if (m?.inputs_schema && Object.keys(m.inputs_schema?.properties || {}).length) return m.inputs_schema;
      if (Array.isArray(m.args) && m.args.length) return inputsSchemaFromArgs(m.args);
      if (typeof m.signature === "string" && m.signature.includes("(")) return inputsSchemaFromArgs(m.signature);
    } catch {}
    return { type: "object", properties: {} };
  }, [liveSignature, form.manifestText]);

  // Empêche les boucles de sync du manifest
  const manifestLockRef = useRef(false);
  const setManifestSafely = (nextObj) => {
    try {
      const nextText = JSON.stringify(nextObj, null, 2);
      if (nextText !== form.manifestText) {
        manifestLockRef.current = true;
        handleChange("manifestText", nextText);
        // Libérer le lock après le cycle courant
        setTimeout(() => { manifestLockRef.current = false; }, 0);
      }
    } catch {}
  };

  // 1) Auto-sync du manifest depuis la signature
  const lastAutoRef = useRef("");
  useEffect(() => {
    if (!autoFromCode) return;
    if (!liveSignature) return;
    let args = [];
    try { args = parsePythonSignature(liveSignature) || []; } catch {}
    if (!args.length) return;

    const derived = inputsSchemaFromArgs(args);

    let current;
    try { current = JSON.parse(form.manifestText || "{}"); }
    catch { current = {}; }

    const next = {
      kind: current.kind || "function",
      // --- NEW: forcer la note = description UI
      notes: (form.description || "").trim() || undefined,
      inputs_schema: derived,
      outputs_schema: current.outputs_schema || { type: "object", properties: {} },
      artifacts_in: Array.isArray(current.artifacts_in) ? current.artifacts_in : [],
      artifacts_out: Array.isArray(current.artifacts_out) ? current.artifacts_out : [],
      resources: {
        runtime: (current.resources && current.resources.runtime) || "python",
        seconds_hint: (current.resources && current.resources.seconds_hint) ?? 5,
        ...current.resources,
      },
    };
    // --- NEW: injecter keywords dans resources.keywords
    const kws = normalizedKeywords;
    if (kws.length) {
      next.resources = next.resources || {};
      next.resources.keywords = kws;
    } else if (next.resources?.keywords) {
      // s'il n'y en a pas dans le UI, on efface
      const { keywords, ...rest } = next.resources;
      next.resources = rest;
    }

    const text = JSON.stringify(next, null, 2);
    if (text !== form.manifestText && text !== lastAutoRef.current) {
      lastAutoRef.current = text;
      manifestLockRef.current = true;
      handleChange("manifestText", text);
      setTimeout(() => { manifestLockRef.current = false; }, 0);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoFromCode, liveSignature, form.description, normalizedKeywords.join("|")]);

  // 2) Même si autoFromCode est OFF, on garde manifest.notes / resources.keywords alignés avec le UI
  useEffect(() => {
    if (manifestLockRef.current) return;
    let m;
    try { m = JSON.parse(form.manifestText || "{}"); } catch { return; }

    let changed = false;

    // notes ← description
    const desc = (form.description || "").trim();
    if (desc) {
      if (m.notes !== desc) { m.notes = desc; changed = true; }
    } else if (m.notes) {
      delete m.notes; changed = true;
    }

    // resources.keywords ← normalizedKeywords
    const kws = normalizedKeywords;
    m.resources = m.resources && typeof m.resources === "object" ? m.resources : {};
    const curKws = Array.isArray(m.resources.keywords) ? normalizeKeywords(m.resources.keywords) : [];
    const same =
      JSON.stringify([...curKws].sort()) === JSON.stringify([...kws].sort());
    if (!same) {
      if (kws.length) m.resources.keywords = kws;
      else delete m.resources.keywords;
      changed = true;
    }

    if (changed) setManifestSafely(m);
  }, [form.description, normalizedKeywords.join("|"), form.manifestText, autoFromCode]);

  // Local preview (Pyodide)
  const runLocalPreview = async (inputs) => {
    try {
      const packages = parseRequirementsText(localPkgs);
      push("Running locally (Pyodide)…", "info");
      setLocalOut({ stdout: "", stderr: "", result: null, error: null });

      const py = await ensurePyodide();
      const preparedInputs = await materializeFilesToPyFS(py, inputs);

      const res = await runPythonInBrowser({
        code: localCode,
        inputs: preparedInputs,
        packages,
        timeoutSec: 60,
        onStdout: (c) => setLocalOut((p) => ({ ...p, stdout: p.stdout + c })),
        onStderr: (c) => setLocalOut((p) => ({ ...p, stderr: p.stderr + c })),
      });

      setLocalOut((p) => ({ ...p, result: res.result, error: res.error || null }));
      if (res.error) push("Local run finished with errors (see below).", "error");
      else push("Local run completed.", "success");
    } catch (err) {
      setLocalOut({ stdout: "", stderr: String(err), result: null, error: String(err) });
      push(`Local run failed: ${err.message}`, "error");
    }
  };

  // Remote preview
  const [runStatus, setRunStatus] = useState(null);
  const pollerRef = useRef(null);
  useEffect(() => () => clearTimeout(pollerRef.current), []);

  const pollStatus = useCallback(async (runId) => {
    try {
      const st = await apiFetch(`/runs/${runId}`);
      setRunStatus(st);
      if (!TERMINAL_STATUSES.has(st.status)) {
        pollerRef.current = setTimeout(() => pollStatus(runId), 1500);
      }
    } catch (err) {
      const msg = err?.message || "Unknown error";
      push(`Polling error: ${msg}`, "error");
      setRunStatus((prev) => ({ ...prev, status: "error", error: msg }));
    }
  }, [push]);

  const runRemotePreview = async (inputs) => {
    if (!apiKey) {
      push("Please provide your API Key (top right) to run on the server.", "error");
      return;
    }
    clearTimeout(pollerRef.current);
    setRunStatus(null);

    try {
      const expectsInputs = /def\s+main\s*\(\s*inputs\b/i.test(localCode || "");
      const requirementsTxt = (localPkgs || "").trim();
      const previewPayload = {
        language: "python",
        code: localCode,
        inputs: expectsInputs ? { inputs } : inputs,
        requirements_txt: requirementsTxt || undefined
      };

      let r;
      try {
        r = await apiFetch("/dev/windmill/preview", { method: "POST", apiKey, json: previewPayload });
      } catch (e) {
        if (e.status === 404 || e.status === 405) {
          // Fallback run (envoie aussi la description utile côté Windmill)
          r = await apiFetch("/dev/windmill/run", {
            method: "POST",
            apiKey,
            json: {
              code: localCode,
              inputs,
              ephemeral: true,
              language: "python",
              description: (form.description || "").trim() || `dev ${form.namespace}/${form.name}`,
              requirements_txt: requirementsTxt || undefined
            }
          });
          push(`Server run ${r.run_id} started (fallback).`, "info");
          setRunStatus({ run_id: r.run_id, status: r.status });
          pollStatus(r.run_id);
          RunsHistory.add(r.run_id, { function_id: null, version: null, name: form.name, namespace: form.namespace });
          return;
        }
        throw e;
      }

      setRunStatus(r);
      RunsHistory.add(r.run_id, { function_id: null, version: null, name: form.name, namespace: form.namespace });
      push("Windmill preview completed ✅", "success");
    } catch (err) {
      push(`Remote run failed: ${err.message}`, "error");
    }
  };

  const manifestOk = useMemo(() => {
    try { JSON.parse(form.manifestText); return true; } catch { return false; }
  }, [form.manifestText]);

  const resolvedWmPath = useMemo(() => {
    const ns = (form.namespace || "").trim();
    const nm = (form.name || "").trim();
    return `u/admin/dev/${ns || "x"}/${nm || "x"}`;
  }, [form.namespace, form.name]);

  // Conditions de publication (ajout: description + ≥1 mot-clé)
  const canPublish = !!jwt
    && (localCode || "").trim().length > 0
    && manifestOk
    && form.namespace.trim()
    && form.name.trim()
    && form.version.trim()
    && (form.description || "").trim().length > 0
    && normalizedKeywords.length > 0;

  const publish = async () => {
    if (!jwt) return push("Please sign in to publish.", "error");
    const codeToPublish = (localCode || "").trim();
    if (!codeToPublish) return push("Code is empty — add code before publishing.", "error");

    let manifest;
    try { manifest = JSON.parse(form.manifestText); }
    catch { return push("Manifest JSON is invalid.", "error"); }

    // S'assurer juste avant l’envoi que notes/keywords sont OK
    {
      const desc = (form.description || "").trim();
      if (desc) manifest.notes = desc; else delete manifest.notes;
      const kws = normalizedKeywords;
      manifest.resources = manifest.resources && typeof manifest.resources === "object" ? manifest.resources : {};
      if (kws.length) manifest.resources.keywords = kws; else delete manifest.resources.keywords;
    }

    setPublishing(true);
    try {
      // 1) Upsert/Création de la fonction + métadonnées
      const fn = await apiFetch("/functions", {
        method: "POST",
        json: {
          namespace: form.namespace.trim(),
          name: form.name.trim(),
          visibility: form.visibility,
          // --- NEW: transmettre les métadonnées au backend
          description: (form.description || "").trim() || null,
          keywords: normalizedKeywords
        },
        jwt
      });

      // 2) Publication de la version (manifest + code + wm_path)
      const ver = await apiFetch(`/functions/${fn.id}/versions`, {
        method: "POST",
        json: {
          version: form.version.trim(),
          manifest,
          code: codeToPublish,
          wm_path: resolvedWmPath,
        },
        jwt,
      });

      push(
        `Version v${ver.version} published successfully! Windmill path: ${ver.wm_path || resolvedWmPath}`,
        "success"
      );
      nav(`/functions/${fn.id}`);
    } catch (err) {
      push(`Publish failed: ${err.message}`, "error");
    } finally {
      setPublishing(false);
    }
  };

  const RemoteOutputs = ({ st }) => {
    const hasStdout = typeof st?.stdout === "string" && st.stdout.length;
    const hasStderr = typeof st?.stderr === "string" && st.stderr.length;
    const anyResult = st?.result ?? st?.outputs ?? st?.output ?? null;
    if (!hasStdout && !hasStderr && anyResult == null && !st?.error) return null;
    return (
      <div className="mt-4 space-y-3">
        {hasStdout && (<><div className="text-xs text-slate-500">stdout</div><pre className="bg-white border rounded p-2 overflow-auto whitespace-pre-wrap min-h-[40px]">{st.stdout}</pre></>)}
        {hasStderr && (<><div className="text-xs text-slate-500">stderr</div><pre className="bg-white border rounded p-2 overflow-auto whitespace-pre-wrap min-h-[40px]">{st.stderr}</pre></>)}
        {anyResult !== null && (<><div className="text-xs text-slate-500">result</div><pre className="bg-white border rounded p-2 overflow-auto whitespace-pre-wrap">{typeof anyResult === "string" ? anyResult : JSON.stringify(anyResult, null, 2)}</pre></>)}
        {st?.error && (<div className="text-red-600 text-sm"><b>error:</b>{" "}<span className="whitespace-pre-wrap">{typeof st.error === "string" ? st.error : JSON.stringify(st.error)}</span></div>)}
      </div>
    );
  };

  return (
    <Page
      title="Publish a function"
      actions={
        <Button onClick={publish} disabled={publishing || !canPublish}>
          {publishing ? "Publishing..." : "Publish"}
        </Button>
      }
    >
      <div className="space-y-6">
        {/* 1) Dev test en premier */}
        <div className="border rounded-lg p-4 bg-white">
          <h3 className="font-semibold text-slate-800 mb-2">Dev test (Local or Server)</h3>
          <p className="text-sm text-slate-500 mb-2">
            Inputs schema is derived from the manifest or from <span className="font-mono">def main(...)</span> in the editor.
            Use <b>Run locally</b> (Pyodide) or <b>Run on server</b> to preview remotely.
          </p>

          {!parsedInputsSchema ? (
            <div className="text-sm text-red-600">Manifest JSON is invalid — fix it to enable the test form.</div>
          ) : (
            <>
              <SchemaRunner
                schema={parsedInputsSchema}
                onRun={runLocalPreview}
                renderControls={({ getPayload }) => (
                  <div className="flex flex-wrap gap-2">
                    <Button
                      className="bg-emerald-600 text-white"
                      onClick={async () => {
                        try { await runLocalPreview(getPayload()); }
                        catch (e) { push(e?.message || "Validation error", "error"); }
                      }}
                    >
                      Run locally
                    </Button>
                    <Button
                      className="bg-slate-800 text-white"
                      onClick={async () => {
                        try { await runRemotePreview(getPayload()); }
                        catch (e) { push(e?.message || "Validation error", "error"); }
                      }}
                    >
                      Run on Server
                    </Button>
                  </div>
                )}
              />

              {/* === CODE === */}
              <div className="mt-4 border rounded-lg p-3 bg-white">
                <h4 className="font-semibold mb-2 text-slate-800">Python code</h4>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Expects <span className="font-mono">main(inputs)</span>
                </label>
                <div className="border rounded overflow-hidden">
                  <CodeMirror
                    value={localCode}
                    height="520px"
                    extensions={[python(), keymap.of([indentWithTab]) ]}
                    basicSetup={{ lineNumbers: true, highlightActiveLine: true, indentOnInput: true }}
                    onChange={(value) => setLocalCode(value)}
                  />
                </div>

                {/* Packages textarea */}
                <div className="mt-3">
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    PyPI packages (one per line, like <span className="font-mono">requirements.txt</span>; pure-Python only)
                  </label>
                  <textarea
                    className="border rounded px-2 py-1.5 w-full text-sm font-mono"
                    rows={6}
                    value={localPkgs}
                    onChange={(e) => setLocalPkgs(e.target.value)}
                    placeholder={"packaging\npydantic==2.*"}
                  />
                </div>
              </div>

              {/* === Local outputs === */}
              <div className="border rounded-lg p-3 bg-slate-50 mt-4">
                <h4 className="font-semibold mb-3 text-slate-800">Local output</h4>

                <div className="grid gap-3 md:grid-cols-3">
                  <div className="space-y-1">
                    <div className="text-xs text-slate-600 font-medium">stdout</div>
                    <pre className="bg-white border rounded p-2 overflow-auto whitespace-pre-wrap min-h-[120px]">
                      {localOut.stdout || ""}
                    </pre>
                  </div>
                  <div className="space-y-1">
                    <div className="text-xs text-slate-600 font-medium">stderr</div>
                    <pre className="bg-white border rounded p-2 overflow-auto whitespace-pre-wrap min-h-[120px]">
                      {localOut.stderr || ""}
                    </pre>
                  </div>
                  <div className="space-y-1">
                    <div className="text-xs text-slate-600 font-medium">result</div>
                    <pre className="bg-white border rounded p-2 overflow-auto whitespace-pre-wrap min-h-[120px]">
                      {typeof localOut.result === "string" ? localOut.result : JSON.stringify(localOut.result, null, 2)}
                    </pre>
                  </div>
                </div>

                {localOut.error && (
                  <div className="text-red-600 mt-3">
                    <b>error:</b>{" "}
                    <span className="whitespace-pre-wrap">{String(localOut.error)}</span>
                  </div>
                )}
              </div>

              {/* === Windmill run === */}
              <div className="border rounded-lg p-4 bg-slate-50 mt-4">
                <h4 className="font-semibold mb-2 text-slate-800">Windmill run</h4>
                {!runStatus && (<div className="text-sm text-slate-500">Fill inputs above and click <b>Run on Windmill</b> to start a remote run.</div>)}
                {runStatus && (
                  <>
                    <div className="grid md:grid-cols-2 gap-x-4 gap-y-2 text-sm">
                      <div>Run ID:</div>
                      <div className="font-mono flex items-center gap-2">
                        {runStatus.run_id}
                        <CopyButton text={runStatus.run_id} label="Copy" />
                      </div>
                      <div>Status:</div><div className="font-semibold">{runStatus.status}</div>
                      <div>Started:</div><div>{fmtDate(runStatus.started_at)}</div>
                      <div>Finished:</div><div>{fmtDate(runStatus.finished_at)}</div>
                      <div>Billed (seconds):</div><div>{fmtInt(runStatus.billed_seconds)}</div>
                      <div>Billed (tokens):</div><div>{fmtInt(runStatus.billed_tokens)}</div>
                      <div>Token rate:</div><div>{runStatus.token_rate_per_second ?? "—"}/s</div>
                      <div>Balance after:</div><div>{fmtInt(runStatus.token_balance_after)}</div>
                      {runStatus.error && (<div className="text-red-600 md:col-span-2">Error: {runStatus.error}</div>)}
                    </div>
                    <RemoteOutputs st={runStatus} />
                    <div className="text-xs text-slate-500 mt-3">
                      Requires a valid <b>API Key</b>. Uses <code>/dev/windmill/preview</code> or falls back to <code>/dev/windmill/run</code>.
                    </div>
                  </>
                )}
              </div>
            </>
          )}
        </div>

        {/* 2) Metadata + Namespace/Name/Version/Visibility + Manifest JSON */}
        <div className="grid md:grid-cols-3 gap-6">
          <div className="space-y-4">
            <Input label="Namespace" value={form.namespace} onChange={(e) => handleChange("namespace", e.target.value)} />
            <Input label="Name" value={form.name} onChange={(e) => handleChange("name", e.target.value)} />
            <Input label="Version" value={form.version} onChange={(e) => handleChange("version", e.target.value)} />
            <Select label="Visibility" value={form.visibility} onChange={(e) => handleChange("visibility", e.target.value)}>
              <option value="private">private</option>
              <option value="monetized">monetized</option>
            </Select>

            {/* NEW: Description (obligatoire) */}
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Description <span className="text-rose-600">*</span></label>
              <textarea
                className="border rounded p-2 w-full text-sm"
                rows={4}
                value={form.description}
                onChange={(e) => handleChange("description", e.target.value)}
                placeholder="Briefly describe what your function does…"
              />
              <div className="text-xs text-slate-500 mt-1">
                Will be saved on the function and mirrored to <code>manifest.notes</code>.
              </div>
            </div>

            {/* NEW: Keywords (obligatoire ≥1) */}
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Keywords <span className="text-rose-600">*</span> <span className="text-slate-400">(comma-separated)</span>
              </label>
              <input
                className="input"
                value={form.keywordsText}
                onChange={(e) => handleChange("keywordsText", e.target.value)}
                placeholder="pdf, parsing, invoice"
              />
              <div className="text-xs text-slate-500 mt-1">
                Will be saved on the function and mirrored to <code>manifest.resources.keywords</code>.
              </div>
              {normalizedKeywords.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {normalizedKeywords.map((k) => (
                    <span key={k} className="badge">{k}</span>
                  ))}
                </div>
              )}
            </div>

            <div className="flex items-center gap-2 text-sm">
              <input id="autoFromCode" type="checkbox" className="h-4 w-4" checked={!!autoFromCode} onChange={(e) => setAutoFromCode(e.target.checked)} />
              <label htmlFor="autoFromCode" className="select-none">Auto-sync manifest from <code>def main(...)</code> signature</label>
            </div>

            {liveSignature && (
              <div className="text-xs text-slate-600">
                Detected signature: <code className="font-mono bg-slate-100 px-1 py-0.5 rounded">{liveSignature}</code>
              </div>
            )}

            {!manifestOk && <div className="text-xs text-red-600">Manifest JSON is invalid.</div>}

            {/* Publish preconditions */}
            <div className="text-xs mt-2">
              <div className={(form.description || "").trim() ? "text-green-700" : "text-amber-600"}>
                • Description { (form.description || "").trim() ? "✓" : "is required" }
              </div>
              <div className={normalizedKeywords.length ? "text-green-700" : "text-amber-600"}>
                • At least one keyword { normalizedKeywords.length ? "✓" : "is required" }
              </div>
            </div>
          </div>

          <div className="md:col-span-2 space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Manifest JSON</label>
              <textarea
                className="border rounded p-2 w-full font-mono text-xs min-h-[260px]"
                value={form.manifestText}
                onChange={(e) => handleChange("manifestText", e.target.value)}
              />
              <div className="text-xs text-slate-500 mt-1">
                On publish, the UI sends <code>version</code>, <code>manifest</code>, <code>code</code>, and a fixed <code>wm_path</code> (<span className="font-mono">{resolvedWmPath}</span>).
                {autoFromCode ? (
                  <> Manifest <b>auto-updates</b> from the signature; disable the toggle above to edit manually.</>
                ) : (
                  <> Manifest is in <b>manual</b> mode.</>
                )}
                {" "}Description/keywords are always mirrored into <code>notes</code> and <code>resources.keywords</code>.
              </div>
              {/* Quick view of mirrored meta */}
              <div className="mt-2 text-xs text-slate-600">
                <div><b>notes:</b> {(form.description || "").trim() || "—"}</div>
                <div><b>resources.keywords:</b> {kwArrayToText(normalizedKeywords) || "—"}</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Page>
  );
}
