import React from "react";
import { ext } from "./fileUtils";
import { motion } from "framer-motion";
import { 
  FileCode, 
  File, 
  PenTool, 
  ChevronRight, 
  FolderOpen 
} from "lucide-react";

// Animations d'entrée légères (GPU friendly)
const CONTAINER_VARIANTS = {
  hidden: { opacity: 0 },
  visible: { 
    opacity: 1, 
    transition: { duration: 0.4, ease: "easeOut" } 
  }
};

export default function FileLists({
  listSaved = [],
  listDraftsOnly = [],
  active,
  isDirty,
  openFile,
}) {
  
  // Petit helper pour le rendu des items afin de garder le code DRY et propre
  const renderItem = (p, isDraft) => {
    const isActive = active === p;
    const fileExt = isDraft ? "draft" : ext(p);
    const hasChanges = isDirty(p);

    return (
      <li key={(isDraft ? "d-" : "s-") + p} className="group relative">
        <button
          onClick={() => openFile(p)}
          type="button"
          title={p}
          className={`
            relative w-full flex items-center justify-between px-3 py-2.5 
            rounded-xl text-sm transition-all duration-200 ease-out 
            border border-transparent outline-none focus:ring-2 focus:ring-slate-200
            transform-gpu
            ${isActive 
              ? "bg-black text-white shadow-lg shadow-slate-200 border-black/10 scale-[1.02]" 
              : "text-slate-600 hover:bg-slate-50 hover:text-black hover:border-slate-200 hover:shadow-sm"
            }
          `}
        >
          <div className="flex items-center gap-3 overflow-hidden">
            {/* Icone contextuelle */}
            <div className={`
              shrink-0 flex items-center justify-center w-6 h-6 rounded-md transition-colors
              ${isActive ? "bg-white/20 text-white" : "bg-slate-100 text-slate-400 group-hover:text-black group-hover:bg-white"}
            `}>
              {isDraft ? <PenTool size={12} /> : <FileCode size={13} />}
            </div>

            {/* Nom du fichier */}
            <span className={`truncate font-medium ${isActive ? "text-white" : "text-slate-700 group-hover:text-black"}`}>
              {p}
            </span>
          </div>

          <div className="flex items-center gap-2 pl-2">
            {/* Extension / Badge Draft */}
            <span className={`
              text-[10px] uppercase tracking-wider font-bold opacity-0 group-hover:opacity-100 transition-opacity duration-300
              ${isActive ? "text-slate-400 opacity-100" : "text-slate-300"}
            `}>
              {fileExt}
            </span>

            {/* Indicateur Dirty (Point orange) */}
            {hasChanges && (
              <span className="relative flex h-2 w-2">
                <span className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-75 ${isActive ? "bg-amber-400" : "bg-amber-500"}`}></span>
                <span className={`relative inline-flex rounded-full h-2 w-2 ${isActive ? "bg-amber-400" : "bg-amber-500"}`}></span>
              </span>
            )}
            
            {/* Chevron actif */}
            {isActive && <ChevronRight size={14} className="text-white/50 animate-pulse" />}
          </div>
        </button>
      </li>
    );
  };

  return (
    <motion.div 
      initial="hidden"
      animate="visible"
      variants={CONTAINER_VARIANTS}
      className="h-full w-full bg-white border border-slate-200 rounded-[1.5rem] shadow-xl shadow-slate-200/50 flex flex-col overflow-hidden"
    >
      {/* Header Décoratif */}
      <div className="p-5 border-b border-slate-100 bg-white/50 backdrop-blur-sm sticky top-0 z-10">
        <div className="flex items-center gap-2 text-slate-400 mb-1">
           <FolderOpen size={16} />
           <span className="text-xs font-bold uppercase tracking-widest">Explorer</span>
        </div>
        <h2 className="text-xl font-bold tracking-tight text-black">Files</h2>
      </div>

      {/* Zone scrollable fluide */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden p-3 space-y-6 custom-scrollbar">
        
        {/* Section Saved */}
        <div>
          <h3 className="px-3 mb-2 text-xs font-bold uppercase tracking-widest text-slate-400 flex items-center gap-2">
            Saved <div className="h-px bg-slate-100 flex-1" />
          </h3>
          <ul className="space-y-1">
            {listSaved.length === 0 && (
              <li className="px-3 py-4 text-xs text-slate-400 italic text-center border border-dashed border-slate-200 rounded-xl">
                No saved files yet.
              </li>
            )}
            {listSaved.map((p) => renderItem(p, false))}
          </ul>
        </div>

        {/* Section Drafts */}
        <div>
          <h3 className="px-3 mb-2 text-xs font-bold uppercase tracking-widest text-slate-400 flex items-center gap-2">
            Drafts <div className="h-px bg-slate-100 flex-1" />
          </h3>
          <ul className="space-y-1">
            {listDraftsOnly.length === 0 && (
              <li className="px-3 py-2 text-xs text-slate-400 italic opacity-50 pl-4">
                No drafts.
              </li>
            )}
            {listDraftsOnly.map((p) => renderItem(p, true))}
          </ul>
        </div>
      </div>

      {/* Footer Info (Optionnel, pour le style) */}
      <div className="p-3 bg-slate-50 border-t border-slate-100 text-[10px] text-slate-400 text-center font-mono">
        {listSaved.length + listDraftsOnly.length} items total
      </div>
    </motion.div>
  );
}