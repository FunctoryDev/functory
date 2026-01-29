import React from "react";
import { extForLang } from "./fileUtils";
import { motion } from "framer-motion";
import { 
  FilePlus2, 
  X, 
  Check, 
  Code2, 
  FileText, 
  ChevronDown 
} from "lucide-react";

export default function NewFilePanel({
  newLang, setNewLang,
  newName, setNewName,
  useTemplate, setUseTemplate,
  onCreate, onCancel,
}) {
  return (
    <motion.div 
      initial={{ opacity: 0, scale: 0.95, y: 10 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.95, y: 10 }}
      transition={{ duration: 0.2, ease: "easeOut" }}
      className="w-full max-w-md mx-auto"
    >
      {/* OPTIMISATION FIREFOX : 
        Utilisation de bg-white solide au lieu de backdrop-blur excessif.
        border-slate-200 pour la propreté.
      */}
      <div className="relative overflow-hidden rounded-[1.5rem] bg-white border border-slate-200 shadow-2xl shadow-slate-200/50">
        
        {/* Décoration subtile en arrière-plan (non-intrusive pour le GPU) */}
        <div className="absolute top-0 right-0 w-32 h-32 bg-slate-50 rounded-full blur-3xl -z-10 transform translate-x-10 -translate-y-10 pointer-events-none" />

        <div className="p-6 md:p-8 space-y-6">
          
          {/* Header */}
          <div className="flex items-center gap-3 mb-2">
            <div className="h-10 w-10 rounded-xl bg-black text-white flex items-center justify-center shadow-lg shadow-black/20">
              <FilePlus2 size={20} strokeWidth={2.5} />
            </div>
            <div>
              <h3 className="text-xl font-bold tracking-tight text-black">Create new file</h3>
              <p className="text-xs text-slate-400 font-medium">Add a new function or script</p>
            </div>
          </div>

          <div className="space-y-5">
            
            {/* Language Selection */}
            <div className="space-y-1.5">
              <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider ml-1">
                Language
              </label>
              <div className="relative group">
                <div className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none group-focus-within:text-black transition-colors">
                  <Code2 size={16} />
                </div>
                <select
                  value={newLang}
                  onChange={(e) => setNewLang(e.target.value)}
                  className="w-full appearance-none bg-slate-50 border border-slate-200 text-slate-900 text-sm rounded-xl py-3 pl-10 pr-10 focus:ring-2 focus:ring-black focus:border-transparent outline-none transition-all hover:bg-slate-100 font-medium cursor-pointer"
                >
                  <option value="python">Python</option>
                  <option value="javascript">JavaScript</option>
                  <option value="typescript">TypeScript</option>
                  <option value="json">JSON</option>
                  <option value="bash">Bash</option>
                  <option value="text">Plain text</option>
                </select>
                <div className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none">
                  <ChevronDown size={14} />
                </div>
              </div>
            </div>

            {/* Filename Input */}
            <div className="space-y-1.5">
              <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider ml-1">
                File name
              </label>
              <div className="relative group">
                <div className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none group-focus-within:text-black transition-colors">
                  <FileText size={16} />
                </div>
                <input
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder={`untitled${extForLang(newLang)}`}
                  className="w-full bg-slate-50 border border-slate-200 text-slate-900 text-sm rounded-xl py-3 pl-10 pr-4 focus:ring-2 focus:ring-black focus:border-transparent outline-none transition-all placeholder:text-slate-300 font-medium"
                  autoFocus
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      onCreate();
                    }
                  }}
                />
              </div>
              <p className="text-[10px] text-slate-400 pl-1 font-medium">
                Allowed: letters, numbers, <code className="bg-slate-100 px-1 py-0.5 rounded text-slate-600 font-mono">._-/</code>
              </p>
            </div>

            {/* Checkbox "Boilerplate" */}
            <div 
              className="flex items-center gap-3 p-3 rounded-xl border border-transparent hover:bg-slate-50 hover:border-slate-100 transition-all cursor-pointer -mx-3"
              onClick={() => setUseTemplate(!useTemplate)}
            >
              <div className={`
                flex items-center justify-center w-5 h-5 rounded-md border transition-all duration-200
                ${useTemplate ? 'bg-black border-black text-white' : 'bg-white border-slate-300'}
              `}>
                {useTemplate && <Check size={12} strokeWidth={3} />}
              </div>
              <span className="text-sm font-medium text-slate-700 select-none">
                Start with boilerplate code
              </span>
              
              {/* Checkbox input caché mais fonctionnel pour l'accessibilité */}
              <input
                type="checkbox"
                checked={useTemplate}
                onChange={(e) => setUseTemplate(e.target.checked)}
                className="hidden"
              />
            </div>

            {/* Actions */}
            <div className="flex gap-3 pt-2">
              <button 
                onClick={onCreate} 
                className="flex-1 h-12 bg-black text-white text-sm font-bold rounded-full hover:bg-slate-800 hover:shadow-lg hover:shadow-black/20 hover:-translate-y-0.5 transition-all duration-200 flex items-center justify-center gap-2"
                type="button"
              >
                Create File
              </button>
              <button 
                onClick={onCancel} 
                className="h-12 px-6 bg-white text-slate-600 border border-slate-200 text-sm font-bold rounded-full hover:bg-slate-50 hover:text-black hover:border-slate-300 transition-all duration-200 flex items-center justify-center"
                type="button"
              >
                Cancel
              </button>
            </div>

          </div>
        </div>
      </div>
    </motion.div>
  );
}