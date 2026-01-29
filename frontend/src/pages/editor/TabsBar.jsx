import React from "react";
// J'utilise l'icône X de lucide-react pour matcher avec ton design Home
import { X } from "lucide-react"; 

export default function TabsBar({ tabs = [], active, isDirty, setActive, closeTab, showClose = true }) {
  return (
    // Container : Style "Dock" propre, bordure subtile en bas, scrollbar cachée mais fonctionnelle
    <div className="w-full flex items-center bg-slate-50/50 border-b border-slate-200 px-2 pt-2 gap-1 overflow-x-auto scrollbar-hide">
      {tabs.map((p) => {
        const isActive = active === p;
        return (
          <div
            key={p}
            // Design : Forme onglet moderne (rounded-top), interaction fluide
            className={`
              group relative flex items-center gap-2 px-4 py-2.5 rounded-t-xl border-t border-x text-sm font-medium 
              transition-colors duration-200 ease-out select-none min-w-fit
              ${isActive
                ? "bg-white border-slate-200 text-black z-10 translate-y-[1px]" // translate-y-1 pour masquer la border-bottom du parent (effet fusion)
                : "bg-transparent border-transparent text-slate-500 hover:bg-slate-100/80 hover:text-slate-700 mb-[1px]"
              }
            `}
          >
            {/* Ligne noire décorative en haut de l'onglet actif (Signature visuelle premium) */}
            {isActive && (
              <div className="absolute top-0 left-0 right-0 h-[2px] bg-black rounded-t-xl" />
            )}

            {/* Bouton Principal (Nom de l'onglet) */}
            <button 
              onClick={() => setActive(p)} 
              className="truncate max-w-[20ch] outline-none focus:outline-none tracking-tight" 
              type="button" 
              title={p}
            >
              {p}
              
              {/* Indicateur "Non sauvegardé" (Point Ambre pulsant style Home) */}
              {isDirty(p) && (
                 <span className="inline-flex items-center ml-2 align-middle">
                    <span className="relative flex h-2 w-2">
                      <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75"></span>
                      <span className="relative inline-flex rounded-full h-2 w-2 bg-amber-500"></span>
                    </span>
                 </span>
              )}
            </button>

            {/* Bouton Fermer (X) - Apparition fluide au survol */}
            {showClose && (
              <button 
                onClick={(e) => {
                  e.stopPropagation(); // Empêche d'activer l'onglet quand on veut le fermer
                  closeTab(p);
                }} 
                className={`
                  ml-1 p-0.5 rounded-md transition-all duration-200 flex items-center justify-center
                  ${isActive 
                    ? "text-slate-400 hover:bg-slate-100 hover:text-red-600" 
                    : "text-slate-300 opacity-0 group-hover:opacity-100 hover:bg-slate-200 hover:text-red-600"
                  }
                `}
                title="Close" 
                type="button"
              >
                <X size={14} strokeWidth={2.5} />
              </button>
            )}
          </div>
        );
      })}
    </div>
  );
}