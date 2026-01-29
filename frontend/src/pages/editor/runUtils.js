// src/pages/editor/runUtils.js
// Pile utilitaire partagée entre Editor, PublicFunctionPage et RunsPage:
// - postSSE (fetch + XHR fallback)
// - pickUserLog (filtrage des logs pendant le stream)
// - collapseDepsInLogs (compaction des logs non-stream)
// - extractFunctionReturnFromText (extraction du _sk_func_return depuis du texte)
// - isLikelySSEDump / parseSSEDump / normalizeLogsForDisplay / extractFunctionReturn
// - extraction robuste depuis dumps SSE + JSON échappés / double-encodés

import { backendURL } from "@/lib/config";

// Active les logs de debug SSE si window.__DEBUG_SSE__ = true
const DEBUG_SSE =
  typeof window !== "undefined" && !!window.__DEBUG_SSE__;

/* -------------------- Helpers génériques -------------------- */

function _log(...args) {
  if (DEBUG_SSE) console.log("[runUtils]", ...args);
}

// JSON.parse tolérant (gère JSON échappé \" \\n, etc.)
function tryParseJsonRelaxed(str) {
  if (str == null) return null;
  const s = String(str);
  try { return JSON.parse(s); } catch {}
  if (s.includes('\\"') || s.includes("\\n") || s.includes("\\\\")) {
    try {
      const unescaped = s
        .replace(/\\\\/g, "\\")   // \\  -> \
        .replace(/\\"/g, '"')     // \" -> "
        .replace(/\\n/g, "\n");   // \n -> newline
      return JSON.parse(unescaped);
    } catch {}
  }
  return null;
}

// Parse "profond" : retente si JSON.parse retourne une chaîne double-encodée
function deepParseJson(str, depth = 0) {
  if (str == null) return null;
  if (depth > 3) return null;
  let s = String(str);

  // 1) tentative directe
  try {
    const v1 = JSON.parse(s);
    if (v1 && typeof v1 === "object") return v1;
    if (typeof v1 === "string") {
      // 2) si c'est une chaîne qui contient du JSON, retente
      const v2 = deepParseJson(v1, depth + 1);
      if (v2 && typeof v2 === "object") return v2;
    }
  } catch {}

  // 3) déséchappage léger puis re-tentative
  if (s.includes('\\"') || s.includes("\\n") || s.includes("\\\\")) {
    if (s.startsWith('"') && s.endsWith('"')) s = s.slice(1, -1);
    const un = s.replace(/\\\\/g, "\\").replace(/\\"/g, '"').replace(/\\n/g, "\n");
    try {
      const v3 = JSON.parse(un);
      if (v3 && typeof v3 === "object") return v3;
      if (typeof v3 === "string") {
        const v4 = deepParseJson(v3, depth + 1);
        if (v4 && typeof v4 === "object") return v4;
      }
    } catch {}
  }

  return null;
}

// Remonte un éventuel function_return depuis un objet "final" typique
function pickFunctionReturnFromFinal(obj) {
  if (!obj || typeof obj !== "object") return null;
  return (
    obj?.meta?.function_return ??
    obj?.raw?.function_return ??
    obj?.function_return ??
    null
  );
}

// --- petit helper anti-buffering
function _withBuster(path) {
  const sep = path.includes("?") ? "&" : "?";
  return `${path}${sep}x-buster=${Date.now()}&x-accel-buffering=off&no_buffering=1`;
}

/* -------------------- Transports SSE -------------------- */

// --- Transport 1: fetch() + ReadableStream
async function _postSSE_fetch(path, body, { apiKey, signal, onEvent, onFirstByte, onRawChunk }) {
  const r = await fetch(backendURL(_withBuster(path)), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": apiKey || "",
      "Accept": "text/event-stream",
      "Cache-Control": "no-cache, no-transform",
      "Pragma": "no-cache",
    },
    cache: "no-store",
    body: JSON.stringify(body || {}),
    signal,
  });
  if (!r.ok) {
    const txt = await r.text().catch(() => "");
    throw new Error(`HTTP ${r.status} ${txt}`);
  }
  if (!r.body) throw new Error("SSE response has no body");

  const reader = r.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let sawFirst = false;
  let final = null;

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    if (!value) continue;
    if (!sawFirst) { sawFirst = true; try { onFirstByte && onFirstByte(); } catch {} }
    const raw = decoder.decode(value, { stream: true });
    try { onRawChunk && onRawChunk(raw); } catch {}
    buf += raw.replace(/\r\n/g, "\n");
    let idx;
    while ((idx = buf.indexOf("\n\n")) !== -1) {
      const frame = buf.slice(0, idx);
      buf = buf.slice(idx + 2);
      const lines = frame.split("\n");
      const dataLines = [];
      for (const ln of lines) {
        if (!ln || ln.startsWith(":")) continue;
        if (ln.startsWith("data:")) dataLines.push(ln.slice(5).trimStart());
      }
      if (!dataLines.length) continue;
      const joined = dataLines.join("\n");
      const parsed = tryParseJsonRelaxed(joined);
      const payload = typeof parsed === "string" ? deepParseJson(parsed) : parsed;
      if (!payload || typeof payload !== "object") continue;
      const typ = payload?.type;
      const data = payload?.data ?? {};
      if (typ === "event") { try { onEvent && onEvent(data); } catch {} }
      else if (typ === "final" || typ === "result") {
       // Modal ancien format: {"type": "result", "result": {...}}
       // Modal nouveau format: {"type": "final", "data": {...}}
       // Cluster: {"type": "final", "data": {...}}
       if (typ === "result") {
         // Ancien format Modal: résultat dans payload.result
         final = payload.result || data;
       } else {
         // Nouveau format: résultat dans payload.data
         final = data;
       }
     }
      // 🔧 Support Modal streaming events: type="log" ou type="stage"
      else if (typ === "log" || typ === "stage") {
        try { onEvent && onEvent(payload); } catch {}
      }
      // 🔧 Support raw cluster events (no "type" wrapper)
      // Cluster sends: {"stage":"running","msg":"hello"} directly
      else if (!typ && (payload.stage || payload.msg || payload.stdout || payload.stderr || payload.text || payload.line)) {
        try { onEvent && onEvent(payload); } catch {}
      }
      // 🔧 Handle "init" event with run_id from gateway
      else if (typ === "init" && payload.run_id) {
        try { onEvent && onEvent(payload); } catch {}
      }
    }
  }
  if (final == null) throw new Error("SSE ended without 'final'");
  return final;
}

// --- Transport 2: XHR + onprogress
function _postSSE_xhr(path, body, { apiKey, signal, onEvent, onFirstByte, onRawChunk }) {
  return new Promise((resolve, reject) => {
    const url = backendURL(_withBuster(path));
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url, true);
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.setRequestHeader("X-API-Key", apiKey || "");
    xhr.setRequestHeader("Accept", "text/event-stream");
    xhr.setRequestHeader("Cache-Control", "no-cache, no-transform");
    xhr.setRequestHeader("Pragma", "no-cache");

    let buf = "";
    let lastLen = 0;
    let sawFirst = false;
    let final = null;

    const parseChunk = (chunk) => {
      try { onRawChunk && onRawChunk(chunk); } catch {}
      if (!chunk) return;
      buf += chunk.replace(/\r\n/g, "\n");
      let idx;
      while ((idx = buf.indexOf("\n\n")) !== -1) {
        const frame = buf.slice(0, idx);
        buf = buf.slice(idx + 2);
        const lines = frame.split("\n");
        const dataLines = [];
        for (const ln of lines) {
          if (!ln || ln.startsWith(":")) continue;
          if (ln.startsWith("data:")) dataLines.push(ln.slice(5).trimStart());
        }
        if (!dataLines.length) continue;
        const joined = dataLines.join("\n");
        const parsed = tryParseJsonRelaxed(joined);
        const payload = typeof parsed === "string" ? deepParseJson(parsed) : parsed;
        if (!payload || typeof payload !== "object") continue;
        const typ = payload?.type;
        const data = payload?.data ?? {};
        if (typ === "event") { onEvent?.(data); }
        else if (typ === "final" || typ === "result") {
         // Modal ancien format: {"type": "result", "result": {...}}
         // Modal nouveau format: {"type": "final", "data": {...}}
         if (typ === "result") {
           final = payload.result || data;
         } else {
           final = data;
         }
       }
        // 🔧 Support Modal streaming events: type="log" ou type="stage"
        else if (typ === "log" || typ === "stage") {
          onEvent?.(payload);
        }
        // 🔧 Support raw cluster events (no "type" wrapper)
        else if (!typ && (payload.stage || payload.msg || payload.stdout || payload.stderr || payload.text || payload.line)) {
          onEvent?.(payload);
        }
        // 🔧 Handle "init" event with run_id from gateway
        else if (typ === "init" && payload.run_id) {
          onEvent?.(payload);
        }
      }
    };

    xhr.onprogress = () => {
      if (!sawFirst) { sawFirst = true; try { onFirstByte && onFirstByte(); } catch {} }
      const text = xhr.responseText || "";
      if (text.length > lastLen) {
        const chunk = text.slice(lastLen);
        lastLen = text.length;
        parseChunk(chunk);
      }
    };
    xhr.onload = () => {
      const text = xhr.responseText || "";
      if (text.length > lastLen) parseChunk(text.slice(lastLen));
      if (final == null) final = { ok: true };
      resolve(final);
    };
    xhr.onerror = () => reject(new Error("Network error"));
    xhr.onabort  = () => reject(new DOMException("Aborted", "AbortError"));
    if (signal) {
      if (signal.aborted) { xhr.abort(); return reject(new DOMException("Aborted", "AbortError")); }
      signal.addEventListener("abort", () => { try { xhr.abort(); } catch {} });
    }
    try { xhr.send(JSON.stringify(body || {})); }
    catch (e) { reject(e); }
  });
}

// --- Sélecteur de transport (fetch → fallback XHR si 1er octet jamais reçu)
async function postSSE(path, body, opts = {}, handlers = {}) {
  let sawFirst = false;
  const h = { ...handlers, onFirstByte: () => { sawFirst = true; try { handlers.onFirstByte?.(); } catch {} } };
  try {
    return await _postSSE_fetch(path, body, { ...opts, ...h });
  } catch (e) {
    if (!sawFirst) return await _postSSE_xhr(path, body, { ...opts, ...handlers });
    throw e;
  }
}

/* -------------------- Extraction du résultat -------------------- */

// ---- Extraction du "function return" depuis du texte brut (stdout/logs)
function extractFunctionReturnFromText(txt = "") {
  if (!txt) return null;
  const s = String(txt);

  // 0) Si c'est visiblement un dump SSE → passer par le parseur dédié
  if (isLikelySSEDump(s)) {
    const fromSSE = extractFunctionReturnFromSSEDump(s);
    if (fromSSE != null) return fromSSE;
  }

  // 1) ligne par ligne (JSON pur ou JSON échappé)
  const lines = s.split(/\r?\n/);
  for (let i = lines.length - 1; i >= 0; i--) {
    const raw = lines[i].trim();
    if (!raw) continue;
    if (!raw.includes("_sk_func_return") && !raw.includes('\\"_sk_func_return\\"')) continue;

    // a) payloads "data: <json>"
    const m = raw.match(/^\s*data\s*:\s*(.*)$/i);
    const candidate = m ? m[1] : raw;

    const obj = deepParseJson(candidate) || tryParseJsonRelaxed(candidate);
    if (obj && typeof obj === "object" && Object.prototype.hasOwnProperty.call(obj, "_sk_func_return")) {
      _log("extractFunctionReturnFromText: hit (line/relaxed)");
      return obj["_sk_func_return"];
    }

    // b) extraction d’un bloc équilibré après "_sk_func_return":
    const idxKey = Math.max(raw.lastIndexOf('"_sk_func_return"'), raw.lastIndexOf('\\"_sk_func_return\\"'));
    if (idxKey !== -1) {
      const braceStart = raw.indexOf("{", idxKey);
      if (braceStart !== -1) {
        let depth = 0, j = braceStart;
        for (; j < raw.length; j++) {
          if (raw[j] === "{") depth++;
          else if (raw[j] === "}") { depth--; if (depth === 0) { j++; break; } }
        }
        if (depth === 0) {
          const candidateObj = raw.slice(braceStart, j);
          const un = candidateObj.replace(/\\\\/g, "\\").replace(/\\"/g, '"').replace(/\\n/g, "\n");
          try {
            const o = JSON.parse(`{"_sk_func_return": ${un}}`);
            if (o && typeof o === "object" && o._sk_func_return != null) return o._sk_func_return;
          } catch {}
        }
      }
    }
  }

  // 2) fallback: cherche des blobs { ... } (brutal mais efficace)
  const blobs = s.match(/\{[\s\S]*?\}/g) || [];
  for (let i = blobs.length - 1; i >= 0; i--) {
    const b = blobs[i];
    if (!b.includes("_sk_func_return") && !b.includes('\\"_sk_func_return\\"')) continue;
    const obj = deepParseJson(b) || tryParseJsonRelaxed(b);
    if (obj && typeof obj === "object" && Object.prototype.hasOwnProperty.call(obj, "_sk_func_return")) {
      _log("extractFunctionReturnFromText: hit (blob scan)");
      return obj["_sk_func_return"];
    }
  }

  return null;
}

// ---- Extraction depuis un dump SSE (texte “data: {..}\n\n”)
function extractFunctionReturnFromSSEDump(t = "") {
  const { events, finals } = parseSSEDump(t);

  // 1) Cherche en priorité dans les finals (meta/raw/function_return)
  for (let i = finals.length - 1; i >= 0; i--) {
    const fr = pickFunctionReturnFromFinal(finals[i]);
    if (fr != null) {
      _log("extractFunctionReturnFromSSEDump: final.function_return found");
      return fr;
    }
  }

  // 2) Sinon, scanne leurs logs / stdout
  for (let i = finals.length - 1; i >= 0; i--) {
    const f = finals[i];
    const text =
      (typeof f?.logs === "string" && f.logs) ||
      (typeof f?.raw?.stdout === "string" && f.raw.stdout) ||
      (typeof f?.result_stdout === "string" && f.result_stdout) ||
      "";
    if (text) {
      const fr = extractFunctionReturnFromText(text);
      if (fr != null) {
        _log("extractFunctionReturnFromSSEDump: found in final.logs/stdout");
        return fr;
      }
    }
  }

  // 3) À défaut, concatène les messages des events et tente l’extraction
  if (events.length) {
    const buf = [];
    for (const e of events) {
      const line =
        (typeof e?.msg === "string" && e.msg) ||
        (typeof e?.stdout === "string" && e.stdout) ||
        (typeof e?.stderr === "string" && e.stderr) ||
        (typeof e?.text === "string" && e.text) ||
        "";
      if (line) buf.push(line);
    }
    if (buf.length) {
      const fr = extractFunctionReturnFromText(buf.join("\n"));
      if (fr != null) {
        _log("extractFunctionReturnFromSSEDump: found in events");
        return fr;
      }
    }
  }

  return null;
}

// Extraction robuste du return, quel que soit le format passé
function extractFunctionReturn(val) {
  if (val == null) return null;

  // objets: divers chemins possibles
  if (typeof val === "object" && !Array.isArray(val)) {
    // artefact direct
    if (val._sk_file) return val._sk_file;

    // s3file-like
    if (val._type && (val.url || val.presigned_url)) return val;

    // payload direct {_sk_func_return: ...}
    if (Object.prototype.hasOwnProperty.call(val, "_sk_func_return")) {
      return val._sk_func_return;
    }

    // finals-like: meta/raw/function_return
    const fromFinal = pickFunctionReturnFromFinal(val);
    if (fromFinal != null) return fromFinal;

    // 🔎 fallback ciblés sur des champs texte connus
    const tryText = (t) => {
      if (!t) return null;
      if (isLikelySSEDump(t)) {
        const fr = extractFunctionReturnFromSSEDump(t);
        if (fr != null) return fr;
      }
      return extractFunctionReturnFromText(t);
    };

    // result / logs / raw.stdout / raw.result_stdout
    const fromResult = tryText(val.result);
    if (fromResult != null) return fromResult;

    const fromLogs = tryText(val.logs);
    if (fromLogs != null) return fromLogs;

    const fromStdout = tryText(val?.raw?.stdout);
    if (fromStdout != null) return fromStdout;

    const fromResultStdout = tryText(val?.raw?.result_stdout);
    if (fromResultStdout != null) return fromResultStdout;

    // ❌ surtout PAS: return val;
    // Si rien de clair, on dit "rien trouvé".
    return null;
  }

  if (typeof val === "string") {
    if (isLikelySSEDump(val)) {
      const fromSSE = extractFunctionReturnFromSSEDump(val);
      if (fromSSE != null) return fromSSE;
    }
    const fromText = extractFunctionReturnFromText(val);
    if (fromText != null) return fromText;
    const maybeJson = deepParseJson(val) || tryParseJsonRelaxed(val);
    if (maybeJson != null) return extractFunctionReturn(maybeJson);
  }
  return null;
}

/* -------------------- Filtrage de logs -------------------- */

// --- SSE log filtering: garder seulement les prints de l'utilisateur (streaming)
function pickUserLog(evt, depRef) {
  const INSTALL_TIMEOUT_MS = 250;
  const now = Date.now();

  // --- Support format cluster ET Modal ---
 if (evt && typeof evt === "object") {
   // 1. Events init avec run_id → ignorer (bruit système gateway)
   if (evt.type === "init" && evt.run_id) {
     return null;
   }

   // 2. Format Modal: type:"stage" → ignorer (progression interne)
   if (evt.type === "stage") {
     // Sauf "cancelled" qu'on affiche
     if (evt.stage === "cancelled") {
       const reason = evt.msg || evt.reason || "Run cancelled";
       return `[CANCELLED] ${reason}\n`;
     }
     return null;
   }

   // 3. Format Modal: type:"result" → ignorer (c'est le résultat final, pas un log)
   if (evt.type === "result") {
     return null;
   }

   // 4. Format Modal: type:"log" → c'est un print utilisateur, extraire "line"
   if (evt.type === "log" && typeof evt.line === "string") {
     // On traite la ligne comme un log utilisateur
     // On continue le traitement normal avec evt.line
   }

   // 5. Format cluster: kind:"event/phase" → ignorer (progression interne)
   const kind = String(evt.kind || "").toLowerCase();
   if (kind === "event" || kind === "phase") {
     return null;
   }

   // 6. Events cluster avec stage:"debug" → ignorer (bruit système)
   if (evt.stage === "debug") {
     return null;
   }

   // 7. Stage "cancelled" (cluster) → afficher le message d'annulation
   if (evt.stage === "cancelled") {
     const reason = evt.msg || evt.reason || "Run cancelled";
     return `[CANCELLED] ${reason}\n`;
   }
 }
 // ---------------------------------------------------

  if (evt && typeof evt === "object") {
    const stg = String(evt.stage || "").toLowerCase();
    const msg = String(evt.msg || evt.text || "").trim();
    if (stg === "done" || /^done\.?$/i.test(msg)) return null;
    if (/^materialized\s+cache\s+hit\s*:/i.test(msg)) return null;
    if (/^file\s+markers\s+resolved\b/i.test(msg)) return null;
  }

  let line = "";
  if (typeof evt === "string") line = evt;
  else if (evt) {
    line =
      (typeof evt.msg === "string"   && evt.msg)   ||
      (typeof evt.text === "string"  && evt.text)  ||
      (typeof evt.line === "string"  && evt.line)  ||
      (typeof evt.chunk === "string" && evt.chunk) ||
      (typeof evt.data === "string"  && evt.data)  ||
      JSON.stringify(evt);
  }
  if (!line) return null;

  if (line.includes("\n")) {
    const outs = [];
    for (const ln of line.split(/\r?\n/)) {
      if (!ln) continue;
      const out = pickUserLog({ msg: ln }, depRef);
      if (out) outs.push(out);
    }
    return outs.length ? outs.join("") : null;
  }

  const dep = depRef?.current || (depRef ? (depRef.current = {}) : {});
  dep.lastEvtAt = now;

  if (/"_sk_func_return"\s*:/.test(line)) return null;

  const sysDropRe = new RegExp(
    [
      "^materialized\\s+cache\\s+hit\\s*:\\s*.*$",
      "^file\\s+markers\\s+resolved\\b.*$",
      "^try\\s+BASE\\(sqsh\\)\\s*:.*$",
      "^BASE\\(sqsh\\)(?:\\s+fastpath.*)?$",
      "^\\[FUNC\\s+DEBUG\\]\\b.*$",
      "^The following argument was not expected: --clone$",
      "^Run with --help for more information\\.$",
      "^To activate this environment, use:",
      "^\\s*micromamba activate\\s",
      "^Or to execute a single command in this environment, use:",
      "^\\s*micromamba run -p\\s",
      "^conda-forge\\/(?:linux-[^\\s]+|noarch)\\s+Using cache$",
      "^Pinned packages:\\s*$",
      "^Transaction\\s*$",
      "^\\s*Prefix:\\s",
      "^\\s*Updating specs:",
      "^\\s*Package\\s+Version\\s+Build\\s+Channel\\s+Size\\s*$",
      "^─+\\s*$",
      "^Install:\\s*$",
      "^Summary:\\s*$",
      "^\\s*Install:\\s*\\d+ packages\\s*$",
      "^\\s*Total download:",
      "^Transaction starting$",
      "^Linking\\s",
      "^Transaction finished$",
      "^\\[DEBUG\\] Forcing publish_after_run",
      "^job start", "^tools check", "^try EXACT", "^EXACT",
      "^received zip bundle", "^success", "^\\[PREFLIGHT", "^\\[SQSH\\]", "^squashfuse", "^Usage: squashfuse"
    ].join("|"),
    "i"
  );
  if (sysDropRe.test(line)) return null;

  const looksLikeInstallStart =
    /micromamba\s+(create|install)/i.test(line) ||
    /^Transaction(?:\s|$)/i.test(line) ||
    /^Updating specs:/i.test(line) ||
    /\bpip\s+install\b/i.test(line) ||
    /^Collecting\s+/i.test(line) ||
    /^Linking\b/i.test(line) ||
    /^conda-forge\/(?:linux-[^\s]+|noarch)\s+Using cache/i.test(line) ||
    /^Pinned packages:/i.test(line);

  const looksLikeInstallEnd =
    /^call main:/i.test(line) ||
    /^Running main\b/i.test(line) ||
    /^Executing user code\b/i.test(line);

  if (!dep.installing && looksLikeInstallStart) {
    dep.installing = true; dep.started = true; dep.installSince = Date.now();
    if (!dep.printedStart) { dep.printedStart = true; return "Installing dependencies\n"; }
    return null;
  }

  if (dep.installing && looksLikeInstallEnd) {
    dep.installing = false; dep.done = true;
    if (!dep.printedEnd) { dep.printedEnd = true; return "Dependencies successfully installed\n"; }
    return null;
  }

  const looksLikeInstallNoise =
    looksLikeInstallStart ||
    /^Downloading\s+/i.test(line) ||
    /^Building\s+/i.test(line) ||
    /^Preparing\s+/i.test(line) ||
    /^Resolving\s+/i.test(line) ||
    /^Installing\s+/i.test(line) ||
    /^Added\s+/i.test(line) ||
    /^Using\s+/i.test(line);

  if (dep.installing) {
    const timedOut = dep.installSince && (now - dep.installSince > INSTALL_TIMEOUT_MS);
    if (timedOut || !looksLikeInstallNoise) {
      dep.installing = false; dep.done = true;
      if (!dep.printedEnd) {
        dep.printedEnd = true;
        return "Dependencies successfully installed\n" + (line.endsWith("\n") ? line : (line + "\n"));
      }
      return line.endsWith("\n") ? line : (line + "\n");
    }
    return null;
  }

  const sysPrefixes = [
    "call main:", "job start", "tools check", "try EXACT", "EXACT",
    "received zip bundle", "success", "[PREFLIGHT", "[SQSH]", "squashfuse", "Usage: squashfuse",
    "try BASE(sqsh)", "BASE(sqsh)", "[FUNC DEBUG]", "materialized cache hit", "file markers resolved"
  ];
  for (const p of sysPrefixes) if (line.startsWith(p)) return null;

  if (!line.endsWith("\n")) line += "\n";
  return line;
}

// --- Compaction des logs (non-stream) : masque bruit d’install
function collapseDepsInLogs(text = "") {
  const lines = String(text || "").split(/\r?\n/);
  let installing = false, started = false, done = false, printedStart = false, printedEnd = false;
  const out = [];
  const startRe = /micromamba\s+(create|install)|^Transaction(?:\s|$)|^Transaction Prefix:|^Updating specs:|—\s*TRY\s+conda-forge.*install|\bpip\s+install\b|^Collecting\b|^Linking\b|^conda-forge\/(?:linux-[^\s]+|noarch)\s+Using cache|^Pinned packages:/i;
  const endRe   = /^call main:|^Running main\b|^Executing user code\b/i;
  const dropRe  = new RegExp(
    [
      "^materialized\\s+cache\\s+hit\\s*:\\s*.*$",
      "^file\\s+markers\\s+resolved\\b.*$",
      "^The following argument was not expected: --clone$",
      "^Run with --help for more information\\.$",
      "^To activate this environment, use:",
      "^\\s*micromamba activate\\s",
      "^Or to execute a single command in this environment, use:",
      "^\\s*micromamba run -p\\s",
      "^conda-forge\\/(?:linux-[^\\s]+|noarch)\\s+Using cache$",
      "^Pinned packages:\\s*$",
      "^Transaction\\s*$",
      "^\\s*Prefix:\\s",
      "^\\s*Updating specs:",
      "^\\s*Package\\s+Version\\s+Build\\s+Channel\\s+Size\\s*$",
      "^─+\\s*$",
      "^Install:\\s*$",
      "^Summary:\\s*$",
      "^\\s*Install:\\s*\\d+ packages\\s*$",
      "^\\s*Total download:",
      "^Transaction starting$",
      "^Linking\\s",
      "^Transaction finished$",
      "^\\[DEBUG\\] Forcing publish_after_run",
      "^job start", "^tools check", "^try EXACT", "^EXACT", "^received zip bundle", "^success", "^\\[PREFLIGHT", "^\\[SQSH\\]", "^squashfuse", "^Usage: squashfuse"
    ].join("|"),
    "i"
  );
  for (let ln of lines) {
    if (!ln) continue;
    if (/"_sk_func_return"\s*:/.test(ln)) continue;
    if (dropRe.test(ln)) continue;
    if (!installing && startRe.test(ln)) {
      started = true; installing = true;
      if (!printedStart) { out.push("Installing dependencies"); printedStart = true; }
      continue;
    }
    if (installing && endRe.test(ln)) {
      installing = false; done = true;
      if (!printedEnd) { out.push("Dependencies successfully installed"); printedEnd = true; }
      continue;
    }
    if (done && startRe.test(ln)) { installing = true; continue; }
    if (installing) continue;
    out.push(ln);
  }
  return out.join("\n");
}

/* -------------------- SSE parsing & normalisation -------------------- */

function isLikelySSEDump(t = "") {
  const s = String(t || "");
  const lower = s.toLowerCase();
  return (
    /(^|\n)\s*data\s*:\s*(\{|\[|")/i.test(s) ||
    /(^|\n)\s*(id|event|retry)\s*:/i.test(s)  ||
    lower.includes(": functory-sse")          ||
    s.includes('"type": "event"') || s.includes('\\"type\\": \\"event\\"') ||
    s.includes('"stage":')        || s.includes('\\"stage\\":')
  );
}

function parseSSEDump(s = "") {
  const events = [];
  const finals = [];
  const text = String(s || "").replace(/\r\n/g, "\n");
  const frames = text.split("\n\n");
  for (const frame of frames) {
    const lines = frame.split("\n");
    const dataLines = [];
    for (const ln of lines) {
      const t = ln.trim();
      if (!t || t.startsWith(":")) continue;
      if (t.startsWith("data:")) dataLines.push(t.slice(5).trimStart());
    }
    if (!dataLines.length) continue;
    const joined = dataLines.join("\n");
    const parsed = tryParseJsonRelaxed(joined);
    const payload = typeof parsed === "string" ? deepParseJson(parsed) : parsed;
    if (!payload || typeof payload !== "object") continue;
    if (payload?.type === "event" && payload?.data) events.push(payload.data);
    else if (payload?.type === "final" && payload?.data) finals.push(payload.data);
  }
  _log("parseSSEDump:", { events: events.length, finals: finals.length });
  return { events, finals };
}

function stripSSESyntax(s = "") {
  const { events, finals } = parseSSEDump(s);
  const chunks = [];
  for (const e of events) {
    if (typeof e?.msg === "string") chunks.push(e.msg);
  }
  for (const f of finals) {
    if (typeof f?.logs === "string") chunks.push(f.logs);
    if (typeof f?.raw?.stdout === "string") chunks.push(f.raw.stdout);
    if (typeof f?.result_stdout === "string") chunks.push(f.result_stdout);
  }
  if (chunks.length) return chunks.join("\n");

  const text = String(s || "").replace(/\r\n/g, "\n");
  const lines = text.split("\n");
  const payloads = [];
  for (const lnRaw of lines) {
    const ln = lnRaw || "";
    if (!ln || ln.startsWith(":")) continue;
    if (/^\s*(id|event|retry)\s*:/i.test(ln)) continue;
    const m = ln.match(/^\s*data\s*:\s*(.*)$/i);
    if (m) payloads.push(m[1]);
  }
  return payloads.join("\n");
}

function sseToUserLog(s = "") {
  const { events, finals } = parseSSEDump(s);
  const depRef = { current: {} };
  let out = "";

  for (const e of events) {
    if (String(e?.kind || "") === "log") {
      const picked = pickUserLog(e, depRef);
      if (picked) out += picked;
    } else {
      const picked = pickUserLog(e, depRef);
      if (picked) out += picked;
    }
  }

  if (!out && finals.length) {
    for (const f of finals) {
      if (typeof f?.logs === "string" && f.logs) out += f.logs;
      else if (typeof f?.raw?.stdout === "string" && f.raw.stdout) out += f.raw.stdout;
      else if (typeof f?.result_stdout === "string" && f.result_stdout) out += f.result_stdout;
    }
  }

  if (!out) return "";
  out = out.split(/\r?\n/).filter((ln) => !/"_sk_func_return"\s*:/.test(ln)).join("\n");
  return collapseDepsInLogs(out);
}

// Affichage unifié des logs (SSE ou plat)
function normalizeLogsForDisplay(text = "", opts = {}) {
  const { strategy = "smart" } = opts || {};
  const s = String(text || "");

  if (strategy === "smart") {
    if (isLikelySSEDump(s)) {
      const out = sseToUserLog(s);
      if (out) return out.trim();
      return collapseDepsInLogs(stripSSESyntax(s)).trim();
    }
    return collapseDepsInLogs(s).trim();
  }

  if (strategy === "raw") return s;
  if (strategy === "collapse-only") return collapseDepsInLogs(s);
  return collapseDepsInLogs(s).trim();
}

/* -------------------- Exports -------------------- */

export {
  postSSE,
  pickUserLog,
  collapseDepsInLogs,
  extractFunctionReturnFromText,
  // NEW
  isLikelySSEDump,
  parseSSEDump,
  normalizeLogsForDisplay,
  extractFunctionReturn,
  // helper (non documenté, mais utile si besoin)
  extractFunctionReturnFromSSEDump,
};
