// src/pages/IdeasPage/index.jsx
import React, { useEffect, useState } from "react";
import {
  Page, Button, useApi, useAuth, useToast, fmtInt,
} from "@/App";
import { useSettings } from "@/settings";
import IdeaCard from "./IdeaCard";
import CreateIdeaModal from "./modals/CreateIdeaModal";
import { motion } from "framer-motion";
import { 
  Trophy, ArrowLeft, ArrowRight, Lightbulb, 
  Plus, Sparkles, TrendingUp 
} from "lucide-react";

// --- VISUAL ATOMS ---

const GridPattern = () => (
  <div className="absolute inset-0 -z-10 h-full w-full overflow-hidden bg-white/50 pointer-events-none">
     {/* Grille subtile en fond comme sur le design system */}
     <div className="absolute h-full w-full bg-[linear-gradient(to_right,#00000008_1px,transparent_1px),linear-gradient(to_bottom,#00000008_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]"></div>
     <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/40 to-white pointer-events-none" />
  </div>
);

// small qs builder
const qstr = (o) =>
  Object.entries(o)
    .filter(([, v]) => v !== undefined && v !== null && v !== "")
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`)
    .join("&");

export default function IdeasPage() {
  const LIMIT = 20;
  const [offset, setOffset] = useState(0);
  const params = { sort: "top", limit: LIMIT, offset };
  const path = `/v0/ideas?${qstr(params)}`;

  // Hooks
  const { data, loading, error, refetch } = useApi(path);
  const { push } = useToast();
  const { jwt } = useAuth();
  const { settings } = useSettings() || {};
  const isDev = !!settings?.["ui.is_developer"];

  // Data helpers
  const items = data?.items || [];
  const total = data?.total ?? 0;
  const hasMore = !!data?.has_more;
  const nextOffset = data?.next_offset ?? (offset + LIMIT);

  // Refresh on Auth change
  useEffect(() => { setOffset(0); refetch?.(); }, [jwt]); 

  const [createOpen, setCreateOpen] = useState(false);

  // Handlers
  function onCreated() { setOffset(0); refetch?.(); }
  function onChanged() { refetch?.(); }
  function onRemoved() {
    push("Idea removed from list", "info");
    if (items.length === 1 && offset > 0) setOffset(Math.max(0, offset - LIMIT));
    else refetch?.();
  }

  // Animation Variant simple
  const itemVariant = {
    hidden: { opacity: 0, y: 20 },
    visible: { opacity: 1, y: 0 }
  };

  return (
    <Page hideHeader>
      <div className="relative w-full min-h-screen pb-20 overflow-x-hidden font-sans text-slate-900">
        
        {/* Background Atmosphere */}
        <GridPattern />
        {/* Orbe décorative floue en haut à droite (subtile) */}
        <div className="absolute top-[-10%] right-[-5%] w-[600px] h-[600px] bg-sky-50/50 rounded-full blur-[120px] pointer-events-none -z-10" />
        
        <div className="max-w-6xl mx-auto px-6 md:px-8 space-y-16 pt-20 md:pt-28 relative z-10">
          
          {/* --- HERO SECTION (Match exact capture d'écran) --- */}
          <div className="flex flex-col md:flex-row md:items-start justify-between gap-8">
            <motion.div 
              initial={{ opacity: 0, y: 20 }} 
              animate={{ opacity: 1, y: 0 }} 
              transition={{ duration: 0.6, ease: "easeOut" }}
              className="space-y-6 max-w-3xl"
            >
              {/* Badge Community Vote */}
              <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-slate-100 border border-slate-200 text-xs font-bold uppercase tracking-widest text-slate-600">
                <Trophy size={14} className="text-slate-800" />
                Community Vote
              </div>

              {/* Titre Massive */}
              <div className="space-y-2">
                <h1 className="text-6xl md:text-8xl font-bold tracking-tighter text-black leading-[0.9]">
                  Ideas <span className="text-slate-500">Leaderboard</span>
                </h1>
                <p className="text-xl md:text-2xl text-slate-500 font-light leading-relaxed max-w-xl pt-4">
                  {isDev
                    ? "Find ideas users want, build them, and start earning."
                    : "Share your idea. A developer will build it."}
                </p>
              </div>
            </motion.div>

            {/* Bouton New Idea (Noir, Pill shape) */}
            {jwt && (
              <div className="shrink-0 pt-4 md:pt-0">
                <Button
                  className="group relative h-14 pl-6 pr-8 rounded-full bg-black text-white text-lg font-bold shadow-2xl shadow-slate-200 hover:bg-slate-800 hover:scale-105 transition-all duration-300 flex items-center gap-3"
                  onClick={() => setCreateOpen(true)}
                >
                  <Plus size={24} strokeWidth={2.5} />
                  <span>New Idea</span>
                </Button>
              </div>
            )}
          </div>

          {/* --- LIST SECTION --- */}
          <div className="min-h-[400px]">
            {loading ? (
              <div className="space-y-6">
                {[1, 2, 3].map(i => (
                  <div key={i} className="h-48 w-full rounded-[2.5rem] bg-slate-50 border border-slate-100 animate-pulse" />
                ))}
              </div>
            ) : error ? (
              <div className="rounded-[2.5rem] p-12 bg-red-50 border border-red-100 text-center">
                <div className="inline-flex p-4 rounded-full bg-red-100 text-red-600 mb-4">
                  <Sparkles size={32} />
                </div>
                <h3 className="text-2xl font-bold text-red-900 mb-2">Failed to load ideas</h3>
                <p className="text-red-700 mb-6">{String(error?.message || error)}</p>
                <Button variant="outline" onClick={() => refetch?.()} className="bg-white border-red-200 hover:bg-red-50">
                  Try Again
                </Button>
              </div>
            ) : items.length > 0 ? (
              /* LISTE DES IDÉES */
              <div className="space-y-6">
                {items.map((idea, i) => (
                  <motion.div
                    key={idea.id}
                    initial="hidden"
                    whileInView="visible"
                    viewport={{ once: true, margin: "50px" }}
                    variants={itemVariant}
                    transition={{ duration: 0.5, delay: i * 0.05 }}
                  >
                    {/* WRAPPER STYLE CARTE 
                        rounded-[2.5rem] pour coller à la capture.
                        border-slate-200 pour la bordure subtile.
                        bg-white pour le fond.
                        overflow-hidden pour couper les coins du contenu interne.
                    */}
                    <div className="group relative bg-white rounded-[2.5rem] border border-slate-200 shadow-sm hover:shadow-xl hover:shadow-slate-200/40 transition-all duration-300 overflow-hidden">
                       {/* On passe className à IdeaCard au cas où il l'accepte pour retirer ses propres styles (shadow/border) 
                          afin d'éviter les doubles bordures. 
                       */}
                       <div className="p-1"> {/* Petit padding interne optionnel si IdeaCard colle trop aux bords */}
                          <IdeaCard
                            idea={idea}
                            onChanged={onChanged}
                            onRemoved={onRemoved}
                            className="shadow-none border-none bg-transparent" // Tentative de reset des styles internes
                          />
                       </div>
                    </div>
                  </motion.div>
                ))}

                {/* --- PAGINATION (Style Pill Flottant) --- */}
                <div className="mt-20 pt-10 border-t border-slate-100 flex flex-col sm:flex-row items-center justify-between gap-6">
                  <div className="text-sm font-bold text-slate-400 uppercase tracking-widest flex items-center gap-2">
                     <TrendingUp size={16} />
                     Showing {Math.min(total, offset + items.length)} of {fmtInt(total)}
                  </div>
                  
                  <div className="flex gap-2 bg-white p-1.5 rounded-full border border-slate-200 shadow-sm">
                    <Button
                      variant="ghost"
                      disabled={offset <= 0}
                      onClick={() => {
                        setOffset(Math.max(0, offset - LIMIT));
                        window.scrollTo({ top: 0, behavior: 'smooth' });
                      }}
                      className="rounded-full px-6 hover:bg-slate-100 text-slate-600 disabled:opacity-30 h-12 flex items-center gap-2"
                    >
                      <ArrowLeft size={18} /> Previous
                    </Button>
                    <div className="w-px bg-slate-200 my-2" />
                    <Button
                      variant="ghost"
                      disabled={!hasMore}
                      onClick={() => {
                        setOffset(nextOffset);
                        window.scrollTo({ top: 0, behavior: 'smooth' });
                      }}
                      className="rounded-full px-6 hover:bg-black hover:text-white transition-colors text-black disabled:opacity-30 h-12 flex items-center gap-2"
                    >
                      Next <ArrowRight size={18} />
                    </Button>
                  </div>
                </div>
              </div>
            ) : (
              /* EMPTY STATE */
              <div className="flex flex-col items-center justify-center py-32 px-4 text-center border-2 border-dashed border-slate-200 rounded-[3rem] bg-slate-50/30">
                <div className="h-24 w-24 bg-white rounded-full flex items-center justify-center shadow-lg mb-8 border border-slate-100">
                  <Lightbulb size={48} className="text-yellow-400 fill-yellow-400" />
                </div>
                <h3 className="text-3xl font-bold text-slate-900 mb-4">No ideas yet</h3>
                <p className="text-xl text-slate-500 max-w-md mx-auto mb-10 leading-relaxed">
                  The leaderboard is empty. Be the legend who starts the movement.
                </p>
                <Button 
                  onClick={() => setCreateOpen(true)} 
                  className="rounded-full px-10 h-14 bg-black text-white text-lg font-bold shadow-xl hover:scale-105 transition-transform"
                >
                  Submit First Idea
                </Button>
              </div>
            )}
          </div>
        </div>

        {/* Create Idea modal */}
        <CreateIdeaModal
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          onCreated={onCreated}
        />
      </div>
    </Page>
  );
}