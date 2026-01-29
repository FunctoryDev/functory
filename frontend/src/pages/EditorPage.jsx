// src/pages/EditorPage.jsx
import React, { useEffect, useMemo, useRef, useState, useCallback } from "react";
import { useParams, useNavigate, useLocation } from "react-router-dom";
import { Page, useAuth, inputsSchemaFromArgs, parsePythonSignature, apiFetch } from "../App";
import { useLocalNotification } from "@/components/EditorNotification";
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
import { extractFieldsFromCode, mergeFieldsConfig } from "./editor/schema/sigParser";

import RequirementsPanel from "./editor/RequirementsPanel"
import HardwareSelector from "./editor/HardwareSelector"
import ClaudeAssistantPanel from "./editor/ClaudeAssistantPanel"
import { getProjectMeta, setProjectMeta, listProjects, getActiveProjectId } from "./editor/projects/projectStore";

// Model Caching feature
import {
  useModelCaching,
  ModelCachingCallout,
  ModelCachingModal,
  ModelCachingPanel,
} from "./editor/modelCaching";

import { IfAdmin, IfNotAdmin } from "@/App";
import { useIsAdmin } from "@/app-ctx";
import { useSettings, usePriceDisplay } from "@/settings";

import PublishModal from "./editor/PublishModal";

import {
  postSSE,
  pickUserLog,
  collapseDepsInLogs,
  extractFunctionReturnFromText,
} from "./editor/runUtils";


// ⛔️ SUPPRIMÉ: import SchemaRunner local et sigParser locaux
// import SchemaRunner from "./editor/SchemaRunner";
// import {
//   extractMainSignatureFromCode,
//   normalizeSignature,
//   parsePythonSignature,
//   inputsSchemaFromArgs,
// } from "./editor/schema/sigParser";

import { readDroppedEntries } from "./editor/dndEntries";
import * as lsStore from "./editor/projects/projectStore";
import * as remoteStore from "./editor/projects/remoteStore";

import RawLogsPane from "./editor/RawLogsPane";
import RunDetailSheet from "@/components/RunDetailSheet.jsx";

import RecentRunsCard from "@/components/RecentRunsCard.jsx";
import WelcomeProjectMenu from "@/components/WelcomeProjectMenu.jsx";
import GitHubImportModal from "@/components/GitHubImportModal.jsx";

import { API_BASE, backendURL } from "@/lib/config";
import { motion, AnimatePresence } from "framer-motion";

// --- tiny spinner + page loader (local à EditorPage)
import LogoImg from "@/assets/logo.png";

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
    <div className="fixed inset-0 z-50 bg-black flex flex-col items-center justify-center">
      {/* Logo qui tourne */}
      <div className="relative">
        <img
          src={LogoImg}
          alt="Functory"
          className="w-16 h-16 object-contain animate-spin"
          style={{ animationDuration: "2s" }}
        />
      </div>
      {/* Label */}
      <span className="mt-6 text-white/70 text-sm tracking-wide">{label}</span>
    </div>
  );
}

// --- Tokens: trigger a global refresh (Header listens to this event)
// Anti-double déclenchement: on throttle pendant 400ms.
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

// -------- Helpers tokens (microtokens -> tokens affichés) --------
// Le backend renvoie maintenant des microtokens (1 token = 1000 microtokens).
// On normalise pour l'UI en divisant tous les champs numériques dont le nom
// contient "token" par 1000.
function normalizeTokenFields(root) {
  if (!root || typeof root !== "object") return root;

  let clone;
  try {
    // on évite de muter l'objet original
    clone = JSON.parse(JSON.stringify(root));
  } catch {
    return root;
  }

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

/* ===== Helpers locaux pour extraire la signature de `def main(...)` du code =====
   On garde un extracteur minimal ici, puis on délègue le parsing de cette
   signature à `parsePythonSignature` venant de App. */
function extractMainSignatureFromCode(code = "") {
  const lines = String(code).split(/\r?\n/);
  let i = lines.findIndex((l) => /^\s*(?:async\s+)?def\s+main\s*\(/.test(l));
  if (i === -1) return null;

  // Concaténer jusqu’au ':' final de la signature (gère les signatures multi-lignes)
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
  // Normalisation légère / non-destructive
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
  try {
    return JSON.stringify(val, null, 2);
  } catch {
    return String(val);
  }
}



// --- Sélecteur de transport (par défaut fetch ; overridable via localStorage)

function dispatchRunsRefresh(detail) {
  const evt = new CustomEvent("functory:runs:refresh", {
    detail: { ...detail, ts: Date.now() },
    bubbles: true,
    composed: true,
  });
  try { window.dispatchEvent(evt); } catch {}
  try { document.dispatchEvent(evt); } catch {}
}
function burstRunsRefresh(editorPid, delays = [0,120,350,800,1800,3000]) {
  const d = { editor_project_id: editorPid || null };
  delays.forEach(ms => setTimeout(() => dispatchRunsRefresh(d), ms));
}

// ---- Wrappers qui construisent le body attendu par /gateway/submit
async function submitMainModeSSE_fast(payload, { apiKey, signal }, handlers) {
  const {
    code, entrypoint, inputs,
    pyver, reqs, publish_mode, force_publish,
    
  } = payload || {};

  // ⬅️ récup & normalisation de l’ID projet éditeur
  const editorPid =
    (payload && (payload.editor_project_id || payload.editorProjectId)) ? String(payload.editor_project_id || payload.editorProjectId) : "";
  

  const body = {
    code,
    entrypoint: entrypoint || "main.py",
    publish_mode: publish_mode ?? "explicit+sqsh",
    force_publish: !!force_publish,
    only_main: true,
    main_args: [],
    main_kwargs: inputs || {},
    pyver, reqs,
    ...(editorPid ? { editor_project_id: editorPid, editor_source: "editor" } : {}),
  };
  try {
    const path = `/gateway/submit?stream=true${editorPid ? `&editor_pid=${encodeURIComponent(editorPid)}` : ""}`;

    console.log("[SUBMIT/main-mode] editor project marker", {
      editorPid,
      sentInBody: body.editor_project_id || null,
      url: path,
      bodyPreview: {
        entrypoint: body.entrypoint,
        hasCode: typeof body.code === "string",
        pyver: body.pyver,
        reqs: body.reqs,
        only_main: body.only_main,
      },
    });
    return await postSSE(
      path,
      body,
      {
        apiKey,
        signal,
        onEvent: handlers?.onEvent,
        onFirstByte: handlers?.onFirstByte,
        onRawChunk: handlers?.onRawChunk,
      }
    );
  } finally {
    // Quoi qu'il arrive (succès / erreur / annulation), on rafraîchit la balance.
    triggerTokensRefresh();
  }
}

async function submitMainBundleSSE_fast(payload, { apiKey, signal }, handlers) {
  const {
    files, entrypoint, pyproject,
    publish_mode, force_publish,
    only_main = true, main_kwargs,
    pyver, reqs,
    executor,
  } = payload || {};
  // transforme { path: content } -> [{path, content}]
  const bundle = Object.entries(files || {}).map(([path, content]) => ({ path, content }));
  const editorPid =
    (payload && (payload.editor_project_id || payload.editorProjectId)) ? String(payload.editor_project_id || payload.editorProjectId) : "";
  
  const body = {
    files: bundle,
    entrypoint: entrypoint || "main.py",
    pyproject: typeof pyproject === "string" ? pyproject : undefined,
    publish_mode: publish_mode ?? "explicit+sqsh",
    force_publish: !!force_publish,
    only_main: !!only_main,
    main_args: [],
    main_kwargs: main_kwargs || {},
    pyver, reqs,
    ...(editorPid ? { editor_project_id: editorPid, editor_source: "editor" } : {}),
    ...(executor ? { executor } : {}),
  };
  try {
    const path = `/gateway/submit?stream=true${editorPid ? `&editor_pid=${encodeURIComponent(editorPid)}` : ""}`;

    console.log("[SUBMIT/bundle] editor project marker", {
      editorPid,
      sentInBody: body.editor_project_id || null,
      url: path,
      bodyPreview: {
        entrypoint: body.entrypoint,
        filesCount: Array.isArray(body.files) ? body.files.length : 0,
        hasPyproject: typeof body.pyproject === "string",
        pyver: body.pyver,
        reqs: body.reqs,
        only_main: body.only_main,
      },
    });
    
    return await postSSE(
      path,
      body,
      {
        apiKey,
        signal,
        onEvent: handlers?.onEvent,
        onFirstByte: handlers?.onFirstByte,
        onRawChunk: handlers?.onRawChunk,
      }
    );
  } finally {
    triggerTokensRefresh();
  }
}


// ------ Helpers pour dériver l'env à la manière des tests (pyver/reqs) ------
function derivePyverFromMeta(meta) {
  // meta.python peut être ">=3.12.0" ou "3.12.6". On préfère un X.Y.Z, sinon fallback.
  const raw = String(meta?.python || "").trim();
  if (raw) {
    const m = raw.match(/(\d+\.\d+\.\d+)/);
    if (m) return m[1];
  }
  // même défaut que dans les tests (modifiable au besoin)
  return "3.12.6";
}

function deriveReqsFromMeta(meta) {
  const arr = Array.isArray(meta?.requirements) ? meta.requirements : [];
  // Les tests passent une string espace-séparée: "tsfresh tsflex"
  // On suit le même format, avec "name==ver" quand la version est fournie.
  const parts = [];
  for (const r of arr) {
    const name = String(r?.name || "").trim();
    const ver  = String(r?.version || "").trim();
    if (!name) continue;
    parts.push(ver ? `${name}==${ver}` : name);
  }
  return parts.join(" ").trim(); // ex: "tsfresh tsflex"
}

function deriveCliAptFromMeta(meta) {
  const arr = Array.isArray(meta?.cliDeps) ? meta.cliDeps : [];
  // Filtre les entrées vides et retourne une liste de packages apt
  return arr.filter(p => p && String(p).trim()).map(p => String(p).trim());
}

function buildMainModeFlags({ inputs, meta }) {
  return {
    // Aligné sur les scripts de test
    publish_mode: "explicit+sqsh",
    force_publish: false,
    only_main: true,
    main_args: [],
    main_kwargs: inputs || {},
    pyver: derivePyverFromMeta(meta || {}),
    reqs: deriveReqsFromMeta(meta || {}),
    cli_apt: deriveCliAptFromMeta(meta || {}),
  };
}

// Petit watchdog pour détecter un stream qui “respire” mal côté front/proxy
const useSseWatchdog = () => {
  const start = React.useCallback(() => {}, []);
  const tick  = React.useCallback(() => {}, []);
  const stop  = React.useCallback(() => {}, []);
  return { start, tick, stop };
};

export default function EditorPage() {
  // Use dedicated notification system instead of global toast
  const { notify: push, NotificationContainer } = useLocalNotification();
  const sseWatch = useSseWatchdog();
  const { jwt, apiKey, me } = useAuth() || {};
  const { settings } = useSettings() || {};
  const isBetaTester = !!settings?.["ui.is_beta_tester"];
  const { tokensText } = usePriceDisplay();
  // Coût fixe: 0.1 token/seconde pour beta
  const COST_TOKENS_PER_SEC = 0.1;
  const costPerSecDisplay = tokensText(COST_TOKENS_PER_SEC);
  const [rawOpen, setRawOpen] = useState(false);
  const rawBusRef = useRef({ append: () => {}, clear: () => {} });
  // Empêche les PUT /state tant qu'on n'a pas chargé 1x le state du projet courant
  const [canPersist, setCanPersist] = useState(false);

  const [projectsLoading, setProjectsLoading] = useState(true);
  const [stateLoading, setStateLoading] = useState(true);
  const [showWelcomeMenu, setShowWelcomeMenu] = useState(false);
  const [isCreatingFirstProject, setIsCreatingFirstProject] = useState(false);
  const [showGitHubImportModal, setShowGitHubImportModal] = useState(false);
  const useRemote = Boolean(jwt);
  const loadTokenRef = useRef(0);
  const hydratedPidRef = useRef("");
  // ⬇️ Nouveau: fige l’onglet actif au moment du clic sur Run (corrige le bug)
  const runActivePathRef = useRef("");

  const activePidRef = useRef("");

  // 🔔 Évite de réémettre plusieurs fois le refresh au tout début du run
  const runRefreshEmittedRef = useRef(false);

  const withSseDebugHandlers = React.useCallback((handlers = {}) => {
    const t0 = (typeof performance !== "undefined" ? performance.now() : Date.now());
    let lineSeq = 0;

    const nowMs = () => (typeof performance !== "undefined" ? performance.now() : Date.now());
    const dt = () => (nowMs() - t0).toFixed(0);

    return {
      ...handlers,

      // 🆕 À chaque event SSE important, on notifie le widget d'historique pour refresh
      onEvent: (evt) => {
        console.log("on est la 0")
        const stage = evt?.stage ?? "-";
        const type  = evt?.type  ?? "-";
        try { handlers.onEvent?.(evt); } catch {}
        sseWatch.tick();
        // 🆕 Dès le 1er octet, on notifie l'encart "Recent runs"
        if (!runRefreshEmittedRef.current) {
          try {
            window.dispatchEvent(
              new CustomEvent("functory:runs:refresh", {
                detail: { editor_project_id: activePidRef.current || null, ts: Date.now() },
              })
            );
          } catch {}
          runRefreshEmittedRef.current = true;
        }
        console.log("on est la 1")
        const isTerminal =
          type === "final" ||
          type === "result" ||
          stage === "done" ||
          stage === "post_clean" ||
          stage === "error" ||
          stage === "final"; // au cas où un backend l’emploie

        const isStatusLike =
          evt?.kind === "status" || type === "status"; // compat

        if (isTerminal || isStatusLike) {
          console.log("on est la 2")
          // 🔁 Refresh immédiat (avec horodatage pour éviter la coalescence)
          try {
            window.dispatchEvent(new CustomEvent("functory:runs:refresh", {
              detail: { editor_project_id: activePidRef.current || null, ts: Date.now() },
            }));
          } catch {}
          // 🕒 Postpose un dernier refresh légèrement plus tard (450 ms)
          if (isTerminal) {
            try {
              window.dispatchEvent(new CustomEvent("functory:runs:refresh", {
                detail: { editor_project_id: activePidRef.current || null, ts: Date.now() },
              }));
            } catch {}
          }
        }
      },

      onFirstByte: () => {
        console.log(`[SSE] +${dt()}ms first-byte`);
        try { handlers.onFirstByte?.(); } catch {}
        sseWatch.tick();
      },

      onRawChunk: (raw) => {
        const txt = String(raw || "").replace(/\r\n/g, "\n");
        for (const ln of txt.split("\n")) {
          if (!ln || ln[0] === ":") continue;         // heartbeats/commentaires
          if (ln.startsWith("data:")) {
            lineSeq += 1;
            const payload = ln.slice(5).trim();
            console.log(`[SSE][line ${lineSeq}]`, payload);
            // Essaie de parser pour détecter un "final" envoyé hors onEvent
            try {
              const obj = JSON.parse(payload);
              if (obj?.type === "final" || obj?.type === "result" || obj?.stage === "done") {
                // même traitement terminal que plus haut
                try {
                  window.dispatchEvent(new CustomEvent("functory:runs:refresh", {
                    detail: { editor_project_id: activePidRef.current || null, ts: Date.now() },
                  }));
                } catch {}
                setTimeout(() => {
                  try {
                    window.dispatchEvent(new CustomEvent("functory:runs:refresh", {
                      detail: { editor_project_id: activePidRef.current || null, ts: Date.now() },
                    }));
                  } catch {}
                }, 1000);
              }
            } catch {}
          }
        }
        try { handlers.onRawChunk?.(raw); } catch {}
        sseWatch.tick();
      },
    };
  }, [sseWatch]);

  // ⬇️ Wrappers: si aucun entrypoint fourni, on prend l’onglet figé au clic (si .py)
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

  // 🔎 Wrapper SSE local (EditorPage) qui log chaque ligne `data:` et chaque event
  
  // ---------- Projects ----------
  const [projects, setProjectsState] = useState([]);
  const { pid: routePid } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [activePid, setActivePid] = useState(() =>
    routePid ? String(routePid) : lsStore.getActiveProjectId()
  );

  useEffect(() => { activePidRef.current = String(activePid || ""); }, [activePid]);

  // === Upload multi-champs FilePath =========================================
  const uploadFile = useCallback(async ({ file, def, fieldKey, onProgress, controls }) => {
    const res = await submitMainFile({
      file,
      fieldKey,
      mimetype: file?.type || def?.properties?.mimetype?.enum?.[0] || def?.contentMediaType,
      signal: controls?.controller?.signal,
      onProgress,
    });
    if (typeof res === "string") return res;
    if (res?.remotePath) return res.remotePath;
    if (res?.bucket && res?.objectKey) return `${res.bucket}/${res.objectKey}`;
    throw new Error("Upload response missing remotePath");
  }, []);

  // ---------- Upload auto pour les champs FilePath ----------
  const uploadLocalFile = async ({ file, def, fieldKey, onProgress, controls }) => {

  // ✅ 1) Rien à faire si pas de fichier ou fichier vide
  if (!file || !Number.isFinite(file.size) || file.size <= 0) {
    if (onProgress) onProgress({ phase: "idle", loaded: 0, total: 0, percent: 0, speed: 0, eta: null });
    return ""; // <- string vide → l'UI reste sur "No file selected."
  }

  const totalSize = file.size;
  // -- Stats (vitesse/ETA) basées sur la reprise --
  const nowMs = () => performance.now();
  let statsStartAt = nowMs();     // (ré)initialisé à la reprise
  let resumeBaseLoaded = 0;       // octets déjà envoyés avant reprise
  let lastStatsAt = 0;            // throttle 1s
  let lastSpeed = 0;              // B/s
  let lastEta = null;             // s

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
      eta = null; // pas d'ETA en pause
    }
    const percent = totalSize ? (loaded / totalSize) * 100 : 0;
    onProgress({ phase, loaded, total: totalSize, percent, speed, eta });
  };

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const throwAbort = () => { throw new DOMException("Aborted", "AbortError"); };

  // === (NOUVEAU) Dédup/Reprise locale via localStorage ======================
  const resumeKey = (f) => `uploadSession:${encodeURIComponent(`${f.name}:${f.size}:${f.lastModified||0}`)}`;
  const loadResume = (f) => { try { return JSON.parse(localStorage.getItem(resumeKey(f)) || "null"); } catch { return null; } };
  const saveResume = (f, obj) => { try { localStorage.setItem(resumeKey(f), JSON.stringify(obj)); } catch {} };
  const clearResume = (f) => { try { localStorage.removeItem(resumeKey(f)); } catch {} };

  // 1bis) Si on a déjà un chemin distant confirmé → renvoie direct (pas de réupload)
  const prev = loadResume(file);
  if (prev?.completed && typeof prev.remotePath === "string" && prev.remotePath) {
    emit("complete", totalSize);
    return String(prev.remotePath);
  }

  // 2) Reprise éventuelle d'une session en cours
  let session_id, bucket, object_key;
  let parts = [];            // [{ETag, PartNumber}, ...] -> cumul avec les nouvelles parts
  let partNumber = 1;
  let baseLoaded = 0;        // nombre d’octets déjà transmis (pour la barre de progression)

  if (prev?.session_id && prev?.bucket && prev?.object_key) {
    try {
      const listed = await apiFetch(
        `/files/sessions/${encodeURIComponent(prev.session_id)}/parts`,
        { method: "GET", apiKey }
      );
      const got = Array.isArray(listed?.parts) ? listed.parts : [];
      if (got.length) {
        // suppose des parts contiguës 1..N (cas normal)
        parts = got.map(p => ({ ETag: p.ETag, PartNumber: p.PartNumber }))
                   .sort((a,b) => a.PartNumber - b.PartNumber);
        baseLoaded = got.reduce((acc, p) => acc + (p.Size || 0), 0);
        partNumber = Math.max(...got.map(p => p.PartNumber)) + 1;
        session_id = prev.session_id; bucket = prev.bucket; object_key = prev.object_key;
        resumeBaseLoaded = baseLoaded;
        statsStartAt = nowMs();
        lastStatsAt = 0; lastSpeed = 0; lastEta = null;
        emit("upload", baseLoaded);
        // si toutes les parts sont déjà là mais pas "complete" → compléter maintenant
        if (baseLoaded >= totalSize) {
          await apiFetch(
            `/files/sessions/${encodeURIComponent(session_id)}/complete`,
            { method: "POST", apiKey, json: { parts } }
          );
          const remotePathDone = `${bucket}/${object_key}`;
          saveResume(file, { ...prev, session_id, bucket, object_key, remotePath: remotePathDone, completed: true });
          push(`Uploaded ${file.name}`, "success");
          emit("complete", totalSize);
          return String(remotePathDone);
        }
      }
    } catch (_) {
      // session expirée/invalide -> on repartira sur une nouvelle session
      clearResume(file);
    }
  }

  // 2bis) Pas de session valide -> en créer une nouvelle
  if (!session_id) {
    const sess = await apiFetch(`/files/sessions`, {
      method: "POST",
      apiKey,
      json: {
        filename: file.name,
        content_type: file.type || "application/octet-stream",
        size_hint: file.size,
        asset_kind: "user_upload",
        target_bucket: "tmp",
      },
    });
    session_id = sess.session_id; bucket = sess.bucket; object_key = sess.object_key;
    saveResume(file, { session_id, bucket, object_key, completed: false });
  }

  emit("start", 0);

  // Helper XHR pour suivre la progression d’un PUT de *partie* S3
  const putPartWithProgress = (url, blob, baseLoaded) =>
    new Promise((resolve, reject) => {
      if (controls?.aborted) return reject(new DOMException("Aborted", "AbortError"));

      const xhr = new XMLHttpRequest();

      // exposer de quoi annuler via les contrôles UI
      if (controls) {
        controls.xhr = xhr;
        controls.controller = {
          abort: () => { try { xhr.abort(); } catch {} },
        };
      }

      xhr.open("PUT", url, true);

      xhr.upload.onprogress = (e) => {
        const overallLoaded = Math.min(baseLoaded + (e.loaded || 0), totalSize);
        emit(controls?.paused ? "paused" : "upload", overallLoaded);
      };

      xhr.onload = () => {
        if (controls) controls.xhr = null;
        if (![200, 201, 204].includes(xhr.status)) {
          return reject(new Error(`PUT failed: ${xhr.status} ${xhr.responseText || ""}`));
        }
        const etag = (xhr.getResponseHeader("ETag") || "").replace(/"/g, "");
        if (!etag) return reject(new Error("Missing ETag on part"));
        resolve(etag);
      };

      xhr.onerror = () => {
        if (controls) controls.xhr = null;
        reject(new Error("Network error during PUT"));
      };

      xhr.onabort = () => {
        if (controls) controls.xhr = null;
        reject(new DOMException("Aborted", "AbortError"));
      };

      try { xhr.send(blob); } catch (err) { reject(err); }
    });

  // 3) Upload multipart CONCURRENT (>= 5 MiB) — auto-tuning partSize & concurrency
// ⚠️ S3 impose min 5 MiB par part (sauf la dernière)
const MiB = 1024 * 1024;
const MIN_PART = 5 * MiB;
const MAX_PARTS = 2000; // confort (bien < 10k S3) pour limiter l’overhead

// —— Concurrency (surchargée possible via def["x-concurrency"]) ——
const hw = (navigator.hardwareConcurrency | 0) || 4;
const conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
const eff = (conn && conn.effectiveType) || "";
const saveData = !!(conn && conn.saveData);
const fastNet = /(^|[^a-z])4g($|[^a-z])/.test(eff) || (conn?.downlink || 0) >= 10;

let CONCURRENCY = def?.["x-concurrency"];
if (!Number.isFinite(CONCURRENCY)) {
  CONCURRENCY = Math.max(2, Math.min(6, Math.floor(hw / 2) || 4));
  if (saveData) {
    CONCURRENCY = Math.max(2, Math.min(CONCURRENCY, 3)); // data saver → moins de connexions
  } else if (!fastNet) {
    CONCURRENCY = Math.max(2, Math.min(CONCURRENCY, 4)); // réseau lent → évite le sur-parallélisme
  }
}

// —— Part size (surchargée possible via def["x-part-size"]) ——
let partSize = def?.["x-part-size"];
if (!Number.isFinite(partSize) || partSize < MIN_PART) {
  // Budget RAM grossier via deviceMemory (GiB). On alloue ~ (deviceMemory * 256 MiB), borné [64..512] MiB
  const devMemGiB = (navigator.deviceMemory || 4);
  const memBudgetMiB = Math.max(64, Math.min(512, devMemGiB * 256));

  // Vise ~ (budget / CONCURRENCY) par connexion, borné [8..64] MiB
  let targetMiB = Math.max(8, Math.min(64, Math.floor(memBudgetMiB / CONCURRENCY)));

  // Réseau lent → parts un peu plus grosses pour réduire le chatter HTTP
  if (!fastNet) targetMiB = Math.max(targetMiB, 16);

  // Vise un nombre de parts « agréable » selon la taille du fichier
  const sizeMiB = Math.ceil(file.size / MiB);
  const aimParts =
    sizeMiB < 200   ? 12   :   // < 200 MiB → ~12 parts
    sizeMiB < 1024  ? 100  :   // <   1 GiB → ~100 parts
                        1000;   // ≥  1 GiB → ~1000 parts (reste < MAX_PARTS)
  const byAimMiB = Math.ceil(sizeMiB / Math.min(MAX_PARTS, aimParts));
  targetMiB = Math.max(targetMiB, byAimMiB);

  partSize = Math.max(MIN_PART, targetMiB * MiB);
}

// Assure un plafond MAX_PARTS (et respecte MIN_PART)
const minByMaxParts = Math.ceil(file.size / MAX_PARTS / MiB) * MiB;
if (partSize < minByMaxParts) partSize = Math.max(MIN_PART, minByMaxParts);

// —— Progression globale (tous workers confondus)
let overallLoaded = 0;
const partLoaded = new Map(); // partNumber -> bytes loaded so far

// —— Aborts multiples (tous les XHR en cours)
if (controls) {
  controls.xhrs = [];
  controls.fetchCtrls = [];
  controls.paused = false;
  controls.controller = {
    abort: () => {
      try { controls.aborted = true; } catch {}
      for (const x of controls.xhrs) { try { x.abort(); } catch {} }
      for (const c of controls.fetchCtrls) { try { c.abort(); } catch {} }
    },
  };
  // ⏸ Pause immédiate: marque paused + annule tous les XHR actifs
  controls.pause = () => {
    try { controls.paused = true; } catch {}
    for (const x of controls.xhrs) { try { x.abort(); } catch {} }
    for (const c of controls.fetchCtrls) { try { c.abort(); } catch {} }
    emit("paused", overallLoaded);
  };
  // ▶️ Reprise: enlève paused et repart sur une baseline stats fraîche
  controls.resume = () => {
    try { controls.paused = false; } catch {}
    // Reset baseline vitesse/ETA depuis la reprise
    resumeBaseLoaded = overallLoaded;
    statsStartAt = performance.now();
    lastStatsAt = 0; lastSpeed = 0; lastEta = null;
    controls.fetchCtrls = [];
  };
}

// Helper: options d'apiFetch avec AbortController traçable
const abortableOpts = (opts = {}) => {
  if (!controls) return opts;
  const ctrl = new AbortController();
  controls.fetchCtrls.push(ctrl);
  return { ...opts, signal: ctrl.signal };
};

// (optionnel) Résume si des parts existent déjà (session encore ouverte)
let already = { parts: [] };
try {
  already = await apiFetch(
    `/files/sessions/${encodeURIComponent(session_id)}/parts`,
    { method: "GET", apiKey }
  );
} catch {}
const uploadedSet = new Set((already?.parts || []).map(p => Number(p.PartNumber)));
// initialise progression sur parts complètes déjà présentes
overallLoaded = (already?.parts || []).reduce((sum, p) => sum + (Number(p.Size) || 0), 0);
resumeBaseLoaded = overallLoaded;
statsStartAt = nowMs();
lastStatsAt = 0; lastSpeed = 0; lastEta = null;
emit("upload", overallLoaded);

// Patch putPartWithProgress pour multi-connexions + agrégation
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
      if (delta) {
        partLoaded.set(partNumber, cur);
        overallLoaded += delta;
        emit(controls?.paused ? "paused" : "upload", overallLoaded);
      }
    };
    xhr.onload = () => {
      // fin de part -> s’assure que la progression va à 100% de ce chunk
      const prev = partLoaded.get(partNumber) || 0;
      if (prev < blob.size) {
        overallLoaded += (blob.size - prev);
        partLoaded.set(partNumber, blob.size);
        emit("upload", overallLoaded);
      }
      const etag = (xhr.getResponseHeader("ETag") || "").replace(/"/g, "");
      if (!etag) return reject(new Error("Missing ETag on part"));
      // retire le XHR de la liste active
      if (controls?.xhrs) {
        const i = controls.xhrs.indexOf(xhr);
        if (i >= 0) controls.xhrs.splice(i, 1);
      }
      resolve(etag);
    };
    xhr.onerror = () => reject(new Error("Network error during PUT"));
    xhr.onabort = () => {
      if (controls?.paused) return resolve({ __paused: true });
      return reject(new DOMException("Aborted", "AbortError"));
    };
    try { xhr.send(blob); } catch (err) { reject(err); }
  });

// Générateur de tâches (saute les parts déjà uploadées)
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
   if (!parts.some(q => q.PartNumber === pn)) {
     parts.push({ ETag: p.ETag, PartNumber: pn });
   }
 }

// Pool de workers
const worker = async () => {
  while (true) {
    // pause "douce" entre tasks
    while (controls?.paused) {
      emit("paused", overallLoaded);
      await sleep(150);
      if (controls?.aborted) throwAbort();
    }
    if (controls?.aborted) throwAbort();
    const task = nextTask();
    if (!task) break;
    const { partNumber, blob } = task;
    // signer l’URL de cette part
    const { url } = await apiFetch(
      `/files/sessions/${encodeURIComponent(session_id)}/sign-part?part_number=${partNumber}`,
      abortableOpts({ method: "POST", apiKey })
    );
    // Si la pause est arrivée entre la signature et l’envoi, on ré-enfile la part
    if (controls?.paused) {
      retryQueue.push({ partNumber, blob });
      emit("paused", overallLoaded);
      continue;
    }
    const etagOrPaused = await sendPartWithProgress(url, blob, partNumber);
    // ⏸ Si pause: on annule la contribution de cette part (non commit côté S3),
    // on la ré-enfile pour plus tard et on repart en boucle (qui restera bloquée sur paused).
    if (etagOrPaused && etagOrPaused.__paused) {
      const prev = partLoaded.get(partNumber) || 0;
      if (prev) {
        overallLoaded = Math.max(0, overallLoaded - prev);
        partLoaded.delete(partNumber);
        emit("paused", overallLoaded);
      }
      retryQueue.push({ partNumber, blob });
      continue; // revient en haut → la boucle attendra tant que controls.paused est vrai
    }
    const etag = etagOrPaused;
    parts.push({ ETag: etag, PartNumber: partNumber });
  }
};

const pool = Array.from({ length: CONCURRENCY }, () => worker());
await Promise.all(pool);

// 4) Complete multipart
while (controls?.paused) { emit("paused", overallLoaded); await sleep(150); if (controls?.aborted) throwAbort(); }
await apiFetch(
  `/files/sessions/${encodeURIComponent(session_id)}/complete`,
  abortableOpts({ method: "POST", apiKey, json: { parts } })
);

  const remotePath = `${bucket}/${object_key}`;
  saveResume(file, { session_id, bucket, object_key, remotePath, completed: true });
  if (!remotePath) {
    // sécurité: jamais renvoyer un objet; si pas de chemin, renvoie string vide
    return "";
  }

  push(`Uploaded ${file.name}`, "success");
  emit("complete", totalSize);

  // ✅ 2) Toujours renvoyer une **chaîne**
  return String(remotePath);
};

  // ---------- Helpers payload pour submit ----------
  const buildPyprojectFromMeta = (meta = {}) => {
    const VERSION_RE = /^\d+\.\d+\.\d+$/;
    const py = (meta.python || "").trim();
    const pyValid = meta?.reqUI?.valid?.python === true;
    const isValidPy = pyValid && VERSION_RE.test(py);

    // Ne persister que les dépendances validées (cohérent avec RequirementsPanel)
    const deps = Array.isArray(meta.requirements) ? meta.requirements : [];
    const validPkgs = meta?.reqUI?.valid?.pkgs || {};
    const depsPins = deps
      .map((d, idx) => {
        const name = (d?.name || "").trim();
        const ver  = (d?.version || "").trim();
        const isValid = Boolean(validPkgs[idx]?.name) && Boolean(validPkgs[idx]?.version);
        if (!isValid || !name || !ver) return null;
        return `"${name}==${ver}"`;
      })
      .filter(Boolean);

    const lines = [];
    lines.push("[project]");
    if (isValidPy) lines.push(`requires-python = "==${py}"`);
    lines.push("dependencies = [");
    if (depsPins.length) {
      lines.push("  " + depsPins.join(",\n  "));
    }
    lines.push("]");

    // ---- Hardware Functory ----
    const hw = meta?.hardware;
    if (hw && (hw.key || hw.cpu != null || hw.memoryMb != null || hw.gpuType || hw.gpuMemGb != null)) {
      lines.push("");
      lines.push("[tool.functory]");
      if (hw.key)              lines.push(`compute_tier_key = "${hw.key}"`);
      if (hw.cpu != null)      lines.push(`cpu = ${hw.cpu}`);
      if (hw.memoryMb != null) lines.push(`memory_mb = ${hw.memoryMb}`);
      if (hw.gpuType)          lines.push(`gpu_type = "${hw.gpuType}"`);
      if (hw.gpuMemGb != null) lines.push(`gpu_memory_gb = ${hw.gpuMemGb}`);
    }

    return lines.join("\n");
  };

  const collectAllFiles = () => {
    const files = {};
    const keys = Array.from(new Set([...Object.keys(saved), ...Object.keys(drafts)]));
    for (const p of keys) {
      files[p] = drafts[p] ?? saved[p]?.content ?? "";
    }
    return files;
  };

  const getPyprojectText = () => {
    const meta = activeProject?.id ? getProjectMeta(activeProject.id) : {};
    // si déjà présent dans l’arbo
    const existing = saved["pyproject.toml"]?.content ?? drafts["pyproject.toml"];
    return existing || buildPyprojectFromMeta(meta || {});
  };

  
  // Persistance de l'ID projet actif (local — ça va très bien)
  useEffect(() => lsStore.setActiveProjectId(activePid), [activePid]);

  // URL → état : si :pid change, on aligne activePid
  useEffect(() => {
    const urlId = routePid ? String(routePid) : "";
    if (urlId && urlId !== String(activePid || "")) {
      setActivePid(urlId);
    }
    // Si pas d'ID en URL, on laisse l'effet inverse gérer la redirection
    // (quand activePid est connu)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [routePid]);

  // État → URL : quand activePid change, pousse /editor/:pid
  useEffect(() => {
    if (!activePid) return;
    const target = `/editor/${String(activePid)}`;
    if (location.pathname !== target) {
      navigate(target, { replace: true });
    }
  }, [activePid, navigate, location.pathname]);

  // Si l'ID en URL n'existe pas/plus → bascule vers le plus récent et avertis
  useEffect(() => {
    if (!projects.length) return;
    const urlId = routePid ? String(routePid) : "";
    // si un :pid est présent dans l'URL mais ne correspond à aucun projet connu,
    // on renvoie vers le premier de la liste (supposé le plus récent) et on notifie.
    if (urlId && !projects.some(p => String(p.id) === urlId)) {
      setActivePid(String(projects[0].id));
      try {
        push("Projet introuvable — redirection vers votre dernier projet.", "warning");
      } catch {}
    }
  }, [projects, routePid, push]);

  useEffect(() => {
    // On passe en mode "lecture seule" tant que le nouveau projet n'est pas hydraté
    setCanPersist(false);
    setStateLoading(true); 
    hydratedPidRef.current = ""; // marqueur : pas encore hydraté
  }, [activePid]);

  // Charger la liste de projets (remote si connecté, sinon local)
  useEffect(() => {
    (async () => {
      setProjectsLoading(true);
      setShowWelcomeMenu(false);
      try {
        if (useRemote) {
          // --- REMOTE
          const raw = await remoteStore.listProjects({ jwt });
          const normalized = raw.map(p => ({ ...p, id: String(p.id) }));
          setProjectsState(normalized);

          if (!normalized.length) {
            // aucun projet → afficher le menu de bienvenue au lieu de créer automatiquement
            setShowWelcomeMenu(true);
            setStateLoading(false); // pas de state à charger si pas de projet
          } else {
            // s'assurer que activePid pointe vers un existant (en STRING)
            const wanted = String(activePid || "");
            const exists = normalized.some(p => p.id === wanted);
            if (!exists) setActivePid(String(normalized[0].id));
          }
        } else {
          // --- LOCAL
          const list = lsStore.listProjects();
          const normalized = list.map(p => ({ ...p, id: String(p.id) }));
          setProjectsState(normalized);

          if (!list.length) {
            // aucun projet → afficher le menu de bienvenue au lieu de créer automatiquement
            setShowWelcomeMenu(true);
            setStateLoading(false); // pas de state à charger si pas de projet
          } else {
            // miroir localStorage du tableau de projets
            lsStore.setProjects(list);
            if (!(activePid || routePid) && list.length) setActivePid(String(list[0].id));
          }
        }
      } catch (e) {
        push(e?.message || "Failed to load projects", "error");
      } finally {
        setProjectsLoading(false);
      }
    })();
  }, [useRemote, jwt, push]);

  // Handler pour créer le premier projet depuis le menu de bienvenue
  const handleCreateFirstProject = async ({ name, kind }) => {
    setIsCreatingFirstProject(true);
    try {
      let newProject;
      if (useRemote) {
        const created = await remoteStore.createProject({ name, kind }, { jwt });
        newProject = { ...created, id: String(created.id) };
      } else {
        const p = lsStore.createProject({ name, kind });
        newProject = { ...p, id: String(p.id) };
      }
      setProjectsState([newProject]);
      setActivePid(String(newProject.id));
      setShowWelcomeMenu(false);
      setStateLoading(true); // va charger le state du nouveau projet
    } catch (e) {
      push(e?.message || "Failed to create project", "error");
    } finally {
      setIsCreatingFirstProject(false);
    }
  };

  // Handler pour créer un projet depuis l'import GitHub
  const handleGitHubImportComplete = async (result) => {
    if (!result) return;

    setIsCreatingFirstProject(true);
    try {
      const projectName = result.project_name || "github-import";
      const kind = "single"; // GitHub imports sont toujours single file

      let newProject;
      if (useRemote) {
        const created = await remoteStore.createProject({ name: projectName, kind }, { jwt });
        newProject = { ...created, id: String(created.id) };

        // Write the generated main.py content
        await remoteStore.writeFile(newProject.id, "main.py", result.main_py, { jwt });

        // Save the state with the generated code and metadata
        const newState = {
          saved: {
            "main.py": {
              content: result.main_py,
              lang: "python",
              updatedAt: new Date().toISOString(),
            },
          },
          drafts: {},
          tabs: ["main.py"],
          active: "main.py",
          meta: {
            python: result.python_version || "3.11.11",
            requirements: result.requirements || [],
            hardware: null,
            reqPanelOpen: true,
            reqUI: { hints: {}, valid: {} },
          },
        };
        await remoteStore.saveProjectState(newProject.id, newState, { jwt });
      } else {
        // Local storage
        const p = lsStore.createProject({ name: projectName, kind });
        newProject = { ...p, id: String(p.id) };

        // Update local storage with the generated code
        lsStore.saveProjectState(newProject.id, {
          saved: {
            "main.py": {
              content: result.main_py,
              lang: "python",
              updatedAt: new Date().toISOString(),
            },
          },
          drafts: {},
          tabs: ["main.py"],
          active: "main.py",
        });
        setProjectMeta(newProject.id, {
          python: result.python_version || "3.11.11",
          requirements: result.requirements || [],
          hardware: null,
          reqPanelOpen: true,
          reqUI: { hints: {}, valid: {} },
        });
      }

      setProjectsState(prev => [...prev, newProject]);
      setActivePid(String(newProject.id));
      setShowWelcomeMenu(false);
      setShowGitHubImportModal(false);
      setStateLoading(true); // va charger le state du nouveau projet

      push(`Project "${projectName}" created from GitHub!`, "success");
    } catch (e) {
      push(e?.message || "Failed to create project from GitHub import", "error");
    } finally {
      setIsCreatingFirstProject(false);
    }
  };


  const activeProject = useMemo(() => {
   const pid = String(activePid || "");
   return projects.find(p => String(p.id) === pid) || null;
 }, [projects, activePid]);
  
  const isSingle = activeProject?.kind === "single";

  // Helpers single-file
  const isPyprojectPath = (p) => String(p || "").split("/").pop() === "pyproject.toml";
  const pickPreferredActive = (savedDict = {}, draftsDict = {}) => {
    const keys = Array.from(new Set([...Object.keys(savedDict || {}), ...Object.keys(draftsDict || {})]));
    // Exclut .keep et pyproject
    const candidates = keys.filter((k) => !k.endsWith("/.keep") && !isPyprojectPath(k));
    // Priorité absolue à main.py
    const main = candidates.find((k) => k === "main.py");
    return main || candidates[0] || "";
  };

  const [reqOpen, setReqOpen] = useState(false);
  const [reqReloadKey, setReqReloadKey] = useState(0);

  // - Python: absent, format non X.Y.Z, ou non validé (reqUI.valid.python !== true)
  // - Déps: au moins un item avec nom/vers. manquants, ou non validés (reqUI.valid.pkgs[i].name/version !== true)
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
      const nameOk = v.name === true;
      const verOk  = v.version === true;
      return !name || !ver || nameOk !== true || verOk !== true;
    });

    const shouldOpen = (!pyOk) || anyDepInProgress;
    // Single: on pilote reqOpen local + on persiste l'état souhaité
    if (isSingle) setReqOpen(shouldOpen);
    // Multi: le panneau gère l'ouverture via meta.reqPanelOpen
    setProjectMeta(activeProject.id, { reqPanelOpen: shouldOpen });
  }, [activeProject?.id, isSingle]);

  // Quand on réhydrate depuis le pyproject (reqReloadKey change),
  // refermer le panneau en single si Python+deps sont présents.
  useEffect(() => {
    if (!isSingle || !activeProject?.id) return;
    const meta = getProjectMeta(activeProject.id);
    const hasPy   = Boolean(meta?.python && String(meta.python).trim());
    const hasDeps = Array.isArray(meta?.requirements);
    if (hasPy && hasDeps) {
      if (meta?.reqPanelOpen) setProjectMeta(activeProject.id, { reqPanelOpen: false });
      setReqOpen(false);
    }
  }, [reqReloadKey, isSingle, activeProject?.id]);

  // Initialize selectedHardware when project changes (for Modal pricing display)
  useEffect(() => {
    if (!activeProject?.id) {
      setSelectedHardware(null);
      return;
    }
    const meta = getProjectMeta(activeProject.id) || {};
    if (meta.hardware) {
      setSelectedHardware(meta.hardware);
    } else {
      setSelectedHardware(null);
    }
  }, [activeProject?.id]);
  const toggleRequirements = () => {
    if (!activeProject?.id) return;
    const meta = getProjectMeta(activeProject.id);
    const next = setProjectMeta(activeProject.id, { reqPanelOpen: !meta.reqPanelOpen });
    setReqOpen(!!next.reqPanelOpen);
  };

  // ---------- Project-scoped editor state ----------
  const [saved,  setSaved ]  = useState({});
  const [drafts, setDrafts]  = useState({});
  const [tabs,   setTabs]    = useState([]);
  const [active, setActive]  = useState("");
  const [runOut, setRunOut]  = useState(null);
  const [runBusy, setRunBusy]= useState(false);
  const [stopping, setStopping] = useState(false);
  const [currentRunId, setCurrentRunId] = useState(null);
  const [isFull, setIsFull]  = useState(false);

  // Sidebar resize state
  const SIDEBAR_MIN_WIDTH = 200;
  const SIDEBAR_MAX_WIDTH = 500;
  const SIDEBAR_DEFAULT_WIDTH = 288; // w-72 = 18rem = 288px
  const SIDEBAR_STORAGE_KEY = "editor:sidebar:width";

  const [sidebarWidth, setSidebarWidth] = useState(() => {
    try {
      const stored = localStorage.getItem(SIDEBAR_STORAGE_KEY);
      if (stored) {
        const parsed = parseInt(stored, 10);
        if (!isNaN(parsed) && parsed >= SIDEBAR_MIN_WIDTH && parsed <= SIDEBAR_MAX_WIDTH) {
          return parsed;
        }
      }
    } catch {}
    return SIDEBAR_DEFAULT_WIDTH;
  });
  const [isResizing, setIsResizing] = useState(false);
  const resizeRef = useRef(null);

  // Editor height resize state
  const EDITOR_MIN_HEIGHT = 200;
  const EDITOR_MAX_HEIGHT = 900;
  const EDITOR_DEFAULT_HEIGHT = 450;
  const EDITOR_HEIGHT_STORAGE_KEY = "editor:editor:height";

  // Header scroll state for visual effects
  const [isScrolled, setIsScrolled] = useState(false);

  const [editorHeight, setEditorHeight] = useState(() => {
    try {
      const stored = localStorage.getItem(EDITOR_HEIGHT_STORAGE_KEY);
      if (stored) {
        const parsed = parseInt(stored, 10);
        if (!isNaN(parsed) && parsed >= EDITOR_MIN_HEIGHT && parsed <= EDITOR_MAX_HEIGHT) {
          return parsed;
        }
      }
    } catch {}
    return EDITOR_DEFAULT_HEIGHT;
  });
  const [isResizingEditor, setIsResizingEditor] = useState(false);
  const editorContainerRef = useRef(null);

  // Handle sidebar resize
  const startResizing = useCallback((e) => {
    e.preventDefault();
    setIsResizing(true);
  }, []);

  useEffect(() => {
    if (!isResizing) return;

    const handleMouseMove = (e) => {
      const newWidth = e.clientX - (resizeRef.current?.getBoundingClientRect().left || 0);
      const clampedWidth = Math.min(SIDEBAR_MAX_WIDTH, Math.max(SIDEBAR_MIN_WIDTH, newWidth));
      setSidebarWidth(clampedWidth);
    };

    const handleMouseUp = () => {
      setIsResizing(false);
      // Save to localStorage
      try {
        localStorage.setItem(SIDEBAR_STORAGE_KEY, String(sidebarWidth));
      } catch {}
    };

    document.addEventListener("mousemove", handleMouseMove);
    document.addEventListener("mouseup", handleMouseUp);

    // Prevent text selection while resizing
    document.body.style.userSelect = "none";
    document.body.style.cursor = "col-resize";

    return () => {
      document.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseup", handleMouseUp);
      document.body.style.userSelect = "";
      document.body.style.cursor = "";
    };
  }, [isResizing, sidebarWidth]);

  // Handle scroll for header effect
  useEffect(() => {
    const handleScroll = () => {
      setIsScrolled(window.scrollY > 10);
    };
    window.addEventListener("scroll", handleScroll, { passive: true });
    handleScroll(); // Check initial state
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  // Handle editor height resize
  const startResizingEditor = useCallback((e) => {
    e.preventDefault();
    setIsResizingEditor(true);
  }, []);

  useEffect(() => {
    if (!isResizingEditor) return;

    const handleMouseMove = (e) => {
      const containerTop = editorContainerRef.current?.getBoundingClientRect().top || 0;
      const newHeight = e.clientY - containerTop;
      const clampedHeight = Math.min(EDITOR_MAX_HEIGHT, Math.max(EDITOR_MIN_HEIGHT, newHeight));
      setEditorHeight(clampedHeight);
    };

    const handleMouseUp = () => {
      setIsResizingEditor(false);
      // Save to localStorage
      try {
        localStorage.setItem(EDITOR_HEIGHT_STORAGE_KEY, String(editorHeight));
      } catch {}
    };

    document.addEventListener("mousemove", handleMouseMove);
    document.addEventListener("mouseup", handleMouseUp);

    // Prevent text selection while resizing
    document.body.style.userSelect = "none";
    document.body.style.cursor = "row-resize";

    return () => {
      document.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseup", handleMouseUp);
      document.body.style.userSelect = "";
      document.body.style.cursor = "";
    };
  }, [isResizingEditor, editorHeight]);

  const [executor, setExecutor] = useState("modal"); // "cluster" | "modal" - default is modal
  const [selectedHardware, setSelectedHardware] = useState(null); // hardware config for Modal pricing
  const [showClaudeAssistant, setShowClaudeAssistant] = useState(false); // Claude AI assistant panel (admin only)

  // Force modal executor for non-admin users
  const { isAdmin } = useIsAdmin();
  useEffect(() => {
    if (!isAdmin) {
      setExecutor("modal");
    }
  }, [isAdmin]);
  const sseAbortRef = useRef(null);

  // Modal pricing per second (from modal.com/pricing - February 2025)
  const MODAL_PRICING = {
    // CPU: $0.0000131 per core per second
    cpuPerCore: 0.0000131,
    // Memory: $0.00000222 per GiB per second
    memoryPerGiB: 0.00000222,
    // GPU pricing per second
    gpu: {
      "B200": 0.001736,
      "H200": 0.001261,
      "H100": 0.001097,
      "A100-80GB": 0.000694,
      "A100-40GB": 0.000583,
      "A100": 0.000583, // default to 40GB
      "L40S": 0.000542,
      "A10G": 0.000306,
      "A10": 0.000306,
      "L4": 0.000222,
      "T4": 0.000164,
    },
  };

  // Calculate Modal cost per second based on selected hardware
  const calculateModalCostPerSec = React.useCallback((hw) => {
    if (!hw) return 0;

    let cost = 0;

    // CPU cost: per core per second
    if (hw.cpu) {
      cost += hw.cpu * MODAL_PRICING.cpuPerCore;
    }

    // Memory cost: convert MB to GiB and multiply
    if (hw.memoryMb) {
      const memoryGiB = hw.memoryMb / 1024;
      cost += memoryGiB * MODAL_PRICING.memoryPerGiB;
    }

    // GPU cost: lookup by type
    if (hw.gpuType) {
      const gpuKey = Object.keys(MODAL_PRICING.gpu).find(
        (k) => hw.gpuType.toUpperCase().includes(k.toUpperCase())
      );
      if (gpuKey) {
        cost += MODAL_PRICING.gpu[gpuKey];
      }
    }

    return cost;
  }, []);

  // Compute display cost based on executor and hardware
  // Prefer price from the tier (pricePerSecondTokens) if available
  const modalCostPerSec = React.useMemo(() => {
    if (selectedHardware?.pricePerSecondTokens) {
      // Convert microtokens/sec to USD/sec: microtokens / 1,000,000
      return selectedHardware.pricePerSecondTokens / 1_000_000;
    }
    return calculateModalCostPerSec(selectedHardware);
  }, [selectedHardware, calculateModalCostPerSec]);

  // Format cost for display: shows $ per second
  const formatCostDisplay = React.useCallback((cost) => {
    if (!Number.isFinite(cost) || cost === 0) return "$0.00";
    // Format with appropriate precision - always show full number
    if (cost >= 0.01) {
      return `$${cost.toFixed(4)}`;
    } else if (cost >= 0.001) {
      return `$${cost.toFixed(5)}`;
    } else if (cost >= 0.0001) {
      return `$${cost.toFixed(6)}`;
    } else {
      // For very small values, show in full decimal notation
      return `$${cost.toFixed(8)}`;
    }
  }, []);

  // Model Caching feature - detects ML model usage and suggests caching
  // Enabled for beta testers OR in development mode
  const isDev = import.meta.env?.DEV || window.location.hostname === "localhost";
  const modelCachingEnabled = isBetaTester || isDev;
  const modelCaching = useModelCaching(activeProject?.id, {
    saved,
    enabled: modelCachingEnabled,
  });

  // Stop/Cancel a running execution
  const stopRun = async () => {
    if (!sseAbortRef.current && !currentRunId) return;

    setStopping(true);

    // 1. First abort the SSE stream
    if (sseAbortRef.current) {
      try {
        sseAbortRef.current.abort();
      } catch (e) {
        console.error("[stopRun] abort error:", e);
      }
      sseAbortRef.current = null;
    }

    // 2. Call the cancel API if we have a run_id
    if (currentRunId && jwt) {
      try {
        const res = await apiFetch(`/me/runs/${currentRunId}/cancel`, {
          method: "POST",
          jwt,
        });
        if (res?.success) {
          const billedInfo = res.billed_tokens
            ? ` (${res.billed_seconds}s, ${res.billed_tokens} tokens)`
            : res.billed_seconds
            ? ` (${res.billed_seconds}s)`
            : "";
          push(`Execution stopped${billedInfo}`, "stopped");
          setRunOut((prev) => ({
            ...(prev || {}),
            streaming: false,
            status: "stopped",
            billed_seconds: res.billed_seconds,
            billed_tokens: res.billed_tokens,
          }));
        } else {
          push(res?.message || "Failed to stop run", "error");
        }
      } catch (e) {
        console.error("[stopRun] cancel API error:", e);
        push("Execution aborted locally", "stopped");
      }
    } else {
      push("Execution aborted", "stopped");
    }

    setRunBusy(false);
    setStopping(false);
    setCurrentRunId(null);
    setRunOut((prev) => ({
      ...(prev || {}),
      streaming: false,
      status: prev?.status || "stopped",
    }));
  };

  // ⬇️ COLLE ICI le bloc “Anti-reload & HMR resilience”
  // --- Anti-reload & HMR resilience (Editor only, stable) --------------------
  useEffect(() => {
    // Définir une fonction stable (pas redéclarée à chaque render)
    const handleBeforeUnload = (e) => {
      const hasActiveStream = !!sseAbortRef.current;
      const busy = hasActiveStream || runBusy;
      if (!busy) return;
      e.preventDefault();
      e.returnValue = "";
      try { sessionStorage.setItem("sk_run_interrupted", "1"); } catch {}
    };
    // Attacher une seule fois
    window.addEventListener("beforeunload", handleBeforeUnload);

    // Hook HMR Vite stable (pas rebranché à chaque render)
    if (import.meta?.hot && !window.__vite_fullreload_hooked) {
      window.__vite_fullreload_hooked = true;
      import.meta.hot.on?.("vite:beforeFullReload", () => {
        try {
          if (runBusy || sseAbortRef.current) {
            sessionStorage.setItem("sk_run_interrupted", "1");
          }
        } catch {}
      });
    }

    return () => {
      window.removeEventListener("beforeunload", handleBeforeUnload);
    };
  // 🧠 dépendances stables : on ne veut pas que le handler soit recréé en boucle
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Buffer local pour des mises à jour fluides (évite le batching React)
  const logsBufRef = useRef("");
  const flushTimerRef = useRef(0);
  // État éphémère pour compacter les logs d'installation de deps
  const depRef = useRef({
   installing: false,
   started: false,
   done: false,
   printedStart: false,
   printedEnd: false,
   installSince: 0,
   lastEvtAt: 0,
 });

  const flushLogsBuffered = () => {
    if (!logsBufRef.current) return;
    const chunk = logsBufRef.current;
    logsBufRef.current = "";
    setRunOut(prev => ({
      ...(prev || {}),
      logs:   ((prev?.logs   ?? "")) + chunk,
      stdout: ((prev?.stdout ?? "")) + chunk,
      streaming: true,
    }));
  };
  const scheduleFlush = () => {
    if (flushTimerRef.current) return;
    const delay = document.hidden ? 30 : 16; // ~33ms en BG, ~16ms en FG
    flushTimerRef.current = window.setTimeout(() => {
      flushTimerRef.current = 0;
      flushLogsBuffered();
      // Tant que le stream est ouvert, on reprogramme pour rester fluide
      if (sseAbortRef.current) scheduleFlush();
    }, delay);
  };

  useEffect(() => {
    return () => {
      if (flushTimerRef.current) {
        clearTimeout(flushTimerRef.current);
        flushTimerRef.current = 0;
      }
    };
  }, []);

  // ESC pour quitter le plein écran
  useEffect(() => {
    if (!isFull) return;
    const onKey = (e) => { if (e.key === "Escape") setIsFull(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isFull]);

  // Charger l’état du projet actif
  useEffect(() => {
    if (!activePid) return;
    setStateLoading(true);
    const token = ++loadTokenRef.current;            // identifie ce cycle de load
    const pidAtStart = String(activePid);
    (async () => {
      try {
        const s = useRemote
          ? await remoteStore.loadProjectState(activePid, { jwt })
          : lsStore.loadProjectState(activePid);

        if (loadTokenRef.current !== token || String(activePid) !== pidAtStart) return;
        setSaved(s.saved || {});
        setDrafts(s.drafts || {});
        setTabs(s.tabs || []);
        // 🧷 Choix actif robuste (préférence main.py, exclusion pyproject)
        const preferred = pickPreferredActive(s.saved, s.drafts);
        setActive(s.active || preferred || "");
        setRunOut(null);

        // 📦 Si le state contient un meta côté serveur, le restaurer dans localStorage
        if (useRemote && s.meta) {
          const currentMeta = getProjectMeta(activePid) || {};
          // Le meta serveur a priorité (source de vérité)
          setProjectMeta(activePid, { ...currentMeta, ...s.meta });
        }

        // 🧩 Import TOML → meta (LOCAL uniquement ; en remote on attend le snapshot FS)
        try {
          if (!useRemote) {
            const changed = applyMetaFromPyprojectIfPresent(activePid, s.saved, { clearReqUI: true, hardOverride: true });
              if (changed) {
                // ⬅️ signale au panneau qu'il doit se recharger/valider depuis TOML
                setReqReloadKey((k) => k + 1);
              }
          }
        } catch {}

        // 🔁 Si connecté: on hydrate depuis le FS serveur (source de vérité)
        if (useRemote) {
          try {
            const snap = await remoteStore.fetchSnapshot(activePid, { jwt, maxBytes: 5_000_000 });
            if (loadTokenRef.current !== token || String(activePid) !== pidAtStart) return;
            const fsSaved = reconcileFsIntoState({
              snapFiles: snap?.files || {},
              currentSaved: s.saved || {},
            });
            // On garde les drafts (travail non-sauvé) et on remplace le saved par le FS
            setSaved(fsSaved);
            // corriger le fichier actif si nécessaire
            const preferredFS = pickPreferredActive(fsSaved, s.drafts);
            setActive((prev) => {
              if (loadTokenRef.current !== token || String(activePid) !== pidAtStart) return prev;
              // Si l'actif courant est pyproject en single → force main.py / préféré
              if (isSingle && isPyprojectPath(prev)) return preferredFS || "main.py" || prev || "";
              // Sinon, garde l'actif s'il existe, sinon bascule sur le préféré
              return (prev && fsSaved[prev]) ? prev : (preferredFS || prev || "");
            });

            // 🧩 Import des requirements depuis pyproject.toml → meta
            // Note: Si le meta serveur n'existait pas, on reconstruit depuis TOML
            try {
              // Utiliser clearReqUI=false si on a déjà un meta serveur avec reqUI valide
              const hasServerMeta = s.meta && s.meta.reqUI;
              applyMetaFromPyprojectIfPresent(activePid, fsSaved, { clearReqUI: !hasServerMeta });
              // ⬅️ signale au panneau qu'il doit se recharger/valider depuis TOML
              setReqReloadKey((k) => k + 1);
            } catch (_) {}
          } catch (e) {
            push(`FS reload failed: ${e?.message || e}`, "error");
          }
        }
        hydratedPidRef.current = pidAtStart;   // on marque le projet réellement hydraté
        setCanPersist(true);
      } catch (e) {
        push(e?.message || "Failed to load project state", "error");
      } finally {
        // ⬅️ fin hydratation (quel que soit le résultat)
        setStateLoading(false);
      }
    })();
  }, [activePid, useRemote, jwt, push, isSingle]);

  // Re-évaluer l'ouverture après (ré)hydratation du panneau Requirements
  useEffect(() => {
    if (!activeProject?.id) return;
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
      return !name || !ver || v.name !== true || v.version !== true;
    });
    const shouldOpen = (!pyOk) || anyDepInProgress;
    if (isSingle) setReqOpen(shouldOpen);
    setProjectMeta(activeProject.id, { reqPanelOpen: shouldOpen });
  }, [reqReloadKey, isSingle, activeProject?.id]);

  // Persister l'état (remote si connecté, sinon local)
  useEffect(() => {
    if (!activePid) return;
    if (!canPersist) return;
    if (String(hydratedPidRef.current) !== String(activePid)) return; // évite d'écrire dans le mauvais projet
    // Récupérer le meta actuel pour le persister aussi côté serveur
    const currentMeta = getProjectMeta(activePid);
    const payload = { saved, drafts, tabs, active, meta: currentMeta };
    if (useRemote) {
      remoteStore.saveProjectState(activePid, payload, { jwt })
        .catch((e) => push(`Save failed: ${e?.message || e}`, "error"));
    } else {
      lsStore.saveProjectState(activePid, payload);
    }
  }, [activePid, saved, drafts, tabs, active, useRemote, jwt, push, canPersist]);

  // Purge automatique des drafts devenus identiques aux saved (ex: après hydratation FS)
  useEffect(() => {
    setDrafts((prev) => {
      let changed = false;
      const next = { ...prev };
      for (const k of Object.keys(next)) {
        if ((saved[k]?.content ?? undefined) === next[k]) {
          delete next[k];
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, [saved]);

  // ---------- Helpers ----------
  const isDirty = (p) =>
    Object.prototype.hasOwnProperty.call(drafts, p) &&
    drafts[p] !== (saved[p]?.content ?? "");
  const contentFor = (p) => (drafts[p] ?? saved[p]?.content ?? "");
  // ——— Préremplissage Publish: entrypoint + docstring
  const pubEntrypoint =
    (runActivePathRef.current && /\.py$/i.test(runActivePathRef.current))
      ? runActivePathRef.current
      : (active && /\.py$/i.test(active) ? active : "main.py");

  const pubDesc =
    extractMainDocstringFromCode(
      (contentFor(pubEntrypoint) || contentFor("main.py") || "")
    );
  const metaFor = (p) => saved[p] || { lang: langFor(p), updatedAt: null };

  const ensureKeepIfEmpty = (ns, nd, parent) => {
    if (!parent) return [ns, nd];
    const prefix = parent + "/";
    const keep = prefix + ".keep";
    const hasOtherInSaved  = Object.keys(ns).some((k) => k.startsWith(prefix) && k !== keep);
    const hasOtherInDrafts = Object.keys(nd).some((k) => k.startsWith(prefix) && k !== keep);
    if (!hasOtherInSaved && !hasOtherInDrafts) {
      const nd2 = { ...nd };
      if (!Object.prototype.hasOwnProperty.call(nd2, keep)) nd2[keep] = "";
      return [ns, nd2];
    }
    return [ns, nd];
  };

  const pruneKeepIfNonEmpty = (ns, nd, parent) => {
    if (!parent) return [ns, nd];
    const prefix = parent + "/";
       const keep = prefix + ".keep";
    const hasOther =
      Object.keys(ns).concat(Object.keys(nd)).some((k) => k.startsWith(prefix) && k !== keep);
    if (hasOther && (ns[keep] || Object.prototype.hasOwnProperty.call(nd, keep))) {
      const ns2 = { ...ns }; const nd2 = { ...nd };
      delete ns2[keep]; delete nd2[keep];
      return [ns2, nd2];
    }
    return [ns, nd];
  };

  const openFile = (p) => {
    if (!p) return;
    // 🔒 En single-file: pyproject.toml jamais ouvrable
    if (isSingle && isPyprojectPath(p)) {
      push("In single-file projects, requirements are managed in the side panel. `pyproject.toml` is not directly editable.", "info");
      return;
    }
    if (!tabs.includes(p)) setTabs((t) => [...t, p]);
    setActive(p);
    setRunOut(null);
  };
  const closeTab = (p) => {
    const idx = tabs.indexOf(p);
    const nt = tabs.filter((x) => x !== p);
    setTabs(nt);
    if (active === p) {
      const fallback = nt[idx - 1] || nt[idx] || "";
      setActive(fallback);
    }
  };

  const saveFile = (p) => {
    // Sécurité: si aucun draft ou si identique au saved → rien à sauver
    const hasDraft = Object.prototype.hasOwnProperty.call(drafts, p);
    const currentSaved = saved[p]?.content ?? "";
    if (!hasDraft || drafts[p] === currentSaved) {
      push("No changes to save.", "info");
      return;
    }
    const content = drafts[p];
    const lang = metaFor(p).lang || langFor(p);
    setSaved({ ...saved, [p]: { content, lang, updatedAt: nowIso() } });
    const doRemote = async () => {
      if (useRemote && jwt) {
        try { await remoteStore.writeFile(activePid, p, content, { jwt }); }
        catch (e) { push(`Server save failed: ${e?.message || e}`, "error"); }
      }
    };
    doRemote();
    // On supprime le draft devenu identique au saved
    setDrafts((d) => {
      const nd = { ...d };
      delete nd[p];
      return nd;
    });
    // push(`Saved ${p}`, "success");
  };
  
  const revertFile = (p) => {
    if (!saved[p]) {
      const next = { ...drafts }; delete next[p]; setDrafts(next);
      push("Draft cleared.", "success");
      return;
    }
    setDrafts({ ...drafts, [p]: saved[p].content });
    push("Reverted to last saved content.", "success");
  };
  const onChangeCode = (value) => { if (active) setDrafts((d) => ({ ...d, [active]: value })); };

  // --- RENAME (file)
  const renamePath = (oldPath, newPathRaw) => {
    if (!newPathRaw || newPathRaw === oldPath) return;
    const np = sanitizeName(newPathRaw);
    if (!np) { push("Invalid name.", "error"); return; }
    if (np.includes("//")) { push("Invalid path.", "error"); return; }
    if (saved[np] || drafts[np]) { push("Target already exists.", "error"); return; }

    const nextSaved = { ...saved };
    const nextDrafts = { ...drafts };
    if (nextSaved[oldPath]) { nextSaved[np] = nextSaved[oldPath]; delete nextSaved[oldPath]; }
    if (Object.prototype.hasOwnProperty.call(nextDrafts, oldPath)) { nextDrafts[np] = nextDrafts[oldPath]; delete nextDrafts[oldPath]; }
    setSaved(nextSaved); setDrafts(nextDrafts);
    setTabs((t) => t.map((x) => (x === oldPath ? np : x)));
    if (active === oldPath) setActive(np);
    if (useRemote && jwt) {
      remoteStore.movePath(activePid, oldPath, np, "file", { jwt })
        .catch((e) => push(`Server move failed: ${e?.message || e}`, "error"));
    }
  };

  // --- RENAME (dir, cascade)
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
      if ((saved[candidate] && !toRename.includes(candidate)) || (drafts[candidate] && !toRename.includes(candidate))) {
        push(`Target already exists: ${candidate}`, "error");
        return;
      }
    }
    const ns = { ...saved }; const ndrafts = { ...drafts };
    const mapKey = (k) => newDir + k.slice(oldDir.length);
    for (const k of toRename) {
      if (ns[k]) { ns[mapKey(k)] = ns[k]; delete ns[k]; }
      if (Object.prototype.hasOwnProperty.call(ndrafts, k)) { ndrafts[mapKey(k)] = ndrafts[k]; delete ndrafts[k]; }
    }
    setSaved(ns); setDrafts(ndrafts);
    setTabs((t) => t.map((x) => x.startsWith(prefix) ? mapKey(x) : x));
    if (active.startsWith(prefix)) setActive(mapKey(active));
    if (useRemote && jwt) {
      remoteStore.movePath(activePid, oldDir, newDir, "dir", { jwt })
        .catch((e) => push(`Server folder move failed: ${e?.message || e}`, "error"));
    }
  };

  // --- DELETE helpers
  const deletePath = (p, { skipConfirm = false } = {}) => {
    if (!skipConfirm && !confirm(`Delete ${p}?`)) return;
    let nextSaved = { ...saved }; let nextDrafts = { ...drafts };
    delete nextSaved[p]; delete nextDrafts[p];
    const parent = p.split("/").slice(0, -1).join("/");
    [nextSaved, nextDrafts] = ensureKeepIfEmpty(nextSaved, nextDrafts, parent);
    setSaved(nextSaved); setDrafts(nextDrafts); closeTab(p);
    if (useRemote && jwt) {
      remoteStore.deletePath(activePid, p, "file", { jwt })
        .catch((e) => push(`Server delete failed: ${e?.message || e}`, "error"));
    }
  };
  const deleteDir = (dirPath, { skipConfirm = false } = {}) => {
    const prefix = dirPath + "/";
    const keys = Array.from(new Set([...Object.keys(saved), ...Object.keys(drafts)])).filter(k => k.startsWith(prefix));
    const count = keys.length;
    if (!skipConfirm) {
      if (!count) { push("Folder is empty (or virtual).", "info"); return; }
      if (!confirm(`Delete folder “${dirPath}” and ${count} file(s)?`)) return;
    }
    const ns = { ...saved }; const nd = { ...drafts };
    for (const k of keys) { delete ns[k]; delete nd[k]; }
    setSaved(ns); setDrafts(nd);
    setTabs((t) => t.filter(x => !x.startsWith(prefix)));
    if (active.startsWith(prefix)) setActive("");


    if (useRemote && jwt) {
      remoteStore.deletePath(activePid, dirPath, "dir", { jwt })
        .catch((e) => push(`Server folder delete failed: ${e?.message || e}`, "error"));
    }
  };

  // --- Bridge FileTree actions
  const handleTreeRename = ({ path, kind, newBase }) => {
    if (kind === "dir") renameDir(path, newBase);
    else {
      const parent = path.split("/").slice(0, -1).join("/");
      const newFull = (parent ? parent + "/" : "") + newBase;
      renamePath(path, newFull);
    }
  };
  const handleTreeDelete = ({ path, kind }) => {
    if (kind === "dir") deleteDir(path, { skipConfirm: true });
    else deletePath(path, { skipConfirm: true });
  };

  // --- Création: fichier & dossier (supporte chemins imbriqués)
  const createFileAt = async (raw) => {
    const p = sanitizeName(raw);
    if (!p) { push("Invalid file name.", "error"); return; }
    if (saved[p] || drafts[p]) { push("A file with that name already exists.", "error"); return; }

    const content = "";                         // création “réelle” (vide)
    const lang = langFor(p);
    const parent = p.split("/").slice(0, -1).join("/");

    // 1) État local → saved (existe “pour de vrai” dans le workspace)
    let ns = { ...saved, [p]: { content, lang, updatedAt: nowIso() } };
    let nd = { ...drafts };
    // si un .keep traîne dans le dossier de destination, on le purge
    [ns, nd] = pruneKeepIfNonEmpty(ns, nd, parent);
    setSaved(ns);
    setDrafts(nd);

    // 2) Côté serveur → créer le fichier immédiatement
    if (useRemote && jwt) {
      try {
        // s’assure que le dossier existe (noop si déjà présent)
        if (parent) { try { await remoteStore.mkdir(activePid, parent, { jwt }); } catch {} }
        await remoteStore.writeFile(activePid, p, content, { jwt });
      } catch (e) {
        push(`Server create failed: ${e?.message || e}`, "error");
      }
    }

    openFile(p);
    push(`Created ${p}`, "success");
  };
  const createFolderAt = (raw) => {
    const dir = sanitizeName(raw);
    if (!dir) { push("Invalid folder name.", "error"); return; }
    if (dir.includes("//")) { push("Invalid folder path.", "error"); return; }
    const exists = [...Object.keys(saved), ...Object.keys(drafts)]
      .some(k => k === dir || k.startsWith(dir + "/"));
    if (exists) { push("Folder already exists.", "error"); return; }
    const keep = `${dir}/.keep`;
    setDrafts({ ...drafts, [keep]: "" });
    push(`Created folder ${dir}`, "success");
    if (useRemote && jwt) {
      remoteStore.mkdir(activePid, dir, { jwt })
        .catch((e) => push(`Server mkdir failed: ${e?.message || e}`, "error"));
    }
  };

  // --- MOVE (file OR dir, cascade)
  const movePath = ({ from, to, kind = "file" }) => {
    const allKeys = Array.from(new Set([...Object.keys(saved), ...Object.keys(drafts)]));

    const moveFile = () => {
      if (saved[to] || drafts[to]) { push("A file already exists at destination.", "error"); return; }
      let ns = { ...saved }; let nd = { ...drafts };
      if (ns[from]) { ns[to] = ns[from]; delete ns[from]; }
      if (Object.prototype.hasOwnProperty.call(nd, from)) { nd[to] = nd[from]; delete nd[from]; }
      const srcParent = from.split("/").slice(0, -1).join("/");
      const dstParent = to.split("/").slice(0, -1).join("/");
      [ns, nd] = ensureKeepIfEmpty(ns, nd, srcParent);   // si le dossier source devient vide → .keep
      [ns, nd] = pruneKeepIfNonEmpty(ns, nd, dstParent); // si le dossier dest avait un .keep inutile → on l’enlève
      setSaved(ns); setDrafts(nd);
      setTabs((t) => t.map((x) => (x === from ? to : x)));
      if (active === from) setActive(to);
      if (useRemote && jwt) {
      remoteStore.movePath(activePid, from, to, kind, { jwt })
        .catch((e) => push(`Server move failed: ${e?.message || e}`, "error"));
    }
    };

    const moveDir = () => {
      if (to === from || to.startsWith(from + "/")) {
        push("Cannot move a folder into itself or its subfolder.", "error");
        return;
      }
      const prefix = from + "/";
      const toMove = allKeys.filter(k => k.startsWith(prefix));

      if (toMove.length === 0) {
        const keepSrc = `${from}/.keep`;
        if (!allKeys.includes(keepSrc)) {
          push("Folder is empty and virtual; nothing to move.", "info");
          return;
        }
        toMove.push(keepSrc);
      }

      const existing = new Set(allKeys);
      for (const k of toMove) {
        const k2 = to + k.slice(from.length);
        if (existing.has(k2)) {
          push(`A file already exists at destination: ${k2}`, "error");
          return;
        }
      }

      let ns = { ...saved }; let nd = { ...drafts };
      const mapKey = (k) => to + k.slice(from.length);
      for (const k of toMove) {
        if (ns[k]) { ns[mapKey(k)] = ns[k]; delete ns[k]; }
        if (Object.prototype.hasOwnProperty.call(nd, k)) { nd[mapKey(k)] = nd[k]; delete nd[k]; }
      }
      const srcParent = from.split("/").slice(0, -1).join("/");
      const dstParent = to.split("/").slice(0, -1).join("/");
      [ns, nd] = ensureKeepIfEmpty(ns, nd, srcParent);
      [ns, nd] = pruneKeepIfNonEmpty(ns, nd, dstParent);
      setSaved(ns); setDrafts(nd);

      setTabs((t) => t.map((x) => x.startsWith(prefix) ? mapKey(x) : x));
      if (active.startsWith(prefix)) setActive(mapKey(active));

      if (useRemote && jwt) {
        remoteStore.movePath(activePid, from, to, "dir", { jwt })
            .catch((e) => push(`Server move failed: ${e?.message || e}`, "error"));
        }
    };

    if (kind === "dir") moveDir();
    else moveFile();
  };

  // ============ DYNAMIC INPUTS (NEW) ============
  const codeForActive = useMemo(() => (active ? contentFor(active) : ""), [active, drafts, saved]);
  const liveSignature = useMemo(() => {
    if (!active || langFor(active) !== "python") return null;
    const raw = extractMainSignatureFromCode(codeForActive || "");
    return normalizeSignature(raw);
  }, [active, codeForActive]);

  const parsedInputsSchema = useMemo(() => {
    if (!liveSignature) return { type: "object", properties: {} };
    try {
      const args = parsePythonSignature(liveSignature);
      if (args.length) {
        let schema =
          inputsSchemaFromArgs(args) || { type: "object", properties: {} };

        // ✅ Fallback: forcer upload en FilePath si explicitement marqué via x-ui ou format
        for (const [k, prop] of Object.entries(schema.properties || {})) {
          // Uniquement si x-ui="file" ou x-ui="filepath" ou format="filepath" (pas basé sur le nom)
          if (prop?.["x-ui"] === "file" || prop?.["x-ui"] === "filepath" || prop?.format === "filepath") {
            schema.properties[k] = { ...(prop || {}), type: "string", format: "filepath" };
            delete schema.properties[k]["x-ui"];
          }
        }

        // ✅ Extraire et fusionner la config fields() si présente
        const fieldsConfig = extractFieldsFromCode(codeForActive);
        if (fieldsConfig) {
          schema = mergeFieldsConfig(schema, fieldsConfig);
        }

        return schema;
      }
    } catch (e) {
      console.error("[SIG] parse/inputsSchemaFromArgs error:", e);
    }
    return { type: "object", properties: {} };
  }, [liveSignature, codeForActive]);

  useEffect(() => {
  }, [liveSignature, parsedInputsSchema]);

  // SchemaRunner → on récupère un getter pour les valeurs
  const getPayloadRef = useRef(() => ({}));
  const schemaSubmitRef = useRef(null);

  const runOnBackend = useMemo(
    () => makeRunOnBackend({
      // === passe toutes les dépendances nécessaires ===
      // UI / état
      push, setRunBusy, setRunOut, rawBusRef, sseWatch, pickUserLog, depRef, logsBufRef, scheduleFlush,

      // auth
      apiKey, jwt,

      // projet / sélection
      active, isSingle, activeProject,
      // ⬅️ nouveau: ref congelée de l’onglet utilisé pour le Run
      runActivePathRef,

      // helpers éditeur
      langFor, contentFor, collectAllFiles, getPyprojectText,

      // inputs dynamiques
      getPayloadRef,

      // meta/env
      getProjectMeta, buildMainModeFlags,

      // executor override (admin only)
      executor,

      // backend calls
      submitMainBundleSSE_fast: submitBundleSSE, 
      submitMainModeSSE_fast: submitModeSSE, 
      submitMainBundle,

      // flux / annulation
      sseAbortRef,

      // run tracking for cancellation
      setCurrentRunId,

      // logs / résultat
      extractFunctionReturnFromText, toDisplayString, collapseDepsInLogs,
    }),
    [
      active, isSingle, activeProject?.id,
      apiKey, jwt,
      saved, drafts,                 // ✅ clé : runner voit toujours l'état le plus récent
      executor,                      // ⚙️ admin executor toggle
    ]
  );

  const safeRun = React.useCallback(() => {
    // Définir d'abord la fonction à appeler
    const actuallyRun = () => {
      const pidNow = String(activeProject?.id || "");
      if (!pidNow || pidNow !== String(hydratedPidRef.current)) {
        push("Chargement du projet en cours — exécution annulée pour éviter un mix de projets.", "warning");
        return;
      }
      // Figer l’onglet actif au moment du Run
      runActivePathRef.current = active;
      console.log("[RUN] start", {
        projectId: String(activeProject?.id || ""),
        entrypoint: runActivePathRef.current,
        mode: isSingle ? "single" : "bundle",
      });
      runRefreshEmittedRef.current = false;
      Promise.resolve(runOnBackend()).finally(() => {
        triggerTokensRefresh();
      });
    };

    // Déclenche la validation du SchemaRunner (sync ou async)
    if (schemaSubmitRef.current) {
      const res = schemaSubmitRef.current();
      if (res && typeof res.then === "function") {
        res.then((ok) => { if (ok !== false) actuallyRun(); });
        return;
      }
      if (res === false) return;
    }

    // Si pas de validation ou validation OK synchronement
    actuallyRun();
  }, [active, activeProject?.id, runOnBackend, push, isSingle]);

  const doPublish = React.useCallback(async (pubMeta) => {
   if (!activeProject?.id) { push("No active project.", "error"); return; }
   setPubBusy(true);
   try {
     const editorPid = String(activeProject.id); // 🔑
     const projMeta = getProjectMeta(activeProject.id) || {};
     const flags = buildMainModeFlags({ inputs: {}, meta: projMeta });
     // Choix entrypoint: l’onglet figé au dernier Run si dispo, sinon actif/main.py
     const epGuess = (runActivePathRef.current && /\.py$/i.test(runActivePathRef.current))
       ? runActivePathRef.current
       : (active && /\.py$/i.test(active) ? active : "main.py");

     let body;
     if (isSingle) {
       body = {
         code: contentFor(active || "main.py"),
         entrypoint: epGuess,
         publish_mode: "explicit+sqsh",
         force_publish: true,
         only_main: true,
         main_args: [],
         main_kwargs: {},
         pyver: flags.pyver,
         reqs: flags.reqs,
         publish_meta: pubMeta,
         editor_project_id: editorPid,      // ⬅️ aussi dans le body
         editor_source: "editor",
       };
     } else {
       const files = Object.entries(collectAllFiles()).map(([path, content]) => ({ path, content }));
       body = {
         files,
         entrypoint: epGuess,
         pyproject: getPyprojectText(),
         publish_mode: "explicit+sqsh",
         force_publish: true,
         only_main: true,
         main_args: [],
         main_kwargs: {},
         pyver: flags.pyver,
         reqs: flags.reqs,
         publish_meta: pubMeta,
         editor_project_id: editorPid,
         editor_source: "editor",
       };
     }

     // Appel JSON (pas de SSE) → /gateway/submit publie et renvoie un final JSON
     const url = `/gateway/submit${editorPid ? `?editor_pid=${encodeURIComponent(editorPid)}` : ""}`;
     const res = await apiFetch(url, { method: "POST", apiKey, json: body });
     setPubOpen(false);
     // Si le backend renvoie un slug/URL, on tente une redirection
     try {
       const slug = res?.function?.slug || res?.published?.slug || res?.slug;
       if (slug) window.location.assign(`/f/${slug}`);
     } catch {}
   } catch (e) {
     push(e?.message || "Publish failed.", "error");
   } finally {
     setPubBusy(false);
     // rafraîchir solde tokens si la publication a consommé de l’exec
     triggerTokensRefresh();
   }
 }, [active, isSingle, activeProject?.id, apiKey, push, contentFor, collectAllFiles, getPyprojectText]);

  // ---------- Toolbar projet ----------
  const [newProjOpen, setNewProjOpen] = useState(false);
  const [newProjName, setNewProjName] = useState("");
  const [nameError, setNameError] = useState("");
  const [newProjKind, setNewProjKind] = useState("multi");

  // Modal de renommage
  const [renameOpen, setRenameOpen] = useState(false);
  const [renameName, setRenameName] = useState("");

  // Dropdown sélecteur de projet
  const [projectPickerOpen, setProjectPickerOpen] = useState(false);
  const projectPickerRef = useRef(null);

  // Fermer le picker quand on clique ailleurs
  useEffect(() => {
    if (!projectPickerOpen) return;
    const handleClickOutside = (e) => {
      if (projectPickerRef.current && !projectPickerRef.current.contains(e.target)) {
        setProjectPickerOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [projectPickerOpen]);

  const [pubOpen, setPubOpen] = useState(false);
  const [pubBusy, setPubBusy] = useState(false);

  // ===== Run detail sheet =====
  const [runSheetOpen, setRunSheetOpen] = useState(false);
  const [runSheetId, setRunSheetId] = useState(null);
  const [runSheetLoading, setRunSheetLoading] = useState(false);
  const [runSheetData, setRunSheetData] = useState(null);

  // État “hint doc” (sessionStorage)
  const [howtoHidden, setHowtoHidden] = useState(() => {
    try { return sessionStorage.getItem(HOWTO_HINT_KEY) === "1"; } catch { return false; }
  });

  const loadRunDetail = React.useCallback(async (id) => {
    if (!id || !jwt) return;
    setRunSheetLoading(true);
    try {
      // endpoint principal
      let res = await apiFetch(`/me/runs/${encodeURIComponent(id)}`, { method: "GET", jwt });
      // tolérance format {item}/{run}/direct
      const data = res?.item || res?.run || res;
      setRunSheetData(data ? normalizeTokenFields(data) : null);
    } catch (e1) {
      // fallback si ton API expose aussi /runs/:id
      try {
        let res2 = await apiFetch(`/runs/${encodeURIComponent(id)}`, { method: "GET", jwt });
        const data2 = res2?.item || res2?.run || res2;
        setRunSheetData(data2 ? normalizeTokenFields(data2) : null);
      } catch (e2) {
        setRunSheetData(null);
        push(`Failed to load run ${id}: ${e2?.message || e2}`, "error");
      }
    } finally {
      setRunSheetLoading(false);
    }
  }, [jwt, push]);

  const openRunDetail = React.useCallback((id) => {
    setRunSheetId(id);
    setRunSheetOpen(true);
    loadRunDetail(id);
  }, [loadRunDetail]);

  // refresh live quand un run du projet bouge (événement déjà émis par tes SSE)
  React.useEffect(() => {
    const onRefresh = () => {
      if (runSheetOpen && runSheetId) loadRunDetail(runSheetId);
    };
    window.addEventListener("functory:runs:refresh", onRefresh);
    return () => window.removeEventListener("functory:runs:refresh", onRefresh);
  }, [runSheetOpen, runSheetId, loadRunDetail]);

  // Vérification si un projet avec ce nom existe déjà
  const checkNameExists = React.useCallback((name) => {
    if (!name.trim()) {
      setNameError("");
      return false;
    }
    const exists = projects.some(
      (p) => p.name.toLowerCase() === name.trim().toLowerCase()
    );
    if (exists) {
      setNameError("A project with this name already exists");
      return true;
    }
    setNameError("");
    return false;
  }, [projects]);

  const handleNameChange = (e) => {
    const value = e.target.value;
    setNewProjName(value);
    checkNameExists(value);
  };

  const createProjectUI = async () => {
    if (!newProjName.trim()) {
      setNameError("Project name is required");
      return;
    }
    if (checkNameExists(newProjName)) {
      return;
    }
    try {
      if (useRemote) {
        const p = await remoteStore.createProject({ name: newProjName, kind: newProjKind }, { jwt });
        const list = await remoteStore.listProjects({ jwt });
        const normalized = list.map(p => ({ ...p, id: String(p.id) }));
        setProjectsState(normalized);
        setActivePid(String(p.id));
      } else {
        const p = lsStore.createProject({ name: newProjName, kind: newProjKind });
        setProjectsState(lsStore.listProjects());
        setActivePid(String(p.id));
      }
      setNewProjOpen(false);
      setNewProjName("");
      setNameError("");
      push("Project created.", "success");
    } catch (e) {
      push(e?.message || "Create failed", "error");
    }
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
            setActivePid(nextId); // si vide, la page restera sur /editor ; sinon /editor/:id
        } else {
            lsStore.deleteProject(activeProject.id);
            const all = lsStore.listProjects();
            setProjectsState(all);
            setActivePid(all[0]?.id || "");
        }
        push("Project deleted.", "success");
        } catch (e) {
        push(e?.message || "Delete failed", "error");
        }
  };

  // ---------- DnD import externe (multi ONLY) ----------
  const dropRef = useRef(null);
  const setDropTarget = (el) => { dropRef.current = el; };

  useEffect(() => {
    if (isSingle) return;
    const el = dropRef.current;
    if (!el) return;

    const onDragOver = (e) => { e.preventDefault(); };
    const onDrop = async (e) => {
      e.preventDefault();
      if (!activeProject) return;
      const arr = await readDroppedEntries(e.dataTransfer);
      if (!arr?.length) return;
      const nd = { ...drafts };
      let added = 0;
      for (const f of arr) {
        const p = f.path.replace(/^\.?\//, "");
        nd[p] = f.content;
        added++;
      }
      setDrafts(nd);
      push(`Imported ${added} file(s)`, "success");
    };

    el.addEventListener("dragover", onDragOver);
    el.addEventListener("drop", onDrop);
    return () => {
      el.removeEventListener("dragover", onDragOver);
      el.removeEventListener("drop", onDrop);
    };
  }, [activeProject, drafts, isSingle, isFull, push]);

  const allPaths = useMemo(() => {
    const s = new Set([...Object.keys(saved), ...Object.keys(drafts)]);
    let arr = [...s];
    // En single-file on ne montre jamais pyproject (même si par sécurité FileTree n'est pas rendu)
    if (isSingle) arr = arr.filter((p) => !isPyprojectPath(p));
    return arr.sort();
  }, [saved, drafts, isSingle]);

  
    // Génère / met à jour pyproject.toml à partir du meta du projet
  const upsertPyprojectFile = React.useCallback(
    (projectId) => {
      if (!projectId) return;
      const meta = getProjectMeta(projectId) || {};
      const toml = buildPyprojectFromMeta(meta);

      const path = "pyproject.toml";
      setSaved((prev) => ({
        ...prev,
        [path]: { content: toml, lang: "text", updatedAt: nowIso() },
      }));

      if (useRemote && jwt) {
        remoteStore
          .writeFile(projectId, path, toml, { jwt })
          .catch((e) =>
            push(`Server save failed: ${e?.message || e}`, "error"),
          );
      }
    },
    [useRemote, jwt, push]
  );

  // ⬅️ Quand le hardware change : on met à jour le meta + pyproject.toml
  const handleHardwareChange = React.useCallback(
    (hardware) => {
      if (!activeProject?.id || !hardware) return;
      const pid = String(activeProject.id);

      // garde aussi les anciens champs pour compat
      const payload = {
        hardware,
        computeTierKey: hardware.key || null,
        computeTierId: hardware.id || null,
        compute_tier_key: hardware.key || null,
        compute_tier_id: hardware.id || null,
      };

      setProjectMeta(pid, payload);
      upsertPyprojectFile(pid);
      setReqReloadKey((k) => k + 1);

      // Store hardware for Modal pricing display
      setSelectedHardware(hardware);
    },
    [activeProject?.id, upsertPyprojectFile, setReqReloadKey]
  );

  // Callback pour sauvegarder le meta côté serveur quand il change
  const handleMetaChange = useCallback(
    (newMeta) => {
      if (!useRemote || !jwt || !activePid) return;
      if (String(hydratedPidRef.current) !== String(activePid)) return;
      // Sauvegarder le meta dans le state serveur (debounce via le setTimeout dans RequirementsPanel)
      const payload = { saved, drafts, tabs, active, meta: newMeta };
      remoteStore.saveProjectState(activePid, payload, { jwt })
        .catch((e) => console.warn(`Meta save failed: ${e?.message || e}`));
    },
    [useRemote, jwt, activePid, saved, drafts, tabs, active]
  );

  const renderEditorSurface = (isOverlay = false) => {
    const showEditor = isOverlay || !isFull;
    return (
      <div className={isOverlay ? "fixed inset-0 z-[9999] bg-gradient-to-br from-slate-50 via-white to-slate-100 overflow-auto" : "min-h-screen bg-gradient-to-br from-slate-50 via-white to-slate-100"}>
        {/* Header moderne intégré avec effet de scroll */}
        <header className={`sticky top-0 z-40 transition-all duration-300 ease-out ${
          isScrolled
            ? 'backdrop-blur-xl bg-white/95 shadow-lg shadow-slate-200/20'
            : 'backdrop-blur-sm bg-white/60'
        }`}>
          <div className="max-w-[1920px] mx-auto px-4 sm:px-6 lg:px-8">
            <div className={`flex items-center justify-between transition-all duration-300 border-b ${
              isScrolled
                ? 'h-14 border-slate-200/80'
                : 'h-16 border-slate-200/40'
            }`}>
              {/* Gauche: Project selector */}
              <div className="flex items-center gap-4">
                <div className="relative" ref={projectPickerRef}>
                  <button
                    type="button"
                    onClick={() => setProjectPickerOpen(!projectPickerOpen)}
                    className="flex items-center gap-3 bg-white/80 backdrop-blur-sm border border-slate-200/80 rounded-xl pl-4 pr-3 py-2.5 text-sm font-medium text-slate-700 hover:border-slate-300 hover:bg-white hover:shadow-lg hover:shadow-slate-200/50 focus:outline-none focus:ring-2 focus:ring-slate-900/10 transition-all duration-200 cursor-pointer min-w-[200px]"
                  >
                    <span className="text-lg">{activeProject?.kind === "single" ? "📝" : "📁"}</span>
                    <span className="flex-1 text-left truncate">{activeProject?.name || "Select project"}</span>
                    <svg className={`w-4 h-4 text-slate-400 transition-transform duration-200 ${projectPickerOpen ? "rotate-180" : ""}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                    </svg>
                  </button>
                  {/* Dropdown menu */}
                  <AnimatePresence>
                    {projectPickerOpen && (
                      <motion.div
                        initial={{ opacity: 0, y: -10, scale: 0.95 }}
                        animate={{ opacity: 1, y: 0, scale: 1 }}
                        exit={{ opacity: 0, y: -10, scale: 0.95 }}
                        transition={{ duration: 0.15 }}
                        className="absolute top-full left-0 mt-2 w-80 bg-white/95 backdrop-blur-xl rounded-2xl shadow-2xl shadow-slate-900/10 border border-slate-200/60 overflow-hidden z-50"
                      >
                        <div className="p-3 border-b border-slate-100/80 bg-slate-50/50">
                          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">Your Projects</div>
                        </div>
                        <div className="max-h-[320px] overflow-y-auto">
                          {projects.map(p => (
                            <button
                              key={p.id}
                              type="button"
                              onClick={() => { setActivePid(p.id); setProjectPickerOpen(false); }}
                              className={`w-full flex items-center gap-3 px-4 py-3 text-left transition-all duration-150 ${
                                p.id === activePid ? "bg-slate-100/80 border-l-2 border-slate-900" : "hover:bg-slate-50 border-l-2 border-transparent"
                              }`}
                            >
                              <span className="text-xl">{p.kind === "single" ? "📝" : "📁"}</span>
                              <div className="flex-1 min-w-0">
                                <div className={`text-sm font-medium truncate ${p.id === activePid ? "text-slate-900" : "text-slate-700"}`}>{p.name}</div>
                                <div className="text-xs text-slate-400">{p.kind === "single" ? "Single file" : "Multi-file project"}</div>
                              </div>
                              {p.id === activePid && (
                                <svg className="w-5 h-5 text-slate-900 shrink-0" fill="currentColor" viewBox="0 0 20 20">
                                  <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                                </svg>
                              )}
                            </button>
                          ))}
                        </div>
                        <div className="p-3 border-t border-slate-100/80 bg-slate-50/50">
                          <button
                            type="button"
                            onClick={() => { setProjectPickerOpen(false); setNewProjOpen(true); }}
                            className="w-full flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-medium text-slate-700 hover:text-slate-900 hover:bg-white rounded-xl transition-all"
                          >
                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                            </svg>
                            Create New Project
                          </button>
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
                {/* Project actions */}
                {activeProject && (
                  <div className="flex items-center gap-1">
                    <button
                      className="p-2 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition-all"
                      onClick={() => { setRenameName(activeProject.name); setRenameOpen(true); }}
                      type="button"
                      title="Rename project"
                    >
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                      </svg>
                    </button>
                    <button
                      className="p-2 text-slate-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-all"
                      onClick={deleteProjectUI}
                      type="button"
                      title="Delete project"
                    >
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                      </svg>
                    </button>
                  </div>
                )}
              </div>
              {/* Droite: New project button */}
              <button
                className="group relative inline-flex items-center gap-2 px-4 py-2.5 text-sm font-semibold text-white bg-slate-900 rounded-xl transition-all duration-300 shadow-lg shadow-slate-900/20 hover:shadow-xl hover:shadow-slate-900/30 hover:scale-[1.02] active:scale-[0.98] overflow-hidden"
                onClick={() => setNewProjOpen(true)}
                type="button"
              >
                <span className="absolute inset-0 bg-gradient-to-r from-slate-800 via-slate-700 to-slate-800 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                <svg className="relative w-4 h-4 transition-transform duration-300 group-hover:rotate-90" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                </svg>
                <span className="relative">New Project</span>
              </button>
            </div>
          </div>
        </header>

        {/* Main content */}
        <div className="max-w-[1920px] mx-auto px-4 sm:px-6 lg:px-8 py-6" ref={resizeRef}>
          <div className="flex">

            {/* Sidebar gauche */}
            {isSingle ? (
              reqOpen ? (
                <>
                <aside
                  className="shrink-0 space-y-4 hidden md:block pr-3"
                  style={{ width: sidebarWidth }}
                >
                  <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300 hover:shadow-2xl hover:shadow-slate-200/40">
                    <RequirementsPanel
                      projectId={activeProject.id}
                      isSingle
                      onCloseSingle={() => {
                        if (!activeProject?.id) return;
                        setProjectMeta(activeProject.id, { reqPanelOpen: false });
                        setReqOpen(false);
                      }}
                      reloadKey={reqReloadKey}
                      onUpsertFile={(path, content) => {
                        setSaved((prev) => ({
                          ...prev,
                          [path]: { content, lang: langFor(path), updatedAt: nowIso() },
                        }));
                        if (useRemote && jwt) {
                          remoteStore
                            .writeFile(activePid, path, content, { jwt })
                            .catch((e) => push(`Server save failed: ${e?.message || e}`, "error"));
                        }
                      }}
                      onMetaChange={handleMetaChange}
                    />
                  </div>
                  {isBetaTester && (
                    <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300 hover:shadow-2xl hover:shadow-slate-200/40">
                      <HardwareSelector projectId={activeProject.id} compact onChange={handleHardwareChange} />
                    </div>
                  )}
                  {/* Model Caching - Callout when detected but not enabled, Panel when enabled */}
                  {modelCachingEnabled && modelCaching.shouldShowCallout && !modelCaching.isEnabled && (
                    <ModelCachingCallout
                      analysis={modelCaching.analysis}
                      onEnable={modelCaching.handleOpenModal}
                      onDismiss={modelCaching.handleDismiss}
                      onLearnMore={modelCaching.handleOpenModal}
                      variant="sidebar"
                    />
                  )}
                  {modelCachingEnabled && modelCaching.isEnabled && (
                    <ModelCachingPanel
                      projectId={activeProject.id}
                      analysis={modelCaching.analysis}
                      onOpenEnableModal={modelCaching.handleOpenModal}
                      compact
                    />
                  )}
                  <IfAdmin>
                    <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300 hover:shadow-2xl hover:shadow-slate-200/40">
                      <div className="p-4">
                        <div className="flex items-center justify-between mb-3">
                          <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Executor</span>
                          <span className="text-[10px] text-orange-500 font-medium px-2 py-0.5 bg-orange-50 rounded-full">Admin</span>
                        </div>
                        <div className="flex gap-1 p-1 bg-slate-100/80 rounded-xl">
                          <button
                            type="button"
                            onClick={() => setExecutor("cluster")}
                            className={`flex-1 px-3 py-2 text-xs font-medium rounded-lg transition-all duration-200 ${
                              executor === "cluster"
                                ? "bg-white text-slate-900 shadow-md shadow-slate-200/50"
                                : "text-slate-500 hover:text-slate-700 hover:bg-white/50"
                            }`}
                          >
                            Cluster
                          </button>
                          <button
                            type="button"
                            onClick={() => setExecutor("modal")}
                            className={`flex-1 px-3 py-2 text-xs font-medium rounded-lg transition-all duration-200 ${
                              executor === "modal"
                                ? "bg-white text-slate-900 shadow-md shadow-slate-200/50"
                                : "text-slate-500 hover:text-slate-700 hover:bg-white/50"
                            }`}
                          >
                            Modal
                          </button>
                        </div>
                      </div>
                    </div>
                    {/* Claude AI Assistant Toggle */}
                    <button
                      type="button"
                      onClick={() => setShowClaudeAssistant(!showClaudeAssistant)}
                      className={`w-full p-3 rounded-2xl border transition-all duration-300 flex items-center gap-3 ${
                        showClaudeAssistant
                          ? "bg-gradient-to-r from-violet-500 to-purple-600 text-white border-violet-400 shadow-lg shadow-violet-200/50"
                          : "bg-white/80 backdrop-blur-sm border-slate-200/60 text-slate-700 hover:border-violet-300 hover:shadow-lg hover:shadow-violet-100/50"
                      }`}
                    >
                      <div className={`p-2 rounded-xl ${showClaudeAssistant ? "bg-white/20" : "bg-gradient-to-br from-violet-500 to-purple-600"}`}>
                        <svg className={`w-4 h-4 ${showClaudeAssistant ? "text-white" : "text-white"}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M9.75 3.104v5.714a2.25 2.25 0 01-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 014.5 0m0 0v5.714c0 .597.237 1.17.659 1.591L19.8 15.3M14.25 3.104c.251.023.501.05.75.082M19.8 15.3l-1.57.393A9.065 9.065 0 0112 15a9.065 9.065 0 00-6.23.693L5 14.5m14.8.8l1.402 1.402c1.232 1.232.65 3.318-1.067 3.611A48.309 48.309 0 0112 21c-2.773 0-5.491-.235-8.135-.687-1.718-.293-2.3-2.379-1.067-3.611L5 14.5" />
                        </svg>
                      </div>
                      <div className="flex-1 text-left">
                        <div className="text-xs font-semibold">Claude Assistant</div>
                        <div className={`text-[10px] ${showClaudeAssistant ? "text-white/70" : "text-slate-500"}`}>AI-powered code updates</div>
                      </div>
                      <span className={`text-[10px] font-medium px-2 py-0.5 rounded-full ${showClaudeAssistant ? "bg-white/20 text-white" : "bg-orange-50 text-orange-500"}`}>
                        Admin
                      </span>
                    </button>
                    {/* Claude Assistant Panel */}
                    {showClaudeAssistant && activeProject?.id && (
                      <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-violet-200/60 shadow-xl shadow-violet-200/30 overflow-hidden h-96">
                        <ClaudeAssistantPanel
                          projectId={activeProject.id}
                          onFilesUpdated={async () => {
                            // Refresh project files from S3 after Claude updates
                            if (!activeProject?.id) return;
                            try {
                              // Fetch fresh files from S3
                              const snapshot = await remoteStore.fetchSnapshot(activeProject.id, { jwt });
                              if (snapshot?.files) {
                                // Update drafts with new file contents
                                const newDrafts = {};
                                for (const [path, fileData] of Object.entries(snapshot.files)) {
                                  if (fileData.content != null) {
                                    newDrafts[path] = fileData.content;
                                  }
                                }
                                setDrafts(prev => ({ ...prev, ...newDrafts }));
                                // Also update saved state
                                const newSaved = {};
                                for (const [path, fileData] of Object.entries(snapshot.files)) {
                                  if (fileData.content != null) {
                                    newSaved[path] = {
                                      content: fileData.content,
                                      updatedAt: fileData.mtime,
                                    };
                                  }
                                }
                                setSaved(prev => ({ ...prev, ...newSaved }));
                              }
                            } catch (err) {
                              console.error("Failed to refresh files after Claude update:", err);
                            }
                          }}
                        />
                      </div>
                    )}
                  </IfAdmin>
                </aside>
                {/* Resize handle */}
                <div
                  className={`hidden md:flex w-2 cursor-col-resize items-center justify-center group hover:bg-slate-200/50 transition-colors rounded-full mx-1 ${isResizing ? 'bg-slate-300/50' : ''}`}
                  onMouseDown={startResizing}
                >
                  <div className={`w-0.5 h-12 rounded-full transition-colors ${isResizing ? 'bg-slate-400' : 'bg-slate-300 group-hover:bg-slate-400'}`} />
                </div>
                </>
              ) : null
            ) : (
              <>
              <aside
                ref={isOverlay ? setDropTarget : (!isOverlay ? setDropTarget : null)}
                className="shrink-0 space-y-4 hidden md:block pr-3"
                style={{ width: sidebarWidth }}
              >
                <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300 hover:shadow-2xl hover:shadow-slate-200/40">
                  <FileTree
                    files={allPaths}
                    active={active}
                    onOpen={openFile}
                    onMove={movePath}
                    onRename={handleTreeRename}
                    onDelete={handleTreeDelete}
                    onCreateFile={createFileAt}
                    onCreateFolder={createFolderAt}
                  />
                </div>
                {activeProject?.id && (
                  <>
                    <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300 hover:shadow-2xl hover:shadow-slate-200/40">
                      <RequirementsPanel
                        projectId={activeProject.id}
                        reloadKey={reqReloadKey}
                        onUpsertFile={(path, content) => {
                          setSaved((prev) => ({
                            ...prev,
                            [path]: { content, lang: langFor(path), updatedAt: nowIso() },
                          }));
                          if (useRemote && jwt) {
                            remoteStore
                              .writeFile(activePid, path, content, { jwt })
                              .catch((e) => push(`Server save failed: ${e?.message || e}`, "error"));
                          }
                        }}
                        onMetaChange={handleMetaChange}
                      />
                    </div>
                    {isBetaTester && (
                      <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300 hover:shadow-2xl hover:shadow-slate-200/40">
                        <HardwareSelector projectId={activeProject.id} onChange={handleHardwareChange} />
                      </div>
                    )}
                    {/* Model Caching - Callout when detected but not enabled, Panel when enabled */}
                    {modelCachingEnabled && modelCaching.shouldShowCallout && !modelCaching.isEnabled && (
                      <ModelCachingCallout
                        analysis={modelCaching.analysis}
                        onEnable={modelCaching.handleOpenModal}
                        onDismiss={modelCaching.handleDismiss}
                        onLearnMore={modelCaching.handleOpenModal}
                        variant="sidebar"
                      />
                    )}
                    {modelCachingEnabled && modelCaching.isEnabled && (
                      <ModelCachingPanel
                        projectId={activeProject.id}
                        analysis={modelCaching.analysis}
                        onOpenEnableModal={modelCaching.handleOpenModal}
                      />
                    )}
                    <IfAdmin>
                      <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300 hover:shadow-2xl hover:shadow-slate-200/40">
                        <div className="p-4">
                          <div className="flex items-center justify-between mb-3">
                            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Executor</span>
                            <span className="text-[10px] text-orange-500 font-medium px-2 py-0.5 bg-orange-50 rounded-full">Admin</span>
                          </div>
                          <div className="flex gap-1 p-1 bg-slate-100/80 rounded-xl">
                            <button
                              type="button"
                              onClick={() => setExecutor("cluster")}
                              className={`flex-1 px-3 py-2 text-xs font-medium rounded-lg transition-all duration-200 ${
                                executor === "cluster"
                                  ? "bg-white text-slate-900 shadow-md shadow-slate-200/50"
                                  : "text-slate-500 hover:text-slate-700 hover:bg-white/50"
                              }`}
                            >
                              Cluster
                            </button>
                            <button
                              type="button"
                              onClick={() => setExecutor("modal")}
                              className={`flex-1 px-3 py-2 text-xs font-medium rounded-lg transition-all duration-200 ${
                                executor === "modal"
                                  ? "bg-white text-slate-900 shadow-md shadow-slate-200/50"
                                  : "text-slate-500 hover:text-slate-700 hover:bg-white/50"
                              }`}
                            >
                              Modal
                            </button>
                          </div>
                        </div>
                      </div>
                      {/* Claude AI Assistant Toggle */}
                      <button
                        type="button"
                        onClick={() => setShowClaudeAssistant(!showClaudeAssistant)}
                        className={`w-full p-3 rounded-2xl border transition-all duration-300 flex items-center gap-3 ${
                          showClaudeAssistant
                            ? "bg-gradient-to-r from-violet-500 to-purple-600 text-white border-violet-400 shadow-lg shadow-violet-200/50"
                            : "bg-white/80 backdrop-blur-sm border-slate-200/60 text-slate-700 hover:border-violet-300 hover:shadow-lg hover:shadow-violet-100/50"
                        }`}
                      >
                        <div className={`p-2 rounded-xl ${showClaudeAssistant ? "bg-white/20" : "bg-gradient-to-br from-violet-500 to-purple-600"}`}>
                          <svg className={`w-4 h-4 ${showClaudeAssistant ? "text-white" : "text-white"}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                            <path strokeLinecap="round" strokeLinejoin="round" d="M9.75 3.104v5.714a2.25 2.25 0 01-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 014.5 0m0 0v5.714c0 .597.237 1.17.659 1.591L19.8 15.3M14.25 3.104c.251.023.501.05.75.082M19.8 15.3l-1.57.393A9.065 9.065 0 0112 15a9.065 9.065 0 00-6.23.693L5 14.5m14.8.8l1.402 1.402c1.232 1.232.65 3.318-1.067 3.611A48.309 48.309 0 0112 21c-2.773 0-5.491-.235-8.135-.687-1.718-.293-2.3-2.379-1.067-3.611L5 14.5" />
                          </svg>
                        </div>
                        <div className="flex-1 text-left">
                          <div className="text-xs font-semibold">Claude Assistant</div>
                          <div className={`text-[10px] ${showClaudeAssistant ? "text-white/70" : "text-slate-500"}`}>AI-powered code updates</div>
                        </div>
                        <span className={`text-[10px] font-medium px-2 py-0.5 rounded-full ${showClaudeAssistant ? "bg-white/20 text-white" : "bg-orange-50 text-orange-500"}`}>
                          Admin
                        </span>
                      </button>
                      {/* Claude Assistant Panel */}
                      {showClaudeAssistant && activeProject?.id && (
                        <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-violet-200/60 shadow-xl shadow-violet-200/30 overflow-hidden h-96">
                          <ClaudeAssistantPanel
                            projectId={activeProject.id}
                            onFilesUpdated={async () => {
                              // Refresh project files from S3 after Claude updates
                              if (!activeProject?.id) return;
                              try {
                                // Fetch fresh files from S3
                                const snapshot = await remoteStore.fetchSnapshot(activeProject.id, { jwt });
                                if (snapshot?.files) {
                                  // Update drafts with new file contents
                                  const newDrafts = {};
                                  for (const [path, fileData] of Object.entries(snapshot.files)) {
                                    if (fileData.content != null) {
                                      newDrafts[path] = fileData.content;
                                    }
                                  }
                                  setDrafts(prev => ({ ...prev, ...newDrafts }));
                                  // Also update saved state
                                  const newSaved = {};
                                  for (const [path, fileData] of Object.entries(snapshot.files)) {
                                    if (fileData.content != null) {
                                      newSaved[path] = {
                                        content: fileData.content,
                                        updatedAt: fileData.mtime,
                                      };
                                    }
                                  }
                                  setSaved(prev => ({ ...prev, ...newSaved }));
                                }
                              } catch (err) {
                                console.error("Failed to refresh files after Claude update:", err);
                              }
                            }}
                          />
                        </div>
                      )}
                    </IfAdmin>
                  </>
                )}
              </aside>
              {/* Resize handle */}
              <div
                className={`hidden md:flex w-2 cursor-col-resize items-center justify-center group hover:bg-slate-200/50 transition-colors rounded-full mx-1 ${isResizing ? 'bg-slate-300/50' : ''}`}
                onMouseDown={startResizing}
              >
                <div className={`w-0.5 h-12 rounded-full transition-colors ${isResizing ? 'bg-slate-400' : 'bg-slate-300 group-hover:bg-slate-400'}`} />
              </div>
              </>
            )}

            {/* Zone principale */}
            <section className={`flex-1 min-w-0 space-y-6 ${(!isSingle || reqOpen) ? 'pl-3' : ''}`}>

              {/* Card principale de l'éditeur */}
              <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300">

                {/* Header avec tabs et actions */}
                <div className="border-b border-slate-100/80 bg-gradient-to-r from-slate-50/80 to-white/80 backdrop-blur-sm overflow-visible">
                  <div className="px-4 pt-3">
                    <TabsBar
                      tabs={tabs}
                      active={active}
                      isDirty={isDirty}
                      setActive={setActive}
                      closeTab={closeTab}
                      showClose={!isSingle}
                    />
                  </div>

                  {/* Toolbar */}
                  <div className="px-4 py-3 flex items-center gap-3 flex-wrap overflow-visible">
                    {/* Actions gauche */}
                    <div className="flex items-center gap-2">
                      {isSingle && !reqOpen && (
                        <button
                          type="button"
                          className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-600 bg-slate-100/80 hover:bg-slate-200/80 rounded-xl transition-all duration-200 hover:shadow-md"
                          onClick={toggleRequirements}
                        >
                          <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                          </svg>
                          Requirements
                        </button>
                      )}

                      {!isSingle && active && (
                        <div className="flex items-center gap-2 px-3 py-2 bg-slate-50/80 rounded-xl border border-slate-200/60 backdrop-blur-sm">
                          <svg className="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                          </svg>
                          <span className="text-xs font-medium text-slate-600">{active}</span>
                          {saved[active]?.updatedAt && (
                            <span className="text-[10px] text-slate-400">
                              saved {new Date(saved[active].updatedAt).toLocaleTimeString()}
                            </span>
                          )}
                        </div>
                      )}
                    </div>

                    {/* Spacer */}
                    <div className="flex-1" />

                    {/* Actions droite */}
                    <div className="flex items-center gap-2">
                      {/* Bouton Fullscreen / Exit Fullscreen */}
                      {isFull ? (
                        <button
                          type="button"
                          className="inline-flex items-center gap-2 px-3 py-2 text-xs font-medium text-slate-700 bg-slate-100/80 hover:bg-slate-200/80 border border-slate-200/60 rounded-xl transition-all duration-200 group hover:shadow-md"
                          onClick={() => setIsFull(false)}
                          title="Exit fullscreen (Esc)"
                        >
                          <svg className="w-4 h-4 text-slate-500 group-hover:text-slate-700 transition-colors" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 9V4.5M9 9H4.5M9 9L3.5 3.5M9 15v4.5M9 15H4.5M9 15l-5.5 5.5M15 9h4.5M15 9V4.5M15 9l5.5-5.5M15 15h4.5M15 15v4.5m0-4.5l5.5 5.5" />
                          </svg>
                          Exit Fullscreen
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="p-2.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100/80 rounded-xl transition-all duration-200 hover:shadow-md"
                          onClick={() => setIsFull(true)}
                          disabled={!active}
                          title="Fullscreen"
                        >
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
                          </svg>
                        </button>
                      )}

                      {active && !isSingle && (
                        <button
                          className="p-2.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100/80 rounded-xl transition-all duration-200 hover:shadow-md"
                          onClick={() => {
                            const np = prompt("Rename to:", active);
                            if (np) renamePath(active, np);
                          }}
                          type="button"
                          title="Rename file"
                        >
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                          </svg>
                        </button>
                      )}

                      {active && !isSingle && (
                        <button
                          className="p-2.5 text-slate-400 hover:text-red-500 hover:bg-red-50/80 rounded-xl transition-all duration-200"
                          onClick={() => deletePath(active)}
                          type="button"
                          title="Delete file"
                        >
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                          </svg>
                        </button>
                      )}

                      <IfAdmin>
                        <button
                          type="button"
                          className={`p-2.5 rounded-xl transition-all duration-200 ${rawOpen ? "text-amber-600 bg-amber-50/80" : "text-slate-400 hover:text-slate-600 hover:bg-slate-100/80"}`}
                          onClick={() => setRawOpen(o => !o)}
                          title={rawOpen ? "Hide raw logs" : "Show raw logs"}
                        >
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4" />
                          </svg>
                        </button>
                      </IfAdmin>

                      {/* Divider */}
                      <div className="w-px h-6 bg-slate-200/60" />

                      {/* Save/Revert actions */}
                      {active && isDirty(active) && (
                        <>
                          <button
                            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-600 bg-slate-100/80 hover:bg-slate-200/80 rounded-xl transition-all duration-200 hover:shadow-md"
                            onClick={() => revertFile(active)}
                            type="button"
                          >
                            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h10a8 8 0 018 8v2M3 10l6 6m-6-6l6-6" />
                            </svg>
                            Revert
                          </button>
                          <button
                            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-white bg-emerald-500 hover:bg-emerald-600 rounded-xl transition-all duration-200 shadow-lg shadow-emerald-500/20 hover:shadow-xl hover:shadow-emerald-500/30 hover:scale-[1.02] active:scale-[0.98]"
                            onClick={() => saveFile(active)}
                            type="button"
                          >
                            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                            </svg>
                            Save
                          </button>
                        </>
                      )}

                      {/* Publish button */}
                      {active && langFor(active) === "python" && !isDirty(active) && (
                        <button
                          type="button"
                          className="group relative inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-700 bg-slate-100/80 hover:bg-slate-900 hover:text-white rounded-xl transition-all duration-300 ease-out border border-slate-200/60 hover:border-slate-900 hover:shadow-lg hover:shadow-slate-900/20 hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100 disabled:hover:bg-slate-100 disabled:hover:text-slate-700 disabled:hover:border-slate-200/60 disabled:hover:shadow-none overflow-hidden"
                          disabled={runBusy || pubBusy}
                          onClick={() => setPubOpen(true)}
                        >
                          <span className="absolute inset-0 bg-gradient-to-r from-slate-800 to-slate-900 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                          <svg className="relative w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            {/* Cloud */}
                            <path
                              className="transition-transform duration-300 origin-center group-hover:scale-110"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              strokeWidth={2}
                              d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9"
                            />
                            {/* Arrow */}
                            <path
                              className="transition-transform duration-300 group-hover:-translate-y-1"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              strokeWidth={2}
                              d="M15 13l-3-3m0 0l-3 3m3-3v12"
                            />
                          </svg>
                          <span className="relative">Publish</span>
                        </button>
                      )}

                      {/* Run button */}
                      {runBusy ? (
                        <button
                          onClick={stopRun}
                          disabled={stopping}
                          className="inline-flex items-center gap-1.5 px-4 py-2.5 text-xs font-semibold text-white bg-red-500 hover:bg-red-600 rounded-xl transition-all duration-200 shadow-lg shadow-red-500/25 hover:shadow-xl hover:shadow-red-500/35"
                          type="button"
                        >
                          <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 16 16">
                            <rect width="10" height="10" x="3" y="3" rx="1" />
                          </svg>
                          {stopping ? "Stopping…" : "Stop"}
                        </button>
                      ) : (
                        <div className="relative group/runbtn">
                          <button
                            disabled={!active || langFor(active) !== "python"}
                            onClick={safeRun}
                            className="group relative inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-slate-900 rounded-xl transition-all duration-300 ease-out shadow-lg shadow-slate-900/25 hover:shadow-xl hover:shadow-slate-900/30 hover:scale-[1.03] active:scale-[0.97] disabled:opacity-50 disabled:cursor-not-allowed disabled:shadow-none disabled:hover:scale-100 overflow-hidden"
                            type="button"
                          >
                            <span className="absolute inset-0 bg-gradient-to-r from-slate-800 via-slate-700 to-slate-800 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                            <span className="absolute inset-0 opacity-0 group-hover:opacity-20 transition-opacity duration-500">
                              <span className="absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,rgba(255,255,255,0.3),transparent_70%)] animate-pulse" />
                            </span>
                            <svg className="relative w-3.5 h-3.5 transition-transform duration-300 group-hover:scale-110 group-hover:translate-x-0.5" fill="currentColor" viewBox="0 0 16 16">
                              <path d="M6 3.5a.5.5 0 01.79-.407l7 4.5a.5.5 0 010 .814l-7 4.5A.5.5 0 016 12.5v-9z"/>
                            </svg>
                            <span className="relative">{isSingle ? "Run" : "Run Bundle"}</span>
                          </button>
                          {/* Tooltip coût au hover - bulle stylisée (en dessous) */}
                          <div className="absolute left-1/2 -translate-x-1/2 top-full mt-2 pointer-events-none opacity-0 group-hover/runbtn:opacity-100 transition-all duration-200 ease-out -translate-y-1 group-hover/runbtn:translate-y-0 z-50">
                            <div className="relative px-3 py-2 bg-gradient-to-br from-slate-800 to-slate-900 rounded-xl shadow-xl shadow-slate-900/30 border border-slate-700/50 backdrop-blur-sm">
                              {/* Flèche du tooltip (en haut) */}
                              <div className="absolute left-1/2 -translate-x-1/2 -top-1.5 w-3 h-3 bg-slate-800 rotate-45 border-l border-t border-slate-700/50" />
                              <div className="flex items-center gap-2">
                                <div className={`flex items-center justify-center w-5 h-5 rounded-full ${executor === "modal" ? "bg-emerald-500/20" : "bg-amber-500/20"}`}>
                                  <svg className={`w-3 h-3 ${executor === "modal" ? "text-emerald-400" : "text-amber-400"}`} fill="currentColor" viewBox="0 0 20 20">
                                    <path d="M10 18a8 8 0 100-16 8 8 0 000 16zm1-12a1 1 0 10-2 0v4a1 1 0 00.293.707l2.828 2.829a1 1 0 101.415-1.415L11 9.586V6z"/>
                                  </svg>
                                </div>
                                <div className="flex flex-col">
                                  <span className="text-[10px] text-slate-400 font-medium">
                                    {executor === "modal" ? "Modal cost" : "Execution cost"}
                                  </span>
                                  <span className="text-xs font-bold text-white">
                                    {executor === "modal" && modalCostPerSec > 0 ? (
                                      <>{formatCostDisplay(modalCostPerSec)}<span className="text-slate-400 font-normal">/sec</span></>
                                    ) : executor === "modal" && modalCostPerSec === 0 ? (
                                      <span className="text-slate-400 font-normal text-[10px]">Select hardware</span>
                                    ) : (
                                      <>{costPerSecDisplay}<span className="text-slate-400 font-normal">/sec</span></>
                                    )}
                                  </span>
                                  {executor === "modal" && selectedHardware && (
                                    <span className="text-[9px] text-slate-500 font-normal mt-0.5 max-w-[120px] truncate">
                                      {selectedHardware.gpuType || `${selectedHardware.cpu} vCPU`}
                                    </span>
                                  )}
                                </div>
                              </div>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                {/* Help hint for single file */}
                {isSingle && !howtoHidden && (
                  <div className="px-4 py-2.5 bg-gradient-to-r from-blue-50/50 to-indigo-50/50 border-b border-blue-100/50 flex items-center justify-between">
                    <a
                      href="/docs/how-to-function"
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-center gap-2 text-xs text-blue-600 hover:text-blue-800 transition-colors"
                    >
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                      </svg>
                      Need help? Read our guide on creating functions
                    </a>
                    <button
                      type="button"
                      onClick={() => {
                        setHowtoHidden(true);
                        try { sessionStorage.setItem(HOWTO_HINT_KEY, "1"); } catch {}
                      }}
                      className="p-1 text-slate-400 hover:text-slate-600 rounded transition-colors"
                    >
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                      </svg>
                    </button>
                  </div>
                )}

                {/* Schema runner / inputs */}
                {active && langFor(active) === "python" && (
                  <div className="px-4 py-3 bg-gradient-to-r from-slate-50/80 to-white/80 border-b border-slate-100/80">
                    <SchemaRunner
                      schema={parsedInputsSchema}
                      uploadFile={uploadLocalFile}
                      renderControls={({ getPayload, submit }) => {
                        getPayloadRef.current = getPayload;
                        schemaSubmitRef.current = submit;
                        return null;
                      }}
                    />
                  </div>
                )}

                {/* Code editor */}
                <div className="relative" ref={editorContainerRef}>
                  {active ? (
                    showEditor ? (
                      <CodeEditor
                        value={contentFor(active)}
                        language={langFor(active)}
                        onChange={onChangeCode}
                        onSave={() => active && isDirty(active) ? saveFile(active) : push("No changes to save.", "info")}
                        height={isOverlay ? "calc(100vh - 200px)" : `${editorHeight}px`}
                      />
                    ) : (
                      <div style={{ height: `${editorHeight}px`, minHeight: "200px" }} className="bg-slate-50/50" />
                    )
                  ) : (
                    <div className="flex items-center justify-center bg-gradient-to-b from-slate-50/30 to-slate-100/30" style={{ height: `${editorHeight}px`, minHeight: "200px" }}>
                      <div className="text-center">
                        <div className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-slate-100/80 flex items-center justify-center">
                          <svg className="w-8 h-8 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                          </svg>
                        </div>
                        <p className="text-sm font-medium text-slate-500 mb-1">No file selected</p>
                        <p className="text-xs text-slate-400">Open or create a file to start editing</p>
                      </div>
                    </div>
                  )}
                </div>
                {/* Editor height resize handle */}
                {!isOverlay && (
                  <div
                    className={`h-2 cursor-row-resize flex items-center justify-center group hover:bg-slate-100/80 transition-colors ${isResizingEditor ? 'bg-slate-200/80' : ''}`}
                    onMouseDown={startResizingEditor}
                  >
                    <div className={`w-16 h-0.5 rounded-full transition-colors ${isResizingEditor ? 'bg-slate-400' : 'bg-slate-200 group-hover:bg-slate-400'}`} />
                  </div>
                )}
              </div>

              {/* Output section */}
              <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300">
                <RunOutput out={runOut} />
              </div>

              <RawLogsPane open={rawOpen} busRef={rawBusRef} />

              {/* Recent runs */}
              {activeProject?.id && (
                <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-slate-200/60 shadow-xl shadow-slate-200/30 overflow-hidden transition-all duration-300">
                  <RecentRunsCard
                    editorProjectId={String(activeProject.id)}
                    onOpenDetail={openRunDetail}
                  />
                </div>
              )}
            </section>
          </div>
        </div>
      </div>
    );
  };

  return (
    <>
      <Page fullBleed hideHeader>
      {/* Surface normale avec transition fluide */}
      <AnimatePresence mode="wait">
        {!stateLoading && !projectsLoading && !showWelcomeMenu && (
          <motion.div
            key={activePid || "editor"}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
            className="contents"
          >
            {renderEditorSurface(false)}
          </motion.div>
        )}
      </AnimatePresence>
      {/* Overlay plein écran */}
      {isFull && renderEditorSurface(true)}

      {/* ⬅️ Overlay de chargement pendant load/hydratation */}
      <AnimatePresence>
        {(projectsLoading || stateLoading) && (
          <motion.div
            key="loading-overlay"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.3, ease: "easeInOut" }}
            className="fixed inset-0 z-[200] flex items-center justify-center bg-gradient-to-br from-slate-50/95 via-white/95 to-slate-100/95 backdrop-blur-sm"
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.9, y: 10 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: -5 }}
              transition={{ duration: 0.35, ease: "easeOut", delay: 0.05 }}
              className="flex flex-col items-center gap-5"
            >
              {/* Functory logo spinner */}
              <motion.div
                className="relative w-16 h-16 flex items-center justify-center"
                animate={{ rotate: 360 }}
                transition={{ duration: 1.5, repeat: Infinity, ease: "linear" }}
              >
                <img
                  src={LogoImg}
                  alt="Loading"
                  className="w-12 h-12 object-contain"
                  style={{ filter: "brightness(0)" }}
                />
              </motion.div>

              {/* Loading text with animated dots */}
              <div className="flex flex-col items-center gap-2">
                <motion.p
                  className="text-sm font-medium text-slate-700"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: 0.2 }}
                >
                  Loading project
                  <motion.span
                    animate={{ opacity: [0, 1, 0] }}
                    transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
                  >
                    ...
                  </motion.span>
                </motion.p>
                <motion.p
                  className="text-xs text-slate-400"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: 0.35 }}
                >
                  Preparing your workspace
                </motion.p>
              </div>

              {/* Progress bar shimmer effect */}
              <motion.div
                initial={{ opacity: 0, width: 0 }}
                animate={{ opacity: 1, width: 160 }}
                transition={{ delay: 0.15, duration: 0.4 }}
                className="h-1 bg-slate-200 rounded-full overflow-hidden"
              >
                <motion.div
                  className="h-full bg-slate-900 rounded-full"
                  animate={{
                    x: ["-100%", "200%"],
                  }}
                  transition={{
                    duration: 1.5,
                    repeat: Infinity,
                    ease: "easeInOut",
                  }}
                  style={{ width: "50%" }}
                />
              </motion.div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Menu de bienvenue pour créer le premier projet */}
      <AnimatePresence>
        {showWelcomeMenu && !projectsLoading && (
          <WelcomeProjectMenu
            onCreateProject={handleCreateFirstProject}
            onOpenGitHubImport={() => setShowGitHubImportModal(true)}
            isCreating={isCreatingFirstProject}
          />
        )}
      </AnimatePresence>

      {/* GitHub Import Modal */}
      <GitHubImportModal
        isOpen={showGitHubImportModal}
        onClose={() => setShowGitHubImportModal(false)}
        onImportComplete={handleGitHubImportComplete}
        jwt={jwt}
      />

      <AnimatePresence>
        {newProjOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="absolute inset-0 bg-black/50 backdrop-blur-sm"
              onClick={() => { setNewProjOpen(false); setNewProjName(""); setNameError(""); }}
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 20 }}
              transition={{ type: "spring", damping: 25, stiffness: 300 }}
              className="relative w-full max-w-md bg-white rounded-2xl shadow-2xl border border-slate-200/60 overflow-hidden"
            >
              {/* Header */}
              <div className="px-6 py-5 border-b border-slate-100 bg-gradient-to-r from-slate-50 to-white">
                <div className="flex items-center gap-4">
                  <motion.div
                    initial={{ rotate: -180, scale: 0 }}
                    animate={{ rotate: 0, scale: 1 }}
                    transition={{ type: "spring", damping: 15, stiffness: 200, delay: 0.1 }}
                    className="p-2.5 bg-slate-900 rounded-xl text-white shadow-lg shadow-slate-900/25"
                  >
                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                    </svg>
                  </motion.div>
                  <div>
                    <motion.h3
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.15 }}
                      className="text-lg font-bold text-slate-900"
                    >
                      Create New Project
                    </motion.h3>
                    <motion.p
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.2 }}
                      className="text-xs text-slate-500"
                    >
                      Start building something amazing
                    </motion.p>
                  </div>
                  <motion.button
                    initial={{ opacity: 0, scale: 0 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ delay: 0.25 }}
                    whileHover={{ scale: 1.1, rotate: 90 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => { setNewProjOpen(false); setNewProjName(""); setNameError(""); }}
                    className="ml-auto p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                  >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                    </svg>
                  </motion.button>
                </div>
              </div>

              {/* Body */}
              <div className="px-6 py-6 space-y-6">
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.2 }}
                >
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                    Project Name
                  </label>
                  <div className="relative">
                    <motion.input
                      animate={nameError ? { x: [0, -6, 6, -4, 4, -2, 2, 0] } : {}}
                      transition={{ duration: 0.4, ease: "easeInOut" }}
                      className={`w-full bg-slate-50 border-2 rounded-xl px-4 py-3 text-sm font-medium text-slate-900 placeholder:text-slate-400 focus:outline-none focus:bg-white transition-all duration-200 ${
                        nameError
                          ? "border-red-400 focus:border-red-500 bg-red-50/50"
                          : "border-slate-200 focus:border-slate-900"
                      }`}
                      value={newProjName}
                      onChange={handleNameChange}
                      onKeyDown={(e) => { if (e.key === "Enter" && !nameError && newProjName.trim()) createProjectUI(); if (e.key === "Escape") { setNewProjOpen(false); setNewProjName(""); setNameError(""); } }}
                      placeholder="my-awesome-project"
                      autoFocus
                    />
                    <AnimatePresence mode="wait">
                      {nameError && (
                        <motion.div
                          initial={{ opacity: 0, y: -8, scale: 0.95 }}
                          animate={{ opacity: 1, y: 0, scale: 1 }}
                          exit={{ opacity: 0, y: -4, scale: 0.95 }}
                          transition={{ type: "spring", stiffness: 500, damping: 30 }}
                          className="absolute right-3 top-1/2 -translate-y-1/2"
                        >
                          <motion.div
                            animate={{ rotate: [0, -10, 10, -5, 5, 0] }}
                            transition={{ duration: 0.5, delay: 0.1 }}
                            className="p-1.5 bg-red-100 rounded-lg"
                          >
                            <svg className="w-4 h-4 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                            </svg>
                          </motion.div>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                  <AnimatePresence mode="wait">
                    {nameError && (
                      <motion.p
                        initial={{ opacity: 0, height: 0, y: -4 }}
                        animate={{ opacity: 1, height: "auto", y: 0 }}
                        exit={{ opacity: 0, height: 0, y: -4 }}
                        transition={{ type: "spring", stiffness: 400, damping: 25 }}
                        className="mt-2 text-xs font-medium text-red-500 flex items-center gap-1.5 overflow-hidden"
                      >
                        <motion.span
                          initial={{ scale: 0 }}
                          animate={{ scale: 1 }}
                          transition={{ type: "spring", stiffness: 500, damping: 20, delay: 0.1 }}
                          className="inline-flex items-center justify-center w-4 h-4 bg-red-100 rounded-full"
                        >
                          <span className="text-red-500 text-[10px] font-bold">!</span>
                        </motion.span>
                        {nameError}
                      </motion.p>
                    )}
                  </AnimatePresence>
                </motion.div>

                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.25 }}
                >
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
                    Project Type
                  </label>
                  <div className="grid grid-cols-2 gap-4">
                    <motion.button
                      type="button"
                      onClick={() => setNewProjKind("single")}
                      whileHover={{ scale: 1.02, y: -2 }}
                      whileTap={{ scale: 0.98 }}
                      className={`group relative p-5 rounded-2xl border-2 transition-all duration-300 text-left overflow-hidden ${
                        newProjKind === "single"
                          ? "border-slate-900 bg-slate-900 text-white shadow-lg shadow-slate-900/25"
                          : "border-slate-200 hover:border-slate-300 hover:shadow-md bg-white"
                      }`}
                    >
                      <motion.div
                        animate={{ scale: newProjKind === "single" ? [1, 1.2, 1] : 1 }}
                        transition={{ duration: 0.3 }}
                        className="text-3xl mb-3"
                      >
                        📝
                      </motion.div>
                      <div className={`text-sm font-bold ${newProjKind === "single" ? "text-white" : "text-slate-900"}`}>
                        Single File
                      </div>
                      <div className={`text-xs mt-1 ${newProjKind === "single" ? "text-slate-300" : "text-slate-500"}`}>
                        Quick scripts & functions
                      </div>
                      {newProjKind === "single" && (
                        <motion.div
                          initial={{ scale: 0 }}
                          animate={{ scale: 1 }}
                          className="absolute top-3 right-3"
                        >
                          <svg className="w-5 h-5 text-white" fill="currentColor" viewBox="0 0 20 20">
                            <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                          </svg>
                        </motion.div>
                      )}
                    </motion.button>
                    <motion.button
                      type="button"
                      onClick={() => setNewProjKind("multi")}
                      whileHover={{ scale: 1.02, y: -2 }}
                      whileTap={{ scale: 0.98 }}
                      className={`group relative p-5 rounded-2xl border-2 transition-all duration-300 text-left overflow-hidden ${
                        newProjKind === "multi"
                          ? "border-slate-900 bg-slate-900 text-white shadow-lg shadow-slate-900/25"
                          : "border-slate-200 hover:border-slate-300 hover:shadow-md bg-white"
                      }`}
                    >
                      <motion.div
                        animate={{ scale: newProjKind === "multi" ? [1, 1.2, 1] : 1 }}
                        transition={{ duration: 0.3 }}
                        className="text-3xl mb-3"
                      >
                        📁
                      </motion.div>
                      <div className={`text-sm font-bold ${newProjKind === "multi" ? "text-white" : "text-slate-900"}`}>
                        Multi File
                      </div>
                      <div className={`text-xs mt-1 ${newProjKind === "multi" ? "text-slate-300" : "text-slate-500"}`}>
                        Complex projects
                      </div>
                      {newProjKind === "multi" && (
                        <motion.div
                          initial={{ scale: 0 }}
                          animate={{ scale: 1 }}
                          className="absolute top-3 right-3"
                        >
                          <svg className="w-5 h-5 text-white" fill="currentColor" viewBox="0 0 20 20">
                            <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                          </svg>
                        </motion.div>
                      )}
                    </motion.button>
                  </div>

                  {/* GitHub Import Option */}
                  <motion.button
                    type="button"
                    onClick={() => {
                      setNewProjOpen(false);
                      setNewProjName("");
                      setNameError("");
                      setShowGitHubImportModal(true);
                    }}
                    whileHover={{ scale: 1.01, y: -2 }}
                    whileTap={{ scale: 0.99 }}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.35 }}
                    className="w-full mt-4 group relative p-4 rounded-2xl border-2 border-dashed border-slate-300 hover:border-slate-400 bg-white hover:bg-slate-50 transition-all duration-300 text-left overflow-hidden"
                  >
                    <div className="flex items-center gap-4">
                      <div className="p-2.5 bg-slate-900 rounded-xl text-white">
                        <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                          <path fillRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" clipRule="evenodd" />
                        </svg>
                      </div>
                      <div className="flex-1">
                        <div className="text-sm font-bold text-slate-900">Import from GitHub</div>
                        <div className="text-xs text-slate-500">
                          Analyze a repo and create a Functory function
                        </div>
                      </div>
                      <motion.div
                        initial={{ x: 0 }}
                        whileHover={{ x: 4 }}
                        className="text-slate-400"
                      >
                        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                        </svg>
                      </motion.div>
                    </div>
                  </motion.button>
                </motion.div>
              </div>

              {/* Footer */}
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.3 }}
                className="px-6 py-4 border-t border-slate-100 bg-slate-50/80 flex items-center justify-end gap-3"
              >
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  className="px-5 py-2.5 text-sm font-medium text-slate-600 hover:text-slate-900 hover:bg-slate-200 rounded-xl transition-all duration-200"
                  onClick={() => { setNewProjOpen(false); setNewProjName(""); setNameError(""); }}
                  type="button"
                >
                  Cancel
                </motion.button>
                <motion.button
                  whileHover={!nameError && newProjName.trim() ? { scale: 1.03, y: -1 } : {}}
                  whileTap={!nameError && newProjName.trim() ? { scale: 0.97 } : {}}
                  className={`group relative inline-flex items-center gap-2 px-6 py-2.5 text-sm font-semibold rounded-xl transition-all duration-300 overflow-hidden ${
                    nameError || !newProjName.trim()
                      ? "text-slate-400 bg-slate-200 cursor-not-allowed"
                      : "text-white bg-slate-900 shadow-lg shadow-slate-900/25 hover:shadow-xl hover:shadow-slate-900/30"
                  }`}
                  onClick={createProjectUI}
                  disabled={!!nameError || !newProjName.trim()}
                  type="button"
                >
                  {!nameError && newProjName.trim() && (
                    <span className="absolute inset-0 bg-gradient-to-r from-slate-800 via-slate-700 to-slate-800 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                  )}
                  <motion.svg
                    className="relative w-4 h-4"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    animate={!nameError && newProjName.trim() ? {} : { opacity: 0.5 }}
                    whileHover={!nameError && newProjName.trim() ? { rotate: 90 } : {}}
                    transition={{ duration: 0.2 }}
                  >
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                  </motion.svg>
                  <span className="relative">Create Project</span>
                </motion.button>
              </motion.div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Modal de renommage */}
      {renameOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setRenameOpen(false)} />
          <div className="relative w-full max-w-md bg-white rounded-2xl shadow-2xl border border-slate-200/60 overflow-hidden">
            {/* Header */}
            <div className="px-6 py-5 border-b border-slate-100 bg-gradient-to-r from-slate-50 to-white">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-gradient-to-br from-amber-500 to-orange-500 rounded-xl text-white shadow-lg shadow-amber-500/25">
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                  </svg>
                </div>
                <div>
                  <h3 className="text-lg font-bold text-slate-900">Rename Project</h3>
                  <p className="text-xs text-slate-500">Give your project a new name</p>
                </div>
              </div>
            </div>

            {/* Body */}
            <div className="px-6 py-5">
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                Project Name
              </label>
              <input
                className="w-full bg-white border border-slate-200 rounded-xl px-4 py-3 text-sm font-medium text-slate-900 placeholder:text-slate-300 focus:outline-none focus:ring-2 focus:ring-amber-500/20 focus:border-amber-500 transition-all"
                value={renameName}
                onChange={(e) => setRenameName(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && renameName.trim()) {
                    (async () => {
                      try {
                        if (useRemote) {
                          await remoteStore.renameProject(activeProject.id, renameName.trim(), { jwt });
                          setProjectsState(await remoteStore.listProjects({ jwt }));
                        } else {
                          lsStore.renameProject(activeProject.id, renameName.trim());
                          setProjectsState(lsStore.listProjects());
                        }
                        push("Project renamed successfully!", "success");
                        setRenameOpen(false);
                      } catch (e) {
                        push(e?.message || "Rename failed", "error");
                      }
                    })();
                  }
                  if (e.key === "Escape") setRenameOpen(false);
                }}
                placeholder="my-project-name"
                autoFocus
              />
              <p className="mt-2 text-xs text-slate-400">
                Current: <span className="font-medium text-slate-600">{activeProject?.name}</span>
              </p>
            </div>

            {/* Footer */}
            <div className="px-6 py-4 border-t border-slate-100 bg-slate-50/50 flex items-center justify-end gap-3">
              <button
                className="px-4 py-2 text-sm font-medium text-slate-600 hover:text-slate-800 hover:bg-slate-100 rounded-lg transition-all"
                onClick={() => setRenameOpen(false)}
                type="button"
              >
                Cancel
              </button>
              <button
                className="inline-flex items-center gap-1.5 px-5 py-2 text-sm font-semibold text-white bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-600 hover:to-orange-600 rounded-xl transition-all shadow-lg shadow-amber-500/25 disabled:opacity-50 disabled:cursor-not-allowed"
                onClick={async () => {
                  if (!renameName.trim()) return;
                  try {
                    if (useRemote) {
                      await remoteStore.renameProject(activeProject.id, renameName.trim(), { jwt });
                      setProjectsState(await remoteStore.listProjects({ jwt }));
                    } else {
                      lsStore.renameProject(activeProject.id, renameName.trim());
                      setProjectsState(lsStore.listProjects());
                    }
                    push("Project renamed successfully!", "success");
                    setRenameOpen(false);
                  } catch (e) {
                    push(e?.message || "Rename failed", "error");
                  }
                }}
                disabled={!renameName.trim() || renameName.trim() === activeProject?.name}
                type="button"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
                Rename
              </button>
            </div>
          </div>
        </div>
      )}

      {pubOpen && (
        <PublishModal
          open
          onClose={() => !pubBusy && setPubOpen(false)}
          // 🔑 ID du projet éditeur
          repoId={String(activeProject?.id || "")}
          // 🔧 Entrypoint deviné (même heuristique que pour Run), déjà résolu dans pubEntrypoint
          entrypoint={pubEntrypoint}
          // 🔐 JWT pour l'authentification
          jwt={jwt}
          // 🧠 Code pour le pricing intelligent
          code={contentFor(pubEntrypoint) || contentFor("main.py") || ""}
          pyproject={contentFor("pyproject.toml") || ""}
          initial={{
            name: (activeProject?.name || "My-Function"),
            // 📝 Pré-rempli depuis le docstring/commentaires de def main(...)
            description: pubDesc || "",
            tagsCsv: "",
            marginPerSec: 0,
            fixedFee: 0,
          }}
        />
      )}

      {/* Model Caching Activation Modal */}
      {modelCaching.showModal && (
        <ModelCachingModal
          open
          onClose={modelCaching.handleCloseModal}
          onConfirm={modelCaching.handleEnable}
          analysis={modelCaching.analysis}
          projectName={activeProject?.name || "this project"}
        />
      )}
    </Page>

      {/* Run detail sheet */}
      <RunDetailSheet
        open={runSheetOpen}
        onClose={() => setRunSheetOpen(false)}
        runId={runSheetId}
        data={runSheetData}
        loading={runSheetLoading}
      />

      {/* Editor-specific notification system */}
      <NotificationContainer />
    </>
  );
}


function reconcileFsIntoState({ snapFiles = {}, currentSaved = {} }) {
  const nextSaved = {};
  for (const [p, meta] of Object.entries(snapFiles)) {
    if (typeof meta?.content === "string") {
      nextSaved[p] = {
        content: meta.content,
        lang: langFor(p),
        updatedAt: meta.mtime || nowIso(),
      };
    } else if (currentSaved[p]) {
      // pas de contenu renvoyé (binaire/limite) → on conserve l’existant si on l’a
      nextSaved[p] = currentSaved[p];
    }
  }
  return nextSaved;
}

// ====== Import util: pyproject.toml → meta (python + requirements) ======
function importMetaFromPyproject(tomlText = "") {
  try {
    const txt = String(tomlText || "");
    // extrait requires-python = "<specifier>"
    let python = null;
    const pyMatch = txt.match(/^\s*requires-python\s*=\s*"(.*?)"\s*$/m);
    if (pyMatch) {
      // on récupère le premier X.Y.Z si présent, sinon on garde la chaîne telle quelle
      const m2 = (pyMatch[1] || "").match(/(\d+\.\d+\.\d+)/);
      python = m2 ? m2[1] : (pyMatch[1] || "").trim();
    }
    // extrait dependencies = [ "pkg==ver", "name", ... ]
    const deps = [];
    const depBlock = txt.match(/^\s*dependencies\s*=\s*\[(.*?)\]\s*$/ms);
    if (depBlock) {
      let inner = depBlock[1] || "";
      // retire commentaires #... en fin de ligne
      inner = inner.replace(/#[^\n]*$/gm, "");
      const items = inner.match(/"([^"]+)"/g) || [];
      for (const it of items) {
        const raw = it.replace(/^"/, "").replace(/"$/, "").trim();
        if (!raw) continue;
        const m = raw.match(/^([A-Za-z0-9._\-]+)(==(.+))?$/);
        if (m) {
          deps.push({ name: m[1], version: m[3] || "" });
        } else {
          // si format non "pkg==ver", on prend juste le nom
          deps.push({ name: raw, version: "" });
        }
      }
    }
    // ---- [tool.functory] : hardware ----
    let hardware = null;
    const toolBlock = txt.match(/\[tool\.functory\]([\s\S]*?)(?=\n\[[^\]]+\]|\s*$)/m);
    if (toolBlock) {
      const body = toolBlock[1] || "";
      const grabStr = (key) => {
        const m = body.match(new RegExp(`^\\s*${key}\\s*=\\s*"(.*?)"\\s*$`, "m"));
        return m ? m[1].trim() : null;
      };
      const grabNum = (key) => {
        const m = body.match(new RegExp(`^\\s*${key}\\s*=\\s*([0-9.]+)\\s*$`, "m"));
        return m ? Number(m[1]) : null;
      };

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
    
  } catch {
    return null;
  }
}

// ====== Applique l'import meta depuis un pyproject présent dans un dictionnaire saved ======
function applyMetaFromPyprojectIfPresent(
  projectId,
  savedDict = {},
  { clearReqUI = true, hardOverride = true } = {}
) {
  try {
    const pyproj = savedDict["pyproject.toml"]?.content ?? "";
    if (!pyproj) return false;

    const imported = importMetaFromPyproject(pyproj);
    if (!imported) return false;

    // Meta actuel du projet
    const current = getProjectMeta(projectId) || {};

    // Source de vérité = TOML
    const reqs = hardOverride
      ? (imported.requirements || [])
      : (imported.requirements ?? current.requirements ?? []);

    const next = {
      ...current,
      python: hardOverride
        ? (imported.python || "")
        : (imported.python ?? current.python ?? ""),
      requirements: reqs,
      hardware: hardOverride
        ? (imported.hardware || null)
        : (imported.hardware ?? current.hardware ?? null),
    };

    // Reconstruire reqUI avec les dépendances importées pré-validées
    // (si elles sont dans le TOML avec name==version, elles étaient valides au moment de la sauvegarde)
    if (clearReqUI) {
      const pkgsHints = {};
      const pkgsValid = {};
      for (let i = 0; i < reqs.length; i++) {
        const r = reqs[i] || {};
        const hasName = Boolean((r.name || "").trim());
        const hasVersion = Boolean((r.version || "").trim());
        // Marquer comme valide si nom ET version sont présents (vient du TOML validé)
        pkgsHints[i] = { name: null, version: null };
        pkgsValid[i] = { name: hasName && hasVersion, version: hasName && hasVersion };
      }
      next.reqUI = {
        hints: { python: null, pkgs: pkgsHints },
        valid: { python: Boolean((next.python || "").trim()), pkgs: pkgsValid },
      };
    }

    // Détection de changement
    const before = JSON.stringify({
      python: current.python ?? "",
      requirements: current.requirements ?? [],
      hardware: current.hardware ?? null,
    });
    const after = JSON.stringify({
      python: next.python ?? "",
      requirements: next.requirements ?? [],
      hardware: next.hardware ?? null,
    });
    const changed = before !== after;

    // Persist
    setProjectMeta(projectId, next);

    return changed;
  } catch {
    return false;
  }
}

