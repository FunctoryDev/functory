// src/pages/editor/inputs/FilePathInput.jsx
import React from "react";
import { SchemaRunner } from "../../../App";
import { motion } from "framer-motion";
import { FileUp, Link as LinkIcon, Sparkles, ArrowRight } from "lucide-react";

/**
 * FilePathInput — pont vers le SchemaRunner central (src/App.jsx)
 * Design "Epic Clean" mis à jour pour matcher la Home Page.
 * Optimisé pour Firefox (animations fluides, pas de lag).
 */
export default function FilePathInput({
  name = "file",
  label = "File",
  onChange,
  accept = "",
  binary = true,
  additionalProps = {},
  additionalRequired = [],
  initialValues = {},
}) {
  // ----- construit le schéma combiné (LOGIQUE INCHANGÉE) -----
  const properties = { ...additionalProps };

  if (binary) {
    properties[name] = {
      type: "object",
      title: label,
      "x-ui": "file",
      contentMediaType: accept || undefined,
      "x-accept": accept || undefined,
      properties: {
        file_b64: { type: "string", contentEncoding: "base64" },
        filename: { type: "string" },
        mimetype: { type: "string" },
      },
      required: ["file_b64", "filename"],
      default: { file_b64: "", filename: "", mimetype: "" },
    };
  } else {
    properties[name] = {
      type: "string",
      title: label,
      description: "Workspace path (ex: data/input.csv)",
      default: "",
    };
  }

  // champs requis
  const required = [
    ...(Array.isArray(additionalRequired) ? additionalRequired : []),
    ...(binary ? [name] : []),
  ];

  // injecte les valeurs initiales
  for (const [k, v] of Object.entries(initialValues || {})) {
    if (!properties[k]) continue;
    properties[k] = { ...(properties[k] || {}), default: v };
  }

  const schema = { type: "object", properties, required };

  const handleRun = (vals) => {
    onChange?.(vals ?? null);
  };

  // ----- RENDU DESIGN -----

  // Détermine l'icône et le texte selon le mode
  const Icon = binary ? FileUp : LinkIcon;
  const subLabel = binary ? "Upload Data" : "Reference Path";

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: "easeOut" }} // Smooth & light for Firefox
      className="w-full"
    >
      <div className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition-all duration-300 hover:shadow-md hover:border-slate-300">
        
        {/* Décoration d'arrière-plan très légère pour la profondeur sans lag */}
        <div className="pointer-events-none absolute -right-10 -top-10 h-32 w-32 rounded-full bg-slate-50 opacity-0 transition-opacity duration-500 group-hover:opacity-100 blur-2xl" />

        {/* Header de l'input */}
        <div className="relative z-10 mb-6 flex items-center justify-between border-b border-slate-100 pb-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-50 text-black ring-1 ring-slate-200 transition-colors group-hover:bg-black group-hover:text-white group-hover:ring-black">
              <Icon size={18} strokeWidth={2} />
            </div>
            <div className="flex flex-col">
              <span className="text-sm font-bold uppercase tracking-wide text-slate-400">
                {subLabel}
              </span>
              <span className="text-lg font-bold leading-none text-black">
                {label}
              </span>
            </div>
          </div>
          {/* Petit indicateur visuel */}
          <div className="hidden sm:block">
             <Sparkles size={14} className="text-slate-300" />
          </div>
        </div>

        {/* Formulaire Runner */}
        <div className="relative z-10">
          <SchemaRunner
            schema={schema}
            onRun={handleRun}
            renderControls={({ submit }) => (
              <div className="mt-6">
                <button
                  type="button"
                  onClick={submit}
                  className="group/btn relative w-full cursor-pointer overflow-hidden rounded-xl bg-black py-4 px-6 text-white shadow-lg shadow-slate-200 transition-all active:scale-[0.98] hover:shadow-xl"
                >
                  {/* Fond Shinny au survol (CSS pur pour perf Firefox) */}
                  <div className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/20 to-transparent transition-transform duration-700 ease-in-out group-hover/btn:translate-x-full" />
                  
                  <div className="relative flex items-center justify-center gap-2 font-bold tracking-tight">
                    <span>
                      {binary ? "Confirm & Upload" : "Set Path Variables"}
                    </span>
                    <ArrowRight 
                      size={16} 
                      className="transition-transform duration-300 group-hover/btn:translate-x-1" 
                    />
                  </div>
                </button>
              </div>
            )}
          />
        </div>
      </div>
    </motion.div>
  );
}