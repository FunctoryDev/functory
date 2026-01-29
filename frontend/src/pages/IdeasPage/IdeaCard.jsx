// src/pages/IdeasPage/IdeaCard.jsx
import React, { useEffect, useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import {
  SkeletonCard,
  useApi, apiFetch, useAuth, useToast, cls, fmtDate, fmtInt,
} from "@/App";
import AttachFunctionModal from "./modals/AttachFunctionModal";
import CommunitySuggestionsModal from "./modals/CommunitySuggestionsModal";
import { motion, AnimatePresence } from "framer-motion";
import { 
  MessageCircle, Paperclip, Zap, Trash2, 
  MoreHorizontal, ChevronDown, Sparkles, Send, LogIn
} from "lucide-react";

/* ---------- Visual Atoms ---------- */

// Un Pill plus moderne et "flat" comme sur la home
function Pill({ children, className = "" }) {
  return (
    <span
      className={cls(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-bold tracking-wide uppercase",
        "border-slate-200 bg-slate-50 text-slate-600",
        className
      )}
    >
      {children}
    </span>
  );
}

function Tag({ t }) {
  return (
    <span className="inline-flex items-center px-2 py-1 rounded-md bg-slate-100 text-slate-600 text-[10px] font-semibold hover:bg-slate-200 transition-colors border border-slate-200 mr-1">
      #{t}
    </span>
  );
}

// Animation constants optimized for performance
const SPRING_TRANSITION = { type: "spring", stiffness: 400, damping: 30 };

/* ---------- Modale Login Required ---------- */
function LoginRequiredModal({ open, onClose }) {
  const navigate = useNavigate();

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm animate-in fade-in duration-200">
      <div 
        className="bg-white rounded-2xl shadow-2xl p-6 max-w-sm w-full border border-slate-100 scale-100 animate-in zoom-in-95 duration-200"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex flex-col items-center text-center space-y-4">
          <div className="h-12 w-12 bg-slate-100 rounded-full flex items-center justify-center">
            <LogIn size={24} className="text-slate-900" />
          </div>
          
          <div className="space-y-2">
            <h3 className="text-lg font-bold text-slate-900">Account Required</h3>
            <p className="text-sm text-slate-500 leading-relaxed">
              You must be logged in to vote or contribute to ideas.
            </p>
          </div>

          <div className="flex gap-3 w-full pt-2">
            <button 
              onClick={onClose}
              className="flex-1 py-2.5 rounded-xl font-bold text-slate-600 bg-slate-50 hover:bg-slate-100 transition-colors text-sm"
            >
              Cancel
            </button>
            <button 
              onClick={() => navigate("/auth")}
              className="flex-1 py-2.5 rounded-xl font-bold text-white bg-black hover:bg-slate-800 transition-all text-sm shadow-lg shadow-black/20 hover:shadow-xl"
            >
              Log In
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ---------- Comments Section ---------- */
function Comments({ ideaId, canComment }) {
  const { jwt, me } = useAuth();
  const { push } = useToast();
  const { data, refetch, loading } = useApi(`/v0/ideas/${ideaId}/comments`);
  const [text, setText] = useState("");
  const items = Array.isArray(data) ? data.filter(c => c.status !== "deleted") : [];
  const hasMine = !!(me?.user_id) && items.some(c => c.author_user_id === me.user_id);
  const canSend = canComment && !hasMine && text.trim().length > 0;

  const INITIAL_COUNT = 3;
  const STEP = 5;
  const [visibleCount, setVisibleCount] = useState(INITIAL_COUNT);

  useEffect(() => { setVisibleCount(INITIAL_COUNT); }, [ideaId]);
  useEffect(() => { setVisibleCount(v => Math.max(v, INITIAL_COUNT)); }, [items]);

  async function send() {
    if (!canSend) return;
    try {
      await apiFetch(`/v0/ideas/${ideaId}/comments`, { method: "POST", json: { body: text }, jwt });
      setText("");
      refetch?.();
    } catch (e) {
      const msg = e?.status === 409
        ? "Vous avez déjà commenté cette idée."
        : `Comment failed: ${e?.message || e}`;
      push(msg, e?.status === 409 ? "warning" : "danger");
    }
  }

  async function del(commentId) {
    try {
      await apiFetch(`/v0/ideas/comments/${commentId}`, { method: "DELETE", jwt });
      refetch?.();
    } catch (e) {
      push(`Delete failed: ${e?.message || e}`, "danger");
    }
  }

  if (loading) return <div className="p-4"><SkeletonCard lines={2} /></div>;

  return (
    <motion.div 
      initial={{ opacity: 0 }} 
      animate={{ opacity: 1 }} 
      className="space-y-4 pt-4 border-t border-slate-100"
    >
      {!(data?.length) && (
        <div className="text-slate-400 text-sm py-2 px-1">No comments yet. Be the first!</div>
      )}

      <div className="space-y-3">
        {items.slice(0, visibleCount).map((c) => {
          const handle = c.author_username || (c.author_user_id ? c.author_user_id.slice(0, 6) : null);
          const isMe = me?.user_id === c.author_user_id;
          
          return (
            <motion.div
              layout
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              key={c.id}
              className={cls(
                "group relative rounded-2xl p-4 text-sm transition-all",
                isMe ? "bg-slate-50 border border-slate-200" : "bg-white border border-slate-100 shadow-sm"
              )}
            >
              <div className="flex items-center justify-between text-xs text-slate-500 mb-2">
                <div className="flex items-center gap-2">
                   <div className={cls("w-2 h-2 rounded-full", isMe ? "bg-black" : "bg-slate-300")} />
                   {c.author_user_id ? (
                    <a href={`/u/${encodeURIComponent(c.author_username || c.author_user_id)}`} className="font-bold text-slate-900 hover:underline">
                      @{handle}
                    </a>
                   ) : <span className="font-bold text-slate-900">Anonymous</span>}
                   <span>• {fmtDate(c.created_at)}</span>
                </div>

                {(isMe || me?.is_admin) && c.status !== "deleted" && (
                  <button
                    className="opacity-0 group-hover:opacity-100 text-red-500 hover:bg-red-50 p-1 rounded transition-all"
                    onClick={() => del(c.id)}
                    type="button"
                    title="Delete comment"
                  >
                    <Trash2 size={14} />
                  </button>
                )}
              </div>

              <div className="text-slate-700 leading-relaxed whitespace-pre-wrap pl-4 border-l-2 border-slate-100">
                {c.body}
              </div>
            </motion.div>
          );
        })}
      </div>

      {items.length > visibleCount && (
        <div className="flex justify-center pt-2">
          <button
            type="button"
            onClick={() => setVisibleCount(Math.min(items.length, visibleCount + STEP))}
            className="text-xs font-bold text-slate-500 hover:text-black flex items-center gap-1 transition-colors px-3 py-1 rounded-full hover:bg-slate-100"
          >
            Show more comments <ChevronDown size={12} />
          </button>
        </div>
      )}

      {canComment && !hasMine && (
        <div className="flex gap-3 items-end pt-2">
          <div className="flex-grow relative">
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Write your thoughts..."
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-black/5 focus:border-black/20 outline-none transition-all resize-none h-[50px] focus:h-[80px] min-h-[50px]"
            />
          </div>
          <button
            onClick={send}
            disabled={!canSend}
            type="button"
            className="h-[50px] w-[50px] flex items-center justify-center rounded-xl bg-black text-white shadow-lg shadow-black/20 hover:scale-105 active:scale-95 disabled:opacity-50 disabled:hover:scale-100 disabled:shadow-none transition-all"
          >
            {/* CHANGED: Replaced Paperclip with Send/Arrow icon */}
            <Send size={18} className="ml-0.5" /> 
          </button>
        </div>
      )}
    </motion.div>
  );
}

/* ---------- Main Card ---------- */
export default function IdeaCard({ idea, onChanged, onRemoved, className = "" }) {
  const { jwt, me } = useAuth();
  const { push } = useToast();
  const [openAttach, setOpenAttach] = useState(false);
  const [openSuggestions, setOpenSuggestions] = useState(false);
  const [showLoginModal, setShowLoginModal] = useState(false); // New Login Modal State
  const [hasUpvoted, setHasUpvoted] = useState(!!idea.has_upvoted);
  const [upvotes, setUpvotes] = useState(idea.upvotes_count || 0);
  const [showComments, setShowComments] = useState(false);

  // Meta overflow logic (kept logic intact)
  const metaRef = useRef(null);
  const [metaExpanded, setMetaExpanded] = useState(false);
  const [metaOverflow, setMetaOverflow] = useState(false);

  useEffect(() => {
    const el = metaRef.current;
    if (!el) return;
    const check = () => {
      setMetaOverflow(el.scrollHeight > el.clientHeight || el.scrollWidth > el.clientWidth);
    };
    check();
    const ro = new ResizeObserver(check);
    ro.observe(el);
    return () => ro.disconnect();
  }, [idea?.tags, idea?.creator_username, idea?.creator_user_id, idea?.created_at]);

  useEffect(() => { setHasUpvoted(!!idea.has_upvoted); }, [idea.has_upvoted]);
  useEffect(() => { setUpvotes(idea.upvotes_count || 0); }, [idea.upvotes_count]);

  async function upvote() {
    // UPDATED: Check auth before voting
    if (!me) {
      setShowLoginModal(true);
      return;
    }

    try {
      const out = await apiFetch(`/v0/ideas/${idea.id}/upvote`, { method: "POST", jwt });
      setHasUpvoted(!!out.has_upvoted);
      setUpvotes(typeof out.upvotes_count === "number" ? out.upvotes_count : (upvotes + 1));
      onChanged?.({ ...idea, upvotes_count: out.upvotes_count, has_upvoted: !!out.has_upvoted });
    } catch (e) { push(`Upvote failed: ${e?.message || e}`, "danger"); }
  }
  
  async function unvote() {
    // Unvote requires auth too (though logic implies you can't unvote if not logged in to see status)
    if (!me) {
      setShowLoginModal(true);
      return;
    }

    try {
      const out = await apiFetch(`/v0/ideas/${idea.id}/upvote`, { method: "DELETE", jwt });
      setHasUpvoted(!!out.has_upvoted);
      setUpvotes(typeof out.upvotes_count === "number" ? out.upvotes_count : Math.max(0, upvotes - 1));
      onChanged?.({ ...idea, upvotes_count: out.upvotes_count, has_upvoted: !!out.has_upvoted });
    } catch (e) { push(`Unvote failed: ${e?.message || e}`, "danger"); }
  }

  async function removeIdea() {
    try {
      await apiFetch(`/v0/ideas/${idea.id}`, { method: "DELETE", jwt });
      onRemoved?.(idea.id);
      push("Idea deleted", "info");
    } catch (e) { push(`Delete failed: ${e?.message || e}`, "danger"); }
  }

  function handleProposed() {
    setOpenAttach(false);
    onChanged?.();
  }
  function handleSuggestionsChanged() {
    onChanged?.();
  }

  const isOwner = me?.user_id === idea.creator_user_id;

  // Status Styling Logic
  const isSolved = idea.status === "solved";
  const statusStyles = isSolved
    ? "bg-emerald-100/50 border-emerald-200 text-emerald-800"
    : "bg-amber-100/50 border-amber-200 text-amber-800";

  return (
    <motion.article
      layout
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-50px" }}
      className={cls(
        "group relative bg-white rounded-3xl border border-slate-200 overflow-hidden transform-gpu",
        "hover:border-slate-300 hover:shadow-2xl hover:shadow-slate-200/50 transition-all duration-300 ease-out",
        className
      )}
    >
      <div className="flex flex-col md:flex-row">
        
        {/* LEFT COLUMN: Upvote (Distinct visual block) */}
        <div className="flex md:flex-col items-center md:justify-start justify-between p-4 md:p-5 md:pr-0 md:w-20 border-b md:border-b-0 md:border-r border-slate-100 bg-slate-50/50 md:bg-transparent">
           
           {/* Upvote Button */}
           <button
             onClick={hasUpvoted ? unvote : upvote}
             className={cls(
               "flex md:flex-col items-center gap-2 md:gap-1 px-3 py-2 md:py-3 rounded-xl transition-all duration-300",
               hasUpvoted 
                ? "bg-black text-white shadow-lg shadow-black/20 scale-105" 
                : "bg-white border border-slate-200 text-slate-500 hover:border-black hover:text-black hover:shadow-md"
             )}
           >
             <Zap size={20} className={cls(hasUpvoted ? "fill-white" : "fill-transparent")} />
             <span className="font-mono font-bold text-sm">{fmtInt(upvotes)}</span>
           </button>
           
           {/* Mobile only spacers or extra logic could go here */}
           <div className="md:hidden text-xs font-bold text-slate-400 uppercase tracking-wider">
              {idea.status}
           </div>
        </div>

        {/* RIGHT COLUMN: Content */}
        <div className="flex-1 p-5 md:p-6 min-w-0">
          
          {/* Header Row */}
          <div className="flex items-start justify-between gap-4 mb-3">
            <div className="space-y-1">
              <div className="flex items-center gap-3 flex-wrap">
                <h3 className="text-xl md:text-2xl font-bold tracking-tight text-slate-900 leading-tight">
                  {idea.title}
                </h3>
                <Pill className={cls("hidden md:inline-flex", statusStyles)}>
                  {idea.status}
                </Pill>
              </div>
            </div>

            {/* Actions Menu */}
            <div className="flex items-center gap-2 shrink-0">
              {/* UPDATED: Attach button hidden if not logged in (me) */}
              {me && (
                <button
                   onClick={() => setOpenAttach(true)}
                   title="Attach a function"
                   className="p-2 rounded-full hover:bg-slate-100 text-slate-500 hover:text-black transition-colors"
                >
                  <Paperclip size={18} />
                </button>
              )}
              
              <button
                 onClick={() => setOpenSuggestions(true)}
                 title="Community Suggestions"
                 className="p-2 rounded-full hover:bg-slate-100 text-slate-500 hover:text-black transition-colors"
              >
                <Sparkles size={18} />
              </button>
              {(isOwner || me?.is_admin) && (
                <div className="ml-1 pl-1 border-l border-slate-200">
                  <ConfirmDangerIcon onConfirm={removeIdea} />
                </div>
              )}
            </div>
          </div>

          {/* Description */}
          <div className="text-sm md:text-base text-slate-600 leading-relaxed font-medium mb-4 whitespace-pre-wrap">
            {idea.description}
          </div>

          {/* Footer: Meta + Tags */}
          <div className="relative flex flex-wrap items-center justify-between gap-y-3 pt-4 border-t border-slate-100/50">
             
             {/* Meta Info (User, Date, Tags) */}
             <div 
               ref={metaRef}
               className={cls(
                 "flex items-center gap-2 text-xs text-slate-500 font-medium pr-16",
                 metaExpanded ? "flex-wrap" : "flex-nowrap overflow-hidden h-6"
               )}
             >
                {/* Tags */}
                {!!idea.tags?.length && idea.tags.map(t => <Tag key={t} t={t} />)}
                
                {!!idea.tags?.length && <span className="text-slate-300 px-1">|</span>}

                <div className="flex items-center gap-1 min-w-fit">
                  <span>by</span>
                  {idea.creator_user_id ? (
                    <a
                      href={`/u/${encodeURIComponent(idea.creator_username || idea.creator_user_id)}`}
                      className="text-slate-900 font-bold hover:underline"
                    >
                      @{idea.creator_username || idea.creator_user_id.slice(0, 6)}
                    </a>
                  ) : <span className="text-slate-900 font-bold">unknown</span>}
                </div>
                
                <span className="text-slate-300">•</span>
                <span className="whitespace-nowrap">{fmtDate(idea.created_at)}</span>
             </div>

             {/* Overflow toggle */}
             {metaOverflow && !metaExpanded && (
                <button 
                  onClick={() => setMetaExpanded(true)}
                  className="absolute left-auto right-0 top-3 text-[10px] font-bold uppercase tracking-wider bg-white pl-2 text-black hover:underline"
                >
                  + More
                </button>
             )}
             {metaExpanded && metaOverflow && (
               <button 
                  onClick={() => setMetaExpanded(false)}
                  className="text-[10px] font-bold text-slate-400 hover:text-black uppercase tracking-wider ml-2"
                >
                  Less
               </button>
             )}

             {/* Comments Toggle */}
             <button
               onClick={() => setShowComments(!showComments)}
               className={cls(
                 "flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider transition-colors ml-auto pl-4",
                 showComments ? "text-black" : "text-slate-400 hover:text-black"
               )}
             >
               <MessageCircle size={14} />
               {showComments ? "Hide Comments" : "Discuss"}
             </button>
          </div>

          {/* Animated Comments Section */}
          <AnimatePresence>
            {showComments && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: "auto", opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={SPRING_TRANSITION}
                className="overflow-hidden"
              >
                <Comments ideaId={idea.id} canComment />
              </motion.div>
            )}
          </AnimatePresence>

        </div>
      </div>

      {/* Modals Logic Preserved */}
      <AttachFunctionModal
        open={openAttach}
        onClose={() => setOpenAttach(false)}
        ideaId={idea.id}
        onProposed={handleProposed}
      />
      <CommunitySuggestionsModal
        open={openSuggestions}
        onClose={() => setOpenSuggestions(false)}
        ideaId={idea.id}
        tenantId={idea.tenant_id}
        isOwner={isOwner}
        onChanged={handleSuggestionsChanged}
      />
      
      {/* New Login Modal */}
      <LoginRequiredModal 
        open={showLoginModal} 
        onClose={() => setShowLoginModal(false)} 
      />
    </motion.article>
  );
}

/* ---------- Simplified Danger Action (Icon Based) ---------- */
function ConfirmDangerIcon({ onConfirm }) {
  const [ask, setAsk] = useState(false);
  
  if (!ask) {
    return (
      <button
        onClick={() => setAsk(true)}
        className="p-2 rounded-full text-slate-400 hover:bg-red-50 hover:text-red-600 transition-colors"
        title="Delete Idea"
      >
        <Trash2 size={18} />
      </button>
    );
  }

  return (
    <div className="flex items-center gap-1 animate-in fade-in zoom-in duration-200">
      <button
        onClick={onConfirm}
        className="text-[10px] font-bold bg-red-600 text-white px-2 py-1 rounded hover:bg-red-700"
      >
        Confirm
      </button>
      <button
        onClick={() => setAsk(false)}
        className="text-[10px] font-bold bg-slate-100 text-slate-600 px-2 py-1 rounded hover:bg-slate-200"
      >
        Cancel
      </button>
    </div>
  );
}