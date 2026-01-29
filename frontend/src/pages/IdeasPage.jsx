// src/pages/IdeasPage.jsx
import React, { useEffect, useMemo, useState } from "react";
import {
  Page, Button, Input, SkeletonCard,
  useApi, apiFetch, useAuth, useToast,
  cls, fmtDate, fmtInt,
} from "@/App";
import { FunctionCard } from "./CatalogPage"; // carte réutilisée

// ---------- UI bits ----------
function Pill({ children, className = "" }) {
  return (
    <span className={cls(
      "inline-flex items-center rounded-full border px-2 py-0.5 text-xs",
      "border-slate-200 bg-white text-slate-600", className
    )}>{children}</span>
  );
}
function Tag({ t }) { return <Pill className="mr-1 mb-1">{t}</Pill>; }
function EmptyState({ title = "No items", hint }) {
  return (
    <div className="border rounded-2xl p-6 bg-white text-center text-slate-600">
      <div className="font-semibold text-slate-800">{title}</div>
      {hint && <div className="mt-1 text-sm">{hint}</div>}
    </div>
  );
}
function Modal({ open, onClose, title, children, className = "max-w-xl" }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 p-4 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/30" onClick={onClose} />
      <div className={cls(
        "relative w-full rounded-3xl border border-slate-200 bg-white shadow-xl",
        className
      )}>
        <div className="p-4 border-b flex items-center justify-between">
          <div className="font-semibold">{title}</div>
          <button className="p-1 rounded hover:bg-slate-100" onClick={onClose} aria-label="Close">✕</button>
        </div>
        <div className="p-4">{children}</div>
      </div>
    </div>
  );
}
function ConfirmDanger({ onConfirm, children = "Delete" }) {
  const [ask, setAsk] = useState(false);
  if (!ask) {
    return (
      <Button variant="danger" size="sm" onClick={() => setAsk(true)}>
        {children}
      </Button>
    );
  }
  return (
    <div className="inline-flex gap-2">
      <Button variant="danger" size="sm" onClick={onConfirm}>Confirm</Button>
      <Button variant="outline" size="sm" onClick={() => setAsk(false)}>Cancel</Button>
    </div>
  );
}

// ---------- API helpers ----------
const qstr = (o) => Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== "")
  .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`).join("&");

// Tentative robuste pour récupérer le résumé d’une fonction (name/desc/icon…)
async function fetchFunctionMeta({ id, jwt }) {
  const tries = [
    `/v0/functions/${encodeURIComponent(id)}`,
    `/functions/${encodeURIComponent(id)}`,
  ];
  for (const path of tries) {
    try {
      const f = await apiFetch(path, { jwt });
      if (f && f.id) return f;
    } catch {}
  }
  return null;
}

// ---------- Create Idea (modal) ----------
function CreateIdeaModal({ open, onClose, onCreated }) {
  const { jwt } = useAuth();
  const { push } = useToast();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [tagsText, setTagsText] = useState("");
  const [busy, setBusy] = useState(false);

  const tags = useMemo(
    () => tagsText.split(/[,\s]+/).map(s => s.trim().toLowerCase()).filter(Boolean).slice(0, 20),
    [tagsText]
  );
  const canSubmit = title.trim().length >= 3 && description.trim().length >= 3 && !busy;

  async function submit() {
    if (!canSubmit) return;
    setBusy(true);
    try {
      const payload = { title: title.trim(), description: description.trim(), tags };
      const idea = await apiFetch("/v0/ideas", { method: "POST", json: payload, jwt });
      push("Idea created ✔️", "success");
      setTitle(""); setDescription(""); setTagsText("");
      onCreated?.(idea);
      onClose?.();
    } catch (e) {
      push(`Create failed: ${e?.message || e}`, "danger");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Suggest a new function idea">
      <div className="grid gap-3">
        <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Short title (3–200 chars)" maxLength={200} />
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Describe the need/problem and expected output…"
          className="border rounded-lg px-3 py-2 min-h-28"
          maxLength={4000}
        />
        <Input value={tagsText} onChange={(e) => setTagsText(e.target.value)} placeholder="Tags (csv or space-separated)" />
        <div className="flex items-center justify-between">
          <div className="text-xs text-slate-500">
            {tags.length ? <>Tags:&nbsp;{tags.map(t => <Tag key={t} t={t} />)}</> : "Up to 20 tags"}
          </div>
          <Button onClick={submit} disabled={!canSubmit || busy}>
            {busy ? "Creating…" : "Create"}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

// ---------- Selectable Function Card (clic = sélection, pas de lien) ----------
function SelectableFunctionCard({ f, selected, onPick }) {
  function handleClick(e) {
    if (e?.target && (e.target.tagName === "A" || e.target.closest?.("a"))) {
      e.preventDefault();
      e.stopPropagation();
    }
    onPick?.(f.id);
  }
  function handleKeyDown(e) {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onPick?.(f.id);
    }
  }
  return (
    <div
      role="radio"
      aria-checked={selected}
      tabIndex={0}
      onClick={handleClick}
      onKeyDown={handleKeyDown}
      className={cls(
        "relative rounded-2xl ring-1 ring-slate-200 hover:ring-slate-300 transition",
        "bg-white cursor-pointer [&_a]:pointer-events-none",
        selected && "ring-2 ring-slate-900"
      )}
    >
      <FunctionCard
        showIcon
        item={{
          id: f.id,
          name: f.name,
          description: f.description,
          keywords: Array.isArray(f.keywords) ? f.keywords : [],
          icon_url: f.icon_url || f.icon || undefined,
          monetization: f.monetization || null,
          rating_avg_all: f.rating_avg_all || 0,
          rating_count_all: f.rating_count_all || 0,
        }}
      />
      <div className="px-3 pb-3">
        <label className="inline-flex items-center gap-2 text-sm select-none">
          <input type="radio" name="fnPick" checked={selected} onChange={() => onPick?.(f.id)} />
          {selected ? "Selected" : "Pick this function"}
        </label>
      </div>
      <div className={cls(
        "absolute top-3 right-3 rounded-full px-2 py-0.5 text-xs font-medium",
        selected ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-600"
      )}>
        {selected ? "Selected" : "Tap to select"}
      </div>
    </div>
  );
}

// ---------- Community Suggestions (modal): liste des propositions ----------
function CommunitySuggestionsModal({ open, onClose, ideaId, isOwner, onChanged }) {
  const { jwt } = useAuth();
  const { push } = useToast();
  const [loading, setLoading] = useState(false);
  const [cands, setCands] = useState([]);

  useEffect(() => {
    let alive = true;
    (async () => {
      if (!open) return;
      setLoading(true);
      try {
        const rows = await apiFetch(`/v0/ideas/${ideaId}/candidates`, { method: "GET", jwt });
        if (!alive) return;
        setCands(Array.isArray(rows) ? rows : []);
      } catch (e) {
        if (alive) setCands([]);
        push(`Failed to load suggestions: ${e?.message || e}`, "danger");
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, [open, ideaId, jwt, push]);

  function groupByStatus(items) {
    const acc = { accepted: [], suggested: [], rejected: [] };
    for (const x of items) {
      const s = (x.status || "suggested");
      if (acc[s]) acc[s].push(x);
      else acc.suggested.push(x);
    }
    return acc;
  }

  async function acceptOne(c) {
    try {
      await apiFetch(`/v0/ideas/${ideaId}/candidates/${c.id}/accept`, { method: "POST", jwt });
      // met à jour localement
      setCands(prev => prev.map(x => x.id === c.id ? { ...x, status: "accepted", decided_at: new Date().toISOString() } : x));
      onChanged?.();
      push("Suggestion accepted ✔️", "success");
    } catch (e) {
      push(`Accept failed: ${e?.message || e}`, "danger");
    }
  }

  async function rejectOne(c) {
    try {
      await apiFetch(`/v0/ideas/${ideaId}/candidates/${c.id}/reject`, {
        method: "POST",
        json: { reason: null },
        jwt
      });
      setCands(prev => prev.map(x => x.id === c.id ? { ...x, status: "rejected", decided_at: new Date().toISOString() } : x));
      onChanged?.();
      push("Suggestion rejected", "info");
    } catch (e) {
      push(`Reject failed: ${e?.message || e}`, "danger");
    }
  }

  const { accepted, suggested, rejected } = groupByStatus(cands);
  const hasAny = cands.length > 0;

  return (
    <Modal open={open} onClose={onClose} title="Community suggestions" className="max-w-5xl">
      <div className="max-h-[72vh] overflow-y-auto pr-1 pt-1">
        {loading && !hasAny ? (
          <SkeletonCard lines={5} />
        ) : !hasAny ? (
          <EmptyState title="No suggestions yet" hint="When the community suggests functions, they'll appear here." />
        ) : (
          <div className="space-y-8">
            {/* Accepted */}
            {accepted.length > 0 && (
              <section>
                <div className="mb-2 flex items-center gap-2">
                  <Pill className="bg-emerald-50 border-emerald-200 text-emerald-700">accepted</Pill>
                  <div className="text-xs text-slate-500">{accepted.length}</div>
                </div>
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {accepted.map((c) => (
                    <SuggestionItem key={c.id} cand={c} isOwner={isOwner} onAccept={acceptOne} onReject={rejectOne} />
                  ))}
                </div>
              </section>
            )}

            {/* Pending / suggested */}
            <section>
              <div className="mb-2 flex items-center gap-2">
                <Pill className="bg-amber-50 border-amber-200 text-amber-700">pending</Pill>
                <div className="text-xs text-slate-500">{suggested.length}</div>
              </div>
              {suggested.length ? (
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {suggested.map((c) => (
                    <SuggestionItem key={c.id} cand={c} isOwner={isOwner} onAccept={acceptOne} onReject={rejectOne} />
                  ))}
                </div>
              ) : (
                <div className="text-sm text-slate-500">No pending suggestions.</div>
              )}
            </section>

            {/* Rejected */}
            {rejected.length > 0 && (
              <section>
                <div className="mb-2 flex items-center gap-2">
                  <Pill className="bg-slate-100 border-slate-200 text-slate-600">rejected</Pill>
                  <div className="text-xs text-slate-500">{rejected.length}</div>
                </div>
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {rejected.map((c) => (
                    <SuggestionItem key={c.id} cand={c} isOwner={isOwner} onAccept={acceptOne} onReject={rejectOne} />
                  ))}
                </div>
              </section>
            )}
          </div>
        )}
      </div>
      <div className="mt-4 border-t pt-3 flex justify-end">
        <Button variant="outline" onClick={onClose}>Close</Button>
      </div>
    </Modal>
  );
}

// Un item de suggestion avec aperçu de fonction
function SuggestionItem({ cand, isOwner, onAccept, onReject }) {
  const { jwt } = useAuth();
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    (async () => {
      setLoading(true);
      try {
        const f = await fetchFunctionMeta({ id: cand.function_id, jwt });
        if (!alive) return;
        setMeta(f ? {
          id: f.id,
          name: f.name,
          description: f.description,
          keywords: Array.isArray(f.keywords) ? f.keywords : [],
          icon_url: f.icon_url || f.icon || null,
          monetization: f.monetization || null,
          rating_avg_all: f.rating_avg_all || 0,
          rating_count_all: f.rating_count_all || 0,
        } : null);
      } catch {
        if (alive) setMeta(null);
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, [cand.function_id, jwt]);

  const authorShort = cand.proposed_by_user_id ? cand.proposed_by_user_id.slice(0, 6) : "anon";

  return (
    <div className="rounded-2xl ring-1 ring-slate-200 bg-white p-3">
      {/* Aperçu fonction (card si meta sinon fallback simple) */}
      <div className={cls("[&_a]:pointer-events-none")}>
        {loading ? (
          <SkeletonCard lines={3} />
        ) : meta ? (
          <FunctionCard showIcon item={meta} />
        ) : (
          <div className="border rounded-xl p-3 bg-slate-50">
            <div className="text-sm text-slate-600">Function ID</div>
            <div className="font-mono text-xs text-slate-900">{cand.function_id}</div>
          </div>
        )}
      </div>

      {/* Infos suggestion */}
      <div className="mt-2 text-xs text-slate-500 flex items-center justify-between gap-2">
        <div className="truncate">
          by{" "}
          {cand.proposed_by_user_id ? (
            <a
              href={`/u/${encodeURIComponent(cand.proposed_by_user_id)}`}
              className="font-medium text-slate-700 hover:underline"
            >
              @{authorShort}
            </a>
          ) : (
            <span className="font-medium text-slate-700">anonymous</span>
          )}
          {" "}• {fmtDate(cand.created_at)}
        </div>
        <Pill className={cls(
          cand.status === "accepted" && "bg-emerald-50 border-emerald-200 text-emerald-700",
          cand.status === "rejected" && "bg-slate-100 border-slate-200 text-slate-600",
          cand.status === "suggested" && "bg-amber-50 border-amber-200 text-amber-700"
        )}>
          {cand.status}
        </Pill>
      </div>

      {cand.note && (
        <div className="mt-2 text-sm text-slate-700">
          {cand.note}
        </div>
      )}

      {/* Actions (seulement pour le créateur de l’idée et statut pending) */}
      {isOwner && cand.status === "suggested" && (
        <div className="mt-3 flex gap-2">
          <Button size="sm" onClick={() => onAccept?.(cand)}>Accept</Button>
          <Button size="sm" variant="outline" onClick={() => onReject?.(cand)}>Reject</Button>
        </div>
      )}
    </div>
  );
}

// ---------- Attach Function (modal): scrollable + 6 par 6 + “Load more” ----------
function AttachFunctionModal({ open, onClose, ideaId, onProposed }) {
  const PAGE_SIZE = 6;
  const { jwt, me } = useAuth();
  const { push } = useToast();

  const [loading, setLoading] = useState(false);
  const [functions, setFunctions] = useState([]);
  const [nextOffset, setNextOffset] = useState(0);
  const [total, setTotal] = useState(0);

  const [fnId, setFnId] = useState("");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const filtered = functions;

  useEffect(() => {
    if (!open) return;
    setFunctions([]);
    setNextOffset(0);
    setTotal(0);
    setFnId("");
  }, [open]);

  useEffect(() => {
    let alive = true;
    (async () => {
      if (!open) return;
      setLoading(true);
      try {
        const handle = (me?.username || me?.user_id || "").trim();
        if (!handle) {
          if (alive) { setFunctions([]); setTotal(0); setNextOffset(null); }
          return;
        }
        const url = `/profiles/handle/${encodeURIComponent(handle)}/functions?offset=0&limit=${PAGE_SIZE}`;
        const res = await apiFetch(url, { method: "GET", jwt });
        const items = Array.isArray(res?.items) ? res.items : [];
        if (!alive) return;
        setFunctions(items);
        setTotal(Number(res?.total || items.length || 0));
        setNextOffset(res?.next_offset ?? null);
      } catch {
        if (alive) { setFunctions([]); setTotal(0); setNextOffset(null); }
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, [open, jwt, me]);

  async function loadMore() {
    if (loading || nextOffset == null) return;
    setLoading(true);
    try {
      const handle = (me?.username || me?.user_id || "").trim();
      if (!handle) return;
      const url = `/profiles/handle/${encodeURIComponent(handle)}/functions?offset=${encodeURIComponent(nextOffset)}&limit=${PAGE_SIZE}`;
      const res = await apiFetch(url, { method: "GET", jwt });
      const items = Array.isArray(res?.items) ? res.items : [];
      setFunctions((prev) => [...prev, ...items]);
      setTotal(Number(res?.total || total));
      setNextOffset(res?.next_offset ?? null);
    } catch (e) {
      useToast().push(`Load more failed: ${e?.message || e}`, "danger");
    } finally {
      setLoading(false);
    }
  }

  async function submit() {
    const picked = (fnId || "").trim();
    if (!picked) return useToast().push("Select a function.", "warning");
    setSubmitting(true);
    try {
      const payload = { function_id: picked, note: note || undefined };
      await apiFetch(`/v0/ideas/${ideaId}/candidates`, { method: "POST", json: payload, jwt });
      onProposed?.();
      onClose?.();
      useToast().push("Function suggested ✔️", "success");
    } catch (e) {
      useToast().push(`Suggestion failed: ${e?.message || e}`, "danger");
    } finally {
      setSubmitting(false);
    }
  }

  const emptyList = !loading && functions.length === 0;
  const selectedFn = functions.find((x) => x.id === fnId) || null;

  return (
    <Modal open={open} onClose={onClose} title="Attach one of your functions" className="max-w-5xl">
      <div className="mb-2 flex items-center">
        <div className="text-sm text-slate-500 ml-auto">
          {filtered.length} / {total || functions.length} shown
        </div>
      </div>

      <div className="max-h-[72vh] overflow-y-auto pr-1 px-1 md:px-2 pt-2">
        {loading && !functions.length ? (
          <SkeletonCard lines={5} />
        ) : emptyList ? (
          <div className="text-sm text-slate-600">
            We couldn’t list your functions automatically.<br />
            Only your <b>public (monetized)</b> functions appear here.
          </div>
        ) : (
          <>
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {filtered.map((f) => (
                <SelectableFunctionCard
                  key={f.id}
                  f={f}
                  selected={fnId === f.id}
                  onPick={(id) => setFnId(id)}
                />
              ))}
            </div>

            <div className="flex justify-center mt-4">
              <Button variant="outline" onClick={loadMore} disabled={loading || nextOffset == null}>
                {nextOffset == null ? "No more" : (loading ? "Loading…" : "Load more")}
              </Button>
            </div>
          </>
        )}

        <div className="mt-4">
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Optional note for the idea creator…"
            className="border rounded-lg px-3 py-2 min-h-20 w-full"
            maxLength={600}
          />
        </div>
      </div>

      <div className="mt-4 border-t pt-3 flex items-center justify-between gap-3">
        <div className="min-w-0 text-sm text-slate-600 truncate">
          {selectedFn ? (
            <span className="truncate">
              Selected:&nbsp;
              <span className="font-medium text-slate-900">{selectedFn.name}</span>
              <span className="text-slate-400"> ({selectedFn.id})</span>
            </span>
          ) : (
            <span>No function selected</span>
          )}
        </div>
        <div className="shrink-0 flex gap-2">
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button onClick={submit} disabled={submitting || !fnId}>
            {submitting ? "Suggesting…" : "Suggest"}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

// ---------- Comments ----------
function Comments({ ideaId, canComment }) {
  const { jwt, me } = useAuth();
  const { push } = useToast();
  const { data, refetch, loading } = useApi(`/v0/ideas/${ideaId}/comments`);
  const [text, setText] = useState("");
  const canSend = canComment && text.trim().length > 0;

  async function send() {
    if (!canSend) return;
    try {
      await apiFetch(`/v0/ideas/${ideaId}/comments`, { method: "POST", json: { body: text }, jwt });
      setText("");
      refetch?.();
    } catch (e) { push(`Comment failed: ${e?.message || e}`, "danger"); }
  }
  async function del(commentId) {
    try { await apiFetch(`/v0/ideas/comments/${commentId}`, { method: "DELETE", jwt }); refetch?.(); }
    catch (e) { push(`Delete failed: ${e?.message || e}`, "danger"); }
  }

  if (loading) return <SkeletonCard lines={3} />;
  return (
    <div className="space-y-2">
      {!(data?.length) && <EmptyState title="No comments yet" hint="Be the first to start the discussion." />}
      {data?.map((c) => {
        const handle = c.author_username || (c.author_user_id ? c.author_user_id.slice(0, 6) : null);
        return (
          <div key={c.id} className="border rounded-xl p-3 bg-white">
            <div className="flex items-center justify-between text-xs text-slate-500">
              <div className="truncate">
                {c.author_user_id ? (
                  <a
                    href={`/u/${encodeURIComponent(c.author_username || c.author_user_id)}`}
                    className="font-medium text-slate-700 hover:underline"
                  >
                    @{handle}
                  </a>
                ) : (
                  <span className="font-medium text-slate-700">anonymous</span>
                )}
                <span className="ml-2">{fmtDate(c.created_at)}</span>
              </div>
              {(me?.user_id === c.author_user_id || me?.is_admin) && c.status !== "deleted" && (
                <button className="text-red-600 hover:underline" onClick={() => del(c.id)}>Delete</button>
              )}
            </div>
            <div className={cls("mt-2 text-sm", c.status === "deleted" && "line-through text-slate-400")}>
              {c.body}
            </div>
          </div>
        );
      })}
      {canComment && (
        <div className="mt-2 flex gap-2">
          <Input value={text} onChange={(e) => setText(e.target.value)} placeholder="Add a comment…" />
          <Button onClick={send} disabled={!canSend}>Send</Button>
        </div>
      )}
    </div>
  );
}

// ---------- Idea Card ----------
function IdeaCard({ idea, onChanged, onRemoved }) {
  const { jwt, me } = useAuth();
  const { push } = useToast();
  const [openComments, setOpenComments] = useState(false);
  const [openAttach, setOpenAttach] = useState(false);
  const [openSeeCands, setOpenSeeCands] = useState(false);
  const [hasUpvoted, setHasUpvoted] = useState(!!idea.has_upvoted);
  const [upvotes, setUpvotes] = useState(idea.upvotes_count || 0);

  useEffect(() => { setHasUpvoted(!!idea.has_upvoted); }, [idea.has_upvoted]);
  useEffect(() => { setUpvotes(idea.upvotes_count || 0); }, [idea.upvotes_count]);

  async function upvote() {
    try {
      const out = await apiFetch(`/v0/ideas/${idea.id}/upvote`, { method: "POST", jwt });
      setHasUpvoted(!!out.has_upvoted);
      setUpvotes(typeof out.upvotes_count === "number" ? out.upvotes_count : (upvotes + 1));
      onChanged?.({ ...idea, upvotes_count: out.upvotes_count, has_upvoted: !!out.has_upvoted });
    } catch (e) { push(`Upvote failed: ${e?.message || e}`, "danger"); }
  }
  async function unvote() {
    try {
      const out = await apiFetch(`/v0/ideas/${idea.id}/upvote`, { method: "DELETE", jwt });
      setHasUpvoted(!!out.has_upvoted);
      setUpvotes(typeof out.upvotes_count === "number" ? out.upvotes_count : Math.max(0, upvotes - 1));
      onChanged?.({ ...idea, upvotes_count: out.upvotes_count, has_upvoted: !!out.has_upvoted });
    } catch (e) { push(`Unvote failed: ${e?.message || e}`, "danger"); }
  }
  async function removeIdea() {
    try { await apiFetch(`/v0/ideas/${idea.id}`, { method: "DELETE", jwt }); onRemoved?.(idea.id); push("Idea deleted", "info"); }
    catch (e) { push(`Delete failed: ${e?.message || e}`, "danger"); }
  }

  function handleProposed() {
    setOpenAttach(false);
    onChanged?.();
  }
  const handle = idea.creator_username || (idea.creator_user_id ? idea.creator_user_id.slice(0, 6) : null);
  const isOwner = me?.user_id === idea.creator_user_id;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex items-start gap-4">
        {/* Votes */}
        <div className="flex flex-col items-center min-w-16">
          <div className="text-xs text-slate-500">Upvotes</div>
          <div className="text-2xl font-bold">{fmtInt(upvotes)}</div>
          {hasUpvoted ? (
            <Button size="sm" variant="outline" onClick={unvote}>Unvote</Button>
          ) : (
            <Button size="sm" onClick={upvote}>Upvote</Button>
          )}
        </div>

        {/* Body */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <div className="font-semibold text-slate-900">{idea.title}</div>
            <Pill className={cls(
              idea.status === "solved" ? "bg-emerald-50 border-emerald-200 text-emerald-700" : "bg-amber-50 border-amber-200 text-amber-700"
            )}>{idea.status}</Pill>
            {idea.tags?.length ? (
              <div className="ml-2 flex flex-wrap gap-1">{idea.tags.map((t) => <Tag key={t} t={t} />)}</div>
            ) : null}
          </div>
          <div className="mt-1 text-slate-700 whitespace-pre-wrap">{idea.description}</div>

          <div className="mt-2 text-xs text-slate-500">
            by{" "}
            {idea.creator_user_id ? (
              <a
                href={`/u/${encodeURIComponent(idea.creator_username || idea.creator_user_id)}`}
                className="font-medium text-slate-700 hover:underline"
              >
                @{handle}
              </a>
            ) : (
              <span className="font-medium text-slate-700">unknown</span>
            )}
            {" "}• created {fmtDate(idea.created_at)} • last activity {fmtDate(idea.last_activity_at)}
            {!!idea.comments_count && <span className="ml-2">{fmtInt(idea.comments_count)} comments</span>}
            {!!idea.candidates_count && <span className="ml-2">{fmtInt(idea.candidates_count)} suggestions</span>}
          </div>

          {/* Actions */}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={() => setOpenComments((v) => !v)}>
              {openComments ? "Hide comments" : "Show comments"}
            </Button>
            <Button size="sm" onClick={() => setOpenAttach(true)}>Attach a function</Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setOpenSeeCands(true)}
              disabled={!(idea.candidates_count > 0)}
            >
              See community suggestions{idea.candidates_count > 0 ? ` (${idea.candidates_count})` : ""}
            </Button>
            {(isOwner || me?.is_admin) && (
              <ConfirmDanger onConfirm={removeIdea} />
            )}
          </div>

          {/* Comments */}
          {openComments && (
            <div className="mt-3">
              <Comments ideaId={idea.id} canComment />
            </div>
          )}
        </div>
      </div>

      {/* Modals */}
      <AttachFunctionModal
        open={openAttach}
        onClose={() => setOpenAttach(false)}
        ideaId={idea.id}
        onProposed={handleProposed}
      />
      <CommunitySuggestionsModal
        open={openSeeCands}
        onClose={() => setOpenSeeCands(false)}
        ideaId={idea.id}
        isOwner={isOwner}
        onChanged={onChanged}
      />
    </div>
  );
}

// ---------- Ideas Leaderboard (always top, 20/page) ----------
export default function IdeasPage() {
  const LIMIT = 20;
  const [offset, setOffset] = useState(0);
  const params = { sort: "top", limit: LIMIT, offset };
  const path = `/v0/ideas?${qstr(params)}`;

  const { data, loading, error, refetch } = useApi(path);
  const items = data?.items || [];
  const total = data?.total ?? 0;
  const hasMore = !!data?.has_more;
  const nextOffset = data?.next_offset ?? (offset + LIMIT);

  const { push } = useToast();
  const { jwt } = useAuth();

  useEffect(() => { setOffset(0); refetch?.(); }, [jwt]); // refresh quand auth change

  const [createOpen, setCreateOpen] = useState(false);

  function onCreated() { setOffset(0); refetch?.(); }
  function onChanged() { refetch?.(); }
  function onRemoved() {
    push("Idea removed from list", "info");
    if (items.length === 1 && offset > 0) setOffset(Math.max(0, offset - LIMIT));
    else refetch?.();
  }

  return (
    <Page hideHeader>
      <div className="max-w-5xl mx-auto space-y-8">
        {/* HERO */}
        <section className="rounded-3xl border border-slate-200 bg-gradient-to-b from-white to-slate-50 p-6 md:p-8 shadow-sm">
          <div className="flex items-start justify-between gap-6">
            <div className="min-w-0">
              <h1 className="text-4xl md:text-5xl font-bold tracking-tight text-slate-900">Ideas leaderboard</h1>
              <p className="mt-2 text-slate-600">The most upvoted ideas from the community. Sorted by upvotes, 20 at a time.</p>
            </div>
            <div className="shrink-0">
              <Button className="bg-slate-900 text-white rounded-full px-5 py-2.5" onClick={() => setCreateOpen(true)}>
                Add a new idea
              </Button>
            </div>
          </div>
        </section>

        {/* LIST */}
        {loading ? (
          <div className="space-y-4"><SkeletonCard /><SkeletonCard /><SkeletonCard /></div>
        ) : error ? (
          <EmptyState title="Failed to load ideas" hint={String(error?.message || error)} />
        ) : (
          <>
            {items.length ? (
              <div className="space-y-4">
                {items.map((idea) => (
                  <IdeaCard key={idea.id} idea={idea} onChanged={onChanged} onRemoved={onRemoved} />
                ))}

                {/* Pagination 20 by 20 */}
                <div className="flex items-center justify-between">
                  <div className="text-sm text-slate-500">
                    Showing {Math.min(total, offset + items.length)} of {total}
                  </div>
                  <div className="flex gap-2">
                    <Button variant="outline" disabled={offset <= 0} onClick={() => setOffset(Math.max(0, offset - LIMIT))}>Previous</Button>
                    <Button disabled={!hasMore} onClick={() => setOffset(nextOffset)}>Next</Button>
                  </div>
                </div>
              </div>
            ) : (
              <EmptyState title="No ideas yet" hint="Be the first to suggest a new idea." />
            )}
          </>
        )}
      </div>

      {/* Create Idea modal */}
      <CreateIdeaModal open={createOpen} onClose={() => setCreateOpen(false)} onCreated={onCreated} />
    </Page>
  );
}
