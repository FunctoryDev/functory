// src/components/SchemaRunner.jsx
import React, { useEffect, useMemo, useRef, useState, useCallback } from "react";

function prettyBytes(n) {
  if (!Number.isFinite(n)) return "—";
  const u = ["B", "KB", "MB", "GB", "TB"];
  let i = 0;
  let v = Math.max(0, n);
  while (v >= 1024 && i < u.length - 1) {
    v /= 1024;
    i++;
  }
  const digits = v < 10 && i > 0 ? 1 : 0;
  return `${v.toFixed(digits)} ${u[i]}`;
}
function fmtETA(sec) {
  if (sec == null || !Number.isFinite(sec)) return "—";
  const s = Math.max(0, Math.round(sec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return m ? `${m}m${String(r).padStart(2, "0")}s` : `${r}s`;
}

/** utils locaux (pas de dépendance à App.jsx) */
const cls = (...xs) => xs.filter(Boolean).join(" ");

// --- Petit bouton "i" avec tooltip (auto-contained) ---
function InfoI({ text }) {
  if (!text) return null;
  return (
    <span
      className="group/hint relative ml-1 inline-flex h-4 w-4 items-center justify-center rounded-full border border-slate-300 text-[10px] leading-none text-slate-600 cursor-help select-none"
      aria-label="hint"
      title={String(text)}           // fallback système
      tabIndex={0}                   // focus clavier => tooltip visible
    >
      i
      <span
        className="pointer-events-none absolute left-1/2 top-full z-10 mt-1 -translate-x-1/2 whitespace-nowrap rounded-md bg-slate-900 px-2 py-1 text-[10px] text-white opacity-0 shadow-lg transition-opacity duration-150 group-hover/hint:opacity-100 group-focus/hint:opacity-100"
      >
        {String(text)}
      </span>
    </span>
  );
}

function isFileObjectDef(def) {
  const p = def?.properties || {};
  const hasTriplet =
    p.file_b64?.type === "string" &&
    p.filename?.type === "string" &&
    p.mimetype?.type === "string";
  return ((def?.type === "object") && hasTriplet) || def?.["x-ui"] === "file";
}
function isBase64StringDef(def) {
  return (
    def?.type === "string" &&
    (def?.contentEncoding === "base64" || def?.["x-ui"] === "file-b64")
  );
}
function isFilePathDef(def) {
  return def?.["x-ui"] === "filepath" || def?.format === "filepath";
}

function getAcceptFromDef(def) {
  const enumTypes = def?.properties?.mimetype?.enum;
  if (Array.isArray(enumTypes) && enumTypes.length) return enumTypes.join(",");
  if (def?.contentMediaType) return def.contentMediaType;
  if (def?.["x-accept"]) return def["x-accept"];
  return undefined;
}
function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => {
      const res = String(r.result || "");
      resolve(res.includes(",") ? res.split(",", 2)[1] : res);
    };
    r.onerror = () => reject(r.error || new Error("readAsDataURL failed"));
    r.readAsDataURL(file);
  });
}

// --- Helpers types numériques ---
const isIntegerType = (def) => def?.type === "integer" || def?.type === "int";
const isFloatType = (def) => def?.type === "number" || def?.type === "float";
const SHOW_PAUSE = false;

function coerceNumericValue(def, raw, keyForError = "value") {
  if (isIntegerType(def)) {
    if (typeof raw === "number") return Math.trunc(raw);
    if (typeof raw === "string") {
      const s = raw.trim();
      if (s === "") return s;
      if (!/^-?\d+$/.test(s)) {
        throw new Error(`Le champ "${keyForError}" doit être un entier (ex: -3, 0, 42).`);
      }
      return parseInt(s, 10);
    }
    throw new Error(`Le champ "${keyForError}" doit être un entier.`);
  }

  if (isFloatType(def)) {
    if (typeof raw === "number") return raw;
    if (typeof raw === "string") {
      const s = raw.trim().replace(",", ".");
      if (s === "") return s;
      if (!/^-?\d*(?:\.\d+)?$/.test(s)) {
        throw new Error(
          `Le champ "${keyForError}" doit être un nombre (séparateur décimal "." ou ",").`
        );
      }
      const n = parseFloat(s);
      if (Number.isNaN(n)) {
        throw new Error(
          `Le champ "${keyForError}" doit être un nombre valide (ex: 3,14 ou 3.14).`
        );
      }
      return n;
    }
    throw new Error(
      `Le champ "${keyForError}" doit être un nombre (séparateur décimal "." ou ",").`
    );
  }

  return raw;
}

// --- Capacité responsive en "unités" (colonnes virtuelles) ---
function computeCapacity(width) {
  if (width < 520) return 4;
  if (width < 860) return 8;
  if (width < 1200) return 12;
  return 24;
}

/** Poids (span) par type / défini */
function spanFor(def, capacity) {
  const cap = Math.max(1, capacity || 4);
  const isTextarea = def?.format === "textarea" || def?.["x-ui"] === "textarea";

  if (def?.type === "boolean") return 2;
  if (isIntegerType(def) || isFloatType(def)) return 2;

  if (Array.isArray(def?.enum)) return Math.min(2, cap);

  if (isTextarea) return cap;

  if ((def?.type === "object" || def?.type === "array")) {
    if (isFileObjectDef(def)) return Math.min(4, cap);
    return cap;
  }

  if (isBase64StringDef(def) || isFileObjectDef(def)) return Math.floor(cap / 2);

  if (def?.type === "string" || !def?.type) return Math.min(4, cap);

  return Math.min(2, cap);
}

function isEligibleSpan4(def) {
  const isTextarea = def?.format === "textarea" || def?.["x-ui"] === "textarea";
  const isPlainString =
    (def?.type === "string" || !def?.type) &&
    !isTextarea &&
    !isBase64StringDef(def) &&
    !isFileObjectDef(def);
  const isFileTriplet = isFileObjectDef(def) && (def?.type === "object");
  return isPlainString || isFileTriplet;
}

function adjustSpansForRows(entries, capacity, baseSpans) {
  const clamped = baseSpans.map((s) => Math.min(Math.max(1, s), capacity));
  if (capacity !== 12) {
    return clamped;
  }

  const adjusted = [...clamped];
  let rowStart = 0;
  let acc = 0;

  const finalizeRow = (startIdx, endIdxExclusive) => {
    const row = [];
    for (let i = startIdx; i < endIdxExclusive; i++) {
      row.push({ idx: i, span: adjusted[i], def: entries[i][1] });
    }
    if (
      row.length === 2 &&
      row[0].span === 4 &&
      row[1].span === 4 &&
      isEligibleSpan4(row[0].def) &&
      isEligibleSpan4(row[1].def)
    ) {
      adjusted[row[0].idx] = 6;
      adjusted[row[1].idx] = 6;
    }
  };

  for (let i = 0; i < adjusted.length; i++) {
    const s = adjusted[i];
    if (acc + s > capacity) {
      finalizeRow(rowStart, i);
      rowStart = i;
      acc = 0;
    }
    acc += s;
  }
  finalizeRow(rowStart, adjusted.length);

  return adjusted;
}

/**
 * Calcule les options dynamiques d'un champ basé sur la valeur d'un autre champ
 * @param {Object} def - La définition du champ
 * @param {Object} allValues - Toutes les valeurs des champs
 * @returns {Array|null} - Les options calculées ou null si pas de dépendance
 */
function computeDynamicOptions(def, allValues) {
  const dependsOn = def?.["x-dependsOn"];
  const dynamicOptions = def?.["x-dynamicOptions"];

  if (!dependsOn || !dynamicOptions) return null;

  const parentValue = allValues?.[dependsOn];
  if (parentValue === undefined || parentValue === null || parentValue === "") {
    // Retourner les options du premier parent par défaut
    const firstKey = Object.keys(dynamicOptions)[0];
    return firstKey ? dynamicOptions[firstKey] : [];
  }

  return dynamicOptions[parentValue] || [];
}

/**
 * Vérifie si un champ a des dépendances dynamiques
 */
function hasDynamicDependency(def) {
  return !!def?.["x-dependsOn"] && !!def?.["x-dynamicOptions"];
}

export default function SchemaRunner({
  schema,
  values: extValues,       // ✅ valeurs contrôlées (optionnel)
  onChange,                 // ✅ callback de remontée (optionnel)
  onRun,
  renderControls,
  uploadFile,
}) {
  useEffect(() => {}, [uploadFile]);

  // Interne (non contrôlé) + wrapper qui notifie le parent
  const [valuesState, setValuesState] = useState({});
  const setValues = useCallback(
    (updater) => {
      setValuesState((prev) => {
        const next = typeof updater === "function" ? updater(prev) : updater;
        try { onChange?.(next); } catch {}
        return next;
      });
    },
    [onChange]
  );
  const values = extValues !== undefined ? extValues : valuesState;

  const [rawJson, setRawJson] = useState("");
  const [mode, setMode] = useState("form");
  const [error, setError] = useState("");
  const [capacity, setCapacity] = useState(4);
  const containerRef = useRef(null);
  const [uploading, setUploading] = useState({});
  const [uploadProg, setUploadProg] = useState({});
  const uploadCtrlsRef = useRef({});
  const uploadInputRefsRef = useRef({});

  const prettyBytesLocal = (n) => {
    const num = Math.max(0, Number(n) || 0);
    const units = ["B", "KB", "MB", "GB", "TB"];
    let i = 0, v = num;
    while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
    const d = v >= 10 || i === 0 ? 0 : 1;
    return `${v.toFixed(d)} ${units[i]}`;
  };
  const fmtETALocal = (s) => (s == null || !isFinite(s) || s < 0 ? "—" : `${Math.floor(s/60)}m${Math.floor(s%60)}s`);

  const inputFieldCls =
    "w-full rounded-lg border border-slate-300/80 bg-white px-3 py-2 text-[15px] " +
    "placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-300/60 focus:border-slate-400 transition";
  const inputFieldSmCls =
    "w-full rounded-lg border border-slate-300/80 bg-white px-2.5 py-1.5 text-[14px] " +
    "placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-300/60 focus:border-slate-400 transition";

  const isTextarea = (def) =>
    def?.format === "textarea" || def?.["x-ui"] === "textarea";

  // Observer largeur
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const w = entry.contentRect?.width || el.clientWidth || 0;
        const next = computeCapacity(w);
        setCapacity((prev) => (prev === next ? prev : next));
      }
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // valeurs initiales selon le schema
  const buildInitials = (sc) => {
    const props = sc?.properties || {};

    // Premier passage: valeurs initiales de base
    const initials = Object.entries(props).reduce((acc, [key, def]) => {
      const t = def.type || "string";
      let d = def.default;
      if (d === undefined && isFilePathDef(def)) d = "";
      if (!d && isFileObjectDef(def)) {
        d = {
          file_b64: "",
          filename: "",
          mimetype:
            def?.properties?.mimetype?.enum?.[0] ||
            def?.contentMediaType ||
            "",
        };
      }
      // Enum statique: prendre la première valeur si pas de default
      if (d === undefined && Array.isArray(def.enum) && def.enum.length > 0) {
        d = def.enum[0];
      }
      if (d === undefined) {
        if (t === "boolean") d = false;
        else if (isIntegerType(def) || isFloatType(def)) d = 0;
        else if (t === "object") d = {};
        else if (t === "array") d = [];
        else d = "";
      }
      acc[key] = d;
      return acc;
    }, {});

    // Deuxième passage: gérer les champs avec dépendances dynamiques
    for (const [key, def] of Object.entries(props)) {
      if (hasDynamicDependency(def)) {
        const dynamicOpts = computeDynamicOptions(def, initials);
        if (dynamicOpts && dynamicOpts.length > 0) {
          // Prendre la première option disponible basée sur la valeur du parent
          initials[key] = dynamicOpts[0];
        }
      }
    }

    return initials;
  };

  const sameKind = (a, b) => {
    if (!a || !b) return false;
    if (isFilePathDef(a) || isFilePathDef(b)) return isFilePathDef(a) && isFilePathDef(b);
    if (isFileObjectDef(a) || isFileObjectDef(b)) return isFileObjectDef(a) && isFileObjectDef(b);
    if (isBase64StringDef(a) || isBase64StringDef(b)) return isBase64StringDef(a) && isBase64StringDef(b);
    const ta = a.type || "string";
    const tb = b.type || "string";
    const uia = a["x-ui"] || a.format || "";
    const uib = b["x-ui"] || b.format || "";
    const ea = Array.isArray(a.enum);
    const eb = Array.isArray(b.enum);
    return ta === tb && String(uia) === String(uib) && ea === eb;
  };

  const shallowEqual = (x, y) => {
    if (x === y) return true;
    const kx = Object.keys(x || {});
    const ky = Object.keys(y || {});
    if (kx.length !== ky.length) return false;
    for (const k of kx) {
      if (x[k] !== y[k]) return false;
    }
    return true;
  };

  const prevSchemaRef = useRef(null);
  const prevInitialsRef = useRef({});
  const mountedRef = useRef(false);

  // ⚙️ Reconcilier valeurs quand le schema change (sans tout réinitialiser)
  useEffect(() => {
    const nextInitials = buildInitials(schema);

    if (!mountedRef.current) {
      mountedRef.current = true;
      prevSchemaRef.current = schema;
      prevInitialsRef.current = nextInitials;

      // Si contrôlé, on ne force pas les valeurs internes (elles viendront du parent)
      if (extValues === undefined) {
        setValues(nextInitials);
      }
      setRawJson(JSON.stringify(extValues ?? nextInitials, null, 2));
      setError("");
      return;
    }

    const prevSchema = prevSchemaRef.current || { properties: {} };
    const prevInitials = prevInitialsRef.current || {};

    if (extValues === undefined) {
      setValues((prevValues) => {
        const out = {};
        const nextProps = schema?.properties || {};
        const prevProps = prevSchema?.properties || {};

        for (const [key, def] of Object.entries(nextProps)) {
          const had = key in prevProps;
          const same = had && sameKind(prevProps[key], def);
          const prevVal = prevValues?.[key];
          const oldDefVal = prevInitials?.[key];
          const newDefVal = nextInitials?.[key];

          if (same) {
            const userUntouched =
              (isFilePathDef(def) && (prevVal === "" || prevVal === oldDefVal)) ||
              JSON.stringify(prevVal) === JSON.stringify(oldDefVal);
            out[key] = userUntouched ? newDefVal : prevVal;
          } else if (had && !same) {
            out[key] = newDefVal;
          } else {
            out[key] = newDefVal;
          }
        }

        const prevFP = Object.entries(prevProps).filter(([, d]) => isFilePathDef(d)).map(([k]) => k);
        const nextFP = Object.entries(nextProps).filter(([, d]) => isFilePathDef(d)).map(([k]) => k);
        if (prevFP.length === 1 && nextFP.length === 1) {
          const [oldK] = prevFP;
          const [newK] = nextFP;
          if (!(oldK in nextProps) && (newK in out)) {
            const carry = prevValues?.[oldK];
            if (typeof carry === "string" && carry.trim()) {
              out[newK] = carry;
            }
          }
        }

        return shallowEqual(prevValues || {}, out) ? (prevValues || {}) : out;
      });
    }

    prevSchemaRef.current = schema;
    prevInitialsRef.current = nextInitials;
    if (mode === "json") setRawJson((_) => JSON.stringify(buildPayload(), null, 2));
    setError("");
  }, [schema]); // eslint-disable-line react-hooks/exhaustive-deps

  // Si le parent remplace les values (ex: "Fill form"), on les reflète dans l'aperçu JSON
  useEffect(() => {
    if (extValues !== undefined && mode === "json") {
      try { setRawJson(JSON.stringify(extValues ?? {}, null, 2)); } catch {}
    }
  }, [extValues, mode]);

  const jsonPreview = useMemo(() => {
    try {
      return mode === "json" ? JSON.parse(rawJson || "{}") : values;
    } catch {
      return null;
    }
  }, [mode, rawJson, values]);

  const buildPayload = () => {
    const payload =
      mode === "json" ? JSON.parse(rawJson || "{}") : { ...values };

    // coercitions / conversions
    for (const [k, def] of Object.entries(schema?.properties || {})) {
      if (
        (def.type === "object" || def.type === "array") &&
        typeof payload[k] === "string" &&
        !isFileObjectDef(def)
      ) {
        try {
          payload[k] = JSON.parse(payload[k]);
        } catch {}
      }
      if (isIntegerType(def) || isFloatType(def)) {
        payload[k] = coerceNumericValue(def, payload[k], k);
      }
    }

    // 🧹 suppression des fichiers "vides"
    for (const [k, def] of Object.entries(schema?.properties || {})) {
      if (isFilePathDef(def) && typeof payload[k] === "string" && payload[k].trim() === "") {
        delete payload[k];
      }
      if (isFileObjectDef(def)) {
        const o = payload[k];
        const b64 = (o?.file_b64 || "").trim();
        const fn  = (o?.filename  || "").trim();
        if (!b64 && !fn) delete payload[k];
      }
      if (isBase64StringDef(def) && typeof payload[k] === "string" && payload[k].trim() === "") {
        delete payload[k];
      }
    }

    // validation required
    (schema?.required || []).forEach((key) => {
      const v = payload[key];
      if (v === undefined || v === "") {
        throw new Error(`Missing required field: ${key}`);
      }
      const def = schema?.properties?.[key];
      if (isIntegerType(def) || isFloatType(def)) {
        if (typeof v !== "number" || Number.isNaN(v)) {
          throw new Error(`Le champ "${key}" doit être un nombre valide.`);
        }
      }
    });

    return payload;
  };

  const handleSubmit = async () => {
    setError("");
    try {
      const payload = buildPayload();
      // Si onRun est fourni, on le laisse agir; sinon on renvoie le payload
      if (onRun) {
        await onRun?.(payload);
      }
      return payload; // ✅ permet au parent de récupérer les valeurs normalisées
    } catch (err) {
      const msg = err?.message || "Unknown validation error";
      setError(msg);
      return false; // ✅ convention: false = invalid, ne pas lancer
    }
  };

  // --------- Pré-calcul des spans avec ajustement 4→6 au cap==12 ----------
  const entries = useMemo(
    () => Object.entries(schema?.properties || {}),
    [schema]
  );
  const baseSpans = useMemo(
    () => entries.map(([, def]) => spanFor(def, capacity)),
    [entries, capacity]
  );
  const adjustedSpans = useMemo(
    () => adjustSpansForRows(entries, capacity, baseSpans),
    [entries, capacity, baseSpans]
  );
  const spanByKey = useMemo(() => {
    const map = {};
    entries.forEach(([key], i) => {
      map[key] = adjustedSpans[i];
    });
    return map;
  }, [entries, adjustedSpans]);

  return (
  <div ref={containerRef} className="space-y-4 p-4 rounded-lg bg-white">
    {error && (
      <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded p-2">
        {error}
      </div>
    )}

    {mode === "form" ? (
      <div
        className="grid gap-4"
        style={{ gridTemplateColumns: `repeat(${capacity}, minmax(0, 1fr))` }}
      >
        {entries.map(([key, def]) => {
          const span = spanByKey[key] ?? 4;
          const wrapperStyle = { gridColumn: `span ${span} / span ${span}` };

          const treatAsFilePath = isFilePathDef(def);

          return (
            <div key={key} style={wrapperStyle}>
              {def?.type !== "boolean" && (
                <label className="block text-[12px] font-medium text-slate-600 mb-1 flex items-center gap-1">
                  <span>{def.title || key}</span>
                  {def?.description ? <InfoI text={def.description} /> : null}
                </label>
              )}

              {/* FilePath */}
              {treatAsFilePath && (
                <div className="space-y-2">
                  <input
                    ref={(el) => {
                      if (el) uploadInputRefsRef.current[key] = el;
                    }}
                    name={`file-${key}`}
                    type="file"
                    accept={getAcceptFromDef(def)}
                    className="block w-full text-sm"
                    onChange={async (e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;
                      if (!uploadFile) {
                        setError("Upload not configured for FilePath.");
                        return;
                      }
                      try {
                        setUploading((u) => ({ ...u, [key]: true }));

                        const ctl =
                          uploadCtrlsRef.current[key] ||
                          (uploadCtrlsRef.current[key] = {
                            paused: false,
                            aborted: false,
                            controller: new AbortController(),
                          });

                        setUploadProg((p) => ({
                          ...p,
                          [key]: {
                            phase: "start",
                            loaded: 0,
                            total: file.size,
                            percent: 0,
                            speed: 0,
                            eta: null,
                          },
                        }));

                        const onProgress = (prog) =>
                          setUploadProg((p) => ({ ...p, [key]: prog }));

                        const res = await uploadFile({
                          file,
                          def,
                          fieldKey: key,
                          onProgress,
                          controls: ctl,
                        });

                        const remotePath =
                          typeof res === "string"
                            ? res
                            : res?.remotePath ||
                              (res?.bucket && res?.objectKey
                                ? `${res.bucket}/${res.objectKey}`
                                : "");
                        if (!remotePath) throw new Error("Upload response missing remotePath.");

                        setValues((v) => ({ ...v, [key]: remotePath }));

                        setUploadProg((p) => ({
                          ...p,
                          [key]: {
                            ...(p[key] || {}),
                            phase: "complete",
                            loaded: p[key]?.total ?? file.size,
                            total: p[key]?.total ?? file.size,
                            percent: 100,
                            speed: 0,
                            eta: 0,
                          },
                        }));
                      } catch (err) {
                        if (err?.name !== "AbortError") {
                          setError(err?.message || "Upload failed");
                        } else {
                          setError("");
                        }
                      } finally {
                        setTimeout(() => {
                          setUploadProg((p) => {
                            const { [key]: _omit, ...rest } = p || {};
                            return rest;
                          });
                          if (uploadCtrlsRef.current[key]) {
                            delete uploadCtrlsRef.current[key];
                          }
                        }, 800);
                        setUploading((u) => ({ ...u, [key]: false }));
                      }
                    }}
                  />

                  {(uploading?.[key] || uploadProg[key]) && (
                    <div className="space-y-1">
                      <div className="h-2 w-full bg-slate-200 rounded overflow-hidden">
                        <div
                          className="h-2 bg-blue-500 transition-all"
                          style={{
                            width: `${
                              Math.min(100, Math.max(0, Math.floor(uploadProg[key]?.percent || 0)))
                            }%`,
                          }}
                        />
                      </div>

                      <div className="flex items-center justify-between">
                        <div className="text-[11px] text-slate-600">
                          {uploadProg[key]
                            ? `${prettyBytesLocal(uploadProg[key].loaded || 0)} / ${prettyBytesLocal(
                                uploadProg[key].total || 0
                              )} • ${prettyBytesLocal(uploadProg[key].speed || 0)}/s • ETA ${fmtETALocal(
                                uploadProg[key].eta
                              )}`
                            : "Starting…"}
                        </div>

                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            className="btn btn-danger btn-xs"
                            onClick={() => {
                              const ok = window.confirm(
                                "Cancel this upload?\nThe transfer will stop and the selected file will be cleared."
                              );
                              if (!ok) return;

                              const ctl = uploadCtrlsRef.current[key];
                              if (ctl) {
                                ctl.aborted = true;
                                try { ctl.controller?.abort?.(); } catch {}
                                try { ctl.xhr?.abort?.(); } catch {}
                                delete uploadCtrlsRef.current[key];
                              }
                              const inp = uploadInputRefsRef.current[key];
                              if (inp) {
                                try { inp.value = ""; } catch {}
                              }
                              setValues((v) => ({ ...v, [key]: "" }));

                              setUploading((u) => ({ ...u, [key]: false }));
                              setUploadProg((p) => {
                                const { [key]: _omit, ...rest } = p || {};
                                return rest;
                              });

                              setError("");
                            }}
                          >
                            Stop
                          </button>
                        </div>
                      </div>
                    </div>
                  )}

                  <div className="text-xs text-slate-500">
                    {typeof values?.[key] === "string" && values[key].trim()
                      ? "Uploaded and usable ✓"
                      : null}
                  </div>
                </div>
              )}

              {/* File triplet */}
              {!isFilePathDef(def) && isFileObjectDef(def) && (
                <div className="space-y-2">
                  <input
                    type="file"
                    name={`file-${key}`}
                    accept={getAcceptFromDef(def)}
                    className="block w-full text-sm"
                    onChange={async (e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;
                      try {
                        const b64 = await fileToBase64(file);
                        setValues((v) => ({
                          ...v,
                          [key]: {
                            file_b64: b64,
                            filename: file.name,
                            mimetype:
                              file.type || def?.properties?.mimetype?.enum?.[0] || "",
                          },
                        }));
                      } catch (err) {
                        setError(err?.message || "File read error");
                      }
                    }}
                  />
                  <div className="text-xs text-slate-500">
                    {values?.[key]?.filename ? (
                      <>
                        Selected: <span className="font-mono">{values[key].filename}</span>{" "}
                        ({values[key].mimetype || "unknown"})
                      </>
                    ) : (
                      "No file selected."
                    )}
                  </div>
                </div>
              )}

              {/* String base64 from file */}
              {!isFilePathDef(def) && !isFileObjectDef(def) && isBase64StringDef(def) && (
                <div className="space-y-2">
                  <input
                    type="file"
                    name={`file-${key}`}
                    accept={getAcceptFromDef(def)}
                    className="block w-full text-sm"
                    onChange={async (e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;
                      try {
                        const b64 = await fileToBase64(file);
                        setValues((v) => ({ ...v, [key]: b64 }));
                      } catch (err) {
                        setError(err?.message || "File read error");
                      }
                    }}
                  />
                  <div className="text-xs text-slate-500">
                    {values?.[key]?.length
                      ? "Base64 ready (" + values[key].length + " chars)…"
                      : "No file selected."}
                  </div>
                </div>
              )}

              {/* Enum / Select (static or dynamic) */}
              {(Array.isArray(def.enum) || hasDynamicDependency(def)) && (() => {
                // Calculer les options: dynamiques si dépendance, sinon statiques
                const dynamicOpts = computeDynamicOptions(def, values);
                const options = dynamicOpts || def.enum || [];

                return (
                  <select
                    className={inputFieldSmCls}
                    value={values[key] ?? ""}
                    onChange={(e) => {
                      const newVal = e.target.value;
                      setValues((v) => {
                        const updated = { ...v, [key]: newVal };

                        // Si ce champ est parent d'autres champs, réinitialiser les enfants
                        for (const [childKey, childDef] of Object.entries(schema?.properties || {})) {
                          if (childDef?.["x-dependsOn"] === key) {
                            // Réinitialiser l'enfant à la première option disponible
                            const childOptions = childDef?.["x-dynamicOptions"]?.[newVal] || [];
                            updated[childKey] = childOptions[0] || "";
                          }
                        }

                        return updated;
                      });
                    }}
                  >
                    {options.map((opt) => (
                      <option key={String(opt)} value={opt}>
                        {String(opt)}
                      </option>
                    ))}
                  </select>
                );
              })()}

              {/* Integer */}
              {isIntegerType(def) && (
                <input
                  type="text"
                  inputMode="numeric"
                  pattern="^-?\\d*$"
                  className={inputFieldSmCls}
                  value={values[key] ?? ""}
                  onChange={(e) => {
                    const val = e.target.value.replace(/\s+/g, "");
                    if (val === "" || /^-?\d*$/.test(val)) {
                      setValues((v) => ({ ...v, [key]: val }));
                    }
                  }}
                  placeholder="Ex: 0, 42, -3"
                />
              )}

              {/* Float */}
              {isFloatType(def) && !isIntegerType(def) && (
                <input
                  type="text"
                  inputMode="decimal"
                  pattern="^-?\\d*(?:[.,]\\d*)?$"
                  className={inputFieldSmCls}
                  value={values[key] ?? ""}
                  onChange={(e) => {
                    const val = e.target.value.replace(/\s+/g, "");
                    if (
                      val === "" ||
                      /^-?\d*$/.test(val) ||
                      /^-?\d*(?:[.,]\d*)?$/.test(val)
                    ) {
                      setValues((v) => ({ ...v, [key]: val }));
                    }
                  }}
                  placeholder="Ex: 3,14 ou 3.14"
                />
              )}

              {/* String */}
              {(def.type === "string" || !def.type) &&
                !treatAsFilePath &&
                !isBase64StringDef(def) &&
                !isFileObjectDef(def) &&
                (isTextarea(def) ? (
                  <textarea
                    className="border rounded p-2 w-full text-sm min-h-[120px]"
                    value={values[key] ?? ""}
                    onChange={(e) =>
                      setValues((v) => ({ ...v, [key]: e.target.value }))
                    }
                  />
                ) : (
                  <input
                    className={inputFieldCls}
                    value={values[key] ?? ""}
                    onChange={(e) =>
                      setValues((v) => ({ ...v, [key]: e.target.value }))
                    }
                  />
                ))}

              {/* Boolean */}
              {def.type === "boolean" && (
                <label className="inline-flex items-center gap-2 text-[14px] text-slate-700 select-none">
                  <input
                    type="checkbox"
                    className="h-4 w-4 rounded"
                    checked={!!values[key]}
                    onChange={(e) =>
                      setValues((v) => ({ ...v, [key]: e.target.checked }))
                    }
                  />
                  <span className="inline-flex items-center gap-1">
                    {def.title || key}
                    {def?.description ? <InfoI text={def.description} /> : null}
                  </span>
                </label>
              )}

              {/* Object/Array */}
              {(def.type === "object" || def.type === "array") && !isFileObjectDef(def) && (
                <textarea
                  className="border rounded p-2 w-full font-mono text-xs min-h-[140px]"
                  value={
                    typeof values[key] === "string"
                      ? values[key]
                      : JSON.stringify(
                          values[key] ?? (def.type === "array" ? [] : {}),
                          null,
                          2
                        )
                  }
                  onChange={(e) => {
                    const txt = e.target.value;
                    try {
                      setValues((v) => ({ ...v, [key]: JSON.parse(txt) }));
                    } catch {
                      setValues((v) => ({ ...v, [key]: txt }));
                    }
                  }}
                />
              )}
            </div>
          );
          })}
        </div>
      ) : (
        <textarea
          className="border rounded p-2 w-full font-mono text-xs min-h-[220px]"
          value={rawJson}
          onChange={(e) => setRawJson(e.target.value)}
        />
      )}

      {renderControls
        ? renderControls({
            submit: handleSubmit,
            getPayload: buildPayload,   // ✅ exposé au parent
            values,
            setValues,
            mode,
            setMode,
          })
        : null}
    </div>
  );
}
