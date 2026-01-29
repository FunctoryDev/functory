// src/pages/EditorPage.jsx
import React, { useEffect, useMemo, useRef, useState, useCallback } from "react";
import { useParams, useNavigate, useLocation } from "react-router-dom";
import { Page, useToast, useAuth, inputsSchemaFromArgs, parsePythonSignature, apiFetch, cls } from "../App";
import SchemaRunner from "../components/SchemaRunner";
import { runPythonInBrowser } from "../pyRunner";
import {
  submitMainFile,
  submitMainBundle,
  submitMainBundleSSE,
  submitMainModeSSE,
  submitMainModeJSON,
} from "@lib/apiClient";
import makeRunOnBackend from "@/lib/editor/runOnBackend";

import TabsBar from "./editor/TabsBar";
import FileTree from "./editor/FileTree";
import CodeEditor from "./editor/CodeEditor";
import RunOutput from "./editor/RunOutput";
import { nowIso, langFor, sanitizeName } from "./editor/fileUtils";

import { extractMainDocstringFromCode } from "./editor/pyDocstring";

import RequirementsPanel from "./editor/RequirementsPanel"
import HardwareSelector from "./editor/HardwareSelector"
import { getProjectMeta, setProjectMeta, listProjects, getActiveProjectId } from "./editor/projects/projectStore";

import { IfAdmin, IfNotAdmin } from "@/App";

import PublishModal from "./editor/PublishModal";

import {
  postSSE,
  pickUserLog,
  collapseDepsInLogs,
  extractFunctionReturnFromText,
} from "./editor/runUtils";


import { readDroppedEntries } from "./editor/dndEntries";
import * as lsStore from "./editor/projects/projectStore";
import * as remoteStore from "./editor/projects/remoteStore";

import RawLogsPane from "./editor/RawLogsPane";
import RunDetailSheet from "@/components/RunDetailSheet.jsx";

import RecentRunsCard from "@/components/RecentRunsCard.jsx";
import { motion, AnimatePresence } from "framer-motion";

// --- Icons pour le nouveau design ---
import { 
  Play, Save, RotateCcw, Trash2, Edit2, 
  FilePlus, FolderPlus, UploadCloud, 
  Maximize2, Minimize2, MoreHorizontal, 
  ChevronRight, Layout, Terminal, Rocket,
  Box, CheckCircle2
} from "lucide-react";


// --- Visual Atoms (Locaux) ---
// Pattern de fond subtil pour éviter le lag sur Firefox (pas de blur complexe ici)
const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden pointer-events-none">
    <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000005_1px,transparent_1px),linear-gradient(to_bottom,#00000005_1px,transparent_1px)] bg-[size:24px_24px]"></div>
    <div className="absolute inset-0 bg-gradient-to-t from-slate-50 via-transparent to-transparent" />
  </div>
);

// --- tiny spinner + page loader (local à EditorPage)
function Spinner({ size = 22, stroke = 3, speed = 0.6, className = "", title = "Loading" }) {
  const r = (size - stroke) / 2;
  const cx = size / 2, cy = size / 2;
  const arc = 2 * Math.PI * r * 0.75;
  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      role="status"
      aria-live="polite"
      aria-label={title}
      className={className}
    >
      <circle cx={cx} cy={cy} r={r} fill="none" stroke="currentColor" strokeOpacity="0.2" strokeWidth={stroke}/>
      <circle
        cx={cx} cy={cy} r={r} fill="none" stroke="currentColor"
        strokeWidth={stroke} strokeLinecap="round"
        strokeDasharray={arc} strokeDashoffset={arc * 0.6}
      >
        <animateTransform attributeName="transform" type="rotate"
          from={`0 ${cx} ${cy}`} to={`360 ${cx} ${cy}`} dur={`${speed}s`} repeatCount="indefinite" />
      </circle>
    </svg>
  );
}

function EditorLoader({ label = "Preparing editor…" }) {
  return (
    <div className="min-h-[60vh] flex items-center justify-center">
      <div className="flex flex-col items-center gap-4 text-slate-400">
        <Spinner size={40} className="text-black" />
        <span className="text-sm font-medium tracking-wide animate-pulse">{label}</span>
      </div>
    </div>
  );
}

// --- Tokens: trigger a global refresh (Header listens to this event)
let __lastTokensRefreshAt = 0;
function triggerTokensRefresh(throttleMs = 400) {
  try {
    const now = Date.now();
    if (now - __lastTokensRefreshAt < throttleMs) return;
    __lastTokensRefreshAt = now;
    window.dispatchEvent(new Event("functory:tokens:refresh"));
  } catch {}
}
const HOWTO_HINT_KEY = "editor:howto:hidden";

// -------- Helpers tokens --------
function normalizeTokenFields(root) {
  if (!root || typeof root !== "object") return root;
  let clone;
  try { clone = JSON.parse(JSON.stringify(root)); } catch { return root; }
  const seen = new WeakSet();
  const walk = (obj) => {
    if (!obj || typeof obj !== "object" || seen.has(obj)) return;
    seen.add(obj);
    for (const [k, v] of Object.entries(obj)) {
      if (v && typeof v === "object") {
        walk(v);
      } else if (typeof v === "number" && /token/i.test(k)) {
        obj[k] = v / 1000;
      }
    }
  };
  walk(clone);
  return clone;
}

/* ===== Helpers locaux pour extraire la signature ===== */
function extractMainSignatureFromCode(code = "") {
  const lines = String(code).split(/\r?\n/);
  let i = lines.findIndex((l) => /^\s*(?:async\s+)?def\s+main\s*\(/.test(l));
  if (i === -1) return null;
  let sig = lines[i].trim();
  while (!/:\s*$/.test(sig) && i + 1 < lines.length) {
    i++;
    sig += " " + lines[i].trim();
  }
  const m = sig.match(/(?:async\s+)?def\s+main\s*\(([\s\S]*?)\)\s*(->\s*[\w\[\],\s\.]+)?\s*:/);
  if (!m) return null;
  const argsPart = m[1] ?? "";
  const retPart = m[2] ? ` ${m[2].trim()}` : "";
  return `def main(${argsPart})${retPart}`;
}

function normalizeSignature(sig) {
  if (!sig) return null;
  return sig
    .replace(/\s+/g, " ")
    .replace(/\(\s+/g, "(")
    .replace(/\s+\)/g, ")")
    .replace(/\s*,\s*/g, ", ")
    .replace(/\s*->\s*/g, " -> ")
    .trim();
}

function toDisplayString(val) {
  if (val === null || val === undefined) return "";
  if (typeof val === "string") return val;
  try { return JSON.stringify(val, null, 2); } catch { return String(val); }
}

function dispatchRunsRefresh(detail) {
  const evt = new CustomEvent("functory:runs:refresh", {
    detail: { ...detail, ts: Date.now() },
    bubbles: true, composed: true,
  });
  try { window.dispatchEvent(evt); } catch {}
  try { document.dispatchEvent(evt); } catch {}
}

// ---- Wrappers Submit ----
async function submitMainModeSSE_fast(payload, { apiKey, signal }, handlers) {
  const { code, entrypoint, inputs, pyver, reqs, publish_mode, force_publish } = payload || {};
  const editorPid = (payload && (payload.editor_project_id || payload.editorProjectId)) ? String(payload.editor_project_id || payload.editorProjectId) : "";
  
  const body = {
    code, entrypoint: entrypoint || "main.py",
    publish_mode: publish_mode ?? "explicit+sqsh", force_publish: !!force_publish,
    only_main: true, main_args: [], main_kwargs: inputs || {},
    pyver, reqs,
    ...(editorPid ? { editor_project_id: editorPid, editor_source: "editor" } : {}),
  };
  try {
    const path = `/gateway/submit?stream=true${editorPid ? `&editor_pid=${encodeURIComponent(editorPid)}` : ""}`;
    return await postSSE(path, body, { apiKey, signal, ...handlers });
  } finally {
    triggerTokensRefresh();
  }
}

async function submitMainBundleSSE_fast(payload, { apiKey, signal }, handlers) {
  const { files, entrypoint, pyproject, publish_mode, force_publish, only_main = true, main_kwargs, pyver, reqs } = payload || {};
  const bundle = Object.entries(files || {}).map(([path, content]) => ({ path, content }));
  const editorPid = (payload && (payload.editor_project_id || payload.editorProjectId)) ? String(payload.editor_project_id || payload.editorProjectId) : "";
  
  const body = {
    files: bundle, entrypoint: entrypoint || "main.py",
    pyproject: typeof pyproject === "string" ? pyproject : undefined,
    publish_mode: publish_mode ?? "explicit+sqsh", force_publish: !!force_publish,
    only_main: !!only_main, main_args: [], main_kwargs: main_kwargs || {},
    pyver, reqs,
    ...(editorPid ? { editor_project_id: editorPid, editor_source: "editor" } : {}),
  };
  try {
    const path = `/gateway/submit?stream=true${editorPid ? `&editor_pid=${encodeURIComponent(editorPid)}` : ""}`;
    return await postSSE(path, body, { apiKey, signal, ...handlers });
  } finally {
    triggerTokensRefresh();
  }
}

// ------ Helpers Meta ------
function derivePyverFromMeta(meta) {
  const raw = String(meta?.python || "").trim();
  if (raw) { const m = raw.match(/(\d+\.\d+\.\d+)/); if (m) return m[1]; }
  return "3.12.6";
}
function deriveReqsFromMeta(meta) {
  const arr = Array.isArray(meta?.requirements) ? meta.requirements : [];
  const parts = [];
  for (const r of arr) {
    const name = String(r?.name || "").trim();
    const ver  = String(r?.version || "").trim();
    if (!name) continue;
    parts.push(ver ? `${name}==${ver}` : name);
  }
  return parts.join(" ").trim();
}
function buildMainModeFlags({ inputs, meta }) {
  return {
    publish_mode: "explicit+sqsh", force_publish: false, only_main: true,
    main_args: [], main_kwargs: inputs || {},
    pyver: derivePyverFromMeta(meta || {}), reqs: deriveReqsFromMeta(meta || {}),
  };
}

const useSseWatchdog = () => {
  const start = React.useCallback(() => {}, []);
  const tick  = React.useCallback(() => {}, []);
  const stop  = React.useCallback(() => {}, []);
  return { start, tick, stop };
};

/* -------------------------------------------------------------------------- */
/* MAIN COMPONENT                               */
/* -------------------------------------------------------------------------- */

export default function EditorPage() {
  const { push } = useToast();
  const sseWatch = useSseWatchdog(push);
  const { jwt, apiKey, me } = useAuth() || {};
  const [rawOpen, setRawOpen] = useState(false);
  const rawBusRef = useRef({ append: () => {}, clear: () => {} });
  const [canPersist, setCanPersist] = useState(false);

  const [projectsLoading, setProjectsLoading] = useState(true);
  const [stateLoading, setStateLoading] = useState(true);
  const useRemote = Boolean(jwt);
  const loadTokenRef = useRef(0);
  const hydratedPidRef = useRef("");
  const runActivePathRef = useRef("");
  const activePidRef = useRef("");
  const runRefreshEmittedRef = useRef(false);

  // SSE Debug Wrappers
  const withSseDebugHandlers = React.useCallback((handlers = {}) => {
    return {
      ...handlers,
      onEvent: (evt) => {
        const stage = evt?.stage ?? "-";
        const type  = evt?.type  ?? "-";
        try { handlers.onEvent?.(evt); } catch {}
        sseWatch.tick();
        if (!runRefreshEmittedRef.current) {
          try {
            window.dispatchEvent(new CustomEvent("functory:runs:refresh", { detail: { editor_project_id: activePidRef.current || null, ts: Date.now() } }));
          } catch {}
          runRefreshEmittedRef.current = true;
        }
        const isTerminal = type === "final" || type === "result" || stage === "done" || stage === "post_clean" || stage === "error" || stage === "final";
        const isStatusLike = evt?.kind === "status" || type === "status";
        if (isTerminal || isStatusLike) {
          try { window.dispatchEvent(new CustomEvent("functory:runs:refresh", { detail: { editor_project_id: activePidRef.current || null, ts: Date.now() } })); } catch {}
          if (isTerminal) {
            try { window.dispatchEvent(new CustomEvent("functory:runs:refresh", { detail: { editor_project_id: activePidRef.current || null, ts: Date.now() } })); } catch {}
          }
        }
      },
      onFirstByte: () => {
        try { handlers.onFirstByte?.(); } catch {}
        sseWatch.tick();
      },
      onRawChunk: (raw) => {
        const txt = String(raw || "").replace(/\r\n/g, "\n");
        for (const ln of txt.split("\n")) {
          if (!ln || ln[0] === ":") continue;
          if (ln.startsWith("data:")) {
            const payload = ln.slice(5).trim();
            try {
              const obj = JSON.parse(payload);
              if (obj?.type === "final" || obj?.type === "result" || obj?.stage === "done") {
                try { window.dispatchEvent(new CustomEvent("functory:runs:refresh", { detail: { editor_project_id: activePidRef.current || null, ts: Date.now() } })); } catch {}
                setTimeout(() => { try { window.dispatchEvent(new CustomEvent("functory:runs:refresh", { detail: { editor_project_id: activePidRef.current || null, ts: Date.now() } })); } catch {} }, 1000);
              }
            } catch {}
          }
        }
        try { handlers.onRawChunk?.(raw); } catch {}
        sseWatch.tick();
      },
    };
  }, [sseWatch]);

  const submitBundleSSE = React.useCallback((payload, opts, handlers) => {
    const ep = runActivePathRef.current;
    const entrypoint = payload?.entrypoint || ((ep && /\.py$/i.test(ep)) ? ep : undefined);
    const editorMarker = activePidRef.current ? { editor_project_id: String(activePidRef.current), editor_source: "editor" } : {};
    return submitMainBundleSSE_fast({ ...payload, entrypoint, ...editorMarker }, opts, withSseDebugHandlers(handlers));
  }, [withSseDebugHandlers])

  const submitModeSSE = React.useCallback((payload, opts, handlers) => {
    const ep = runActivePathRef.current;
    const entrypoint = payload?.entrypoint || ((ep && /\.py$/i.test(ep)) ? ep : undefined);
    const editorMarker = activePidRef.current ? { editor_project_id: String(activePidRef.current), editor_source: "editor" } : {};
    return submitMainModeSSE_fast({ ...payload, entrypoint, ...editorMarker }, opts, withSseDebugHandlers(handlers));
  }, [withSseDebugHandlers]);

  // Projects State
  const [projects, setProjectsState] = useState([]);
  const { pid: routePid } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [activePid, setActivePid] = useState(() => routePid ? String(routePid) : lsStore.getActiveProjectId());

  useEffect(() => { activePidRef.current = String(activePid || ""); }, [activePid]);

  // === (RESTAURÉ) Logic d'Upload Complexe (S3 Multipart) ===
  const uploadLocalFile = async ({ file, def, fieldKey, onProgress, controls }) => {
    // ✅ 1) Rien à faire si pas de fichier ou fichier vide
    if (!file || !Number.isFinite(file.size) || file.size <= 0) {
      if (onProgress) onProgress({ phase: "idle", loaded: 0, total: 0, percent: 0, speed: 0, eta: null });
      return "";
    }
  
    const totalSize = file.size;
    const nowMs = () => performance.now();
    let statsStartAt = nowMs();
    let resumeBaseLoaded = 0;
    let lastStatsAt = 0;
    let lastSpeed = 0;
    let lastEta = null;
  
    const emit = (phase, loaded) => {
      if (!onProgress) return;
      const now = nowMs();
      let speed = lastSpeed;
      let eta = lastEta;
  
      const shouldRecalc = (now - lastStatsAt >= 1000) || phase === "complete" || phase === "start";
      if (!(phase === "paused" || controls?.paused)) {
        if (shouldRecalc) {
          const bytesSinceResume = Math.max(0, loaded - resumeBaseLoaded);
          const elapsed = Math.max(0.001, (now - statsStartAt) / 1000);
          speed = bytesSinceResume / elapsed;
          const remain = Math.max(0, totalSize - loaded);
          eta = speed > 0 ? remain / speed : null;
          lastSpeed = speed; lastEta = eta; lastStatsAt = now;
        }
      } else {
        eta = null;
      }
      const percent = totalSize ? (loaded / totalSize) * 100 : 0;
      onProgress({ phase, loaded, total: totalSize, percent, speed, eta });
    };
  
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const throwAbort = () => { throw new DOMException("Aborted", "AbortError"); };
  
    const resumeKey = (f) => `uploadSession:${encodeURIComponent(`${f.name}:${f.size}:${f.lastModified||0}`)}`;
    const loadResume = (f) => { try { return JSON.parse(localStorage.getItem(resumeKey(f)) || "null"); } catch { return null; } };
    const saveResume = (f, obj) => { try { localStorage.setItem(resumeKey(f), JSON.stringify(obj)); } catch {} };
    const clearResume = (f) => { try { localStorage.removeItem(resumeKey(f)); } catch {} };
  
    const prev = loadResume(file);
    if (prev?.completed && typeof prev.remotePath === "string" && prev.remotePath) {
      emit("complete", totalSize);
      return String(prev.remotePath);
    }
  
    let session_id, bucket, object_key;
    let parts = [];
    let partNumber = 1;
    let baseLoaded = 0;
  
    if (prev?.session_id && prev?.bucket && prev?.object_key) {
      try {
        const listed = await apiFetch(`/files/sessions/${encodeURIComponent(prev.session_id)}/parts`, { method: "GET", apiKey });
        const got = Array.isArray(listed?.parts) ? listed.parts : [];
        if (got.length) {
          parts = got.map(p => ({ ETag: p.ETag, PartNumber: p.PartNumber })).sort((a,b) => a.PartNumber - b.PartNumber);
          baseLoaded = got.reduce((acc, p) => acc + (p.Size || 0), 0);
          partNumber = Math.max(...got.map(p => p.PartNumber)) + 1;
          session_id = prev.session_id; bucket = prev.bucket; object_key = prev.object_key;
          resumeBaseLoaded = baseLoaded;
          statsStartAt = nowMs();
          lastStatsAt = 0; lastSpeed = 0; lastEta = null;
          emit("upload", baseLoaded);
          if (baseLoaded >= totalSize) {
            await apiFetch(`/files/sessions/${encodeURIComponent(session_id)}/complete`, { method: "POST", apiKey, json: { parts } });
            const remotePathDone = `${bucket}/${object_key}`;
            saveResume(file, { ...prev, session_id, bucket, object_key, remotePath: remotePathDone, completed: true });
            push(`Uploaded ${file.name}`, "success");
            emit("complete", totalSize);
            return String(remotePathDone);
          }
        }
      } catch (_) {
        clearResume(file);
      }
    }
  
    if (!session_id) {
      const sess = await apiFetch(`/files/sessions`, {
        method: "POST", apiKey,
        json: { filename: file.name, content_type: file.type || "application/octet-stream", size_hint: file.size, asset_kind: "user_upload", target_bucket: "tmp" },
      });
      session_id = sess.session_id; bucket = sess.bucket; object_key = sess.object_key;
      saveResume(file, { session_id, bucket, object_key, completed: false });
    }
  
    emit("start", 0);
  
    // S3 constants
    const MiB = 1024 * 1024;
    const MIN_PART = 5 * MiB;
    const MAX_PARTS = 2000;
  
    const hw = (navigator.hardwareConcurrency | 0) || 4;
    const conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
    const eff = (conn && conn.effectiveType) || "";
    const saveData = !!(conn && conn.saveData);
    const fastNet = /(^|[^a-z])4g($|[^a-z])/.test(eff) || (conn?.downlink || 0) >= 10;
  
    let CONCURRENCY = def?.["x-concurrency"];
    if (!Number.isFinite(CONCURRENCY)) {
      CONCURRENCY = Math.max(2, Math.min(6, Math.floor(hw / 2) || 4));
      if (saveData) CONCURRENCY = Math.max(2, Math.min(CONCURRENCY, 3));
      else if (!fastNet) CONCURRENCY = Math.max(2, Math.min(CONCURRENCY, 4));
    }
  
    let partSize = def?.["x-part-size"];
    if (!Number.isFinite(partSize) || partSize < MIN_PART) {
      const devMemGiB = (navigator.deviceMemory || 4);
      const memBudgetMiB = Math.max(64, Math.min(512, devMemGiB * 256));
      let targetMiB = Math.max(8, Math.min(64, Math.floor(memBudgetMiB / CONCURRENCY)));
      if (!fastNet) targetMiB = Math.max(targetMiB, 16);
      const sizeMiB = Math.ceil(file.size / MiB);
      const aimParts = sizeMiB < 200 ? 12 : sizeMiB < 1024 ? 100 : 1000;
      const byAimMiB = Math.ceil(sizeMiB / Math.min(MAX_PARTS, aimParts));
      targetMiB = Math.max(targetMiB, byAimMiB);
      partSize = Math.max(MIN_PART, targetMiB * MiB);
    }
  
    const minByMaxParts = Math.ceil(file.size / MAX_PARTS / MiB) * MiB;
    if (partSize < minByMaxParts) partSize = Math.max(MIN_PART, minByMaxParts);
  
    let overallLoaded = 0;
    const partLoaded = new Map();
  
    if (controls) {
      controls.xhrs = [];
      controls.fetchCtrls = [];
      controls.paused = false;
      controls.controller = {
        abort: () => { try { controls.aborted = true; } catch {} for (const x of controls.xhrs) { try { x.abort(); } catch {} } for (const c of controls.fetchCtrls) { try { c.abort(); } catch {} } },
      };
      controls.pause = () => { try { controls.paused = true; } catch {} for (const x of controls.xhrs) { try { x.abort(); } catch {} } for (const c of controls.fetchCtrls) { try { c.abort(); } catch {} } emit("paused", overallLoaded); };
      controls.resume = () => { try { controls.paused = false; } catch {} resumeBaseLoaded = overallLoaded; statsStartAt = performance.now(); lastStatsAt = 0; lastSpeed = 0; lastEta = null; controls.fetchCtrls = []; };
    }
  
    const abortableOpts = (opts = {}) => {
      if (!controls) return opts;
      const ctrl = new AbortController();
      controls.fetchCtrls.push(ctrl);
      return { ...opts, signal: ctrl.signal };
    };
  
    let already = { parts: [] };
    try { already = await apiFetch(`/files/sessions/${encodeURIComponent(session_id)}/parts`, { method: "GET", apiKey }); } catch {}
    const uploadedSet = new Set((already?.parts || []).map(p => Number(p.PartNumber)));
    overallLoaded = (already?.parts || []).reduce((sum, p) => sum + (Number(p.Size) || 0), 0);
    resumeBaseLoaded = overallLoaded;
    statsStartAt = nowMs();
    lastStatsAt = 0; lastSpeed = 0; lastEta = null;
    emit("upload", overallLoaded);
  
    const sendPartWithProgress = (url, blob, partNumber) =>
      new Promise((resolve, reject) => {
        if (controls?.aborted) return reject(new DOMException("Aborted", "AbortError"));
        const xhr = new XMLHttpRequest();
        if (controls) controls.xhrs.push(xhr);
        xhr.open("PUT", url, true);
        xhr.upload.onprogress = (e) => {
          const prev = partLoaded.get(partNumber) || 0;
          const cur = Math.min(e.loaded || 0, blob.size);
          const delta = Math.max(0, cur - prev);
          if (delta) { partLoaded.set(partNumber, cur); overallLoaded += delta; emit(controls?.paused ? "paused" : "upload", overallLoaded); }
        };
        xhr.onload = () => {
          const prev = partLoaded.get(partNumber) || 0;
          if (prev < blob.size) { overallLoaded += (blob.size - prev); partLoaded.set(partNumber, blob.size); emit("upload", overallLoaded); }
          const etag = (xhr.getResponseHeader("ETag") || "").replace(/"/g, "");
          if (!etag) return reject(new Error("Missing ETag on part"));
          if (controls?.xhrs) { const i = controls.xhrs.indexOf(xhr); if (i >= 0) controls.xhrs.splice(i, 1); }
          resolve(etag);
        };
        xhr.onerror = () => reject(new Error("Network error during PUT"));
        xhr.onabort = () => { if (controls?.paused) return resolve({ __paused: true }); return reject(new DOMException("Aborted", "AbortError")); };
        try { xhr.send(blob); } catch (err) { reject(err); }
      });
  
    const totalParts = Math.ceil(file.size / partSize) || 1;
    let nextPart = 1;
    const retryQueue = [];
    const nextTask = () => {
      while (nextPart <= totalParts && uploadedSet.has(nextPart)) nextPart += 1;
      if (nextPart > totalParts) return null;
      const partNumber = nextPart++;
      const start = (partNumber - 1) * partSize;
      const end = Math.min(start + partSize, file.size);
      return { partNumber, blob: file.slice(start, end) };
    };
  
    for (const p of (already?.parts || [])) {
       const pn = Number(p.PartNumber);
       if (!parts.some(q => q.PartNumber === pn)) parts.push({ ETag: p.ETag, PartNumber: pn });
    }
  
    const worker = async () => {
      while (true) {
        while (controls?.paused) { emit("paused", overallLoaded); await sleep(150); if (controls?.aborted) throwAbort(); }
        if (controls?.aborted) throwAbort();
        const task = nextTask();
        if (!task) break;
        const { partNumber, blob } = task;
        const { url } = await apiFetch(`/files/sessions/${encodeURIComponent(session_id)}/sign-part?part_number=${partNumber}`, abortableOpts({ method: "POST", apiKey }));
        if (controls?.paused) { retryQueue.push({ partNumber, blob }); emit("paused", overallLoaded); continue; }
        const etagOrPaused = await sendPartWithProgress(url, blob, partNumber);
        if (etagOrPaused && etagOrPaused.__paused) {
          const prev = partLoaded.get(partNumber) || 0;
          if (prev) { overallLoaded = Math.max(0, overallLoaded - prev); partLoaded.delete(partNumber); emit("paused", overallLoaded); }
          retryQueue.push({ partNumber, blob }); continue;
        }
        const etag = etagOrPaused;
        parts.push({ ETag: etag, PartNumber: partNumber });
      }
    };
  
    const pool = Array.from({ length: CONCURRENCY }, () => worker());
    await Promise.all(pool);
  
    while (controls?.paused) { emit("paused", overallLoaded); await sleep(150); if (controls?.aborted) throwAbort(); }
    await apiFetch(`/files/sessions/${encodeURIComponent(session_id)}/complete`, abortableOpts({ method: "POST", apiKey, json: { parts } }));
  
    const remotePath = `${bucket}/${object_key}`;
    saveResume(file, { session_id, bucket, object_key, remotePath, completed: true });
    if (!remotePath) return "";
  
    push(`Uploaded ${file.name}`, "success");
    emit("complete", totalSize);
    return String(remotePath);
  };
  
  // Helpers payload
  const buildPyprojectFromMeta = (meta = {}) => {
    const py = (meta.python || "").trim();
    const deps = Array.isArray(meta.requirements) ? meta.requirements : [];
    const depsLines = deps.map(d => {
        const name = (d?.name || "").trim();
        const ver  = (d?.version || "").trim();
        if (!name) return null;
        return ver ? `"${name}==${ver}"` : `"${name}"`;
      }).filter(Boolean).join(", ");
    const lines = [];
    lines.push("[project]");
    if (py) lines.push(`requires-python = ">=${py}"`); else lines.push(`# requires-python = ">=3.10.0"`);
    lines.push("dependencies = [");
    if (depsLines) lines.push("  " + depsLines);
    lines.push("]");
    const hw = meta?.hardware;
    if (hw && (hw.key || hw.cpu != null || hw.memoryMb != null || hw.gpuType || hw.gpuMemGb != null)) {
      lines.push(""); lines.push("[tool.functory]");
      if (hw.key) lines.push(`compute_tier_key = "${hw.key}"`);
      if (hw.cpu != null) lines.push(`cpu = ${hw.cpu}`);
      if (hw.memoryMb != null) lines.push(`memory_mb = ${hw.memoryMb}`);
      if (hw.gpuType) lines.push(`gpu_type = "${hw.gpuType}"`);
      if (hw.gpuMemGb != null) lines.push(`gpu_memory_gb = ${hw.gpuMemGb}`);
    }
    lines.push(""); return lines.join("\n");
  };

  const collectAllFiles = () => {
    const files = {};
    const keys = Array.from(new Set([...Object.keys(saved), ...Object.keys(drafts)]));
    for (const p of keys) { files[p] = drafts[p] ?? saved[p]?.content ?? ""; }
    return files;
  };
  const getPyprojectText = () => {
    const meta = activeProject?.id ? getProjectMeta(activeProject.id) : {};
    const existing = saved["pyproject.toml"]?.content ?? drafts["pyproject.toml"];
    return existing || buildPyprojectFromMeta(meta || {});
  };

  // Sync Logic
  useEffect(() => lsStore.setActiveProjectId(activePid), [activePid]);
  useEffect(() => { const urlId = routePid ? String(routePid) : ""; if (urlId && urlId !== String(activePid || "")) setActivePid(urlId); }, [routePid]);
  useEffect(() => { if (!activePid) return; const target = `/editor/${String(activePid)}`; if (location.pathname !== target) navigate(target, { replace: true }); }, [activePid, navigate, location.pathname]);
  useEffect(() => {
    if (!projects.length) return;
    const urlId = routePid ? String(routePid) : "";
    if (urlId && !projects.some(p => String(p.id) === urlId)) {
      setActivePid(String(projects[0].id));
      try { push("Project introuvable — redirection.", "warning"); } catch {}
    }
  }, [projects, routePid, push]);

  useEffect(() => { setCanPersist(false); setStateLoading(true); hydratedPidRef.current = ""; }, [activePid]);

  // Load Projects
  useEffect(() => {
    (async () => {
      setProjectsLoading(true);
      try {
        if (useRemote) {
          const raw = await remoteStore.listProjects({ jwt });
          const normalized = raw.map(p => ({ ...p, id: String(p.id) }));
          setProjectsState(normalized);
          if (!normalized.length) {
            const created = await remoteStore.createProject({ name: "My-Script", kind: "single" }, { jwt });
            const np = { ...created, id: String(created.id) };
            setProjectsState([np]); setActivePid(String(np.id));
          } else {
            const wanted = String(activePid || "");
            const exists = normalized.some(p => p.id === wanted);
            if (!exists) setActivePid(String(normalized[0].id));
          }
        } else {
          const list = lsStore.listProjects();
          const normalized = list.map(p => ({ ...p, id: String(p.id) }));
          setProjectsState(normalized);
          if (!list.length) {
            const p = lsStore.createProject({ name: "My-Script", kind: "single" });
            const next = lsStore.listProjects().map(pp => ({ ...pp, id: String(pp.id) }));
            setProjectsState(next); setActivePid(String(p.id));
          }
          lsStore.setProjects(list);
          if (!(activePid || routePid) && list.length) setActivePid(String(list[0].id));
        }
      } catch (e) { push(e?.message || "Failed to load projects", "error"); } finally { setProjectsLoading(false); }
    })();
  }, [useRemote, jwt, push]);

  const activeProject = useMemo(() => { const pid = String(activePid || ""); return projects.find(p => String(p.id) === pid) || null; }, [projects, activePid]);
  const isSingle = activeProject?.kind === "single";
  const isPyprojectPath = (p) => String(p || "").split("/").pop() === "pyproject.toml";
  const pickPreferredActive = (savedDict = {}, draftsDict = {}) => {
    const keys = Array.from(new Set([...Object.keys(savedDict || {}), ...Object.keys(draftsDict || {})]));
    const candidates = keys.filter((k) => !k.endsWith("/.keep") && !isPyprojectPath(k));
    const main = candidates.find((k) => k === "main.py");
    return main || candidates[0] || "";
  };

  const [reqOpen, setReqOpen] = useState(false);
  const [reqReloadKey, setReqReloadKey] = useState(0);

  useEffect(() => {
    if (!activeProject?.id) { setReqOpen(false); return; }
    const VERSION_RE = /^\d+\.\d+\.\d+$/;
    const meta = getProjectMeta(activeProject.id) || {};
    const pyStr = String(meta?.python || "").trim();
    const pyFormatOk = VERSION_RE.test(pyStr);
    const pyValidOk  = meta?.reqUI?.valid?.python === true;
    const pyOk       = pyFormatOk && pyValidOk;
    const reqs = Array.isArray(meta?.requirements) ? meta.requirements : [];
    const anyDepInProgress = reqs.some((r, idx) => {
      const name = String(r?.name || "").trim();
      const ver  = String(r?.version || "").trim();
      const v    = meta?.reqUI?.valid?.pkgs?.[idx] || {};
      const nameOk = v.name === true; const verOk  = v.version === true;
      return !name || !ver || nameOk !== true || verOk !== true;
    });
    const shouldOpen = (!pyOk) || anyDepInProgress;
    if (isSingle) setReqOpen(shouldOpen);
    setProjectMeta(activeProject.id, { reqPanelOpen: shouldOpen });
  }, [activeProject?.id, isSingle]);

  useEffect(() => {
    if (!isSingle || !activeProject?.id) return;
    const meta = getProjectMeta(activeProject.id);
    const hasPy    = Boolean(meta?.python && String(meta.python).trim());
    const hasDeps = Array.isArray(meta?.requirements);
    if (hasPy && hasDeps) {
      if (meta?.reqPanelOpen) setProjectMeta(activeProject.id, { reqPanelOpen: false });
      setReqOpen(false);
    }
  }, [reqReloadKey, isSingle, activeProject?.id]);
  
  const toggleRequirements = () => {
    if (!activeProject?.id) return;
    const meta = getProjectMeta(activeProject.id);
    const next = setProjectMeta(activeProject.id, { reqPanelOpen: !meta.reqPanelOpen });
    setReqOpen(!!next.reqPanelOpen);
  };

  const [saved,  setSaved ]  = useState({});
  const [drafts, setDrafts]  = useState({});
  const [tabs,   setTabs]    = useState([]);
  const [active, setActive]  = useState("");
  const [runOut, setRunOut]  = useState(null);
  const [runBusy, setRunBusy]= useState(false);
  const [isFull, setIsFull]  = useState(false);
  const sseAbortRef = useRef(null);

  // --- Anti-reload & HMR resilience ---
  useEffect(() => {
    const handleBeforeUnload = (e) => {
      const hasActiveStream = !!sseAbortRef.current;
      const busy = hasActiveStream || runBusy;
      if (!busy) return;
      e.preventDefault(); e.returnValue = "";
      try { sessionStorage.setItem("sk_run_interrupted", "1"); } catch {}
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    if (import.meta?.hot && !window.__vite_fullreload_hooked) {
      window.__vite_fullreload_hooked = true;
      import.meta.hot.on?.("vite:beforeFullReload", () => {
        try { if (runBusy || sseAbortRef.current) sessionStorage.setItem("sk_run_interrupted", "1"); } catch {}
      });
    }
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, []);

  const logsBufRef = useRef("");
  const flushTimerRef = useRef(0);
  const depRef = useRef({ installing: false, started: false, done: false, printedStart: false, printedEnd: false, installSince: 0, lastEvtAt: 0 });

  const flushLogsBuffered = () => {
    if (!logsBufRef.current) return;
    const chunk = logsBufRef.current;
    logsBufRef.current = "";
    setRunOut(prev => ({ ...(prev || {}), logs: ((prev?.logs ?? "")) + chunk, stdout: ((prev?.stdout ?? "")) + chunk, streaming: true }));
  };
  const scheduleFlush = () => {
    if (flushTimerRef.current) return;
    const delay = document.hidden ? 30 : 16;
    flushTimerRef.current = window.setTimeout(() => {
      flushTimerRef.current = 0; flushLogsBuffered();
      if (sseAbortRef.current) scheduleFlush();
    }, delay);
  };
  useEffect(() => { return () => { if (flushTimerRef.current) { clearTimeout(flushTimerRef.current); flushTimerRef.current = 0; } }; }, []);

  useEffect(() => {
    if (!isFull) return;
    const onKey = (e) => { if (e.key === "Escape") setIsFull(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isFull]);

  // Load project state
  useEffect(() => {
    if (!activePid) return;
    setStateLoading(true);
    const token = ++loadTokenRef.current;
    const pidAtStart = String(activePid);
    (async () => {
      try {
        const s = useRemote ? await remoteStore.loadProjectState(activePid, { jwt }) : lsStore.loadProjectState(activePid);
        if (loadTokenRef.current !== token || String(activePid) !== pidAtStart) return;
        setSaved(s.saved || {}); setDrafts(s.drafts || {}); setTabs(s.tabs || []);
        const preferred = pickPreferredActive(s.saved, s.drafts);
        setActive(s.active || preferred || ""); setRunOut(null);
        try {
          if (!useRemote) {
            const changed = applyMetaFromPyprojectIfPresent(activePid, s.saved, { clearReqUI: true, hardOverride: true });
            if (changed) setReqReloadKey((k) => k + 1);
          }
        } catch {}
        if (useRemote) {
          try {
            const snap = await remoteStore.fetchSnapshot(activePid, { jwt, maxBytes: 5_000_000 });
            if (loadTokenRef.current !== token || String(activePid) !== pidAtStart) return;
            const fsSaved = reconcileFsIntoState({ snapFiles: snap?.files || {}, currentSaved: s.saved || {} });
            setSaved(fsSaved);
            const preferredFS = pickPreferredActive(fsSaved, s.drafts);
            setActive((prev) => {
              if (loadTokenRef.current !== token || String(activePid) !== pidAtStart) return prev;
              if (isSingle && isPyprojectPath(prev)) return preferredFS || "main.py" || prev || "";
              return (prev && fsSaved[prev]) ? prev : (preferredFS || prev || "");
            });
            try { applyMetaFromPyprojectIfPresent(activePid, fsSaved); setReqReloadKey((k) => k + 1); } catch (_) {}
          } catch (e) { push(`FS reload failed: ${e?.message || e}`, "error"); }
        }
        hydratedPidRef.current = pidAtStart; setCanPersist(true);
      } catch (e) { push(e?.message || "Failed to load project state", "error"); } finally { setStateLoading(false); }
    })();
  }, [activePid, useRemote, jwt, push, isSingle]);

  // Re-eval requirements
  useEffect(() => {
    if (!activeProject?.id) return;
    const meta = getProjectMeta(activeProject.id) || {};
    // [Logique identique à l'original...]
    const reqs = Array.isArray(meta?.requirements) ? meta.requirements : [];
    const anyDepInProgress = reqs.some((r, idx) => {
        const name = String(r?.name || "").trim();
        const ver  = String(r?.version || "").trim();
        const v    = meta?.reqUI?.valid?.pkgs?.[idx] || {};
        return !name || !ver || v.name !== true || v.version !== true;
      });
    const pyValidOk  = meta?.reqUI?.valid?.python === true;
    const shouldOpen = !meta.python || !pyValidOk || anyDepInProgress;
    if (isSingle) setReqOpen(shouldOpen);
    setProjectMeta(activeProject.id, { reqPanelOpen: shouldOpen });
  }, [reqReloadKey, isSingle, activeProject?.id]);

  // Persist
  useEffect(() => {
    if (!activePid || !canPersist) return;
    if (String(hydratedPidRef.current) !== String(activePid)) return;
    const payload = { saved, drafts, tabs, active };
    if (useRemote) { remoteStore.saveProjectState(activePid, payload, { jwt }).catch((e) => push(`Save failed: ${e?.message}`, "error")); }
    else { lsStore.saveProjectState(activePid, payload); }
  }, [activePid, saved, drafts, tabs, active, useRemote, jwt, push, canPersist]);

  useEffect(() => {
    setDrafts((prev) => {
      let changed = false; const next = { ...prev };
      for (const k of Object.keys(next)) { if ((saved[k]?.content ?? undefined) === next[k]) { delete next[k]; changed = true; } }
      return changed ? next : prev;
    });
  }, [saved]);

  const isDirty = (p) => Object.prototype.hasOwnProperty.call(drafts, p) && drafts[p] !== (saved[p]?.content ?? "");
  const contentFor = (p) => (drafts[p] ?? saved[p]?.content ?? "");
  const pubEntrypoint = (runActivePathRef.current && /\.py$/i.test(runActivePathRef.current)) ? runActivePathRef.current : (active && /\.py$/i.test(active) ? active : "main.py");
  const pubDesc = extractMainDocstringFromCode((contentFor(pubEntrypoint) || contentFor("main.py") || ""));
  const metaFor = (p) => saved[p] || { lang: langFor(p), updatedAt: null };

  const ensureKeepIfEmpty = (ns, nd, parent) => {
    if (!parent) return [ns, nd]; const prefix = parent + "/"; const keep = prefix + ".keep";
    const hasOther = Object.keys(ns).concat(Object.keys(nd)).some((k) => k.startsWith(prefix) && k !== keep);
    if (!hasOther) { const nd2 = { ...nd }; nd2[keep] = ""; return [ns, nd2]; }
    return [ns, nd];
  };
  const pruneKeepIfNonEmpty = (ns, nd, parent) => {
    if (!parent) return [ns, nd]; const prefix = parent + "/"; const keep = prefix + ".keep";
    const hasOther = Object.keys(ns).concat(Object.keys(nd)).some((k) => k.startsWith(prefix) && k !== keep);
    if (hasOther) { const ns2 = { ...ns }; const nd2 = { ...nd }; delete ns2[keep]; delete nd2[keep]; return [ns2, nd2]; }
    return [ns, nd];
  };

  const openFile = (p) => {
    if (!p) return;
    if (isSingle && isPyprojectPath(p)) { push("Use side panel for requirements.", "info"); return; }
    if (!tabs.includes(p)) setTabs((t) => [...t, p]);
    setActive(p); setRunOut(null);
  };
  const closeTab = (p) => {
    const idx = tabs.indexOf(p); const nt = tabs.filter((x) => x !== p); setTabs(nt);
    if (active === p) setActive(nt[idx - 1] || nt[idx] || "");
  };
  const saveFile = (p) => {
    const currentSaved = saved[p]?.content ?? "";
    if (!drafts[p] || drafts[p] === currentSaved) { push("No changes to save.", "info"); return; }
    const content = drafts[p]; const lang = metaFor(p).lang || langFor(p);
    setSaved({ ...saved, [p]: { content, lang, updatedAt: nowIso() } });
    if (useRemote && jwt) remoteStore.writeFile(activePid, p, content, { jwt }).catch((e) => push(`Save failed: ${e?.message}`, "error"));
    setDrafts((d) => { const nd = { ...d }; delete nd[p]; return nd; });
  };
  const revertFile = (p) => {
    if (!saved[p]) { const next = { ...drafts }; delete next[p]; setDrafts(next); push("Draft cleared.", "success"); return; }
    setDrafts({ ...drafts, [p]: saved[p].content }); push("Reverted.", "success");
  };
  const onChangeCode = (value) => { if (active) setDrafts((d) => ({ ...d, [active]: value })); };

  // === (RESTAURÉ) Opérations Fichiers ===
  const renamePath = (oldPath, newPathRaw) => {
    if (!newPathRaw || newPathRaw === oldPath) return;
    const np = sanitizeName(newPathRaw);
    if (!np) { push("Invalid name.", "error"); return; }
    if (np.includes("//")) { push("Invalid path.", "error"); return; }
    if (saved[np] || drafts[np]) { push("Target already exists.", "error"); return; }
    const nextSaved = { ...saved }; const nextDrafts = { ...drafts };
    if (nextSaved[oldPath]) { nextSaved[np] = nextSaved[oldPath]; delete nextSaved[oldPath]; }
    if (Object.prototype.hasOwnProperty.call(nextDrafts, oldPath)) { nextDrafts[np] = nextDrafts[oldPath]; delete nextDrafts[oldPath]; }
    setSaved(nextSaved); setDrafts(nextDrafts); setTabs((t) => t.map((x) => (x === oldPath ? np : x)));
    if (active === oldPath) setActive(np);
    if (useRemote && jwt) { remoteStore.movePath(activePid, oldPath, np, "file", { jwt }).catch((e) => push(`Server move failed: ${e?.message || e}`, "error")); }
  };
  const renameDir = (oldDir, newDirRaw) => {
    if (!oldDir) return;
    const nd = sanitizeName(newDirRaw);
    if (!nd) { push("Invalid folder name.", "error"); return; }
    if (nd.includes("/")) { push("Folder name must not contain '/'.", "error"); return; }
    const parent = oldDir.split("/").slice(0, -1).join("/");
    const newDir = (parent ? parent + "/" : "") + nd;
    if (newDir === oldDir) return;
    const prefix = oldDir + "/";
    const keys = Array.from(new Set([...Object.keys(saved), ...Object.keys(drafts)]));
    const toRename = keys.filter(k => k.startsWith(prefix));
    for (const k of toRename) {
      const candidate = newDir + k.slice(oldDir.length);
      if ((saved[candidate] && !toRename.includes(candidate)) || (drafts[candidate] && !toRename.includes(candidate))) { push(`Target already exists: ${candidate}`, "error"); return; }
    }
    const ns = { ...saved }; const ndrafts = { ...drafts };
    const mapKey = (k) => newDir + k.slice(oldDir.length);
    for (const k of toRename) {
      if (ns[k]) { ns[mapKey(k)] = ns[k]; delete ns[k]; }
      if (Object.prototype.hasOwnProperty.call(ndrafts, k)) { ndrafts[mapKey(k)] = ndrafts[k]; delete ndrafts[k]; }
    }
    setSaved(ns); setDrafts(ndrafts); setTabs((t) => t.map((x) => x.startsWith(prefix) ? mapKey(x) : x));
    if (active.startsWith(prefix)) setActive(mapKey(active));
    if (useRemote && jwt) { remoteStore.movePath(activePid, oldDir, newDir, "dir", { jwt }).catch((e) => push(`Server folder move failed: ${e?.message || e}`, "error")); }
  };
  const deletePath = (p, { skipConfirm = false } = {}) => {
    if (!skipConfirm && !confirm(`Delete ${p}?`)) return;
    let nextSaved = { ...saved }; let nextDrafts = { ...drafts };
    delete nextSaved[p]; delete nextDrafts[p];
    const parent = p.split("/").slice(0, -1).join("/");
    [nextSaved, nextDrafts] = ensureKeepIfEmpty(nextSaved, nextDrafts, parent);
    setSaved(nextSaved); setDrafts(nextDrafts); closeTab(p);
    if (useRemote && jwt) { remoteStore.deletePath(activePid, p, "file", { jwt }).catch((e) => push(`Server delete failed: ${e?.message || e}`, "error")); }
  };
  const deleteDir = (dirPath, { skipConfirm = false } = {}) => {
    const prefix = dirPath + "/";
    const keys = Array.from(new Set([...Object.keys(saved), ...Object.keys(drafts)])).filter(k => k.startsWith(prefix));
    const count = keys.length;
    if (!skipConfirm) { if (!count) { push("Folder is empty (or virtual).", "info"); return; } if (!confirm(`Delete folder “${dirPath}” and ${count} file(s)?`)) return; }
    const ns = { ...saved }; const nd = { ...drafts };
    for (const k of keys) { delete ns[k]; delete nd[k]; }
    setSaved(ns); setDrafts(nd); setTabs((t) => t.filter(x => !x.startsWith(prefix)));
    if (active.startsWith(prefix)) setActive("");
    if (useRemote && jwt) { remoteStore.deletePath(activePid, dirPath, "dir", { jwt }).catch((e) => push(`Server folder delete failed: ${e?.message || e}`, "error")); }
  };
  const handleTreeRename = ({ path, kind, newBase }) => { if (kind === "dir") renameDir(path, newBase); else { const parent = path.split("/").slice(0, -1).join("/"); const newFull = (parent ? parent + "/" : "") + newBase; renamePath(path, newFull); } };
  const handleTreeDelete = ({ path, kind }) => { if (kind === "dir") deleteDir(path, { skipConfirm: true }); else deletePath(path, { skipConfirm: true }); };
  const createFileAt = async (raw) => {
    const p = sanitizeName(raw);
    if (!p) { push("Invalid file name.", "error"); return; }
    if (saved[p] || drafts[p]) { push("A file with that name already exists.", "error"); return; }
    const content = ""; const lang = langFor(p); const parent = p.split("/").slice(0, -1).join("/");
    let ns = { ...saved, [p]: { content, lang, updatedAt: nowIso() } }; let nd = { ...drafts };
    [ns, nd] = pruneKeepIfNonEmpty(ns, nd, parent);
    setSaved(ns); setDrafts(nd);
    if (useRemote && jwt) { try { if (parent) { try { await remoteStore.mkdir(activePid, parent, { jwt }); } catch {} } await remoteStore.writeFile(activePid, p, content, { jwt }); } catch (e) { push(`Server create failed: ${e?.message || e}`, "error"); } }
    openFile(p); push(`Created ${p}`, "success");
  };
  const createFolderAt = (raw) => {
    const dir = sanitizeName(raw);
    if (!dir) { push("Invalid folder name.", "error"); return; }
    if (dir.includes("//")) { push("Invalid folder path.", "error"); return; }
    const exists = [...Object.keys(saved), ...Object.keys(drafts)].some(k => k === dir || k.startsWith(dir + "/"));
    if (exists) { push("Folder already exists.", "error"); return; }
    const keep = `${dir}/.keep`; setDrafts({ ...drafts, [keep]: "" }); push(`Created folder ${dir}`, "success");
    if (useRemote && jwt) { remoteStore.mkdir(activePid, dir, { jwt }).catch((e) => push(`Server mkdir failed: ${e?.message || e}`, "error")); }
  };
  const movePath = ({ from, to, kind = "file" }) => {
    const allKeys = Array.from(new Set([...Object.keys(saved), ...Object.keys(drafts)]));
    const moveFile = () => {
      if (saved[to] || drafts[to]) { push("A file already exists at destination.", "error"); return; }
      let ns = { ...saved }; let nd = { ...drafts };
      if (ns[from]) { ns[to] = ns[from]; delete ns[from]; }
      if (Object.prototype.hasOwnProperty.call(nd, from)) { nd[to] = nd[from]; delete nd[from]; }
      const srcParent = from.split("/").slice(0, -1).join("/"); const dstParent = to.split("/").slice(0, -1).join("/");
      [ns, nd] = ensureKeepIfEmpty(ns, nd, srcParent); [ns, nd] = pruneKeepIfNonEmpty(ns, nd, dstParent);
      setSaved(ns); setDrafts(nd); setTabs((t) => t.map((x) => (x === from ? to : x)));
      if (active === from) setActive(to);
      if (useRemote && jwt) { remoteStore.movePath(activePid, from, to, kind, { jwt }).catch((e) => push(`Server move failed: ${e?.message || e}`, "error")); }
    };
    const moveDir = () => {
      if (to === from || to.startsWith(from + "/")) { push("Cannot move a folder into itself or its subfolder.", "error"); return; }
      const prefix = from + "/"; const toMove = allKeys.filter(k => k.startsWith(prefix));
      if (toMove.length === 0) { const keepSrc = `${from}/.keep`; if (!allKeys.includes(keepSrc)) { push("Folder is empty and virtual; nothing to move.", "info"); return; } toMove.push(keepSrc); }
      const existing = new Set(allKeys);
      for (const k of toMove) { const k2 = to + k.slice(from.length); if (existing.has(k2)) { push(`A file already exists at destination: ${k2}`, "error"); return; } }
      let ns = { ...saved }; let nd = { ...drafts }; const mapKey = (k) => to + k.slice(from.length);
      for (const k of toMove) {
        if (ns[k]) { ns[mapKey(k)] = ns[k]; delete ns[k]; }
        if (Object.prototype.hasOwnProperty.call(nd, k)) { nd[mapKey(k)] = nd[k]; delete nd[k]; }
      }
      const srcParent = from.split("/").slice(0, -1).join("/"); const dstParent = to.split("/").slice(0, -1).join("/");
      [ns, nd] = ensureKeepIfEmpty(ns, nd, srcParent); [ns, nd] = pruneKeepIfNonEmpty(ns, nd, dstParent);
      setSaved(ns); setDrafts(nd); setTabs((t) => t.map((x) => x.startsWith(prefix) ? mapKey(x) : x));
      if (active.startsWith(prefix)) setActive(mapKey(active));
      if (useRemote && jwt) { remoteStore.movePath(activePid, from, to, "dir", { jwt }).catch((e) => push(`Server move failed: ${e?.message || e}`, "error")); }
    };
    if (kind === "dir") moveDir(); else moveFile();
  };

  // Dynamic Inputs
  const codeForActive = useMemo(() => (active ? contentFor(active) : ""), [active, drafts, saved]);
  const liveSignature = useMemo(() => {
    if (!active || langFor(active) !== "python") return null;
    return normalizeSignature(extractMainSignatureFromCode(codeForActive || ""));
  }, [active, codeForActive]);

  const parsedInputsSchema = useMemo(() => {
    if (!liveSignature) return { type: "object", properties: {} };
    try {
      const args = parsePythonSignature(liveSignature);
      if (args.length) {
        const schema = inputsSchemaFromArgs(args) || { type: "object", properties: {} };
        for (const [k, prop] of Object.entries(schema.properties || {})) {
            if (k === "upload" || /file|upload|path/i.test(k) || prop?.["x-ui"] === "file") {
                schema.properties[k] = { ...(prop || {}), type: "string", format: "filepath" };
                delete schema.properties[k]["x-ui"];
            }
        }
        return schema;
      }
    } catch (e) { console.error("[SIG] error:", e); }
    return { type: "object", properties: {} };
  }, [liveSignature]);

  const getPayloadRef = useRef(() => ({}));
  const schemaSubmitRef = useRef(null);

  const runOnBackend = useMemo(() => makeRunOnBackend({
      push, setRunBusy, setRunOut, rawBusRef, sseWatch, pickUserLog, depRef, logsBufRef, scheduleFlush,
      apiKey, jwt, active, isSingle, activeProject, runActivePathRef,
      langFor, contentFor, collectAllFiles, getPyprojectText, getPayloadRef,
      getProjectMeta, buildMainModeFlags,
      submitMainBundleSSE_fast: submitBundleSSE, submitMainModeSSE_fast: submitModeSSE, submitMainBundle,
      sseAbortRef, extractFunctionReturnFromText, toDisplayString, collapseDepsInLogs,
  }), [active, isSingle, activeProject?.id, apiKey, jwt, saved, drafts]);

  const safeRun = React.useCallback(() => {
    const actuallyRun = () => {
      const pidNow = String(activeProject?.id || "");
      if (!pidNow || pidNow !== String(hydratedPidRef.current)) { push("Loading... aborted.", "warning"); return; }
      runActivePathRef.current = active;
      runRefreshEmittedRef.current = false;
      Promise.resolve(runOnBackend()).finally(() => { triggerTokensRefresh(); });
    };
    if (schemaSubmitRef.current) {
        const res = schemaSubmitRef.current();
        if (res && typeof res.then === "function") res.then((ok) => { if (ok !== false) actuallyRun(); });
        else if (res !== false) actuallyRun();
    } else { actuallyRun(); }
  }, [active, activeProject?.id, runOnBackend, push]);

  const doPublish = React.useCallback(async (pubMeta) => {
    if (!activeProject?.id) { push("No active project.", "error"); return; }
    setPubBusy(true);
    try {
      const editorPid = String(activeProject.id);
      const projMeta = getProjectMeta(activeProject.id) || {};
      const flags = buildMainModeFlags({ inputs: {}, meta: projMeta });
      const epGuess = (runActivePathRef.current && /\.py$/i.test(runActivePathRef.current)) ? runActivePathRef.current : (active && /\.py$/i.test(active) ? active : "main.py");
      let body;
      if (isSingle) {
        body = { code: contentFor(active || "main.py"), entrypoint: epGuess, publish_mode: "explicit+sqsh", force_publish: true, only_main: true, main_args: [], main_kwargs: {}, pyver: flags.pyver, reqs: flags.reqs, publish_meta: pubMeta, editor_project_id: editorPid, editor_source: "editor" };
      } else {
        const files = Object.entries(collectAllFiles()).map(([path, content]) => ({ path, content }));
        body = { files, entrypoint: epGuess, pyproject: getPyprojectText(), publish_mode: "explicit+sqsh", force_publish: true, only_main: true, main_args: [], main_kwargs: {}, pyver: flags.pyver, reqs: flags.reqs, publish_meta: pubMeta, editor_project_id: editorPid, editor_source: "editor" };
      }
      const url = `/gateway/submit${editorPid ? `?editor_pid=${encodeURIComponent(editorPid)}` : ""}`;
      const res = await apiFetch(url, { method: "POST", apiKey, json: body });
      setPubOpen(false);
      try { const slug = res?.function?.slug || res?.published?.slug || res?.slug; if (slug) window.location.assign(`/f/${slug}`); } catch {}
    } catch (e) { push(e?.message || "Publish failed.", "error"); } finally { setPubBusy(false); triggerTokensRefresh(); }
  }, [active, isSingle, activeProject?.id, apiKey, push, contentFor, collectAllFiles, getPyprojectText]);

  const [newProjOpen, setNewProjOpen] = useState(false);
  const [newProjName, setNewProjName] = useState("New-Project");
  const [newProjKind, setNewProjKind] = useState("multi");
  const [pubOpen, setPubOpen] = useState(false);
  const [pubBusy, setPubBusy] = useState(false);
  
  // Run detail
  const [runSheetOpen, setRunSheetOpen] = useState(false);
  const [runSheetId, setRunSheetId] = useState(null);
  const [runSheetLoading, setRunSheetLoading] = useState(false);
  const [runSheetData, setRunSheetData] = useState(null);
  const [howtoHidden, setHowtoHidden] = useState(() => { try { return sessionStorage.getItem(HOWTO_HINT_KEY) === "1"; } catch { return false; } });

  const loadRunDetail = React.useCallback(async (id) => {
    if (!id || !jwt) return; setRunSheetLoading(true);
    try {
        let res = await apiFetch(`/me/runs/${encodeURIComponent(id)}`, { method: "GET", jwt });
        const data = res?.item || res?.run || res;
        setRunSheetData(data ? normalizeTokenFields(data) : null);
    } catch { setRunSheetData(null); } finally { setRunSheetLoading(false); }
  }, [jwt]);
  const openRunDetail = React.useCallback((id) => { setRunSheetId(id); setRunSheetOpen(true); loadRunDetail(id); }, [loadRunDetail]);
  React.useEffect(() => {
    const onRefresh = () => { if (runSheetOpen && runSheetId) loadRunDetail(runSheetId); };
    window.addEventListener("functory:runs:refresh", onRefresh);
    return () => window.removeEventListener("functory:runs:refresh", onRefresh);
  }, [runSheetOpen, runSheetId, loadRunDetail]);

  const createProjectUI = async () => {
    try {
      if (useRemote) {
        const p = await remoteStore.createProject({ name: newProjName, kind: newProjKind }, { jwt });
        const list = await remoteStore.listProjects({ jwt });
        const normalized = list.map(p => ({ ...p, id: String(p.id) }));
        setProjectsState(normalized); setActivePid(String(p.id));
      } else {
        const p = lsStore.createProject({ name: newProjName, kind: newProjKind });
        setProjectsState(lsStore.listProjects()); setActivePid(String(p.id));
      }
      setNewProjOpen(false); push("Project created.", "success");
    } catch (e) { push(e?.message || "Create failed", "error"); }
  };
  const deleteProjectUI = async () => {
    if (!activeProject) return;
    if (!confirm(`Delete project “${activeProject.name}”? This removes all its local files.`)) return;
    try {
      if (useRemote) {
        await remoteStore.deleteProject(activeProject.id, { jwt });
        const all = await remoteStore.listProjects({ jwt });
        const normalized = all.map(p => ({ ...p, id: String(p.id) }));
        setProjectsState(normalized);
        const nextId = normalized[0]?.id ? String(normalized[0].id) : "";
        setActivePid(nextId);
      } else {
        lsStore.deleteProject(activeProject.id);
        const all = lsStore.listProjects();
        setProjectsState(all);
        setActivePid(all[0]?.id || "");
      }
      push("Project deleted.", "success");
    } catch (e) { push(e?.message || "Delete failed", "error"); }
  };

  // DnD
  const dropRef = useRef(null);
  const setDropTarget = (el) => { dropRef.current = el; };
  useEffect(() => {
    if (isSingle) return; const el = dropRef.current; if (!el) return;
    const onDragOver = (e) => { e.preventDefault(); };
    const onDrop = async (e) => {
        e.preventDefault(); if (!activeProject) return;
        const arr = await readDroppedEntries(e.dataTransfer);
        if (!arr?.length) return;
        const nd = { ...drafts }; let added = 0;
        for (const f of arr) { const p = f.path.replace(/^\.?\//, ""); nd[p] = f.content; added++; }
        setDrafts(nd); push(`Imported ${added} file(s)`, "success");
    };
    el.addEventListener("dragover", onDragOver); el.addEventListener("drop", onDrop);
    return () => { el.removeEventListener("dragover", onDragOver); el.removeEventListener("drop", onDrop); };
  }, [activeProject, drafts, isSingle, isFull, push]);

  const allPaths = useMemo(() => {
    const s = new Set([...Object.keys(saved), ...Object.keys(drafts)]);
    let arr = [...s]; if (isSingle) arr = arr.filter((p) => !isPyprojectPath(p));
    return arr.sort();
  }, [saved, drafts, isSingle]);

  // === (RESTAURÉ) Helpers Pyproject / Hardware ===
  const upsertPyprojectFile = React.useCallback(
    (projectId) => {
      if (!projectId) return;
      const meta = getProjectMeta(projectId) || {};
      const toml = buildPyprojectFromMeta(meta);
      const path = "pyproject.toml";
      setSaved((prev) => ({ ...prev, [path]: { content: toml, lang: "text", updatedAt: nowIso() } }));
      if (useRemote && jwt) { remoteStore.writeFile(projectId, path, toml, { jwt }).catch((e) => push(`Server save failed: ${e?.message || e}`, "error")); }
    },
    [useRemote, jwt, push]
  );

  const handleHardwareChange = React.useCallback(
    (hardware) => {
      if (!activeProject?.id || !hardware) return;
      const pid = String(activeProject.id);
      const payload = { hardware, computeTierKey: hardware.key || null, computeTierId: hardware.id || null, compute_tier_key: hardware.key || null, compute_tier_id: hardware.id || null };
      setProjectMeta(pid, payload);
      upsertPyprojectFile(pid);
      setReqReloadKey((k) => k + 1);
    },
    [activeProject?.id, upsertPyprojectFile, setReqReloadKey]
  );


  /* ------------------------------------------------------------------------ */
  /* DESIGN RENDER (NOUVEAU DESIGN ÉPIQUE)                                    */
  /* ------------------------------------------------------------------------ */

  const renderEditorSurface = (isOverlay = false) => {
    const showEditor = isOverlay || !isFull;
    return (
      <div className={cls(
          "w-full h-full",
          isOverlay && "fixed inset-0 z-50 bg-slate-50 overflow-auto p-4"
      )}>
        <GridPattern />
        
        {/* Grille principale - Espacement aéré */}
        <div className="grid grid-cols-12 gap-6 h-full">
          
          {/* Colonne Gauche (Sidebar) */}
          {(!isOverlay) && (
             <motion.aside 
               initial={{ opacity: 0, x: -20 }}
               animate={{ opacity: 1, x: 0 }}
               transition={{ duration: 0.4 }}
               className="col-span-12 lg:col-span-3 flex flex-col gap-6"
               ref={setDropTarget}
             >
               {isSingle && reqOpen ? (
                 <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col h-[calc(100vh-140px)]">
                    <RequirementsPanel
                      projectId={activeProject?.id} isSingle
                      onCloseSingle={() => {
                        if (!activeProject?.id) return;
                        setProjectMeta(activeProject.id, { reqPanelOpen: false });
                        setReqOpen(false);
                      }}
                      reloadKey={reqReloadKey}
                      onUpsertFile={(path, content) => {
                          setSaved((prev) => ({ ...prev, [path]: { content, lang: langFor(path), updatedAt: nowIso() } }));
                          if(useRemote && jwt) remoteStore.writeFile(activePid, path, content, {jwt}).catch(e=>console.error(e));
                      }}
                    />
                    <div className="p-4 border-t border-slate-100 bg-slate-50/50">
                        <HardwareSelector projectId={activeProject?.id} compact onChange={handleHardwareChange} /> 
                    </div>
                 </div>
               ) : (
                  <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col min-h-[500px] lg:h-[calc(100vh-140px)] relative">
                    {/* Header Sidebar */}
                    <div className="px-5 py-4 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between">
                       <span className="font-semibold text-slate-700 flex items-center gap-2">
                          <FolderPlus size={16} /> Explorer
                       </span>
                       <div className="flex gap-1">
                          <button onClick={()=>createFileAt(prompt("File name:"))} className="p-1.5 rounded-md hover:bg-white hover:shadow-sm text-slate-500 transition-all" title="New file"><FilePlus size={16}/></button>
                          <button onClick={()=>createFolderAt(prompt("Folder name:"))} className="p-1.5 rounded-md hover:bg-white hover:shadow-sm text-slate-500 transition-all" title="New folder"><FolderPlus size={16}/></button>
                       </div>
                    </div>
                    <div className="flex-1 overflow-auto p-2">
                        <FileTree
                           files={allPaths} active={active}
                           onOpen={openFile} onMove={movePath}
                           onRename={handleTreeRename} onDelete={handleTreeDelete}
                           onCreateFile={createFileAt} onCreateFolder={createFolderAt}
                        />
                    </div>
                    {activeProject?.id && !isSingle && (
                       <div className="p-3 border-t border-slate-100 bg-slate-50/30 flex flex-col gap-2">
                          <RequirementsPanel projectId={activeProject.id} reloadKey={reqReloadKey} onUpsertFile={()=>{}} />
                          <HardwareSelector projectId={activeProject.id} onChange={handleHardwareChange} />
                       </div>
                    )}
                  </div>
               )}
             </motion.aside>
          )}

          {/* Zone Principale */}
          <motion.section 
             className={cls(
               "col-span-12 flex flex-col gap-6",
               (!isSingle || (isSingle && reqOpen)) ? "lg:col-span-9" : "lg:col-span-12"
             )}
             initial={{ opacity: 0, y: 20 }}
             animate={{ opacity: 1, y: 0 }}
             transition={{ duration: 0.5, delay: 0.1 }}
          >
             {/* Onglets et Toolbar */}
             <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-1.5 flex items-center justify-between sticky top-0 z-30 backdrop-blur-sm bg-white/90 supports-[backdrop-filter]:bg-white/80">
                <div className="flex-1 overflow-hidden mr-4">
                   <TabsBar 
                      tabs={tabs} active={active} isDirty={isDirty} 
                      setActive={setActive} closeTab={closeTab} 
                      showClose={!isSingle} 
                   />
                </div>

                <div className="flex items-center gap-2 pr-2">
                    {/* Requirements Toggle (Single) */}
                    {isSingle && !reqOpen && (
                       <button onClick={toggleRequirements} className="flex items-center gap-2 px-3 py-1.5 text-xs font-medium text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors">
                          <Layout size={14} /> Req & Hardware
                       </button>
                    )}

                    {/* Actions Contextuelles */}
                    <div className="h-6 w-px bg-slate-200 mx-2 hidden md:block"></div>
                    
                    {active && !isSingle && (
                       <div className="flex items-center gap-1">
                          <button onClick={()=>renamePath(active, prompt("New name:", active))} className="p-2 text-slate-500 hover:text-black hover:bg-slate-100 rounded-lg transition-all" title="Rename"><Edit2 size={16}/></button>
                          <button onClick={()=>deletePath(active)} className="p-2 text-slate-500 hover:text-red-600 hover:bg-red-50 rounded-lg transition-all" title="Delete"><Trash2 size={16}/></button>
                       </div>
                    )}

                    {active && isDirty(active) && (
                       <div className="flex items-center gap-2 bg-amber-50 px-2 py-1 rounded-lg border border-amber-100 animate-in fade-in slide-in-from-right-4 duration-300">
                          <button onClick={()=>revertFile(active)} className="p-1.5 text-amber-700 hover:bg-amber-100 rounded-md" title="Revert"><RotateCcw size={14}/></button>
                          <button onClick={()=>saveFile(active)} className="flex items-center gap-1 px-3 py-1.5 bg-amber-500 hover:bg-amber-600 text-white text-xs font-bold rounded-md shadow-sm transition-all"><Save size={14}/> Save</button>
                       </div>
                    )}

                    <div className="h-6 w-px bg-slate-200 mx-2 hidden md:block"></div>
                    
                    {active && langFor(active)==="python" && !isDirty(active) && (
                       <button onClick={()=>setPubOpen(true)} disabled={runBusy||pubBusy} className="hidden md:flex items-center gap-2 px-4 py-2 text-sm font-semibold text-slate-700 hover:text-black hover:bg-slate-100 rounded-lg transition-all">
                          <UploadCloud size={16} /> Publish
                       </button>
                    )}
                    
                    <button 
                       onClick={safeRun} 
                       disabled={!active || langFor(active)!=="python" || runBusy}
                       className={cls(
                         "flex items-center gap-2 px-5 py-2 rounded-xl text-sm font-bold shadow-md transform active:scale-95 transition-all duration-200",
                         runBusy 
                           ? "bg-slate-100 text-slate-400 cursor-not-allowed" 
                           : "bg-black text-white hover:bg-slate-800 hover:shadow-lg hover:-translate-y-0.5"
                       )}
                    >
                       {runBusy ? <Spinner size={16} /> : <Play size={16} fill="currentColor" />}
                       {runBusy ? "Running..." : "Run"}
                    </button>
                    
                    <button onClick={()=>setIsFull(!isFull)} className="ml-2 p-2 text-slate-400 hover:text-black transition-colors" title="Fullscreen">
                       {isFull ? <Minimize2 size={18}/> : <Maximize2 size={18}/>}
                    </button>
                </div>
             </div>

             {/* Inputs Dynamiques */}
             <AnimatePresence>
               {active && langFor(active) === "python" && liveSignature && (
                 <motion.div 
                    initial={{ height: 0, opacity: 0 }} 
                    animate={{ height: "auto", opacity: 1 }} 
                    exit={{ height: 0, opacity: 0 }}
                    className="bg-white rounded-xl border border-slate-200 shadow-sm p-4 overflow-hidden"
                 >
                    <div className="flex items-center justify-between mb-4">
                       <span className="text-xs font-bold text-slate-400 uppercase tracking-widest flex items-center gap-2">
                          <Terminal size={14}/> Function Inputs
                       </span>
                       <code className="text-xs font-mono bg-slate-100 px-2 py-1 rounded text-slate-600">{liveSignature}</code>
                    </div>
                    <SchemaRunner 
                       schema={parsedInputsSchema} 
                       uploadFile={uploadLocalFile}
                       renderControls={({ getPayload, submit }) => {
                          getPayloadRef.current = getPayload; schemaSubmitRef.current = submit;
                          return null;
                       }} 
                    />
                 </motion.div>
               )}
             </AnimatePresence>

             {/* Editeur de Code (Firefox Opti: translate-z-0 pour nouveau calque) */}
             <div className="relative group bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden transform translate-z-0">
                {active ? (
                   showEditor ? (
                      <div className="h-[60vh] md:h-[65vh]">
                         <CodeEditor 
                            value={contentFor(active)} 
                            language={langFor(active)} 
                            onChange={onChangeCode} 
                            onSave={()=>isDirty(active)?saveFile(active):push("No changes","info")}
                            height="100%"
                         />
                      </div>
                   ) : <div className="h-[50vh]"/>
                ) : (
                   <div className="h-[50vh] flex flex-col items-center justify-center text-slate-400 gap-4">
                      <div className="w-16 h-16 bg-slate-50 rounded-full flex items-center justify-center">
                         <MoreHorizontal size={32} />
                      </div>
                      <p>Select a file to start editing</p>
                   </div>
                )}
             </div>

             {/* Run Output */}
             <div className="flex flex-col gap-4 pb-20">
                {runOut && (
                  <motion.div initial={{opacity:0, y:20}} animate={{opacity:1, y:0}} className="rounded-2xl overflow-hidden shadow-lg border border-slate-200 bg-white">
                      <div className="bg-slate-50 px-4 py-2 border-b border-slate-200 flex justify-between items-center">
                         <span className="text-xs font-bold uppercase tracking-wider text-slate-500">Output</span>
                         <div className="flex gap-2">
                            <IfAdmin>
                               <button onClick={()=>setRawOpen(!rawOpen)} className="text-xs text-slate-400 hover:text-black">Raw Logs</button>
                            </IfAdmin>
                         </div>
                      </div>
                      <RunOutput out={runOut} />
                  </motion.div>
                )}

                {/* Logs Panes & History */}
                <RawLogsPane open={rawOpen} busRef={rawBusRef} />
                
                {activeProject?.id && (
                  <RecentRunsCard 
                     editorProjectId={String(activeProject.id)} 
                     onOpenDetail={openRunDetail}
                  />
                )}
             </div>
          </motion.section>
        </div>
      </div>
    );
  };

  /* ------------------------------------------------------------------------ */
  /* PAGE WRAPPER                               */
  /* ------------------------------------------------------------------------ */
  return (
    <>
      <Page title="Editor" className="bg-slate-50/50">
        <div className="max-w-[1800px] mx-auto p-4 md:p-6 lg:p-8 min-h-screen">
            
            {/* Header intégré dans la page pour plus de contrôle */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8">
               <div className="flex items-center gap-4">
                  <div className="p-3 bg-black text-white rounded-xl shadow-lg shadow-black/20">
                     {activeProject?.kind === "single" ? <Terminal size={24} /> : <Rocket size={24} />}
                  </div>
                  <div>
                     <div className="flex items-center gap-2">
                        <select 
                           value={activePid || ""} 
                           onChange={(e) => setActivePid(String(e.target.value))}
                           className="bg-transparent text-2xl font-bold text-slate-900 border-none outline-none focus:ring-0 cursor-pointer p-0 m-0 w-auto hover:text-black/70 transition-colors appearance-none"
                        >
                           {projects.map(p => (
                             <option key={p.id} value={p.id}>{p.name}</option>
                           ))}
                        </select>
                        <ChevronRight size={20} className="text-slate-300"/>
                     </div>
                     <div className="text-sm text-slate-500 font-medium flex gap-2 items-center">
                        {activeProject?.kind === "single" ? "Single Function" : "Multi-file Project"}
                        <span className="w-1 h-1 rounded-full bg-slate-300"></span>
                        <span className={canPersist ? "text-emerald-500" : "text-amber-500"}>
                           {canPersist ? "Synced" : "Loading..."}
                        </span>
                     </div>
                  </div>
               </div>

               <div className="flex items-center gap-3">
                  <button onClick={() => setNewProjOpen(true)} className="btn-ghost text-slate-500 hover:text-black hover:bg-white text-sm font-semibold px-4 py-2 rounded-lg transition-all">
                     + New Project
                  </button>
                  {activeProject && (
                    <div className="flex items-center gap-2 bg-white rounded-lg p-1 border border-slate-200 shadow-sm">
                       <button onClick={async () => {
                          const nn = prompt("Rename:", activeProject.name);
                          if(nn) {
                             if(useRemote) { await remoteStore.renameProject(activeProject.id, nn, {jwt}); setProjectsState(await remoteStore.listProjects({jwt})); }
                             else { lsStore.renameProject(activeProject.id, nn); setProjectsState(lsStore.listProjects()); }
                          }
                       }} className="p-2 text-slate-400 hover:text-black rounded-md hover:bg-slate-50 transition-colors" title="Rename Project">
                          <Edit2 size={16}/>
                       </button>
                       <div className="w-px h-4 bg-slate-100"></div>
                       <button onClick={deleteProjectUI} className="p-2 text-slate-400 hover:text-red-600 rounded-md hover:bg-red-50 transition-colors" title="Delete Project">
                          <Trash2 size={16}/>
                       </button>
                    </div>
                  )}
               </div>
            </div>

            {/* Contenu Principal */}
            <div className="relative min-h-[600px]">
               {(projectsLoading || stateLoading) && (
                  <div className="absolute inset-0 z-40 bg-white/60 backdrop-blur-sm flex items-center justify-center rounded-3xl border border-white/50">
                     <EditorLoader label={projectsLoading ? "Loading projects..." : "Hydrating workspace..."} />
                  </div>
               )}
               {renderEditorSurface(false)}
            </div>

            {/* Overlay Fullscreen */}
            <AnimatePresence>
               {isFull && (
                 <motion.div 
                    initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                    className="fixed inset-0 z-50 bg-white"
                 >
                    {renderEditorSurface(true)}
                 </motion.div>
               )}
            </AnimatePresence>
        </div>
      </Page>

      {/* Modales */}
      {newProjOpen && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
           <div className="absolute inset-0 bg-black/20 backdrop-blur-sm" onClick={()=>setNewProjOpen(false)}/>
           <motion.div initial={{scale:0.95, opacity:0}} animate={{scale:1, opacity:1}} className="relative bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-sm overflow-hidden">
              <div className="p-6">
                 <h3 className="text-lg font-bold text-slate-900 mb-4">Create New Project</h3>
                 <div className="space-y-4">
                    <div>
                       <label className="text-xs font-bold text-slate-500 uppercase mb-1 block">Name</label>
                       <input autoFocus value={newProjName} onChange={e=>setNewProjName(e.target.value)} onKeyDown={e=>{if(e.key==="Enter") createProjectUI();}} className="w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-black focus:outline-none transition-all"/>
                    </div>
                    <div>
                       <label className="text-xs font-bold text-slate-500 uppercase mb-1 block">Type</label>
                       <div className="grid grid-cols-2 gap-2">
                          <button onClick={()=>setNewProjKind("multi")} className={cls("p-3 rounded-lg border text-sm font-medium transition-all", newProjKind==="multi"?"border-black bg-black text-white":"border-slate-200 text-slate-600 hover:bg-slate-50")}>Multi-file</button>
                          <button onClick={()=>setNewProjKind("single")} className={cls("p-3 rounded-lg border text-sm font-medium transition-all", newProjKind==="single"?"border-black bg-black text-white":"border-slate-200 text-slate-600 hover:bg-slate-50")}>Single File</button>
                       </div>
                    </div>
                 </div>
                 <div className="mt-8 flex justify-end gap-3">
                    <button onClick={()=>setNewProjOpen(false)} className="px-4 py-2 text-sm font-medium text-slate-500 hover:text-black transition-colors">Cancel</button>
                    <button onClick={createProjectUI} className="px-6 py-2 bg-black text-white rounded-full text-sm font-bold hover:bg-slate-800 shadow-lg transition-all">Create Project</button>
                 </div>
              </div>
           </motion.div>
        </div>
      )}

      {pubOpen && (
        <PublishModal
          open onClose={() => !pubBusy && setPubOpen(false)}
          repoId={String(activeProject?.id || "")}
          entrypoint={pubEntrypoint}
          initial={{ name: (activeProject?.name || "My-Function"), description: pubDesc || "", tagsCsv: "", marginPerSec: 0, fixedFee: 0 }}
        />
      )}

      <RunDetailSheet
        open={runSheetOpen} onClose={() => setRunSheetOpen(false)}
        runId={runSheetId} data={runSheetData} loading={runSheetLoading}
      />
    </>
  );
}

// === (RESTAURÉ) Helpers Reconcile/Import Meta ===
function reconcileFsIntoState({ snapFiles = {}, currentSaved = {} }) {
  const nextSaved = {};
  for (const [p, meta] of Object.entries(snapFiles)) {
    if (typeof meta?.content === "string") {
      nextSaved[p] = { content: meta.content, lang: langFor(p), updatedAt: meta.mtime || nowIso() };
    } else if (currentSaved[p]) { nextSaved[p] = currentSaved[p]; }
  }
  return nextSaved;
}

function importMetaFromPyproject(tomlText = "") {
  try {
    const txt = String(tomlText || "");
    let python = null;
    const pyMatch = txt.match(/^\s*requires-python\s*=\s*"(.*?)"\s*$/m);
    if (pyMatch) {
      const m2 = (pyMatch[1] || "").match(/(\d+\.\d+\.\d+)/);
      python = m2 ? m2[1] : (pyMatch[1] || "").trim();
    }
    const deps = [];
    const depBlock = txt.match(/^\s*dependencies\s*=\s*\[(.*?)\]\s*$/ms);
    if (depBlock) {
      let inner = depBlock[1] || "";
      inner = inner.replace(/#[^\n]*$/gm, "");
      const items = inner.match(/"([^"]+)"/g) || [];
      for (const it of items) {
        const raw = it.replace(/^"/, "").replace(/"$/, "").trim();
        if (!raw) continue;
        const m = raw.match(/^([A-Za-z0-9._\-]+)(==(.+))?$/);
        if (m) { deps.push({ name: m[1], version: m[3] || "" }); } 
        else { deps.push({ name: raw, version: "" }); }
      }
    }
    let hardware = null;
    const toolBlock = txt.match(/\[tool\.functory\]([\s\S]*?)(?=\n\[[^\]]+\]|\s*$)/m);
    if (toolBlock) {
      const body = toolBlock[1] || "";
      const grabStr = (key) => { const m = body.match(new RegExp(`^\\s*${key}\\s*=\\s*"(.*?)"\\s*$`, "m")); return m ? m[1].trim() : null; };
      const grabNum = (key) => { const m = body.match(new RegExp(`^\\s*${key}\\s*=\\s*([0-9.]+)\\s*$`, "m")); return m ? Number(m[1]) : null; };
      const key = grabStr("compute_tier_key");
      const cpu = grabNum("cpu");
      const memoryMb = grabNum("memory_mb");
      const gpuType = grabStr("gpu_type");
      const gpuMemGb = grabNum("gpu_memory_gb");
      if (key || cpu != null || memoryMb != null || gpuType || gpuMemGb != null) {
        hardware = { key, cpu, memoryMb, gpuType, gpuMemGb };
      }
    }
    return { python, requirements: deps, hardware };
  } catch { return null; }
}

function applyMetaFromPyprojectIfPresent(projectId, savedDict = {}, { clearReqUI = true, hardOverride = true } = {}) {
  try {
    const pyproj = savedDict["pyproject.toml"]?.content ?? "";
    if (!pyproj) return false;
    const imported = importMetaFromPyproject(pyproj);
    if (!imported) return false;
    const current = getProjectMeta(projectId) || {};
    const reqs = hardOverride ? (imported.requirements || []) : (imported.requirements ?? current.requirements ?? []);
    const next = {
      ...current,
      python: hardOverride ? (imported.python || "") : (imported.python ?? current.python ?? ""),
      requirements: reqs,
      hardware: hardOverride ? (imported.hardware || null) : (imported.hardware ?? current.hardware ?? null),
    };
    // Reconstruire reqUI avec les dépendances importées pré-validées
    if (clearReqUI) {
      const pkgsHints = {};
      const pkgsValid = {};
      for (let i = 0; i < reqs.length; i++) {
        const r = reqs[i] || {};
        const hasName = Boolean((r.name || "").trim());
        const hasVersion = Boolean((r.version || "").trim());
        pkgsHints[i] = { name: null, version: null };
        pkgsValid[i] = { name: hasName && hasVersion, version: hasName && hasVersion };
      }
      next.reqUI = {
        hints: { python: null, pkgs: pkgsHints },
        valid: { python: Boolean((next.python || "").trim()), pkgs: pkgsValid },
      };
    }
    const before = JSON.stringify({ python: current.python ?? "", requirements: current.requirements ?? [], hardware: current.hardware ?? null });
    const after = JSON.stringify({ python: next.python ?? "", requirements: next.requirements ?? [], hardware: next.hardware ?? null });
    const changed = before !== after;
    setProjectMeta(projectId, next);
    return changed;
  } catch { return false; }
}