// src/pages/DetailFunction/PublicFunctionReviews.jsx
import React, { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Button, useToast, useAuth, cls, apiFetch } from "@/App";
import { Card, Field, InputShell, TextArea, Tag } from "./PublicAtoms";
import { fmtDateUser } from "@/settings";

// Ajout des imports pour le design (framer-motion & lucide comme sur la Home)
import { motion, AnimatePresence } from "framer-motion";
import { Star, MessageSquare, Trash2, Edit2, AlertCircle } from "lucide-react";

/**
 * Composant principal
 * Props:
 * - slug: string (slug public ou UUID dans l'URL)
 * - fnId: string|number (id interne de la fonction, optionnel)
 */
function PublicFunctionReviews({ slug, fnId, isOwner = false }) {
  const { me, jwt } = useAuth() || {};
  const { push } = useToast();

  const [loading, setLoading] = useState(true);
  const [posting, setPosting] = useState(false);
  const [editingId, setEditingId] = useState(null); // "new" ou id existant

  // Modal suppression
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [pendingDeleteId, setPendingDeleteId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);

  const [items, setItems] = useState([]); // liste des reviews
  const [totalCount, setTotalCount] = useState(0);
  const [nextCursor, setNextCursor] = useState(null);

  // Éligibilité à noter (doit avoir déjà utilisé la fonction)
  const [eligibleToRate, setEligibleToRate] = useState(true);
  const [eligibilityReason, setEligibilityReason] = useState("");
  const [hasAnyRun, setHasAnyRun] = useState(false);

  // Draft pour créer/éditer
  const [draftRating, setDraftRating] = useState(0);
  const [draftComment, setDraftComment] = useState("");

  // Charge initial + pagination (dépend de slug ET fnId pour gérer le fallback id)
  useEffect(() => {
    if (!slug) return;
    let cancelled = false;

    (async () => {
      setLoading(true);
      try {
        // Reviews
        const res = await fetchList({ slug, fnId });
        if (cancelled) return;
        setItems(res.items);
        setTotalCount(res.totalCount);
        setNextCursor(res.nextCursor);
      } catch (e) {
        // Ne pas afficher d'erreur si la requête a été annulée ou si c'est un 404 attendu
        if (!cancelled && e?.status !== 404) {
          console.warn("Failed to load reviews:", e?.message || e);
        }
        if (!cancelled) {
          setItems([]);
          setTotalCount(0);
          setNextCursor(null);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [slug, fnId]); // Pas de push dans les dépendances - c'est une fonction stable

  // ✅ Détermine s'il existe AU MOINS un run pour cette fonction (sans changer le backend)
  useEffect(() => {
    let dead = false;
    async function refreshHasRun() {
      if (!jwt || !fnId) { if (!dead) setHasAnyRun(false); return; }
      try {
        const res = await apiFetch(
          `/me/runs?function_id=${encodeURIComponent(fnId)}&limit=1`,
          { method: "GET", jwt }
        );
        const arr =
          Array.isArray(res?.items) ? res.items :
          Array.isArray(res) ? res :
          Array.isArray(res?.results) ? res.results : [];
        if (!dead) setHasAnyRun((arr?.length || 0) > 0);
      } catch {
        if (!dead) setHasAnyRun(false);
      }
    }
    refreshHasRun();
    // Se resynchronise quand la page émet un refresh des runs (soumission/fin de run)
    const onRunsRefresh = (e) => {
      const fid = e?.detail?.function_id || e?.detail?.functionId;
      if (!fid || String(fid) === String(fnId)) refreshHasRun();
    };
    window.addEventListener("functory:runs:refresh", onRunsRefresh);
    return () => { dead = true; window.removeEventListener("functory:runs:refresh", onRunsRefresh); };
  }, [fnId, jwt]);

  // ✅ Map vers l’éligibilité d’affichage des étoiles
  useEffect(() => {
    if (!jwt || !me) {
      setEligibleToRate(false);
      setEligibilityReason("");
      return;
    }
    // ⬅️ Interdit l’owner de noter, mais cache aussi le message explicatif
    if (isOwner) {
      setEligibleToRate(false);
      setEligibilityReason("");
      return;
    }

    const eligible = hasAnyRun;
    setEligibleToRate(eligible);
    setEligibilityReason(eligible ? "" : "Run it once above to unlock ratings.");
  }, [hasAnyRun, jwt, me, isOwner]);

  const loadMore = async () => {
    if (!slug || !nextCursor) return;
    try {
      const res = await fetchList({ slug, fnId, cursor: nextCursor });
      setItems((prev) => [...prev, ...res.items]);
      setTotalCount(res.totalCount);
      setNextCursor(res.nextCursor);
    } catch (e) {
      push(`Failed to load more: ${e?.message || e}`, "error");
    }
  };

  const myUserId = me?.user_id ?? me?.userId ?? me?.id ?? null;
  const myReview = useMemo(
    () => (myUserId ? items.find((r) => sameUser(r?.author, myUserId)) : null),
    [items, myUserId]
  );

  // Stats — moyenne arrondie à 2 décimales
  const average = useMemo(() => {
    if (!items?.length) return 0;
    const s = items.reduce((acc, r) => acc + Number(r.rating || 0), 0);
    return roundTo2((s / items.length) || 0);
  }, [items]);

  const canPost = !!jwt && !!me;

  // Réinit du formulaire quand on termine une édition
  useEffect(() => {
    if (!editingId) {
      setDraftRating(0);
      setDraftComment("");
    }
  }, [editingId]);

  const startEditMine = () => {
    if (!myReview) return;
    setEditingId(myReview.id);
    setDraftRating(Number(myReview.rating || 0));
    setDraftComment(myReview.comment || "");
  };

  const cancelEdit = () => {
    setEditingId(null);
    setDraftRating(0);
    setDraftComment("");
  };

  // ==== Quick start par clic sur étoiles (création) ====
  const onQuickPick = (val) => {
    if (!canPost) {
      push("You must be signed in to review.", "error");
      return;
    }
    const v = Number(val || 0);
    if (v <= 0) return;
    setEditingId("new");
    setDraftRating(roundHalf(clamp(v, 0.5, 5)));
  };

  const onSubmit = async () => {
    if (!canPost) {
      push("You must be signed in to review.", "error");
      return;
    }
    const rating = Number(draftRating || 0);
    if (rating < 0.5) {
      push("Please select a rating.", "error");
      return;
    }

    // ✅ demi-étoiles autorisées, clamp 0.5..5
    const ratingVal = Math.max(0.5, Math.min(5, Math.round(rating * 2) / 2));

    setPosting(true);
    try {
      if (editingId && editingId !== "new") {
        // 🔁 UPDATE → /reviews/me
        const updated = await apiFetch(
          `/f_page/${encodeURIComponent(slug)}/reviews/me`,
          {
            method: "PATCH",
            jwt,
            json: { rating: ratingVal, comment: (draftComment || "").trim() || null },
          }
        );
        setItems((prev) =>
          prev.map((it) => (it.id === editingId ? normalizeReview(updated) : it))
        );
        push("Review updated ✔️", "success");
        setEditingId(null);
      } else {
        // ➕ CREATE → si 409 (déjà existant) on bascule en PATCH /me
        try {
          const created = await apiFetch(
            `/f_page/${encodeURIComponent(slug)}/reviews`,
            {
              method: "POST",
              jwt,
              json: { rating: ratingVal, comment: (draftComment || "").trim() || null },
            }
          );
          const norm = normalizeReview(created);
          setItems((prev) => [norm, ...prev.filter((r) => r.id !== norm.id)]);
          setTotalCount((c) => c + 1);
          push("Thanks for your review!", "success");
          setEditingId(null);
        } catch (e) {
          if (e?.status === 409) {
            // Déjà un avis → mettre à jour via /me
            const updated = await apiFetch(
              `/f_page/${encodeURIComponent(slug)}/reviews/me`,
              {
                method: "PATCH",
                jwt,
                json: { rating: ratingVal, comment: (draftComment || "").trim() || null },
              }
            );
            const norm = normalizeReview(updated);
            setItems((prev) => [norm, ...prev.filter((it) => it.id !== norm.id)]);
            push("Review updated ✔️", "success");
            setEditingId(null);
          } else if (e?.status === 403) {
            push(
              "You need at least one run on this function before reviewing. Run it once above, then try again.",
              "error"
            );
            throw e;
          } else {
            throw e;
          }
        }
      }
      setDraftRating(0);
      setDraftComment("");
    } catch (e) {
      push(`Failed to submit review: ${e?.message || e}`, "error");
    } finally {
      setPosting(false);
    }
  };

  // -------- Suppression avec modal de confirmation --------
  const askDeleteMine = () => {
    if (!myReview) return;
    setPendingDeleteId(myReview.id);
    setIsDeleteModalOpen(true);
  };

  const confirmDelete = async () => {
    const id = pendingDeleteId;
    if (!id) return;
    setDeletingId(id);
    try {
      await apiFetch(`/f_page/${encodeURIComponent(slug)}/reviews/${id}`, {
        method: "DELETE",
        jwt,
      });
      setItems((prev) => prev.filter((r) => r.id !== id));
      setTotalCount((c) => Math.max(0, c - 1));
      setEditingId(null);
      setDraftRating(0);
      setDraftComment("");
      setIsDeleteModalOpen(false);
      setPendingDeleteId(null);
      push("Review deleted.", "success");
    } catch (e) {
      push(`Failed to delete: ${e?.message || e}`, "error");
    } finally {
      setDeletingId(null);
    }
  };

  const cancelDelete = () => {
    setIsDeleteModalOpen(false);
    setPendingDeleteId(null);
  };

  /* -------------------- Animations Variants -------------------- */
  const containerVars = {
    hidden: { opacity: 0 },
    show: {
      opacity: 1,
      transition: {
        staggerChildren: 0.05
      }
    }
  };

  const itemVars = {
    hidden: { opacity: 0, y: 15 },
    show: { opacity: 1, y: 0, transition: { type: "spring", stiffness: 300, damping: 24 } }
  };

  return (
    <div className="w-full relative">
      <Card title="Reviews" className="border-none shadow-none bg-transparent p-0">
        
        {/* Header Block Modernisé */}
        <div className="bg-slate-50/80 rounded-[2rem] border border-slate-200 p-6 md:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6 mb-8 relative overflow-hidden group">
            {/* Background pattern subtil */}
            <div className="absolute inset-0 bg-[linear-gradient(to_right,#00000005_1px,transparent_1px),linear-gradient(to_bottom,#00000005_1px,transparent_1px)] bg-[size:24px_24px] pointer-events-none opacity-50" />
            
            <div className="flex items-center gap-5 relative z-10">
                <div className="flex flex-col">
                     <span className="text-sm font-bold text-slate-400 uppercase tracking-widest mb-1">Total Score</span>
                     <div className="flex items-baseline gap-3">
                         <h2 className="text-5xl md:text-6xl font-bold tracking-tighter text-slate-900 leading-none">
                             {average.toFixed(1)}
                         </h2>
                         <div className="flex flex-col items-start">
                             <Stars value={average} size={20} className="mb-1" />
                             <span className="text-sm text-slate-500 font-medium">
                                Based on {totalCount} review{totalCount !== 1 ? "s" : ""}
                             </span>
                         </div>
                     </div>
                </div>
            </div>

            <div className="relative z-10 flex flex-col md:items-end gap-3">
                {canPost ? (
                    myReview ? (
                      <div className="flex flex-wrap gap-2">
                        <Button
                          onClick={startEditMine}
                          className="bg-white hover:bg-slate-50 text-slate-900 border border-slate-200 rounded-full px-5 py-2.5 font-medium shadow-sm transition-all hover:shadow-md flex items-center gap-2"
                        >
                          <Edit2 size={16} /> Edit review
                        </Button>
                        <Button
                          onClick={askDeleteMine}
                          disabled={!!deletingId}
                          className="bg-white hover:bg-red-50 text-red-600 border border-slate-200 hover:border-red-200 rounded-full px-5 py-2.5 font-medium shadow-sm transition-all flex items-center gap-2 disabled:opacity-50"
                        >
                          <Trash2 size={16} /> Delete
                        </Button>
                      </div>
                    ) : !editingId ? (
                      eligibleToRate ? (
                        <div className="bg-white border border-slate-200 rounded-full px-6 py-3 shadow-sm flex items-center gap-4 transition-transform hover:scale-[1.02]">
                          <span className="text-sm font-bold text-slate-700">Rate this function:</span>
                          <QuickRatingBar onPick={onQuickPick} />
                        </div>
                      ) : isOwner ? (
                         <div className="px-4 py-2 rounded-full bg-slate-100 text-slate-500 text-xs font-medium border border-slate-200">
                             You own this function
                         </div>
                      ) : (
                        <div className="flex items-center gap-2 text-sm text-slate-500 bg-slate-100 rounded-full px-4 py-2 border border-slate-200">
                           <AlertCircle size={16} />
                           <span>
                             Run this function once to unlock reviews.
                             {eligibilityReason ? <span className="hidden md:inline"> ({eligibilityReason})</span> : null}
                           </span>
                        </div>
                      )
                    ) : null
                  ) : (
                    <div className="text-sm font-medium text-slate-600 bg-white px-5 py-2.5 rounded-full border border-slate-200 shadow-sm">
                      <Link className="text-black underline decoration-slate-300 underline-offset-4 hover:decoration-black transition-all" to="/waitlist">
                        Sign in
                      </Link>{" "}
                      to rate this function.
                    </div>
                  )}
            </div>
        </div>

        {/* Formulaire d'édition / création avec animation fluide */}
        <AnimatePresence mode="wait">
            {editingId && (
                <motion.div 
                    initial={{ opacity: 0, height: 0, y: -20 }}
                    animate={{ opacity: 1, height: "auto", y: 0 }}
                    exit={{ opacity: 0, height: 0, y: -20 }}
                    transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
                    className="overflow-hidden mb-8"
                >
                    <div className="rounded-[2rem] border border-slate-200 p-6 md:p-8 bg-white shadow-xl shadow-slate-200/50">
                        <h3 className="text-xl font-bold text-slate-900 mb-6">
                            {editingId === "new" ? "Write a review" : "Update your review"}
                        </h3>
                        <div className="grid md:grid-cols-[1fr,2fr] gap-8">
                            <div className="space-y-4">
                                <label className="block text-sm font-bold text-slate-700">Rating</label>
                                <div className="p-4 rounded-2xl bg-slate-50 border border-slate-100 inline-block">
                                    <RatingInput value={draftRating} onChange={setDraftRating} />
                                </div>
                                <p className="text-xs text-slate-500 leading-relaxed">
                                    Hover stars for half-points. Click to lock.
                                </p>
                            </div>
                            <div className="space-y-2">
                                <label className="block text-sm font-bold text-slate-700">Experience (Optional)</label>
                                <InputShell className="!rounded-2xl !border-slate-200 focus-within:!border-black focus-within:!ring-1 focus-within:!ring-black transition-all">
                                    <TextArea
                                        className="!border-none !ring-0 focus:!ring-0 min-h-[120px] resize-none text-base"
                                        value={draftComment}
                                        onChange={(e) => setDraftComment(e.target.value)}
                                        placeholder="Did it work as expected? Is the latency good? Share your thoughts."
                                    />
                                </InputShell>
                            </div>
                        </div>

                        <div className="flex items-center gap-3 mt-8 justify-end border-t border-slate-100 pt-6">
                            <Button
                                onClick={cancelEdit}
                                className="bg-white text-slate-700 hover:bg-slate-50 border border-slate-200 rounded-full px-6 py-2.5 font-medium transition-colors"
                            >
                                Cancel
                            </Button>
                            <Button
                                onClick={onSubmit}
                                disabled={posting || !draftRating}
                                className="bg-black text-white hover:bg-slate-800 rounded-full px-8 py-2.5 font-bold shadow-lg shadow-slate-300 disabled:opacity-50 disabled:shadow-none transition-all hover:-translate-y-0.5"
                            >
                                {posting ? "Saving…" : editingId === "new" ? "Publish Review" : "Save Changes"}
                            </Button>
                        </div>
                    </div>
                </motion.div>
            )}
        </AnimatePresence>

        {/* Liste des reviews */}
        {!editingId && (
            <div className="space-y-6">
                {loading ? (
                    <ReviewSkeletons />
                ) : !items?.length ? (
                    <motion.div 
                        initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                        className="text-center py-12 rounded-[2rem] border border-dashed border-slate-200 bg-slate-50/50"
                    >
                        <MessageSquare className="mx-auto h-10 w-10 text-slate-300 mb-3" />
                        <p className="text-slate-500 font-medium">No reviews yet. Be the first!</p>
                    </motion.div>
                ) : (
                    <motion.div 
                        variants={containerVars}
                        initial="hidden"
                        animate="show"
                        className="grid grid-cols-1 gap-4"
                    >
                        {items.map((r) => (
                             <ReviewItem key={r.id} review={r} meId={myUserId} />
                        ))}
                    </motion.div>
                )}

                {nextCursor && (
                    <div className="pt-4 flex justify-center">
                        <Button
                            onClick={loadMore}
                            className="bg-white hover:bg-slate-50 text-slate-900 border border-slate-200 rounded-full px-8 py-3 font-medium shadow-sm transition-all hover:scale-105"
                        >
                            Load more reviews
                        </Button>
                    </div>
                )}
            </div>
        )}

        {/* Modal de confirmation */}
        {isDeleteModalOpen && (
            <ConfirmModal
                title="Delete your review?"
                description="This will remove your rating and comment from the public page. This action cannot be undone."
                confirmLabel={deletingId ? "Deleting…" : "Yes, delete it"}
                onConfirm={confirmDelete}
                onCancel={cancelDelete}
                confirmDisabled={!!deletingId}
            />
        )}
      </Card>
    </div>
  );
}

/* ============================== Sous-composants Modernisés ============================== */

function ReviewItem({ review, meId }) {
  const isMine = meId && sameUser(review?.author, meId);
  const name =
    review?.author?.username ||
    review?.author?.name ||
    (isMine ? "You" : "Anonymous User");

  return (
    <motion.div 
        variants={{
            hidden: { opacity: 0, y: 15 },
            show: { opacity: 1, y: 0 }
        }}
        layout="position"
        className={cls(
            "group relative rounded-[1.5rem] border p-6 transition-all duration-300",
            isMine ? "bg-slate-50/50 border-slate-200" : "bg-white border-slate-100 hover:border-slate-300 hover:shadow-xl hover:shadow-slate-100 hover:-translate-y-1"
        )}
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 w-full">
          <div className="flex flex-wrap items-center gap-3 mb-3">
            {/* Tag User */}
            {review?.author?.username ? (
              <Link to={`/u/${encodeURIComponent(review.author.username)}`} className="no-underline z-10">
                <div className="flex items-center gap-2 bg-slate-100 hover:bg-slate-200 border border-slate-200 rounded-full pl-1 pr-3 py-1 transition-colors">
                    <div className="w-5 h-5 rounded-full bg-gradient-to-br from-slate-300 to-slate-400" />
                    <span className="text-xs font-bold text-slate-700">@{review.author.username}</span>
                </div>
              </Link>
            ) : (
                <div className="flex items-center gap-2 bg-slate-50 border border-slate-100 rounded-full pl-1 pr-3 py-1">
                    <div className="w-5 h-5 rounded-full bg-slate-200" />
                    <span className="text-xs font-bold text-slate-500">{name}</span>
                </div>
            )}
            
            {/* Stars */}
            <div className="flex items-center gap-1">
                <Stars value={Number(review.rating || 0)} size={14} />
            </div>

            {/* Date */}
            {(review?.created_at || review?.createdAt) && (
              <span className="text-[10px] uppercase tracking-wider font-bold text-slate-300 ml-auto">
                {fmtDateUser(review.created_at || review.createdAt, { withTime: false })}
              </span>
            )}
          </div>
          
          {/* Content */}
          <div className="pl-1">
            {review?.comment ? (
                <p className="text-base text-slate-600 leading-relaxed whitespace-pre-wrap font-normal">
                {review.comment}
                </p>
            ) : (
                <span className="italic text-slate-300 text-sm">No written comment.</span>
            )}
            
            {review?.stderr ? (
                <div className="mt-4 rounded-xl bg-red-50/50 border border-red-100 p-3 overflow-hidden">
                    <div className="text-[10px] font-bold text-red-400 uppercase tracking-wider mb-1 flex items-center gap-1">
                        <AlertCircle size={10} /> Error Output
                    </div>
                    <pre className="text-xs text-red-700 font-mono overflow-auto max-h-32">
                        {review.stderr}
                    </pre>
                </div>
            ) : null}
          </div>
        </div>
      </div>
      
      {/* Badge "Mine" absolu et subtil */}
      {isMine && (
          <div className="absolute top-6 right-6 opacity-0 group-hover:opacity-100 transition-opacity">
              <span className="text-[10px] font-bold uppercase tracking-widest text-slate-300 bg-white px-2 py-1 rounded-full border border-slate-100">Your Review</span>
          </div>
      )}
    </motion.div>
  );
}

function ReviewSkeletons() {
  return (
    <div className="space-y-4">
      {Array.from({ length: 3 }).map((_, i) => (
        <div
          key={i}
          className="rounded-[1.5rem] border border-slate-100 p-6 bg-white"
        >
          <div className="flex items-center gap-3 mb-4">
            <div className="h-6 w-24 bg-slate-100 rounded-full animate-pulse" />
            <div className="h-4 w-20 bg-slate-100 rounded animate-pulse" />
          </div>
          <div className="space-y-2">
            <div className="h-3 w-full bg-slate-100 rounded animate-pulse" />
            <div className="h-3 w-2/3 bg-slate-100 rounded animate-pulse" />
          </div>
        </div>
      ))}
    </div>
  );
}

/* ------------------------------ Input ★ sur 5 ------------------------------ */

function RatingInput({ value, onChange }) {
  const [hover, setHover] = useState(null);
  const live = hover ?? value ?? 0;

  const onWheel = (e) => {
    e.preventDefault();
    const delta = e.deltaY > 0 ? -0.5 : 0.5;
    const next = clamp(roundHalf((value || 0) + delta), 0, 5);
    onChange?.(next);
  };

  return (
    <div className="space-y-1">
      <div
        className="inline-flex items-center gap-1.5 select-none touch-none"
        onMouseLeave={() => setHover(null)}
        onWheel={onWheel}
      >
        {[1, 2, 3, 4, 5].map((i) => (
          <StarInteractive
            key={i}
            index={i}
            liveValue={live}
            setLive={(v) => onChange?.(v)}
            setHover={setHover}
            size={32}
          />
        ))}
      </div>
    </div>
  );
}

function QuickRatingBar({ onPick }) {
  const [hover, setHover] = useState(null);
  const live = hover ?? 0;
  return (
    <div className="inline-flex items-center gap-1 select-none" onMouseLeave={() => setHover(null)}>
      {[1, 2, 3, 4, 5].map((i) => (
        <StarInteractive
          key={`quick-${i}`}
          index={i}
          liveValue={live}
          setHover={setHover}
          setLive={(v) => onPick?.(v)}
          size={24}
        />
      ))}
    </div>
  );
}

function StarInteractive({ index, liveValue, setLive, setHover, size=24 }) {
  const filled = Math.floor(liveValue) >= index ? 100 : 0;
  const hasHalf = Math.ceil(liveValue) === index && liveValue % 1 !== 0 ? 50 : 0;
  const fill = filled ? 100 : hasHalf ? 50 : 0;

  // Interactions simplifiées pour mobile/desktop
  const onEnterLeft = () => setHover?.(index - 0.5);
  const onEnterRight = () => setHover?.(index);
  const onClickLeft = () => setLive?.(index - 0.5);
  const onClickRight = () => setLive?.(index);

  return (
    <div className="relative cursor-pointer transition-transform active:scale-90 hover:scale-110" style={{ width: size, height: size }}>
      <StarIcon fillPct={fill} size={size} className={fill > 0 ? "text-black" : "text-slate-200"} />
      {/* Hitbox Overlay */}
      <div className="absolute inset-0 flex">
          <div className="w-1/2 h-full z-10" onMouseEnter={onEnterLeft} onClick={onClickLeft} />
          <div className="w-1/2 h-full z-10" onMouseEnter={onEnterRight} onClick={onClickRight} />
      </div>
    </div>
  );
}

/* ------------------------------ Stars display ------------------------------ */

function Stars({ value = 0, size = 18, className = "" }) {
  const v = clamp(Number(value || 0), 0, 5);
  const arr = [1, 2, 3, 4, 5];
  return (
    <div className={cls("inline-flex items-center gap-0.5", className)}>
      {arr.map((i) => {
        const full = Math.floor(v) >= i ? 100 : 0;
        const half = Math.ceil(v) === i && v % 1 !== 0 ? 50 : 0;
        const fill = full ? 100 : half ? 50 : 0;
        return <StarIcon key={i} fillPct={fill} size={size} className={fill > 0 ? "text-black" : "text-slate-200"} />;
      })}
    </div>
  );
}

function StarIcon({ fillPct = 0, size = 18, className = "" }) {
  // UseId equivalent for hydration safety
  const [gid] = useState(() => `star-grad-${Math.random().toString(36).slice(2, 10)}`);
  const stop = clamp(fillPct, 0, 100);
  
  // Utilisation de Lucide Star si possible, sinon SVG custom
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={fillPct === 100 ? 0 : 1.5} // Pas de bordure si plein pour look clean
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cls("shrink-0 transition-colors duration-200", className)}
    >
        <defs>
            <linearGradient id={gid} x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset={`${stop}%`} stopColor="currentColor" className="text-black" />
            <stop offset={`${stop}%`} stopColor="transparent" />
            </linearGradient>
        </defs>
        {/* Fill Layer */}
        <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" fill={fillPct === 100 ? "currentColor" : `url(#${gid})`} />
    </svg>
  );
}

/* -------------------------- Modal de confirmation -------------------------- */

function ConfirmModal({
  title = "Are you sure?",
  description = "",
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  onConfirm,
  onCancel,
  confirmDisabled = false,
}) {
  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        if (!confirmDisabled) onConfirm?.();
      } else if (e.key === "Escape") {
        e.preventDefault();
        onCancel?.();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onConfirm, onCancel, confirmDisabled]);

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
      {/* Overlay Backdrop Blur subtil */}
      <motion.div
        initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
        className="absolute inset-0 bg-slate-900/20 backdrop-blur-sm"
        onClick={onCancel}
        aria-hidden="true"
      />
      
      {/* Dialog */}
      <motion.div 
        initial={{ opacity: 0, scale: 0.95, y: 10 }} 
        animate={{ opacity: 1, scale: 1, y: 0 }}
        className="relative z-10 w-full max-w-md bg-white rounded-[2rem] shadow-2xl p-8 border border-slate-100"
      >
        <div className="text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 mb-4">
                <Trash2 className="h-6 w-6 text-red-600" />
            </div>
            <h3 className="text-xl font-bold text-slate-900">{title}</h3>
            {description && (
                <p className="mt-2 text-sm text-slate-500 leading-relaxed">{description}</p>
            )}
        </div>
        
        <div className="mt-8 flex items-center gap-3">
          <Button
            onClick={onCancel}
            className="flex-1 bg-white text-slate-700 hover:bg-slate-50 border border-slate-200 rounded-full px-4 py-3 font-medium transition-colors"
          >
            {cancelLabel}
          </Button>
          <Button
            onClick={onConfirm}
            disabled={!!confirmDisabled}
            className="flex-1 bg-red-600 text-white hover:bg-red-700 border border-transparent rounded-full px-4 py-3 font-bold shadow-lg shadow-red-200 transition-all disabled:opacity-50 disabled:shadow-none"
          >
            {confirmLabel}
          </Button>
        </div>
      </motion.div>
    </div>
  );
}

/* ============================== Helpers & API =============================== */

function roundHalf(n) {
  return Math.round(n * 2) / 2;
}
function roundTo2(n) {
  return Math.round(n * 100) / 100;
}
function clamp(n, a, b) {
  return Math.min(Math.max(n, a), b);
}
function sameUser(author, myId) {
  const aid = author?.user_id ?? author?.userId ?? author?.id;
  return aid && String(aid) === String(myId);
}

function normalizeReview(r) {
  if (!r) return r;
  return {
    id: r.id ?? r.review_id ?? r._id ?? String(Math.random()),
    rating: Number(r.rating ?? r.stars ?? 0),
    comment: r.comment ?? r.text ?? "",
    created_at: r.created_at ?? r.createdAt ?? r.ts ?? null,
    author:
      r.author ??
      r.user ?? {
        username: r.username ?? "Anonymous",
        id: r.user_id ?? r.userId,
        user_id: r.user_id ?? r.userId,
      },
  };
}

// 🔧 Lecture robuste + fallback par ID si nécessaire
async function fetchList({ slug, fnId, cursor, limit = 10 }) {
  const qs =
    `?limit=${encodeURIComponent(limit)}` +
    (cursor ? `&cursor=${encodeURIComponent(cursor)}` : "");

  // Helper pour uniformiser la réponse
  const toResult = (raw) => {
    if (Array.isArray(raw)) {
      return {
        items: raw.map(normalizeReview),
        totalCount: raw.length,
        nextCursor: null,
      };
    }
    const arr =
      raw?.items ??
      raw?.reviews ??
      raw?.data ??
      raw?.results ??
      [];
    return {
      items: (Array.isArray(arr) ? arr : []).map(normalizeReview),
      totalCount:
        raw?.total_count ??
        raw?.total ??
        raw?.count ??
        (Array.isArray(arr) ? arr.length : 0),
      nextCursor:
        raw?.next_cursor ??
        raw?.cursor ??
        raw?.next ??
        raw?.nextPageToken ??
        null,
    };
  };

  // 1) Essai via /f/:slug (accepte slug public et parfois UUID)
  try {
    const raw = await apiFetch(`/f_page/${encodeURIComponent(slug)}/reviews${qs}`, { method: "GET" });
    return toResult(raw);
  } catch (e) {
    // 2) Fallback si 404/400 et qu'on a un fnId → /functions/:id/reviews
    if ((e?.status === 404 || e?.status === 400) && fnId) {
      const raw2 = await apiFetch(`/functions/${encodeURIComponent(fnId)}/reviews${qs}`, { method: "GET" });
      return toResult(raw2);
    }
    throw e;
  }
}

// 🔎 Éligibilité — best effort (si la route n’existe pas, on laisse à true)
async function fetchEligibility({ slug }) {
  try {
    const res = await apiFetch(`/f_page/${encodeURIComponent(slug)}/reviews/eligibility`, { method: "GET" });
    // attendu: { eligible: boolean, reason?: string }
    return {
      eligible: !!res?.eligible,
      reason: res?.reason || "",
    };
  } catch (e) {
    // si 404/400 => on considère que l’éligibilité n’est pas exposée, on autorise
    return { eligible: true, reason: "" };
  }
}

export default PublicFunctionReviews;