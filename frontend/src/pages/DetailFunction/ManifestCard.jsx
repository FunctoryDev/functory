// src/pages/DetailFunction/ManifestCard.jsx
import React from "react";
import { apiFetch, cls } from "@/App";
import { 
  Copy, 
  Download, 
  FileJson, 
  Check, 
  Loader2, 
  AlertCircle 
} from "lucide-react";

/**
 * Fonction utilitaire pour coloriser le JSON (Syntax Highlighting)
 * Retourne une chaîne HTML
 */
function syntaxHighlight(json) {
  if (!json) return "";
  if (typeof json !== 'string') {
    json = JSON.stringify(json, undefined, 2);
  }
  
  // Échappement HTML de base
  json = json.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  
  // Regex magique pour identifier les tokens JSON
  return json.replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, function (match) {
    let cls = 'text-orange-400'; // Nombres (défaut)
    
    if (/^"/.test(match)) {
      if (/:$/.test(match)) {
        cls = 'text-purple-400 font-bold'; // Clés ("key":)
      } else {
        cls = 'text-emerald-400'; // Valeurs String ("value")
      }
    } else if (/true|false/.test(match)) {
      cls = 'text-blue-400 font-bold italic'; // Booléens
    } else if (/null/.test(match)) {
      cls = 'text-slate-500 italic'; // Null
    }
    return '<span class="' + cls + '">' + match + '</span>';
  });
}

export default function ManifestCard({ slug, fnId }) {
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState("");
  const [manifest, setManifest] = React.useState(null);
  const [copied, setCopied] = React.useState(false);

  // --- LOGIQUE DE FETCH ---
  React.useEffect(() => {
    let stop = false;
    
    const fetchManifest = async () => {
      setLoading(true);
      setError("");
      
      try {
        let mf = null;

        // 1. Via ID
        if (fnId) {
          try {
            const vers = await apiFetch(`/functions/${encodeURIComponent(fnId)}/versions`, { method: "GET" });
            const latest = Array.isArray(vers) && vers.length ? vers[0] : null;
            if (latest?.version) {
              mf = await apiFetch(`/functions/${encodeURIComponent(fnId)}/versions/${latest.version}/manifest`, { method: "GET" });
            }
          } catch (err) { /* Silent fail */ }
        }

        // 2. Fallback via Slug
        if (!mf && slug) {
          try {
            const info = await apiFetch(`/f_page/${encodeURIComponent(slug)}`, { method: "GET" });
            mf = info?.latest_version?.manifest || info?.manifest || null;
          } catch (err) { /* Silent fail */ }
        }

        if (!stop) {
          if (!mf) {
            setError("No manifest available.");
            setManifest(null);
          } else {
            setManifest(mf);
          }
        }
      } catch (e) {
        if (!stop) setError(e?.message || "Error fetching manifest");
      } finally {
        if (!stop) setLoading(false);
      }
    };

    fetchManifest();
    return () => { stop = true; };
  }, [slug, fnId]);

  // --- UTILS ---
  const jsonText = React.useMemo(() => {
    if (!manifest) return "";
    try {
      return typeof manifest === "string" ? manifest : JSON.stringify(manifest, null, 2);
    } catch { return String(manifest); }
  }, [manifest]);

  // Version HTML colorisée
  const highlightedHtml = React.useMemo(() => {
      return syntaxHighlight(jsonText);
  }, [jsonText]);

  const copyToClipboard = async () => {
    if (!jsonText) return;
    try {
      await navigator.clipboard.writeText(jsonText);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) { console.error("Copy failed", err); }
  };

  const downloadJson = () => {
    if (!jsonText) return;
    const blob = new Blob([jsonText], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    
    // NOM DU FICHIER DYNAMIQUE
    const fileId = fnId || slug || "unknown";
    a.download = `manifest_${fileId}.json`;
    
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="w-full max-w-full flex flex-col bg-white rounded-[1.5rem] border border-slate-200 shadow-sm hover:shadow-lg transition-shadow duration-300 overflow-hidden">
        {/* --- Header Toolbar --- */}
        <div className="flex flex-row items-center justify-between p-3 border-b border-slate-100 bg-slate-50/50">
            
            {/* Titre */}
            <div className="flex items-center gap-3 px-3">
                <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-white border border-slate-200 shadow-sm text-slate-500">
                   <FileJson size={16} />
                </div>
                <div className="flex flex-col">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Configuration</span>
                    <span className="text-xs font-bold text-slate-700">Manifest JSON</span>
                </div>
            </div>

            {/* Actions : Boutons Compacts */}
            <div className="flex items-center gap-2">
                <button 
                    onClick={copyToClipboard} 
                    title="Copy to clipboard"
                    className={cls(
                        "flex items-center justify-center w-8 h-8 rounded-full transition-all border shadow-sm",
                        copied
                           ? "bg-emerald-50 text-emerald-600 border-emerald-200"
                           : "bg-white text-slate-500 border-slate-200 hover:border-slate-300 hover:text-slate-900 hover:scale-105"
                    )}
                >
                    {copied ? <Check size={14} strokeWidth={3} /> : <Copy size={14} />}
                </button>
                
                <button 
                    onClick={downloadJson} 
                    title="Download JSON file"
                    className="flex items-center justify-center w-8 h-8 rounded-full bg-slate-900 text-white border border-transparent shadow-sm hover:bg-black hover:scale-105 transition-all"
                >
                    <Download size={14} />
                </button>
            </div>
        </div>

        {/* --- Code Content (Dark Mode) --- */}
        <div className="relative bg-[#0F172A] w-full min-h-[300px] flex flex-col">
            {loading ? (
                <div className="absolute inset-0 flex items-center justify-center z-10">
                    <div className="flex flex-col items-center gap-3">
                        <Loader2 className="h-6 w-6 animate-spin text-slate-500" />
                        <span className="text-xs font-medium text-slate-500">Loading manifest...</span>
                    </div>
                </div>
            ) : error ? (
                <div className="absolute inset-0 flex flex-col items-center justify-center text-red-400 gap-3 p-4 z-10">
                    <div className="p-3 bg-red-500/10 rounded-full">
                        <AlertCircle size={24} />
                    </div>
                    <span className="text-sm font-medium">{error}</span>
                </div>
            ) : (
                <div className="w-full h-full flex flex-col">
                    {/* Fake Mac Toolbar */}
                    <div className="flex-none h-8 bg-slate-900/50 flex items-center px-4 gap-2 border-b border-white/5 select-none">
                        <div className="flex gap-1.5 opacity-60">
                            <div className="w-2.5 h-2.5 rounded-full bg-[#FF5F56]" />
                            <div className="w-2.5 h-2.5 rounded-full bg-[#FFBD2E]" />
                            <div className="w-2.5 h-2.5 rounded-full bg-[#27C93F]" />
                        </div>
                    </div>

                    {/* Zone de code avec highlight */}
                    <div className="flex-1 w-full p-5 overflow-auto max-h-[500px] scrollbar-thin scrollbar-thumb-slate-700 scrollbar-track-transparent">
                        <pre className="font-mono text-[11px] leading-relaxed whitespace-pre w-full">
                            <code
                                dangerouslySetInnerHTML={{ __html: highlightedHtml }}
                                className="block w-full text-slate-300"
                            />
                        </pre>
                    </div>
                </div>
            )}
        </div>
    </div>
  );
}