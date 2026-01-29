// src/pages/PublicFunctionPage.jsx
import React, { useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams, useNavigate, useSearchParams } from "react-router-dom";
import {
  SkeletonCard,
  useApi, apiFetch, useAuth,
  usePageProps,
  IfAdmin,
  cls,
} from "@/App";
import { useLocalNotification } from "@/components/EditorNotification";

// Icons
import {
  Zap, Box, Terminal,
  Sparkles, Globe, Lock, Code2,
  Share2, Heart, ChevronDown, ChevronUp
} from "lucide-react";

// Utils (logique pure)
import {
  HIDDEN_NAMESPACE, to6, pick,
  canEditFunction, normalizeMonetization,
  buildSchemaFromInfo, defaultsFromSchema, getDescription,
  isOwnerOfFunction, getInputUi
} from "./DetailFunction/publicFunctionUtils";

// Atomes UI
import { Field, InputShell, TextInput } from "./DetailFunction/PublicAtoms";

// Éditeur
import PublicFunctionEditor from "./DetailFunction/PublicFunctionEditor";
import InputsUiEditor from "./DetailFunction/InputsUiEditor.jsx";

// Panneaux fonctionnels
import {
  InputsCard, ExamplesCard,
  evaluatePricingCodeLocally,
  formatPriceUsd,
} from "./DetailFunction/PublicFunctionPanels";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeRaw from "rehype-raw";

import PublicFunctionReviews from "./DetailFunction/PublicFunctionReviews.jsx";
import { backendURL } from "@/lib/config";
import { submitMainFile } from "@lib/apiClient";
import PublicRecentRunsCard from "../components/RecentRunsCard.jsx";
import RunDetailSheet from "@/components/RunDetailSheet";
import ShareUseCard from "./DetailFunction/ShareUseCard.jsx";
import { SEO, makeCanonical, jsonLdFunction } from "@/lib/seo";
import { trackEvent } from "@/lib/analytics";
import RawLogsPane from "./editor/RawLogsPane";
import InsufficientBalanceModal from "@/components/InsufficientBalanceModal";

// IMPORT DU NOUVEAU COMPOSANT TERMINAL
import LiveExecutionConsole from "./DetailFunction/LiveExecutionConsole.jsx";

// Admin Transfer Panel
import AdminFunctionTransferPanel from "./DetailFunction/AdminFunctionTransferPanel.jsx";

import {
  postSSE,
  pickUserLog,
  collapseDepsInLogs,
  extractFunctionReturnFromText,
} from "./editor/runUtils";

/* --------------------- VISUAL HELPERS --------------------- */

const GridPattern = () => {
  return (
    <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-slate-50/50">
      <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/30 to-white/80 pointer-events-none" />
    </div>
  );
};

/* BentoWrapper - Optimized for Safari (CSS transitions only) */
const BentoWrapper = ({ children, title, icon: Icon, className }) => (
  <div
    className={`group relative overflow-hidden rounded-[2rem] border border-slate-200 bg-white p-6 md:p-8 transition-all duration-300 hover:shadow-xl hover:shadow-slate-200/50 hover:border-slate-300 ${className || ""}`}
  >
    <div className="absolute top-0 right-0 w-32 h-32 bg-gradient-to-br from-slate-100 to-transparent rounded-bl-[4rem] opacity-0 group-hover:opacity-100 transition-opacity duration-300 pointer-events-none" />

    {(title || Icon) && (
      <div className="flex items-center gap-3 mb-6 relative z-10">
        {Icon && (
          <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-100 text-slate-700 group-hover:bg-black group-hover:text-white transition-colors duration-300">
            <Icon size={20} />
          </div>
        )}
        {title && <h3 className="text-xl font-bold tracking-tight text-slate-900">{title}</h3>}
      </div>
    )}
    <div className="relative z-10">
      {children}
    </div>
  </div>
);

/* ExpandableDescription - Description with expand/collapse for long content */
const DESCRIPTION_MAX_HEIGHT = 200; // pixels

const ExpandableDescription = ({ description }) => {
  const [expanded, setExpanded] = useState(false);
  const [needsExpand, setNeedsExpand] = useState(false);
  const contentRef = useRef(null);

  useEffect(() => {
    if (contentRef.current) {
      const contentHeight = contentRef.current.scrollHeight;
      setNeedsExpand(contentHeight > DESCRIPTION_MAX_HEIGHT);
    }
  }, [description]);

  return (
    <div className="relative">
      <div
        ref={contentRef}
        className={cls(
          "prose prose-lg prose-slate max-w-none overflow-hidden transition-all duration-500 ease-in-out",
          !expanded && needsExpand && "max-h-[200px]"
        )}
        style={expanded ? { maxHeight: contentRef.current?.scrollHeight || 'none' } : undefined}
      >
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          rehypePlugins={[rehypeRaw]}
          components={{
            code({inline, className, children, ...props}) {
              return !inline ? (
                <pre className="bg-slate-900 text-slate-50 rounded-2xl p-4 overflow-x-auto text-sm shadow-inner">{children}</pre>
              ) : <code className="bg-slate-100 px-1 py-0.5 rounded font-mono text-sm text-pink-600">{children}</code>
            },
            p: ({children}) => <p className="mb-4 text-slate-600 leading-relaxed">{children}</p>
          }}
        >
          {(description || "").replace(/([^\n])\n(?!\n)/g, "$1  \n")}
        </ReactMarkdown>
      </div>

      {/* Gradient overlay when collapsed */}
      {needsExpand && !expanded && (
        <div className="absolute bottom-0 left-0 right-0 h-24 bg-gradient-to-t from-white via-white/95 to-transparent pointer-events-none" />
      )}

      {/* Expand button - disappears once expanded */}
      {needsExpand && !expanded && (
        <div className="-mt-4 relative z-10 flex justify-center">
          <button
            onClick={() => setExpanded(true)}
            className="group inline-flex items-center gap-2.5 px-6 py-2.5 rounded-full bg-gradient-to-r from-slate-50 to-slate-100 hover:from-slate-100 hover:to-slate-200 text-slate-600 hover:text-slate-900 font-semibold text-sm transition-all duration-300 shadow-sm hover:shadow-lg border border-slate-200/60 hover:border-slate-300"
          >
            <span>Show more</span>
            <ChevronDown size={16} strokeWidth={2.5} className="transition-transform duration-300 group-hover:translate-y-0.5" />
          </button>
        </div>
      )}
    </div>
  );
};

/* --------------------- Helpers SSE & Logs --------------------- */

function _withBuster(path) {
  const sep = path.includes("?") ? "&" : "?";
  return `${path}${sep}x-buster=${Date.now()}&x-accel-buffering=off&no_buffering=1`;
}

function maskApiKey(k) {
  if (!k) return "";
  const s = String(k);
  if (s.length <= 8) return `${s.slice(0, 2)}…${s.slice(-2)}`;
  return `${s.slice(0, 4)}…${s.slice(-4)}`;
}

function isUUID(str) {
  if (!str || typeof str !== "string") return false;
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(str.trim());
}

function emitRecentRunsRefresh(functionId) {
  try {
    window.dispatchEvent(
      new CustomEvent("functory:runs:refresh", {
        detail: { function_id: functionId, ts: Date.now() },
      })
    );
  } catch {}
}

function toDisplayString(val) {
  if (val === null || val === undefined) return "";
  if (typeof val === "string") return val;
  try { return JSON.stringify(val, null, 2); }
  catch { return String(val); }
}

/* ------------------------- Page principale ------------------------- */

export default function PublicFunctionPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { me, jwt, apiKey } = useAuth() || {};
  // Use dedicated notification system
  const { notify: push, NotificationContainer } = useLocalNotification();

  // SSR Data
  const { functionPage } = usePageProps() || {};
  const ssrFunctionPage =
    functionPage &&
    functionPage.slug &&
    slug &&
    decodeURIComponent(functionPage.slug) === decodeURIComponent(slug)
      ? functionPage
      : null;
  const ssrInfo = ssrFunctionPage?.info || null;

  // API Data
  const {
    data: apiInfo,
    error,
    isLoading,
    refetch,
    setData,
  } = useApi(slug ? `/f_page/${encodeURIComponent(slug)}` : null);

  const info = ssrInfo || apiInfo;

  const creatorUsername = useMemo(
    () =>
      info?.created_by_username ||
      pick(info, "creator.username") ||
      pick(info, "user.username") ||
      null,
    [info]
  );

  const description = useMemo(() => getDescription(info || {}), [info]);
  const hasDescription = !!(description && description.trim());
  const rawSchema = useMemo(() => buildSchemaFromInfo(info || {}), [info]);
  const schema = useMemo(() => {
    const props = rawSchema?.properties || {};
    return Object.keys(props).length > 0
      ? rawSchema
      : { type: "object", properties: {} };
  }, [rawSchema]);

  const monet = useMemo(() => normalizeMonetization(info || {}), [info]);

  // Track function view
  useEffect(() => {
    if (info?.id && info?.name) {
      trackEvent("view_item", {
        item_id: info.id,
        item_name: info.name,
        item_category: info.tags?.[0] || "uncategorized",
      });
    }
  }, [info?.id, info?.name, info?.tags]);

  const hasInputs = useMemo(() => {
    const props = schema?.properties || {};
    return Object.keys(props).length > 0;
  }, [schema]);

  // Tags
  const currentTagsArray = useMemo(() => {
    const candidates = [
      pick(info, "latest_version.manifest.keywords"),
      info?.keywords,
      info?.tags,
    ];
    const raw =
      candidates.find((v) => {
        if (Array.isArray(v)) return v.length > 0;
        const s = (typeof v === "string" ? v : String(v ?? "")).trim();
        return s.length > 0;
      }) ?? [];

    const arr = Array.isArray(raw) ? raw : String(raw).split(/[,\n]/g);
    return Array.from(
      new Set(
        arr
          .map((t) => String(t || "").trim().toLowerCase())
          .filter(Boolean)
      )
    );
  }, [info]);

  const initialTagsCsv = useMemo(
    () => (currentTagsArray.length ? currentTagsArray.join(", ") : ""),
    [currentTagsArray]
  );

  const fnIdFromUrl = isUUID(slug) ? slug : null;

  const fnId =
    fnIdFromUrl ||
    info?.id ||
    info?.function_id ||
    info?.functionId ||
    pick(info, "function.id") ||
    null;

  const visibility =
    info?.visibility || pick(info, "function.visibility") || "private";
    const visibilityNorm = String(visibility || "").toLowerCase();
    const isListed   = visibilityNorm === "monetized" || visibilityNorm === "public";
    const isUnlisted = visibilityNorm === "unlisted";

  const editable = canEditFunction(me, info || {});
  const isOwner = isOwnerOfFunction(me, info || {});

  // Edit States
  const [editing, setEditing] = useState(false);

  // Auto-enable edit mode from URL param
  useEffect(() => {
    if (searchParams.get("edit") === "true" && editable && info) {
      setEditing(true);
      // Remove edit param from URL to keep it clean
      searchParams.delete("edit");
      setSearchParams(searchParams, { replace: true });
    }
  }, [searchParams, editable, info, setSearchParams]);
  const [nameDraft, setNameDraft] = useState("");
  const [nameErr, setNameErr] = useState("");
  const [descDraft, setDescDraft] = useState("");
  const [pfDraft, setPfDraft] = useState(0);
  const [ppsDraft, setPpsDraft] = useState(0);
  const [tagsDraft, setTagsDraft] = useState("");
  const [inputUiDraft, setInputUiDraft] = useState({});
  const [saving, setSaving] = useState(false);
  const [visOpen, setVisOpen] = useState(false);
  const [visBusy, setVisBusy] = useState(false);

  // Runner States
  const [inputs, setInputs] = useState({});

  // Track the schema content to avoid unnecessary reinitializations
  const lastSchemaContent = useRef("");

  // Update inputs when schema changes meaningfully
  useEffect(() => {
    if (!schema) return;

    // Create a key from schema properties to detect real changes
    const schemaContent = JSON.stringify(schema.properties || {});

    // Only update if schema content actually changed
    if (schemaContent !== lastSchemaContent.current) {
      const defaults = defaultsFromSchema(schema);

      // Only update if we have actual properties with defaults
      const hasDefaults = Object.keys(defaults).length > 0;
      const hasProperties = Object.keys(schema.properties || {}).length > 0;


      if (hasProperties) {
        setInputs(defaults);
        lastSchemaContent.current = schemaContent;
      }
    }
  }, [schema]);

  // 🎯 Dynamic pricing calculation for header display
  const pricingCode = monet?.pricing_code || null;
  const isDynamicPricingHeader = (monet?.pricing_mode || "fixed") === "dynamic";
  const [headerDynamicPrice, setHeaderDynamicPrice] = useState(null);

  useEffect(() => {
    if (!isDynamicPricingHeader || !pricingCode) {
      setHeaderDynamicPrice(null);
      return;
    }

    // Filter out empty inputs
    const cleanInputs = {};
    for (const [key, value] of Object.entries(inputs || {})) {
      if (value instanceof File) {
        cleanInputs[key] = { filename: value.name, size: value.size, type: value.type };
      } else if (value !== undefined && value !== null && value !== "") {
        cleanInputs[key] = value;
      }
    }

    const result = evaluatePricingCodeLocally(pricingCode, cleanInputs);
    if (result.success) {
      setHeaderDynamicPrice(result);
    } else {
      setHeaderDynamicPrice(null);
    }
  }, [isDynamicPricingHeader, pricingCode, inputs]);

  const [running, setRunning] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [currentRunId, setCurrentRunId] = useState(null);
  const abortControllerRef = useRef(null);
  const streamOpenRef = useRef(false);
  const [runRes, setRunRes] = useState(null);

  // STATE: Affichage de la console
  // On gère un état "fermé manuellement" pour le bouton Rouge
  const [manuallyClosed, setManuallyClosed] = useState(false);

  const [useStream, setUseStream] = useState(true);
  const [streamLogs, setStreamLogs] = useState("");

  const [reqDebug, setReqDebug] = useState(null);

  const [runOptions, setRunOptions] = useState({
    max_tokens: null,
    max_fiat: null,
    fiat_code: null,
  });

  const runRefreshEmittedRef = useRef(false);

  // Buffering logs
  const logsBufRef = useRef("");
  const flushTimerRef = useRef(0);
  const depRef = useRef({
    installing: false, started: false, done: false,
    printedStart: false, printedEnd: false, installSince: 0, lastEvtAt: 0,
  });

  const flushLogsBuffered = () => {
    if (!logsBufRef.current) return;
    const chunk = logsBufRef.current;
    logsBufRef.current = "";
    setStreamLogs((prev) => {
      const MAX = 200_000;
      const s = (prev + chunk);
      return s.length > MAX ? s.slice(-MAX) : s;
    });
  };
  const scheduleFlush = () => {
    if (flushTimerRef.current) return;
    const delay = document.hidden ? 30 : 16;
    flushTimerRef.current = window.setTimeout(() => {
      flushTimerRef.current = 0;
      flushLogsBuffered();
      if (streamOpenRef.current) scheduleFlush();
    }, delay);
  };
  useEffect(() => () => { if (flushTimerRef.current) clearTimeout(flushTimerRef.current); }, []);

  // Examples
  const [examples, setExamples] = useState([]);
  const hasExamples = Array.isArray(examples) && examples.length > 0;
  useEffect(() => {
    (async () => {
      try {
        if (!slug) return;
        const vers = await apiFetch(`/functions/${encodeURIComponent(fnId || fnIdFromUrl || "")}/versions`, { method: "GET" });
        const latest = Array.isArray(vers) && vers.length ? vers[0] : null;
        if (!latest?.version) {
          setExamples([]);
          return;
        }
        const exs = await apiFetch(`/functions/${encodeURIComponent(fnId || fnIdFromUrl || "")}/versions/${latest.version}/examples`, { method: "GET" });
        setExamples(Array.isArray(exs) ? exs : []);
      } catch {
        setExamples([]);
      }
    })();
  }, [slug, fnId, fnIdFromUrl]);

  // Favorites state
  const [isFavorite, setIsFavorite] = useState(false);
  const [favoriteLoading, setFavoriteLoading] = useState(false);
  const [showSavedAnim, setShowSavedAnim] = useState(false);

  // TopUp Modal & User Balance state
  const [topUpOpen, setTopUpOpen] = useState(false);
  const [userBalance, setUserBalance] = useState(null);

  // Fetch user balance
  useEffect(() => {
    if (!me || !jwt) {
      setUserBalance(null);
      return;
    }
    (async () => {
      try {
        const res = await apiFetch("/me/tokens/balance", { jwt });
        setUserBalance(res?.balance ?? null);
      } catch {
        setUserBalance(null);
      }
    })();
  }, [me, jwt]);

  // Listen for balance refresh events (e.g., after a run completes or top-up)
  useEffect(() => {
    if (!me || !jwt) return;
    const onRefresh = async () => {
      try {
        const res = await apiFetch("/me/tokens/balance", { jwt });
        setUserBalance(res?.balance ?? null);
      } catch {}
    };
    window.addEventListener("functory:tokens:refresh", onRefresh);
    return () => window.removeEventListener("functory:tokens:refresh", onRefresh);
  }, [me, jwt]);

  // Fetch favorite status on mount
  useEffect(() => {
    if (!me || !jwt || !fnId) return;
    (async () => {
      try {
        const res = await apiFetch(`/favorites/${fnId}/status`, { jwt });
        setIsFavorite(res?.is_favorite || false);
      } catch {
        setIsFavorite(false);
      }
    })();
  }, [me, jwt, fnId]);

  // Toggle favorite
  const toggleFavorite = async () => {
    if (!me || !jwt || !fnId || favoriteLoading) return;
    setFavoriteLoading(true);
    try {
      const res = await apiFetch(`/favorites/${fnId}/toggle`, { method: "POST", jwt });
      if (res?.is_favorite !== undefined) {
        setIsFavorite(res.is_favorite);
        // Show "Saved" animation when adding to favorites
        if (res.is_favorite) {
          setShowSavedAnim(true);
          setTimeout(() => setShowSavedAnim(false), 1500);
        }
      }
    } catch (e) {
      push(`Failed to update favorite: ${e?.message || e}`, "error");
    } finally {
      setFavoriteLoading(false);
    }
  };

  // Init drafts
  useEffect(() => {
    if (!info) return;
    const m = normalizeMonetization(info);
    setNameDraft(info?.name || "");
    setDescDraft(description || "");
    setPfDraft(m.price_fixed_tokens / 1000);
    setPpsDraft(m.price_per_second_tokens / 1000);
    setTagsDraft(initialTagsCsv);
    setNameErr("");
    try { setInputUiDraft(getInputUi(info) || {}); } catch { setInputUiDraft({}); }
  }, [info, description]);

  useEffect(() => {
    if (editing && !editable) setEditing(false);
  }, [editable, editing]);

  const HIDE_NAMESPACE =
    !info?.namespace ||
    info?.namespace === HIDDEN_NAMESPACE ||
    String(info?.namespace || "").startsWith("user:");

  const onNameChange = (v) => {
    const val = String(v ?? "");
    setNameDraft(val);
    setNameErr(val.trim() ? "" : "Name is required.");
  };

  const [rawOpen, setRawOpen] = useState(false);
  const rawBusRef = useRef({ append: () => {}, clear: () => {} });

  // Run detail modal
  const [runSheetOpen, setRunSheetOpen] = useState(false);
  const [runSheetId, setRunSheetId] = useState(null);
  const [runSheetLoading, setRunSheetLoading] = useState(false);
  const [runSheetData, setRunSheetData] = useState(null);

  const openRunDetail = async (runId) => {
    if (!runId) return;
    if (!jwt) { push("You must be signed in.", "error"); return; }
    setRunSheetOpen(true);
    setRunSheetId(runId);
    setRunSheetLoading(true);
    setRunSheetData(null);
    try {
      const data = await apiFetch(`/me/runs/${encodeURIComponent(runId)}`, {
        method: "GET",
        jwt,
      });
      setRunSheetData(data);
    } catch (e) {
      push(`Failed to load run: ${e?.message || e}`, "error");
    } finally {
      setRunSheetLoading(false);
    }
  };

  const closeRunDetail = () => {
    setRunSheetOpen(false);
    setRunSheetId(null);
    setRunSheetData(null);
    setRunSheetLoading(false);
  };

  // Actions
  const startEdit = () => setEditing(true);
  const cancelEdit = () => {
    if (!info) return;
    const m0 = normalizeMonetization(info);
    setNameDraft(info.name || "");
    setDescDraft(getDescription(info) || "");
    setPfDraft(m0.price_fixed_tokens / 1000);
    setPpsDraft(m0.price_per_second_tokens / 1000);
    setTagsDraft(initialTagsCsv);
    setNameErr("");
    setEditing(false);
  };

  const saveChanges = async () => {
    if (!slug) return;
    if (!jwt) { push("You must be signed in to save changes.", "error"); return; }
    if (nameErr || !nameDraft?.trim()) return;

    const pfTokens = to6(pfDraft);
    const ppsTokens = to6(ppsDraft);
    const pfNew  = Math.round(pfTokens * 1000);
    const ppsNew = Math.round(ppsTokens * 1000);

    const updatesMeta = {};
    if (nameDraft && nameDraft !== info?.name)
      updatesMeta.name = nameDraft.trim();

    if ((descDraft || "").trim() !== (description || "")) {
      updatesMeta.description = (descDraft || "").trim() || null;
    }

    const nextTags = Array.from(
      new Set(
        String(tagsDraft || "")
          .replace(/[;|]/g, ",")
          .split(/[,\n]/g)
          .map((t) => t.trim().toLowerCase())
          .filter(Boolean)
      )
    );
    if (JSON.stringify(nextTags) !== JSON.stringify(currentTagsArray)) {
      updatesMeta.tags = nextTags;
      updatesMeta.keywords = nextTags;
      updatesMeta.tagsCsv = tagsDraft || "";
    }

    const updatesPricing = {
      price_fixed_tokens: pfNew,
      price_per_second_tokens: ppsNew,
    };

    const cleanUi = (ui) => {
      const out = {};
      for (const [k, v] of Object.entries(ui || {})) {
        const t = String(v?.title || "").trim();
        const h = String(v?.hint || "").trim();
        const p = String(v?.placeholder || "").trim();
        const rec = {};
        if (t) rec.title = t;
        if (h) rec.hint = h;
        if (p) rec.placeholder = p;
        if (Object.keys(rec).length) out[k] = rec;
      }
      return out;
    };
    const oldUi = cleanUi(getInputUi(info) || {});
    const newUi = cleanUi(inputUiDraft || {});
    if (JSON.stringify(oldUi) !== JSON.stringify(newUi)) {
      updatesMeta.input_ui = newUi;
    }

    const doMeta = Object.keys(updatesMeta).length > 0;
    const doPricing = true;

    setSaving(true);
    try {
      let updated = null;

      if (doMeta) {
        const resMeta = await apiFetch(`/f_page/${encodeURIComponent(slug)}`, {
          method: "PATCH",
          json: updatesMeta,
          jwt,
        });
        updated = resMeta || updated;
      }

      if (doPricing) {
        const resPricing = await apiFetch(`/f_page/${encodeURIComponent(slug)}/pricing`, {
          method: "PATCH",
          json: updatesPricing,
          jwt,
        });
        updated = resPricing || updated;
      }

      if (updated?.slug && updated.slug !== slug) {
        setData(updated);
        navigate(`/f/${updated.slug}`, { replace: true });
      } else {
        await refetch();
      }

      setEditing(false);
      push("Saved.", "success");
    } catch (e) {
      push(`Save failed: ${e?.message || e}`, "error");
    } finally {
      setSaving(false);
    }
  };

  // --- Visibility actions ---
  const openVisibilityModal = () => setVisOpen(true);
  const closeVisibilityModal = () => !visBusy && setVisOpen(false);

  const doUnlist = async () => {
    if (!slug || !jwt) { push("You must be signed in.", "error"); return; }
    setVisBusy(true);
    try {
      await apiFetch(`/f_page/${encodeURIComponent(slug)}/visibility/unlisted`, {
        method: "POST",
        jwt,
      });
      await refetch();
      push("Function is now Unlisted.", "success");
      setVisOpen(false);
    } catch (e) {
      push(`Failed to unlist: ${e?.message || e}`, "error");
    } finally {
      setVisBusy(false);
    }
  };

  const doRelist = async () => {
    if (!slug || !jwt) { push("You must be signed in.", "error"); return; }
    setVisBusy(true);
    try {
      await apiFetch(`/f_page/${encodeURIComponent(slug)}/visibility`, {
        method: "PATCH",
        jwt,
        json: { visibility: "public" },
      });
      await refetch();
      push("Function is now Listed (monetized).", "success");
      setVisOpen(false);
    } catch (e) {
      push(`Failed to relist: ${e?.message || e}`, "error");
    } finally {
      setVisBusy(false);
    }
  };

  // -- File uploads & Runner Logic
  const isFileLike = (v) =>
    typeof File !== "undefined" && v instanceof File ||
    (v && typeof v === "object" && typeof v.name === "string" && Number.isFinite(v.size));

  async function uploadOneFile(file, fieldKey) {
    const mimetype = file?.type || "application/octet-stream";
    const res = await submitMainFile({ file, fieldKey, mimetype });
    if (typeof res === "string") return res;
    if (res?.remotePath) return res.remotePath;
    if (res?.bucket && res?.objectKey) return `${res.bucket}/${res.objectKey}`;
    throw new Error("Upload response missing remotePath");
  }

  async function preUploadInputs(raw, path = []) {
    if (isFileLike(raw)) {
      const key = path.join(".") || "file";
      return await uploadOneFile(raw, key);
    }
    if (Array.isArray(raw)) {
      const out = [];
      for (let i = 0; i < raw.length; i++) {
        out.push(await preUploadInputs(raw[i], path.concat(String(i))));
      }
      return out;
    }
    if (raw && typeof raw === "object") {
      const out = {};
      for (const [k, v] of Object.entries(raw)) {
        out[k] = await preUploadInputs(v, path.concat(k));
      }
      return out;
    }
    return raw;
  }

  const runFunction = async (overrideInputs) => {
    if (!slug) return;
    if (!apiKey) {
      push("You need an API key to run this function. Sign in and create one first.", "error");
      return;
    }

    trackEvent("function_run_start", { function_slug: slug, use_stream: useStream });

    let functionId = fnId;
    if (!functionId && isUUID(slug)) {
      functionId = slug;
    }
    if (!functionId) {
      try {
        const fresh = await refetch();
        functionId =
          fresh?.data?.id ||
          fresh?.data?.function_id ||
          fresh?.data?.functionId ||
          pick(fresh?.data, "function.id") ||
          null;
      } catch {}
    }

    if (!functionId) {
      push("Unable to determine function ID. Try reloading the page.", "error");
      return;
    }

    // INIT RUN
    setRunning(true);
    setStopping(false);
    setCurrentRunId(null);
    setManuallyClosed(false); // Important: Réouvre la console si elle était fermée
    streamOpenRef.current = true;
    setRunRes(null);
    setStreamLogs("");
    setReqDebug(null);
    runRefreshEmittedRef.current = false;
    logsBufRef.current = "";
    depRef.current = {
      installing: false, started: false, done: false,
      printedStart: false, printedEnd: false, installSince: 0, lastEvtAt: 0,
    };

    // Create abort controller for cancellation
    abortControllerRef.current = new AbortController();

    try { rawBusRef.current?.clear?.(); } catch {}

    let cookedInputs;
    const effectiveInputs = overrideInputs ?? inputs;
    try {
      cookedInputs = await preUploadInputs(effectiveInputs || {});
    } catch (e) {
      setRunning(false);
      streamOpenRef.current = false;
      push(`File upload failed: ${e?.message || e}`, "error");
      return;
    }

    const payload = {
      function_id: functionId,
      only_main: true,
      main_args: [],
      main_kwargs: cookedInputs,
      user_options: (() => {
        const uo = {};
        const tok = Number(runOptions?.max_tokens);
        if (Number.isFinite(tok) && tok > 0) uo.max_price_tokens = tok;
        const amt = Number(runOptions?.max_fiat);
        const code = String(runOptions?.fiat_code || "").toUpperCase();
        if (Number.isFinite(amt) && amt > 0 && code) {
          uo.max_price_fiat = { amount: amt, currency: code };
        }
        return Object.keys(uo).length ? uo : undefined;
      })(),

    };

    const path = `/gateway/submit?stream=${useStream ? "true" : "false"}`;

    try {
      if (useStream) {
        const final = await postSSE(
          path,
          payload,
          { apiKey, signal: abortControllerRef.current?.signal },
          {
            onRequest: (req) => setReqDebug({
              ...req,
              body: { ...req.body, main_kwargs: payload.main_kwargs, user_options: payload.user_options },
            }),
            onFirstByte: () => {
              setRunRes({ status: "running" });
              scheduleFlush();
              if (!runRefreshEmittedRef.current && functionId) {
                emitRecentRunsRefresh(functionId);
                runRefreshEmittedRef.current = true;
              }
            },
            onRawChunk: (raw) => {
              try { rawBusRef.current?.append?.(raw); } catch {}
            },
            onEvent: (evt) => {
              // Capture run_id from events
              const runId = evt?.run_id || evt?.meta?.run_id;
              if (runId && !currentRunId) {
                setCurrentRunId(runId);
              }

              // Handle cancellation events
              if (evt?.stage === "cancelled" || evt?.status === "cancelled") {
                const reason = evt?.cancel_reason || evt?.reason || "user";
                setRunRes((old) => ({
                  ...(old || {}),
                  status: "cancelled",
                  cancel_reason: reason,
                }));

                if (reason === "insufficient_balance") {
                  push("Run stopped: Insufficient token balance. Please add more tokens.", "warning");
                } else {
                  push("Run was cancelled.", "info");
                }
                return;
              }

              let line = pickUserLog(evt, depRef);
              if (!line && typeof evt?.stdout === "string") line = pickUserLog(evt.stdout, depRef);
              if (!line && typeof evt?.stderr === "string") line = pickUserLog(evt.stderr, depRef);
              if (line) {
                const chunk = line.endsWith("\n") ? line : (line + "\n");
                logsBufRef.current += chunk;
                scheduleFlush();
              }
              if (evt && typeof evt === "object" && evt.status) {
                setRunRes((old) => ({ ...(old || {}), status: evt.status, ...evt }));
                const s = String(evt.status || "").toLowerCase();
                if (!runRefreshEmittedRef.current && functionId && (s === "submitted" || s === "queued" || s === "running" || s === "started")) {
                  emitRecentRunsRefresh(functionId);
                  runRefreshEmittedRef.current = true;
                }
              }
            },
          }
        );
        flushLogsBuffered();

        let cleanReturn =
          final?.meta?.function_return ??
          final?.raw?.function_return ??
          final?.result ??
          extractFunctionReturnFromText(
            (final?.raw?.stdout || "") + "\n" +
            (final?.logs || "") + "\n" +
            (streamLogs || "")
          );

        const compactFinalLogs = collapseDepsInLogs(
          (final?.raw?.stdout || "") + (final?.logs || "")
        );
        if (!streamLogs && compactFinalLogs) {
          setStreamLogs((prev) => prev + compactFinalLogs);
        }

        const safeFinal = {
          ...final,
          logs: collapseDepsInLogs(final?.logs || ""),
          raw: {
            ...(final?.raw || {}),
            stdout: collapseDepsInLogs(final?.raw?.stdout || ""),
          },
          stderr: typeof final?.stderr === "string" ? collapseDepsInLogs(final.stderr) : final?.stderr,
        };

        setRunRes((old) => ({
          ...(old || {}),
          status: safeFinal?.status || "completed",
          ...safeFinal,
          function_return: cleanReturn,
          result: cleanReturn,
          result_display: toDisplayString(cleanReturn),
        }));
        trackEvent("function_run_complete", { function_slug: slug, function_id: functionId });
        push("Run completed.", "success");
        try { window.dispatchEvent(new Event("functory:tokens:refresh")); } catch {}
        if (functionId) emitRecentRunsRefresh(functionId);
      } else {
        const url = backendURL(path);
        const headers = {
          "Content-Type": "application/json",
          "Accept": "application/json",
          "X-API-Key": apiKey,
        };

        setReqDebug({
          url: backendURL(_withBuster(path)),
          method: "POST",
          headers: { ...headers, "X-API-Key": maskApiKey(apiKey || "") },
          body: payload,
        });

        const resp = await fetch(url, {
          method: "POST",
          headers,
          body: JSON.stringify(payload),
        });

        if (!resp.ok) {
          if (resp.status === 405) throw new Error("HTTP 405 (method not allowed) — must POST to /gateway/submit");
          const t = await resp.text().catch(() => "");
          throw new Error(t || `HTTP ${resp.status}`);
        }

        const resJson = await resp.json().catch(() => ({}));
        const cleanReturn =
          resJson?.function_return ??
          resJson?.result ??
          extractFunctionReturnFromText(
            (resJson?.raw?.stdout || "") + "\n" + (resJson?.logs || "")
          );

        const compactLogs = collapseDepsInLogs((resJson?.raw?.stdout || "") + (resJson?.logs || ""));
        if (compactLogs) setStreamLogs(compactLogs);

        const safeJson = {
          ...resJson,
          logs: collapseDepsInLogs(resJson?.logs || ""),
          raw: {
            ...(resJson?.raw || {}),
            stdout: collapseDepsInLogs(resJson?.raw?.stdout || ""),
          },
          stderr: typeof resJson?.stderr === "string" ? collapseDepsInLogs(resJson.stderr) : resJson?.stderr,
        };

        setRunRes({
          ...safeJson,
          status: safeJson?.status || "completed",
          function_return: cleanReturn,
          result: cleanReturn,
          result_display: toDisplayString(cleanReturn),
        });
        trackEvent("function_run_complete", { function_slug: slug, function_id: functionId });
        push("Run completed.", "success");
        try { window.dispatchEvent(new Event("functory:tokens:refresh")); } catch {}
        if (functionId) emitRecentRunsRefresh(functionId);
      }
    } catch (e) {
      flushLogsBuffered();
      const msg = e?.message || String(e);
      const status = e?.status;

      // Handle abort/cancel errors gracefully
      if (e?.name === "AbortError" || msg.includes("Aborted") || msg.includes("abort")) {
        // Already handled by stopRun or manual cancellation
        if (!runRes?.status || runRes.status === "running") {
          setRunRes((old) => ({
            ...(old || {}),
            status: "cancelled",
            cancel_reason: "user",
          }));
        }
      } else {
        trackEvent("function_run_error", { function_slug: slug, error: msg });
        if (status === 401 || status === 403) {
          push("Missing or invalid API key. Sign in and create an API key first.", "error");
        } else {
          push(`Run failed: ${msg}`, "error");
        }
        setRunRes({ status: "failed", error: msg });
      }
    } finally {
      setRunning(false);
      setStopping(false);
      streamOpenRef.current = false;
      abortControllerRef.current = null;
    }
  };

  const fillFromExample = (ex) => {
    const exInputs = ex?.inputs ?? ex?.args ?? {};
    setInputs({ ...defaultsFromSchema(schema), ...(exInputs || {}) });
    push("Example loaded into the form.", "success");
  };

  // Stop/Cancel a running function
  const stopRun = async () => {
    if (!currentRunId || !jwt) {
      // If no run ID yet, just abort the stream
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      setRunning(false);
      streamOpenRef.current = false;
      push("Run aborted.", "info");
      return;
    }

    setStopping(true);
    try {
      const res = await apiFetch(`/me/runs/${currentRunId}/cancel`, {
        method: "POST",
        jwt,
      });

      if (res?.success) {
        push("Execution stopped", "stopped");
        setRunRes((old) => ({
          ...(old || {}),
          status: "cancelled",
          cancel_reason: "user",
        }));
      } else {
        push(res?.message || "Failed to stop run.", "error");
      }

      // Abort the stream
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    } catch (e) {
      push(`Failed to stop run: ${e?.message || e}`, "error");
    } finally {
      setStopping(false);
      setRunning(false);
      streamOpenRef.current = false;
    }
  };

  /* ------------------------- Render ------------------------- */

  if (isLoading && !info) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-6">
        <SkeletonCard />
      </div>
    );
  }

  if (error) {
    const code = error?.status || 0;
    const msg =
      code === 404
        ? "Function not found."
        : code === 403
        ? "This function is private."
        : `Error: ${error?.message || error}`;
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-10 text-center">
        <div>
          <h1 className="text-3xl font-bold mb-4">Oops.</h1>
          <p className="text-slate-600">{msg}</p>
          <Link to="/catalog" className="mt-6 inline-block text-blue-600 underline">Go to Catalog</Link>
        </div>
      </div>
    );
  }

  const pfMicro = Number(monet?.price_fixed_tokens ?? 0);
  const ppsMicro = Number(monet?.price_per_second_tokens ?? 0);
  const pf = pfMicro / 1000;
  const pps = ppsMicro / 1000;

  // 🎯 Dynamic pricing: use pricing_summary if available
  const pricingMode = monet?.pricing_mode || "fixed";
  const pricingSummary = monet?.pricing_summary;
  const pricingDescription = monet?.pricing_description;
  const isDynamicPricing = pricingMode === "dynamic";

  // 🎯 Dynamic pricing: show calculated price + base rate
  let _pricingTxt;
  let _baseRateTxt = null;
  if (isDynamicPricing) {
    // If we have a calculated price, show it
    if (headerDynamicPrice?.success && headerDynamicPrice?.price_usd !== undefined) {
      _pricingTxt = formatPriceUsd(headerDynamicPrice.price_usd);
      // Base rate shown separately
      if (pricingSummary) {
        _baseRateTxt = pricingSummary.replace(/\/run$/i, "").trim();
      }
    } else {
      // Fallback to pricing_summary
      _pricingTxt = pricingSummary
        ? pricingSummary.replace(/\/run$/i, "").trim()
        : "Dynamic";
    }
  } else {
    // Fixed pricing: show fixed + variable/s
    _pricingTxt =
      pf === 0 && pps === 0
        ? "0,001/s"
        : `${to6(pf)} + ${to6(pps)}/s`;
  }

  const ownerId =
    info?.created_by_user_id || pick(info, "creator.id") || info?.user_id || pick(info, "function.user_id") || null;
  const meId = me?.id || pick(me, "user.id") || null;
  const meUsername = me?.username || pick(me, "user.username") || null;
  const _isOwner = !!(
    (meId && ownerId && meId === ownerId) ||
    (meUsername && creatorUsername && String(meUsername).toLowerCase() === String(creatorUsername).toLowerCase())
  );

  if (isOwner) {
    _pricingTxt += " (just exec price for you)";
  }

  /* ------------------------- SEO ------------------------- */
  const w = typeof window !== "undefined" ? window : null;
  const origin = w ? w.location.origin : "https://functory.dev";
  const canonical = makeCanonical(origin, `/f/${encodeURIComponent(info?.slug || slug || "")}`);
  const seoTitle = `${info?.name || slug || "Function"} — Functory`;
  const robots = isUnlisted ? "noindex,nofollow" : "index,follow";
  const seoDesc = (() => {
    const raw = (description || "").replace(/\s+/g, " ").trim();
    return raw ? raw.slice(0, 300) : "Run, Publish & Monetize compute. Build functions, ship APIs, get paid.";
  })();
  const seoKeywords = currentTagsArray && currentTagsArray.length ? currentTagsArray : undefined;
  const seoJsonLd = jsonLdFunction(origin, {
    title: info?.name,
    summary: undefined,
    description: description || undefined,
    slug: info?.slug || slug,
    id: fnId || fnIdFromUrl || undefined,
    price_tokens: Number(monet?.price_fixed_tokens || 0) / 1000,
  });
  let backendOrigin;
  try { backendOrigin = new URL(backendURL("/")).origin; } catch {}

  // LOGIQUE D'AFFICHAGE DU TERMINAL
  const activeRun = running || !!runRes || !!streamLogs || !!reqDebug;
  // On ne montre le terminal que s'il y a un run actif ET que l'utilisateur ne l'a pas fermé manuellement
  const showRunPane = activeRun && !manuallyClosed;

  /* ------------------------- VISUAL STRUCTURE ------------------------- */

  return (
    <div className="relative w-full min-h-screen text-slate-900 font-sans selection:bg-black selection:text-white">
      {/* Background Fixe */}
      <div className="fixed inset-0 z-0">
        <GridPattern />
      </div>

      <SEO
        title={seoTitle}
        description={seoDesc}
        keywords={seoKeywords}
        canonical={canonical}
        robots={robots}
        preconnectHref={backendOrigin}
        openGraph={{ url: canonical, type: "website", title: seoTitle, description: seoDesc, siteName: "Functory" }}
        jsonLd={seoJsonLd}
      />

      {/* Main Container */}
      <div className="relative z-10 max-w-7xl mx-auto px-4 md:px-6 pt-24 pb-32 space-y-12">
        
        {/* --- HEADER SECTION --- */}
        <header className="flex flex-col md:flex-row md:items-start justify-between gap-8">
          <div className="flex-1 space-y-6">
            <div className="space-y-2">
              <div className="flex items-center gap-3 text-sm font-bold text-slate-400 uppercase tracking-widest">
                 <Terminal size={14} className="text-black" />
                 <span>Function</span>
                 {info?.namespace && !HIDE_NAMESPACE && (
                    <>
                      <span className="text-slate-300">/</span>
                      <span className="text-slate-600">{info.namespace}</span>
                    </>
                 )}
              </div>

              {!editing ? (
                <h1 className="text-5xl md:text-6xl lg:text-7xl font-bold tracking-tighter text-black leading-[1.1]">
                  {info?.name || slug}
                </h1>
              ) : (
                <div className="max-w-2xl">
                  <Field error={nameErr}>
                    <InputShell invalid={!!nameErr} className="bg-transparent border-0 p-0 shadow-none ring-0">
                      <TextInput
                        value={nameDraft}
                        onChange={(e) => onNameChange(e.target.value)}
                        placeholder="my_function"
                        autoFocus
                        className="text-5xl md:text-6xl font-bold tracking-tighter bg-transparent border-b-2 border-black/20 focus:border-black rounded-none px-0 py-2 h-auto placeholder:text-slate-300 transition-colors"
                      />
                    </InputShell>
                  </Field>
                </div>
              )}
            </div>

            {/* Metadata / Tags */}
            {!editing && (
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <div className="inline-flex items-center gap-2">
                  <div
                    className={cls(
                      "inline-flex items-center gap-2 px-3 py-1.5 rounded-full font-mono text-xs shadow-lg shadow-slate-200",
                      headerDynamicPrice?.success
                        ? "bg-emerald-600 text-white"
                        : "bg-black text-white"
                    )}
                    title={pricingDescription || (isDynamicPricing ? "Dynamic pricing based on inputs" : "Fixed pricing")}
                  >
                      <Zap size={12} className={running ? "animate-pulse text-yellow-300" : "text-slate-400"} />
                      {_pricingTxt}
                      {isDynamicPricing && (
                        <span className="text-[9px] font-medium px-1.5 py-0.5 rounded-full bg-purple-400/30 text-purple-200">
                          DYNAMIC
                        </span>
                      )}
                  </div>
                  {/* Base rate shown to the right when price is calculated */}
                  {_baseRateTxt && (
                    <span className="text-xs text-slate-500 font-medium">
                      {_baseRateTxt}
                    </span>
                  )}
                </div>

                {creatorUsername && !isOwner && (
                    <Link to={`/u/${creatorUsername}`} className="group inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white border border-slate-200 hover:border-black transition-colors font-medium">
                        <span className="w-5 h-5 rounded-full bg-gradient-to-tr from-sky-400 to-emerald-400" />
                        @{creatorUsername}
                    </Link>
                )}
                
                {isOwner && (
                    <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold uppercase tracking-wider">
                        <Lock size={12} />
                        You own this
                    </span>
                )}

                {/* Tags Keywords */}
                {currentTagsArray.slice(0, 4).map(kw => (
                    <Link key={kw} to={`/catalog?q=${encodeURIComponent(kw)}`} className="px-3 py-1.5 rounded-full bg-white border border-slate-200 text-slate-600 hover:text-black hover:border-slate-400 transition-colors text-xs font-medium">
                        #{kw}
                    </Link>
                ))}

                {/* Favorite Button - optimized, simple CSS transitions */}
                {me && !isOwner && (
                  <div className="relative">
                    <button
                      onClick={toggleFavorite}
                      disabled={favoriteLoading}
                      className={cls(
                        "inline-flex items-center justify-center w-7 h-7 rounded-full border transition-all duration-200 active:scale-90",
                        isFavorite
                          ? "bg-rose-50 border-rose-200 text-rose-500"
                          : "bg-white border-slate-200 text-slate-400 hover:text-rose-500 hover:border-rose-200 hover:bg-rose-50/50",
                        favoriteLoading && "opacity-50 cursor-wait"
                      )}
                      title={isFavorite ? "Remove from favorites" : "Add to favorites"}
                    >
                      <Heart
                        size={14}
                        className={cls(
                          "transition-all duration-300",
                          isFavorite && "fill-rose-500"
                        )}
                      />
                    </button>

                    {/* Simple "Saved!" tooltip */}
                    {showSavedAnim && (
                      <span className="absolute -top-6 left-1/2 -translate-x-1/2 px-2 py-0.5 bg-gradient-to-r from-rose-500 to-pink-500 text-white text-[10px] font-bold rounded-full whitespace-nowrap shadow-lg animate-pulse">
                        Saved!
                      </span>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Action Buttons */}
          <div className="flex items-center gap-3 shrink-0">
             <IfAdmin>
                <button onClick={() => setRawOpen((o) => !o)} className="p-3 rounded-full bg-white border border-slate-200 text-slate-500 hover:text-black hover:border-black transition-all" title="Raw Logs">
                    <Terminal size={20} />
                </button>
             </IfAdmin>

             {editable && (
                !editing ? (
                  <button onClick={startEdit} className="px-6 py-3 rounded-full bg-slate-900 text-white font-bold hover:bg-black transition-all hover:scale-105 shadow-xl shadow-slate-200">
                    Edit Function
                  </button>
                ) : (
                  <div className="flex items-center gap-2 bg-white p-1.5 rounded-full border border-slate-200 shadow-xl">
                     <button onClick={cancelEdit} className="px-5 py-2.5 rounded-full text-slate-600 hover:bg-slate-50 font-medium transition-colors">
                        Cancel
                     </button>
                     <button onClick={saveChanges} disabled={saving || !nameDraft} className="px-5 py-2.5 rounded-full bg-black text-white font-bold hover:bg-slate-800 transition-colors disabled:opacity-50">
                        {saving ? "Saving..." : "Save Changes"}
                     </button>
                  </div>
                )
             )}
          </div>
        </header>

        {/* --- MAIN CONTENT GRID --- */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            {/* Left Column (Inputs, Run) */}
            <div className={cls("space-y-8", showRunPane ? "lg:col-span-5" : "lg:col-span-7")}>
                
                {/* 1. Editor Description (only when editing) */}
                {editing && (
                   <BentoWrapper title="Description & Pricing" icon={Code2}>
                      <PublicFunctionEditor
                        descDraft={descDraft} setDescDraft={setDescDraft}
                        tagsDraft={tagsDraft} setTagsDraft={setTagsDraft}
                        pfDraft={pfDraft} setPfDraft={setPfDraft}
                        ppsDraft={ppsDraft} setPpsDraft={setPpsDraft}
                        monet={monet} isOwner={isOwner}
                      />
                   </BentoWrapper>
                )}

                 {/* 1b. Editor Inputs UI (only when editing) */}
                 {editing && hasInputs && (
                    <BentoWrapper title="Form Configuration" icon={Box}>
                         <InputsUiEditor schema={schema} value={inputUiDraft} onChange={setInputUiDraft} />
                    </BentoWrapper>
                 )}

                {/* 2. Standard Description (Read Only) with Expand/Collapse */}
                {!editing && hasDescription && (
                    <ExpandableDescription description={description} />
                )}

                {/* 3. INPUTS CARD (The Runner) */}
                {!editing && (
                    <BentoWrapper 
                        className="bg-white border-slate-200 ring-1 ring-slate-100 shadow-2xl shadow-slate-200/50"
                        title="Run Function"
                        icon={Zap}
                    >
                         {/* On injecte le composant existant mais dans notre wrapper stylé */}
                         <div className="-mt-2">
                             <InputsCard
                                schema={schema}
                                inputs={inputs}
                                setInputs={setInputs}
                                runFunction={runFunction}
                                running={running}
                                fnId={fnId || fnIdFromUrl}
                                apiKey={apiKey}
                                useStream={useStream}
                                setUseStream={setUseStream}
                                monet={monet}
                                isOwner={isOwner}
                                description={null} // Masqué ici car affiché au dessus
                                runOptions={runOptions}
                                setRunOptions={setRunOptions}
                                userBalance={userBalance}
                                onOpenTopUp={() => setTopUpOpen(true)}
                              />
                         </div>
                    </BentoWrapper>
                )}

                {/* Examples & Review */}
                {!editing && (
                    <>
                       {hasExamples && (
                           <BentoWrapper title="Examples" icon={Sparkles} delay={0.1}>
                               <ExamplesCard examples={examples} onFill={fillFromExample} />
                           </BentoWrapper>
                       )}
                       
                       <div className="pt-8">
                           <PublicFunctionReviews slug={slug} fnId={fnId || fnIdFromUrl} isOwner={isOwner} />
                       </div>
                    </>
                )}

            </div>

            {/* Right Column (Results) */}
            <div className={cls("space-y-8", showRunPane ? "lg:col-span-7" : "lg:col-span-5")}>

                 {/* RESULTS (Terminal Console Interactif) */}
                 {showRunPane && (
                    <div className="sticky top-24">
                        <LiveExecutionConsole
                            runRes={runRes}
                            liveLogs={streamLogs}
                            running={running}
                            onClose={() => setManuallyClosed(true)}
                            onStop={stopRun}
                            stopping={stopping}
                        />
                    </div>
                 )}

                 {/* Si on a minimisé ou fermé (et qu'on ne voit plus le terminal grand format),
                     OU si on n'a jamais lancé de run, on affiche les Recent Runs ou Share Use. */}
                 {!editing && (!showRunPane) && (
                    <div className="space-y-6">
                         <BentoWrapper title="Integration" icon={Share2}>
                            <ShareUseCard
                                slug={slug}
                                canonicalSlug={info?.slug || null}
                                fnId={fnId || fnIdFromUrl || null}
                                schema={schema}
                                inputs={inputs}
                                functionName={info?.name || null}
                            />
                         </BentoWrapper>

                         <PublicRecentRunsCard
                            fnId={fnId || fnIdFromUrl}
                            onOpenDetail={openRunDetail}
                         />
                    </div>
                 )}
                 
                 {/* Si le terminal est affiché, on met quand même les runs récents en dessous mais moins visible */}
                 {!editing && showRunPane && (
                     <div className="pt-8 opacity-80 hover:opacity-100 transition-opacity">
                        <PublicRecentRunsCard
                            fnId={fnId || fnIdFromUrl}
                            onOpenDetail={openRunDetail}
                        />
                     </div>
                 )}

                 {/* Si "manuallyClosed" est vrai mais que le run est toujours actif/dispo,
                     le LiveExecutionConsole peut être en mode minimisé (géré par lui-même s'il reste monté,
                     mais ici on l'a démonté avec le showRunPane).
                     
                     FIX: Pour supporter le bouton "Orange" (minimize) du composant LiveExecutionConsole,
                     le composant doit RESTER MONTÉ mais changer son propre affichage.
                     
                     La logique actuelle utilise showRunPane qui dépend de manuallyClosed.
                     Si manuallyClosed=true => showRunPane=false => LiveExecutionConsole est démonté.
                     Donc le bouton Rouge marche (démontage).
                     
                     Pour le bouton Orange (minimize), c'est interne au composant LiveExecutionConsole.
                     Il va rendre un petit onglet "fixed" en bas de page.
                     Mais attention: si showRunPane est true, il prend de la place dans la grille (col-span-7).
                     Si on minimise, on veut peut-être qu'il ne prenne plus de place dans la grille.
                     
                     Actuellement, le composant gère son affichage "fixed" ou "sticky". 
                     Si on clique Orange, il devient fixed bottom-right.
                     La div parent dans PublicFunctionPage reste présente (sticky top-24) mais vide visuellement ?
                     Non, LiveExecutionConsole retourne le markup.
                  */}

            </div>
        </div>


        {/* --- ADMIN: TRANSFERT DE PROPRIÉTÉ (discret, en bas) --- */}
        <AdminFunctionTransferPanel
          functionId={fnId || fnIdFromUrl}
          currentOwner={
            ownerId
              ? {
                  id: ownerId,
                  username: creatorUsername,
                  email: null,
                  is_ghost: info?.created_by_is_ghost || false,
                }
              : null
          }
          onTransferred={() => refetch()}
        />

        {/* --- FOOTER VISIBILITY ACTIONS (Editing) --- */}
        {editing && editable && (
          <div className="flex justify-center pt-12 pb-20">
            <button
              type="button"
              onClick={openVisibilityModal}
              className={cls(
                "group relative inline-flex items-center justify-center gap-3 px-8 py-4 rounded-full text-lg font-bold transition-all duration-300 shadow-xl hover:-translate-y-1",
                isListed 
                  ? "bg-white text-red-600 border border-slate-200 hover:bg-red-50 hover:border-red-200"
                  : "bg-black text-white hover:bg-slate-800"
              )}
            >
              {isListed ? (
                  <>
                    <Globe size={20} className="group-hover:text-red-600" />
                    Make Unlisted
                  </>
              ) : (
                  <>
                    <Globe size={20} />
                    Publish to Catalog
                  </>
              )}
            </button>
          </div>
        )}

      </div>

      {/* --- MODALS --- */}

      {/* Visibility Modal */}
      {visOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-slate-900/60" onClick={closeVisibilityModal} />
          <div className="relative w-full max-w-md rounded-3xl border border-slate-200 bg-white p-8 shadow-2xl"
          >
            <header className="mb-6">
              <h3 className="text-2xl font-bold text-slate-900">
                {isListed ? "Unlist function?" : "Relist function?"}
              </h3>
              <p className="mt-2 text-slate-500 leading-relaxed">
                {isListed
                  ? "Unlisted functions are hidden from search but remain accessible via direct link."
                  : "Relisting makes this function visible in the public catalog and search results."}
              </p>
            </header>
            <div className="flex items-center justify-end gap-3">
              <button
                onClick={closeVisibilityModal}
                className="px-5 py-2.5 rounded-full text-slate-600 font-medium hover:bg-slate-50"
                disabled={visBusy}
              >
                Cancel
              </button>
              <button
                onClick={isListed ? doUnlist : doRelist}
                disabled={visBusy}
                className={cls(
                    "px-6 py-2.5 rounded-full text-white font-bold shadow-lg transition-transform active:scale-95",
                    isListed ? "bg-red-600 hover:bg-red-700" : "bg-emerald-600 hover:bg-emerald-700"
                )}
              >
                {visBusy ? "Processing..." : (isListed ? "Unlist Now" : "Relist Now")}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Admin Raw Logs */}
      <IfAdmin>
        <RawLogsPane open={rawOpen} busRef={rawBusRef} />
      </IfAdmin>

      {/* Run Detail Sheet */}
      <RunDetailSheet
        open={runSheetOpen}
        onClose={closeRunDetail}
        runId={runSheetId}
        data={runSheetData}
        loading={runSheetLoading}
      />

      {/* Insufficient Balance Modal */}
      <InsufficientBalanceModal
        open={topUpOpen}
        onClose={() => setTopUpOpen(false)}
        shortfallTokens={Math.max(0, (monet?.price_fixed_tokens || 0) - (userBalance || 0))}
        requiredTokens={monet?.price_fixed_tokens || 0}
        currentBalance={userBalance || 0}
      />

      {/* Notification system */}
      <NotificationContainer />
    </div>
  );
}