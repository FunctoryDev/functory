// src/pages/DetailFunction/PublicFunctionEditor.jsx
import React from "react";
import { motion } from "framer-motion"; // Pour la fluidité "Waouh"
import { 
  AlignLeft, 
  Tag as TagIcon, 
  Coins, 
  Zap, 
  Save, 
  X 
} from "lucide-react"; // Icônes pour le style visuel

import { Button } from "@/App";
import {
  InputShell,
  TextArea,
  TextInput,
  NumberInputWithAddon,
  Tag,
} from "./PublicAtoms";
import { to6 } from "./publicFunctionUtils";

/* -------------------------------------------------------------------------- */
/* ANIMATIONS                                  */
/* -------------------------------------------------------------------------- */

const containerVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.08,
      delayChildren: 0.1,
    },
  },
};

const itemVariants = {
  hidden: { opacity: 0, y: 15 },
  visible: { 
    opacity: 1, 
    y: 0,
    transition: { type: "spring", stiffness: 50, damping: 15 } // Fluide et sans lag
  },
};

/* -------------------------------------------------------------------------- */
/* COMPOSANTS DE DESIGN                             */
/* -------------------------------------------------------------------------- */

// Un wrapper "Card" style Bento, optimisé Firefox (pas de backdrop-blur lourd sur les inputs)
const EditorCard = ({ children, className = "" }) => (
  <motion.div
    variants={itemVariants}
    className={`bg-white rounded-[1.5rem] border border-slate-200 p-6 shadow-sm transition-all duration-300 hover:shadow-xl hover:shadow-slate-100 hover:border-slate-300 ${className}`}
  >
    {children}
  </motion.div>
);

const SectionLabel = ({ icon: Icon, label, hint }) => (
  <div className="flex items-center justify-between mb-4">
    <div className="flex items-center gap-2">
      <div className="p-2 bg-slate-50 rounded-xl text-slate-700 border border-slate-100">
        <Icon size={18} />
      </div>
      <span className="font-bold text-slate-800 text-lg tracking-tight">{label}</span>
    </div>
    {hint && (
      <span className="hidden sm:block text-xs font-medium text-slate-400 uppercase tracking-wider bg-slate-50 px-2 py-1 rounded-md border border-slate-100">
        {hint}
      </span>
    )}
  </div>
);

/* -------------------------------------------------------------------------- */
/* MAIN COMPONENT                                 */
/* -------------------------------------------------------------------------- */

export default function PublicFunctionEditor({
  descDraft,
  setDescDraft,
  tagsDraft,
  setTagsDraft,
  pfDraft,
  setPfDraft,
  ppsDraft,
  setPpsDraft,
  monet,
  showFooterButtons = false,
  onCancel,
  onSave,
  saving,
  canSave = true,
}) {
  // Aperçu "chips" à partir du CSV
  const tagList = React.useMemo(() => {
    const raw = String(tagsDraft || "")
      .replace(/[;|]/g, ",")
      .split(/[,\n]/g)
      .map((t) => t.trim().toLowerCase())
      .filter(Boolean);
    return Array.from(new Set(raw)).slice(0, 8);
  }, [tagsDraft]);

  const onTagsKeyDown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const v = String(tagsDraft || "").trim();
      const next = v && !v.endsWith(",") ? v + ", " : v;
      setTagsDraft?.(next);
    }
  };

  return (
    <motion.div 
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="max-w-4xl mx-auto space-y-6 pb-10"
    >
      {/* --- SECTION 1: DESCRIPTION --- */}
      <EditorCard>
        <SectionLabel 
          icon={AlignLeft} 
          label="Documentation" 
          hint="Markdown Supported" 
        />
        <div className="relative group">
          {/* Décoration subtile pour le focus */}
          <div className="absolute -inset-1 bg-gradient-to-r from-slate-100 to-slate-50 rounded-2xl blur opacity-0 group-hover:opacity-100 transition duration-500 pointer-events-none" />
          
          <div className="relative">
            <InputShell className="!bg-slate-50/50 !border-slate-200 !rounded-2xl focus-within:!ring-2 focus-within:!ring-black/5 focus-within:!border-slate-300 transition-all">
              <TextArea
                value={descDraft}
                onChange={(e) => setDescDraft(e.target.value)}
                placeholder="Describe clearly what your function does, inputs expected, and outputs returned..."
                className="bg-transparent text-slate-700 placeholder:text-slate-400 min-h-[120px] leading-relaxed resize-none selection:bg-sky-100 selection:text-sky-900"
              />
            </InputShell>
          </div>
        </div>
        <p className="mt-3 text-sm text-slate-400 px-1">
          Tip: Rich descriptions attract 3x more users. Be specific about the JSON structure.
        </p>
      </EditorCard>

      {/* --- SECTION 2: KEYWORDS --- */}
      <EditorCard>
        <SectionLabel 
          icon={TagIcon} 
          label="Discoverability" 
          hint="SEO Keywords"
        />
        <div className="relative">
          <InputShell className="!bg-slate-50/50 !border-slate-200 !rounded-2xl focus-within:!ring-2 focus-within:!ring-black/5 focus-within:!border-slate-300 transition-all">
            <TextInput
              value={tagsDraft || ""}
              onChange={(e) => setTagsDraft?.(e.target.value)}
              onKeyDown={onTagsKeyDown}
              placeholder="e.g. ai, image-processing, automation, pdf..."
              spellCheck={false}
              className="bg-transparent font-medium text-slate-800"
            />
          </InputShell>
        </div>

        {/* Visualisation des tags style "Home Tech Stack" */}
        {tagList.length > 0 && (
          <motion.div 
            layout 
            className="mt-4 flex flex-wrap gap-2"
          >
            {tagList.map((t) => (
              <motion.span
                layout
                initial={{ scale: 0.8, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                key={t}
              >
                <Tag className="!bg-white !border-slate-200 !text-slate-600 !rounded-full !px-3 !py-1 shadow-sm font-mono text-xs uppercase tracking-wide hover:border-black hover:text-black transition-colors cursor-default">
                  #{t}
                </Tag>
              </motion.span>
            ))}
          </motion.div>
        )}
      </EditorCard>

      {/* --- SECTION 3: PRICING (GRID) --- */}
      <div className="grid md:grid-cols-2 gap-6">
        {/* Variable Fee */}
        <EditorCard className="!bg-slate-50 border-dashed border-2 !border-slate-200 hover:!border-slate-300 hover:!bg-white group">
          <SectionLabel 
            icon={Zap} 
            label="Compute Cost" 
            hint="Variable"
          />
          <div className="mt-2">
            <div className="text-3xl font-bold tracking-tighter text-slate-900 mb-4 flex items-baseline gap-1">
               <span className="text-base font-normal text-slate-400">$</span>
               {ppsDraft || "0"}
               <span className="text-sm font-medium text-slate-400 ml-1">/ sec</span>
            </div>
            
            <NumberInputWithAddon
              value={ppsDraft}
              onChange={(v) => setPpsDraft(v)}
              min={0}
              step={0.000001}
              suffix="/ s"
              // On masque visuellement l'input natif pour garder le style custom au dessus, 
              // ou on l'intègre si le composant PublicAtoms est strict.
              // Ici, je garde le composant fonctionnel mais stylisé minimaliste.
              className="!bg-white !rounded-xl !border-slate-200 shadow-sm"
            />
            <p className="mt-3 text-xs font-mono text-slate-400">
              Current: {to6((monet.price_per_second_tokens ?? 0) / 1000)} / s
            </p>
          </div>
        </EditorCard>

        {/* Fixed Fee */}
        <EditorCard className="relative overflow-hidden !bg-slate-900 text-white border-none ring-1 ring-slate-900">
           {/* Decorative Glow */}
           <div className="absolute top-0 right-0 w-32 h-32 bg-sky-500/20 blur-[60px] rounded-full pointer-events-none" />
           
           <div className="relative z-10">
             <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <div className="p-2 bg-white/10 rounded-xl text-sky-400 border border-white/5 backdrop-blur-md">
                    <Coins size={18} />
                  </div>
                  <span className="font-bold text-white text-lg tracking-tight">Fixed Fee</span>
                </div>
                <span className="text-xs font-bold text-sky-400 bg-sky-400/10 px-2 py-1 rounded border border-sky-400/20">
                  PROFIT
                </span>
             </div>

             <div className="mt-2">
                <div className="text-3xl font-bold tracking-tighter text-white mb-4 flex items-baseline gap-1">
                   {pfDraft || "0"}
                   <span className="text-sm font-medium text-slate-400 ml-1">tokens</span>
                </div>

                <div className="invert grayscale brightness-125 contrast-125">
                   {/* Invert trick pour utiliser le composant existant sur fond sombre sans le modifier */}
                   <NumberInputWithAddon
                      value={pfDraft}
                      onChange={(v) => setPfDraft(v)}
                      min={0}
                      step={0.000001}
                      prefix="tokens"
                      className="!bg-white !rounded-xl !border-slate-200"
                    />
                </div>
                <p className="mt-3 text-xs font-mono text-slate-500">
                  Current: {to6((monet.price_fixed_tokens ?? 0) / 1000)} tokens
                </p>
             </div>
           </div>
        </EditorCard>
      </div>

      {/* --- FOOTER ACTIONS --- */}
      {showFooterButtons && (
        <motion.div 
          variants={itemVariants}
          className="flex items-center justify-end gap-3 pt-6 border-t border-slate-100"
        >
          <Button
            onClick={onCancel}
            className="rounded-full px-6 py-3 h-auto text-base font-medium bg-white text-slate-600 border border-slate-200 hover:bg-slate-50 hover:text-black hover:border-slate-300 transition-all"
          >
            <span className="flex items-center gap-2">
               <X size={16} /> Cancel
            </span>
          </Button>
          <Button
            onClick={onSave}
            disabled={!canSave || saving}
            className="rounded-full px-8 py-3 h-auto text-base font-bold bg-black text-white hover:bg-slate-800 disabled:opacity-50 disabled:cursor-not-allowed shadow-lg hover:shadow-xl hover:-translate-y-0.5 transition-all"
          >
            <span className="flex items-center gap-2">
              {saving ? (
                <>Saving...</>
              ) : (
                <>
                  <Save size={16} /> Save Changes
                </>
              )}
            </span>
          </Button>
        </motion.div>
      )}
    </motion.div>
  );
}