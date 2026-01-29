// src/pages/DetailFunction/InputsUiEditor.jsx
import React from "react";
import { Field, InputShell, TextInput, Tag } from "./PublicAtoms";
import { motion, AnimatePresence } from "framer-motion";
import { 
  Type, 
  AlignLeft, 
  HelpCircle, 
  FileText, 
  Hash, 
  MoreHorizontal,
  Settings2
} from "lucide-react";

/**
 * Simple editor for input metadata (label/hint/placeholder).
 * - value = { [fieldKey]: { title?: string, hint?: string, placeholder?: string } }
 * * Updated: "Epic Modern Design" - Firefox Optimized
 */
export default function InputsUiEditor({ schema, value = {}, onChange }) {
  const props = (schema && schema.properties) || {};
  const keys = Object.keys(props);

  // FilePath = either format:"filepath" or x-ui:"filepath" (same rule as the runner)
  const isFilePathDef = (def) =>
    def?.["x-ui"] === "filepath" || def?.format === "filepath";

  const setField = (k, patch) => {
    const cur = value?.[k] || {};
    const next = { ...value, [k]: { ...cur, ...patch } };
    onChange?.(next);
  };

  const cleanEmpty = (k) => {
    const v = value?.[k] || {};
    const t = (v.title || "").trim();
    const h = (v.hint || "").trim();
    const allowPlaceholder = !isFilePathDef(props[k] || {});
    const p = allowPlaceholder ? (v.placeholder || "").trim() : "";

    if (!t && !h && !p) {
      const next = { ...value };
      delete next[k];
      onChange?.(next);
    }
  };

  // --- Empty State ---
  if (!keys.length) {
    return (
      <div className="flex flex-col items-center justify-center py-12 px-4 text-center rounded-[2rem] border border-dashed border-slate-200 bg-slate-50/50">
        <div className="bg-white p-3 rounded-full shadow-sm border border-slate-100 mb-3">
          <MoreHorizontal className="text-slate-400" size={24} />
        </div>
        <p className="text-sm font-medium text-slate-900">No inputs detected</p>
        <p className="text-xs text-slate-500 mt-1 max-w-[200px]">
          Your function doesn't seem to have any arguments to configure.
        </p>
      </div>
    );
  }

  const countConfigured = keys.reduce((acc, k) => {
    const def = props[k] || {};
    const ui = value?.[k] || {};
    const hasTitle = !!(ui.title && ui.title.trim());
    const hasHint = !!(ui.hint && ui.hint.trim());
    const allowPlaceholder = !isFilePathDef(def);
    const hasPlaceholder = allowPlaceholder && !!(ui.placeholder && ui.placeholder.trim());
    return acc + (hasTitle || hasHint || hasPlaceholder ? 1 : 0);
  }, 0);

  return (
    <div className="space-y-6">
      {/* Header Status */}
      <div className="flex items-center justify-between px-1">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
           <Settings2 size={16} className="text-slate-500" />
           <span>Input Configuration</span>
        </div>
        {countConfigured > 0 && (
          <motion.div 
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
          >
            <Tag className="text-emerald-700 border-emerald-200 bg-emerald-50 font-medium px-2.5 py-0.5 rounded-full shadow-sm">
              {countConfigured} / {keys.length} customized
            </Tag>
          </motion.div>
        )}
      </div>

      {/* List */}
      <div className="space-y-4">
        <AnimatePresence>
          {keys.map((k, i) => {
            const def = props[k] || {};
            const ui = value?.[k] || {};
            
            // Type formatting
            const rawType = Array.isArray(def.type) ? def.type.join(" | ") : def.type || def.format || "any";
            const isFilePath = isFilePathDef(def);
            
            // Icon selection based on type
            let TypeIcon = Hash;
            if (rawType.includes("string")) TypeIcon = Type;
            if (isFilePath) TypeIcon = FileText;

            return (
              <motion.div
                key={k}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, delay: i * 0.05, ease: "easeOut" }}
                className="group relative rounded-[1.5rem] border border-slate-200 bg-white hover:border-slate-300 hover:shadow-lg hover:shadow-slate-200/50 transition-all duration-300 overflow-hidden transform-gpu"
              >
                {/* Decoration Gradient */}
                <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-slate-100 via-slate-200 to-white opacity-50 group-hover:opacity-100 transition-opacity" />

                <div className="p-5">
                  {/* Card Header: Field Name & Type */}
                  <div className="flex items-start justify-between mb-6 pb-4 border-b border-slate-50">
                    <div className="flex items-center gap-3">
                      <div className="h-10 w-10 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-center text-slate-500 group-hover:text-black group-hover:bg-slate-100 transition-colors">
                        <TypeIcon size={18} strokeWidth={2} />
                      </div>
                      <div>
                        <div className="text-base font-bold text-slate-900 font-mono tracking-tight flex items-center gap-2">
                          {k}
                        </div>
                        <div className="text-[11px] font-medium text-slate-400 uppercase tracking-wider mt-0.5">
                          {isFilePath ? "File Path" : rawType} Input
                        </div>
                      </div>
                    </div>
                    {/* Optional: Status dot if edited */}
                    {(ui.title || ui.hint || ui.placeholder) && (
                      <div className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)]" />
                    )}
                  </div>

                  {/* Inputs Grid */}
                  <div className="grid md:grid-cols-2 gap-5">
                    
                    {/* Label Input */}
                    <div className="md:col-span-2">
                        <Field 
                            label={<span className="flex items-center gap-1.5"><AlignLeft size={13} /> Label (Title)</span>} 
                            hint="The main friendly name shown to the user."
                        >
                        <InputShell className="bg-slate-50/50 focus-within:bg-white transition-colors">
                            <TextInput
                            className="font-semibold text-slate-800"
                            value={ui.title || ""}
                            onChange={(e) => setField(k, { title: e.target.value })}
                            onBlur={() => cleanEmpty(k)}
                            placeholder={k.charAt(0).toUpperCase() + k.slice(1)} // Smart placeholder
                            />
                        </InputShell>
                        </Field>
                    </div>

                    {/* Hint Input */}
                    <Field 
                        label={<span className="flex items-center gap-1.5"><HelpCircle size={13} /> Hint (Helper)</span>} 
                        hint="Small text under the input."
                    >
                      <InputShell className="bg-slate-50/50 focus-within:bg-white transition-colors">
                        <TextInput
                          value={ui.hint || ""}
                          onChange={(e) => setField(k, { hint: e.target.value })}
                          onBlur={() => cleanEmpty(k)}
                          placeholder="e.g. Enter value in USD..."
                        />
                      </InputShell>
                    </Field>

                    {/* Placeholder Input */}
                    {!isFilePath && (
                      <Field
                        label={<span className="flex items-center gap-1.5"><Type size={13} /> Placeholder</span>}
                        hint="Ghost text inside empty input."
                      >
                        <InputShell className="bg-slate-50/50 focus-within:bg-white transition-colors">
                          <TextInput
                            value={ui.placeholder || ""}
                            onChange={(e) => setField(k, { placeholder: e.target.value })}
                            onBlur={() => cleanEmpty(k)}
                            placeholder="e.g. 100"
                          />
                        </InputShell>
                      </Field>
                    )}
                  </div>
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </div>
  );
}