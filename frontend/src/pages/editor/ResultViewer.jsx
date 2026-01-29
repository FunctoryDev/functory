// src/pages/editor/ResultViewer.jsx
import React, { useMemo, useState } from "react";
import CodeMirror from "@uiw/react-codemirror";
import { json as jsonLang } from "@codemirror/lang-json";
import { backendURL, API_BASE } from "@/lib/config";
import { apiFetch, useAuth } from "@/App";
import { IfAdmin, IfNotAdmin } from "@/App";

/**
 * ResultViewer
 * - Plain text by default
 * - JSON: pretty viewer + Copy
 * - JSON {_type:"s3file"}: card with "Download / Open"
 *   -> DO NOT link directly to /files|/s3/{id}/content (protected by API key)
 *   -> First call POST /files/{id}/share (authenticated with X-API-Key/JWT),
 *      then open /dl/{token}/content?... (public, no headers needed)
 */

export default function ResultViewer({ value, mime, height = "224px", className = "", theme = "light" }) {
  const isDark = theme === "dark";
  const [copied, setCopied] = useState(false);

  const looksJsonString = (s) => {
    if (typeof s !== "string") return false;
    const t = s.trim();
    return (t.startsWith("{") && t.endsWith("}")) || (t.startsWith("[") && t.endsWith("]"));
  };

  const parseMaybeJSON = (v) => {
    if (v && typeof v === "object") return v;
    if (!looksJsonString(v)) return null;
    try { return JSON.parse(v); } catch { return null; }
  };

  const data = useMemo(() => parseMaybeJSON(value), [value]);

  // -------------------------- URL helpers --------------------------
  const ensureBackendURL = (u) => {
    if (!u || typeof u !== "string") return null;
    if (/^https?:\/\//i.test(u)) return u; // already absolute
    return backendURL(u);                   // build against API_BASE
  };

  const filenameFrom = (obj) => {
    return (
      obj?.filename ||
      obj?.name ||
      (() => {
        try {
          const u = new URL(ensureBackendURL(obj?.url));
          return u.searchParams.get("filename");
        } catch { return null; }
      })() ||
      (() => {
        const k = obj?.object_key || obj?.key || "";
        if (!k) return null;
        const parts = String(k).split("/");
        return parts[parts.length - 1] || null;
      })() ||
      "file.bin"
    );
  };

  const uuidRe = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;const fileIdFrom = (obj) => {
    // explicit fields first
    if (obj?.file_id && uuidRe.test(String(obj.file_id))) return obj.file_id;
    if (obj?.id && uuidRe.test(String(obj.id))) return obj.id;
    // si on n'a qu'un presigned_url, on en extrait juste le UUID
    if (obj?.presigned_url) {
      const m = String(obj.presigned_url).match(uuidRe);
      if (m) return m[0];
    }

    // try from URL (supports /files/{id}/content and /s3/{id}/content or /download)
    try {
      const raw = String(obj?.url || "");
      // quick direct match
      let m = raw.match(/\/(?:files|s3)\/([0-9a-f-]{36})\/(?:content|download)/i);
      if (m) return m[1];

      // normalize to absolute and match pathname
      const url = new URL(ensureBackendURL(raw));
      m = url.pathname.match(/\/(?:files|s3)\/([0-9a-f-]{36})\/(?:content|download)/i);
      if (m) return m[1];

      // last resort (disabled): DO NOT extract UUIDs from presigned URLs
      // because they often contain random UUIDs unrelated to Functory file_id
      // → causes POST /files/<wrong>/share → 405
      // const any = raw.match(uuidRe);
      // if (any) return any[0];
    } catch {}
    return null;
  };

  const toContentLink = (shareLink, { disposition = "attachment", filename }) => {
    const base = (shareLink || "").replace(/\/+$/, "");
    const contentPath = `${base}/content`;
    try {
      const url = new URL(ensureBackendURL(contentPath));
      url.searchParams.set("disposition", disposition);
      if (filename) url.searchParams.set("filename", filename);
      return url.toString();
    } catch {
      const p = ensureBackendURL(contentPath);
      const sep = p.includes("?") ? "&" : "?";
      const fn = filename ? `&filename=${encodeURIComponent(filename)}` : "";
      return `${p}${sep}disposition=${encodeURIComponent(disposition)}${fn}`;
    }
  };

  const absOrBackend = (link) => (/^https?:\/\//i.test(link) ? link : backendURL(link));

  const isS3File = (o) => o && typeof o === "object" && o._type === "s3file" && typeof o.url === "string";

  // --------------------- UI: S3 file card ----------------------
  const S3FileCard = ({ file, dark }) => {
    const { apiKey, jwt } = useAuth() || {};
    const name = filenameFrom(file);
    const fileId = fileIdFrom(file); // needed for POST /files/{id}/share

    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);

    const makeShareAndOpen = async (disp = "attachment", inNewTab = false) => {
      setError(null);
      if (!fileId) {
        setError("Missing file_id");
        return;
      }
      if (!apiKey) {
        setError("Missing API key (open Profile → API Keys)");
        return;
      }
      setBusy(true);
      try {
        // apiFetch throws on non-2xx and returns parsed JSON otherwise
        const j = await apiFetch(`/files/${fileId}/share`, { method: "POST", apiKey, jwt });
        const link = absOrBackend(j?.link);
        const contentUrl = toContentLink(link, { disposition: disp, filename: name });

        if (inNewTab) window.open(contentUrl, "_blank", "noopener,noreferrer");
        else window.location.href = contentUrl;
      } catch (e) {
        setError(e?.message || String(e));
      } finally {
        setBusy(false);
      }
    };

    return (
      <div className="w-full h-full flex items-center justify-center">
        {/* carte sans bordure; anneau très léger en light theme si tu veux un peu de séparation */}
        <div className={`w-full max-w-xl rounded-2xl shadow-sm p-5 ring-1 ${dark ? "bg-slate-800 ring-slate-700" : "bg-white ring-gray-100"}`}>
          <div className="flex items-center gap-4">
            {/* File icon */}
            <div className="flex-shrink-0">

              <svg
                className={`w-14 h-14 ${dark ? "text-slate-300" : "text-black"}`}
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <path d="M14 2v6h6" />
              </svg>
            </div>
            
            
            <div className="min-w-0">
              <div className={`text-lg font-semibold truncate ${dark ? "text-slate-100" : ""}`}>{name}</div>
              <IfAdmin><div className={`text-sm break-all ${dark ? "text-slate-400" : "text-gray-500"}`}>
                via API: <code>{API_BASE}</code>
              </div></IfAdmin>
              <IfNotAdmin><div className={`text-sm break-all ${dark ? "text-slate-400" : "text-gray-500"}`}>
                Ready to download
              </div></IfNotAdmin>
              {file?.size ? (
                <div className={`text-xs mt-1 ${dark ? "text-slate-500" : "text-gray-500"}`}>{formatBytes(file.size)}</div>
              ) : null}
            </div>
          </div>

          <div className="mt-5">
            {/* Groupe pill: un seul arrondi, pas d'espace entre les actions */}
            <div className="inline-flex rounded-full overflow-hidden focus-within:ring-2 focus-within:ring-gray-300 ring-offset-2 ring-offset-white">
              <button
              onClick={() => makeShareAndOpen("attachment", false)}
              disabled={busy}
              className="px-5 py-2.5 text-sm font-medium rounded-full bg-black text-white hover:opacity-90 transition disabled:opacity-60 outline-none focus:ring-2 focus:ring-gray-300"
              >
                {busy ? "Preparing…" : "Download"}
              </button>
              <button
              onClick={() => makeShareAndOpen("inline", true)}
              disabled={busy}
              className="px-5 py-2.5 text-sm font-medium rounded-full bg-gray-100 hover:bg-gray-200 text-gray-900 transition disabled:opacity-60 outline-none focus:ring-2 focus:ring-gray-300"
              >
                Open (inline)
              </button>
            </div>
          </div>

          {error ? (
            <div className="mt-3 text-sm text-red-600 break-words">{String(error)}</div>
          ) : null}
        </div>
      </div>
    );
  };

  // Grid if array of s3file
  if (data && Array.isArray(data) && data.every(isS3File)) {
    return (
      <div className={`w-full ${className}`} style={{ height }}>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3 auto-rows-fr">
          {data.map((f, idx) => (
            <div key={idx} className="h-full">
              <S3FileCard file={f} dark={isDark} />
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Single s3file card
  if (data && isS3File(data)) {
    return (
      <div className={`w-full ${className}`} style={{ height }}>
        <S3FileCard file={data} dark={isDark} />
      </div>
    );
  }

  // JSON (non-s3file) → viewer + copy
  if (data) {
    const pretty = JSON.stringify(data, null, 2);
    return (
      <div className={`w-full ${className}`} style={{ height }}>
        <div className={`relative h-full ${isDark ? "bg-slate-900" : ""}`}>
          <CodeMirror
            value={pretty}
            height={height}
            extensions={[jsonLang()]}
            basicSetup={{ lineNumbers: false, highlightActiveLineGutter: false }}
            theme={isDark ? "dark" : "light"}
          />
          <div className="absolute top-2 right-2">
            <CopyButton text={pretty} onCopied={() => flashCopy(setCopied)} copied={copied} dark={isDark} />
          </div>
        </div>
      </div>
    );
  }

  // Plain text — try to extract /files|/s3/.../content and offer a tokenized button
  if (typeof value === "string") {
    const raw = value;
    const maybeProtected = extractInlineProtectedContent(raw); // /files|/s3/<id>/content...
    return (
      <div className={`w-full p-3 whitespace-pre-wrap break-words ${isDark ? "bg-transparent text-slate-300" : ""} ${className}`} style={{ height }}>
        {maybeProtected ? <InlineProtectedDownload protectedPath={maybeProtected} /> : null}
        <pre className={`text-sm ${isDark ? "text-slate-300" : ""}`}>{raw}</pre>
      </div>
    );
  }

  // Fallback
  return (
    <div className={`w-full p-3 text-sm ${isDark ? "bg-transparent text-slate-500" : "text-gray-600"} ${className}`} style={{ height }}>
      (No result)
    </div>
  );
}

/* ------------------------------- UI Helpers ------------------------------- */

function CopyButton({ text, copied, onCopied, dark }) {
  const handle = async () => {
    try { await navigator.clipboard.writeText(text); onCopied?.(); } catch {}
  };
  return (
    <button
      onClick={handle}
      className={`px-3 py-1.5 rounded-md border ${
        copied
          ? "bg-green-50 border-green-300 text-green-700"
          : dark
            ? "bg-slate-800 border-slate-600 text-slate-300 hover:bg-slate-700"
            : "bg-white border-gray-300"
      }`}
    >
      {copied ? "Copied!" : "Copy"}
    </button>
  );
}

function flashCopy(setCopied) {
  setCopied(true);
  setTimeout(() => setCopied(false), 900);
}

function formatBytes(x) {
  if (!Number.isFinite(x)) return "";
  const k = 1024; const sizes = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(x) / Math.log(k));
  return `${(x / Math.pow(k, i)).toFixed(2)} ${sizes[i]}`;
}

function extractInlineProtectedContent(text) {
  if (typeof text !== "string") return null;
  // capture either /files/<uuid>/content or /s3/<uuid>/content (and keep possible query)
  const m = text.match(/(?:^|\s)((?:\/(?:files|s3)\/[0-9a-f-]{36}\/content[^\s"]*))/i);
  return m ? m[1] : null;
}

/** Button that turns a protected /files|/s3/<id>/content into a share token and opens /dl/<token>/content */
function InlineProtectedDownload({ protectedPath }) {
  const { apiKey, jwt } = useAuth() || {};
  const [busy, setBusy] = useState(false);
  const [downloaded, setDownloaded] = useState(false);
  const [err, setErr] = useState(null);

  // extract file_id from the protected path (supports /files and /s3)
  const mm = protectedPath.match(/\/(?:files|s3)\/([0-9a-f-]{36})\/content/i);
  const fileId = mm ? mm[1] : null;

  const onClick = async () => {
    setErr(null);
    if (!fileId) { setErr("Missing file_id"); return; }
    if (!apiKey) { setErr("Missing API key (open Profile → API Keys)"); return; }
    setBusy(true);
    try {
      const j = await apiFetch(`/files/${fileId}/share`, { method: "POST", apiKey, jwt });
      const link = /^https?:\/\//i.test(j?.link) ? j.link : backendURL(j.link);
      const url = `${link.replace(/\/+$/, "")}/content?disposition=attachment`;
      window.location.href = url;
    } catch (e) {
      setErr(e?.message || String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mb-3">
      <button
        onClick={onClick}
        disabled={busy}
        className="px-3 py-1.5 rounded-md bg-black text-white hover:opacity-90 transition disabled:opacity-60 border-0 outline-none focus:ring-2 focus:ring-gray-300"
      >
        {busy ? "Preparing…" : "Download file"}
      </button>
      {err ? <div className="text-xs text-red-600 mt-1 break-all">{String(err)}</div> : null}
      <div className="text-xs text-gray-500 break-all mt-1">Protected path detected: {protectedPath}</div>
    </div>
  );
}
