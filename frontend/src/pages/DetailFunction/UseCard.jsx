// src/pages/DetailFunction/UseCard.jsx
import React, { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { 
  Copy, Check, Terminal, FileJson, 
  Settings, Key, Download, Globe,
  Code2
} from "lucide-react";

import { cls } from "@/App";
import { backendURL } from "@/lib/config";
import { Field, NumberInputWithAddon } from "./PublicAtoms";
import { defaultsFromSchema } from "./publicFunctionUtils";

/* --- 1. Moteur de Coloration Syntaxique (ROBUSTE) --- */

const TOKEN_COLORS = {
  keyword: "text-purple-400 font-bold",
  string: "text-emerald-400",
  comment: "text-slate-500 italic",
  number: "text-orange-400",
  function: "text-blue-400", 
  variable: "text-yellow-100", 
  operator: "text-pink-400", 
  punctuation: "text-slate-400",
};

/**
 * Analyseur syntaxique avec protection stricte des tokens.
 * Utilise des placeholders 'word-like' pour éviter que les regex de nombres/mots-clés ne les cassent.
 */
const highlightSyntax = (code, lang) => {
  if (!code) return "";

  // 1. Échappement HTML
  let html = code
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  // Stockage temporaire.
  // Format du placeholder : _TOK_0_, _TOK_1_ ...
  // L'underscore est un caractère de "mot", donc \b (word boundary) ne matchera pas l'intérieur.
  const tokens = [];
  const save = (content, cls) => {
    tokens.push(`<span class="${cls}">${content}</span>`);
    return `_TOK_${tokens.length - 1}_`; 
  };

  // --- ÉTAPE 1 : Protéger les blocs monolithiques (Strings & Commentaires) ---
  // On le fait en premier pour que les mots-clés à l'intérieur ne soient pas colorés.

  if (lang === "bash" || lang === "python") {
    html = html.replace(/(#.*)/g, (m) => save(m, TOKEN_COLORS.comment));
  } else {
    // JS : // comment ou /* comment */
    html = html.replace(/(\/\/.*)/g, (m) => save(m, TOKEN_COLORS.comment));
  }

  // Strings (Simples et Doubles quotes)
  html = html.replace(/(".*?"|'.*?')/g, (m) => save(m, TOKEN_COLORS.string));


  // --- ÉTAPE 2 : Colorer le code restant (Mots-clés, Nombres, etc.) ---
  // À ce stade, le html ne contient plus de chaines ni de commentaires, juste du code et des _TOK_N_

  // Helper pour remplacer sans toucher aux placeholders existants
  const safeReplace = (regex, cls) => {
    html = html.replace(regex, (match) => {
      // Sécurité absolue : si ça ressemble à un placeholder, on ignore
      if (match.startsWith("_TOK_")) return match;
      return save(match, cls);
    });
  };

  if (lang === "bash") {
    safeReplace(/\b(curl|echo|export)\b/g, TOKEN_COLORS.keyword);
    safeReplace(/(\s-[a-zA-Z-]+\b)/g, "text-blue-300"); // Flags
    safeReplace(/(\$[a-zA-Z_]+)/g, "text-orange-400"); // Vars env
  } 
  else if (lang === "javascript") {
    safeReplace(/\b(import|const|let|var|async|await|if|else|return|from|new|try|catch|while|for)\b/g, TOKEN_COLORS.keyword);
    safeReplace(/\b(true|false|null|undefined)\b/g, TOKEN_COLORS.number);
    safeReplace(/\b(console|JSON|Math|process|window|document)\b/g, "text-yellow-400");
  } 
  else if (lang === "python") {
    safeReplace(/\b(import|from|def|return|if|else|elif|print|with|as|or|and|not|class|try|except)\b/g, TOKEN_COLORS.keyword);
    safeReplace(/\b(True|False|None)\b/g, TOKEN_COLORS.number);
  }

  // Nombres (Ex: 123, 4.5). \b empêche de matcher le chiffre dans _TOK_1_
  safeReplace(/\b(\d+\.?\d*)\b/g, TOKEN_COLORS.number);

  // Fonctions (mot suivi de parenthèse ouverte)
  safeReplace(/\b([a-zA-Z_][a-zA-Z0-9_]*)(?=\s*\()/g, TOKEN_COLORS.function);

  // Variables restantes (tout mot non encore traité)
  // On ignore explicitement les _TOK_ ici aussi par sécurité regex
  html = html.replace(/\b([a-zA-Z_][a-zA-Z0-9_]*)\b/g, (m) => {
    if (m.startsWith("_TOK_") || m.startsWith("&")) return m;
    return save(m, TOKEN_COLORS.variable);
  });

  // Opérateurs et Ponctuation
  html = html.replace(/([(){}\[\]:,\.\=\+\-\*\/\\!<>\|])/g, (m) => {
     // Attention à ne pas casser les underscores des placeholders _TOK_
     if (m === "_" && html.includes(m)) return m; 
     return save(m, TOKEN_COLORS.operator);
  });

  // --- ÉTAPE 3 : Restauration ---
  // On remplace les placeholders par le vrai HTML coloré.
  tokens.forEach((tokenHtml, index) => {
      html = html.replace(`_TOK_${index}_`, tokenHtml);
  });

  return html;
};


/* --- 2. Composants UI --- */

function CodeBlock({ code, lang = "bash", className = "" }) {
  const [isHovered, setIsHovered] = useState(false);
  const highlightedCode = useMemo(() => highlightSyntax(code, lang), [code, lang]);

  return (
    <div 
      className={cls("group/code relative flex flex-col w-full min-w-0", className)}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      {/* Terminal Header */}
      <div className="flex-none h-9 bg-slate-900 flex items-center px-4 gap-2 border-b border-slate-800 select-none z-20">
        <div className="flex gap-1.5">
          <div className="w-2.5 h-2.5 rounded-full bg-[#FF5F56]" />
          <div className="w-2.5 h-2.5 rounded-full bg-[#FFBD2E]" />
          <div className="w-2.5 h-2.5 rounded-full bg-[#27C93F]" />
        </div>
        <div className="ml-auto text-[10px] font-bold font-mono text-slate-500 uppercase tracking-widest opacity-80">
            {lang}
        </div>
      </div>

      {/* Code Area Wrapper - CSS only */}
      <div
        className={cls(
          "relative bg-[#0F172A] w-full min-w-0 overflow-hidden transition-all duration-300",
          isHovered ? "max-h-[60vh]" : "h-[190px]"
        )}
      >
        <div className={cls(
            "w-full px-5 py-5 custom-scrollbar h-full",
            isHovered ? "overflow-y-auto" : "overflow-hidden"
        )}>
           <pre className="m-0 font-mono text-[11px] leading-relaxed whitespace-pre-wrap break-all w-full text-slate-300">
             <code
                className={`language-${lang}`}
                dangerouslySetInnerHTML={{ __html: highlightedCode }}
             />
           </pre>
        </div>

        {/* Gradient Overlay */}
        <div
            className={cls(
              "absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-[#0F172A] via-[#0F172A]/90 to-transparent pointer-events-none z-10 transition-opacity duration-200",
              isHovered ? "opacity-0" : "opacity-100"
            )}
        />

        {/* Hint visuel "Expand" */}
        <div
           className={cls(
             "absolute bottom-4 left-0 right-0 flex justify-center pointer-events-none z-20 transition-all duration-200",
             isHovered ? "opacity-0 translate-y-2" : "opacity-100 translate-y-0"
           )}
        >
            <span className="text-[10px] font-bold uppercase tracking-widest text-white/40 bg-slate-800/50 px-3 py-1 rounded-full border border-white/5">
                Hover to expand
            </span>
        </div>
      </div>
    </div>
  );
}

function useClipboard(timeout = 1500) {
  const [ok, setOk] = useState(false);
  const copy = React.useCallback(async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      setOk(true);
      setTimeout(() => setOk(false), timeout);
    } catch {
      setOk(false);
    }
  }, [timeout]);
  return { copied: ok, copy };
}

const InfoI = ({ text }) => (
  <span className="group relative ml-1.5 inline-flex h-3.5 w-3.5 items-center justify-center rounded-full bg-slate-100 text-[9px] font-bold text-slate-500 cursor-help select-none hover:bg-slate-200 transition-colors">
    ?
    <span className="pointer-events-none absolute left-1/2 bottom-full mb-2 -translate-x-1/2 w-48 whitespace-normal rounded-lg bg-slate-900 px-3 py-2 text-[10px] text-white opacity-0 shadow-xl transition-all duration-200 group-hover:opacity-100 group-hover:translate-y-0 translate-y-1 z-50">
      {text}
      <span className="absolute -bottom-1 left-1/2 -translate-x-1/2 w-2 h-2 bg-slate-900 rotate-45"></span>
    </span>
  </span>
);

/* --- 3. Main Component --- */

export default function UseCard({ runRef, schema, inputs }) {
  
  // ---------------- Logic ----------------
  
  const endpointPath = `/v0/functions/${encodeURIComponent(runRef || "")}/run`;

  const exampleInputs = useMemo(() => {
    if (inputs && typeof inputs === "object") return inputs;
    return defaultsFromSchema(schema || { type: "object", properties: {} });
  }, [schema, inputs]);

  const [maxTokensStr, setMaxTokensStr] = useState("");
  const maxTokens = Number(maxTokensStr);
  const includeMaxTokens = Number.isFinite(maxTokens) && maxTokens > 0;

  const [asMode, setAsMode] = useState("json");
  const [showOptions, setShowOptions] = useState(false);

  const basePayload = useMemo(() => {
    const p = { inputs: exampleInputs || {} };
    if (includeMaxTokens) p.max_tokens = Math.trunc(maxTokens);
    return p;
  }, [exampleInputs, includeMaxTokens, maxTokens]);

  const payloadStr = JSON.stringify(basePayload, null, 2);

  const endpointBaseUrl = new URL(backendURL(endpointPath), window.location.origin).toString();
  
  const endpointUrl =
    asMode && asMode !== "json"
      ? `${endpointBaseUrl}?as=${encodeURIComponent(asMode)}`
      : endpointBaseUrl;

  // --- Snippets ---

  const curl =
    [
      `curl -X POST "${endpointUrl}" \\`,
      `  -H "Content-Type: application/json" \\`,
      `  -H "X-API-Key: $FUNCTORY_API_KEY" \\`,
      `  -d '${payloadStr.replace(/'/g, "\\'")}'`,
      ...(asMode !== "json" ? [`  -o result.bin`] : []),
    ].join("\n");

  const jsFetch = `// npm i cross-fetch (Node) or use native fetch (browser)
import fetch from "cross-fetch";

const res = await fetch("${endpointUrl}", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-API-Key": process.env.FUNCTORY_API_KEY || "<YOUR_API_KEY>"
  },
  body: JSON.stringify(${payloadStr})
});

const ct = res.headers.get("content-type") || "";

if (ct.includes("application/json")) {
  const data = await res.json();
  console.log(data.result ?? data);
} else {
  // Binary: download handling
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "result.bin";
  document.body.appendChild(a);
  a.click();
  a.remove();
}`;

  const pyRequests = `# pip install requests
import os, requests, json

API_KEY = os.getenv("FUNCTORY_API_KEY") or "<YOUR_API_KEY>"
url = "${endpointUrl}"

payload = ${payloadStr}
headers = {
  "Content-Type": "application/json",
  "X-API-Key": API_KEY,
}

r = requests.post(url, headers=headers, data=json.dumps(payload), stream=True)

if "application/json" in (r.headers.get("content-type") or ""):
  print(r.json())
else:
  with open("result.bin", "wb") as f:
    for chunk in r.iter_content(chunk_size=8192):
      f.write(chunk)
  print("Saved to result.bin")`;

  const [lang, setLang] = useState("curl");
  const codeByLang = lang === "curl" ? curl : lang === "js" ? jsFetch : pyRequests;
  const { copied: codeCopied, copy: copyCode } = useClipboard();

  // ---------------- Render ----------------

  const tabs = [
    { id: "curl", label: "cURL", icon: Terminal },
    { id: "js", label: "JavaScript", icon: Code2 },
    { id: "py", label: "Python", icon: FileJson },
  ];

  return (
    <div className="w-full max-w-full flex flex-col bg-white rounded-[1.5rem] border border-slate-200 shadow-sm hover:shadow-lg transition-shadow duration-300 overflow-hidden">
        
        {/* --- Header Toolbar --- */}
        <div className="flex flex-col gap-3 p-4 border-b border-slate-100 bg-slate-50/50">
            
            {/* Ligne 1 : Lang Tabs */}
            <div className="flex justify-between items-center w-full">
                <div className="flex p-1 bg-slate-200/50 rounded-xl relative overflow-x-auto max-w-full no-scrollbar">
                    {tabs.map((tab) => (
                        <button
                            key={tab.id}
                            onClick={() => setLang(tab.id)}
                            className={cls(
                                "relative flex items-center gap-2 px-4 py-1.5 text-xs font-bold rounded-lg transition-all duration-200 focus:outline-none whitespace-nowrap",
                                lang === tab.id
                                  ? "text-slate-900 bg-white shadow-sm border border-slate-200/50"
                                  : "text-slate-500 hover:text-slate-700"
                            )}
                        >
                            <tab.icon size={14} className={lang === tab.id ? "stroke-[2.5px]" : ""} />
                            {tab.label}
                        </button>
                    ))}
                </div>
            </div>

            {/* Ligne 2 : Actions */}
            <div className="flex items-center justify-end gap-2 pt-1 border-t border-slate-200/50 md:border-t-0 md:pt-0">
                 <button
                    onClick={() => setShowOptions(!showOptions)}
                    className={cls(
                        "flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-medium border transition-all",
                        showOptions 
                            ? "bg-slate-100 border-slate-300 text-slate-900" 
                            : "bg-white border-slate-200 text-slate-500 hover:border-slate-300 hover:text-slate-800"
                    )}
                 >
                    <Settings size={12} className={cls("transition-transform", showOptions && "rotate-90")} />
                    <span>Options</span>
                 </button>

                 <button
                    onClick={() => copyCode(codeByLang)}
                    className={cls(
                      "flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-bold transition-all shadow-sm active:scale-95",
                      codeCopied
                        ? "bg-emerald-50 text-emerald-600 border border-emerald-200"
                        : "bg-slate-900 text-white border border-transparent hover:bg-black"
                    )}
                 >
                    {codeCopied ? <Check size={12} strokeWidth={3} /> : <Copy size={12} />}
                    <span>{codeCopied ? "Copied" : "Copy"}</span>
                 </button>
            </div>
        </div>

        {/* --- Options Panel (Accordion) --- */}
        {showOptions && (
            <div className="overflow-hidden bg-slate-50 border-b border-slate-100">
                <div className="p-4 grid md:grid-cols-2 gap-4">
                    <div className="bg-white p-3 rounded-2xl border border-slate-200 shadow-sm">
                        <Field
                            label={<span className="text-[10px]">Max tokens</span>}
                            hint={<span className="text-[10px]">Stop after N tokens.</span>}
                        >
                            <NumberInputWithAddon
                                value={maxTokensStr}
                                onChange={setMaxTokensStr}
                                min={0}
                                step={1}
                                prefix="◆"
                                placeholder="Default"
                                className="!border-slate-200 focus:!ring-slate-900/10 focus:!border-slate-400 !text-xs !py-1.5"
                            />
                        </Field>
                    </div>
                    <div className="bg-white p-3 rounded-2xl border border-slate-200 shadow-sm">
                        <Field
                            label={
                                <span className="inline-flex items-center text-[10px]">
                                    Response Mode
                                    <InfoI text="Use 'Download' for binary files." />
                                </span>
                            }
                            hint={<span className="text-[10px]">Output handling.</span>}
                        >
                            <div className="relative mt-1">
                                <select
                                    className="w-full text-xs rounded-xl border border-slate-200 bg-white px-3 py-2 pr-8 appearance-none focus:outline-none focus:ring-2 focus:ring-slate-100 focus:border-slate-300 transition-all cursor-pointer font-medium text-slate-700"
                                    value={asMode}
                                    onChange={(e) => setAsMode(e.target.value)}
                                >
                                    <option value="json">JSON (Data)</option>
                                    <option value="download">Download (File)</option>
                                </select>
                                <div className="absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none text-slate-400">
                                    {asMode === 'download' ? <Download size={14} /> : <FileJson size={14} />}
                                </div>
                            </div>
                        </Field>
                    </div>
                </div>
            </div>
        )}

        {/* --- Main Code Area --- */}
        <div className="bg-slate-900 min-w-0 w-full">
             <div className="relative w-full min-w-0">
                {lang === "curl" && <CodeBlock code={curl} lang="bash" />}
                {lang === "js" && <CodeBlock code={jsFetch} lang="javascript" />}
                {lang === "py" && <CodeBlock code={pyRequests} lang="python" />}
             </div>
        </div>

        {/* --- Footer Info --- */}
        <div className="grid md:grid-cols-[1fr_auto] text-xs border-t border-slate-200 divide-y md:divide-y-0 md:divide-x divide-slate-200 bg-slate-50/80">
            {/* Endpoint Url */}
            <div className="p-4 flex flex-col justify-center gap-1.5 min-w-0">
                <div className="flex items-center gap-2 text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                    <Globe size={12} /> Endpoint URL
                </div>
                <div className="font-mono text-slate-700 break-all select-all leading-relaxed text-[11px]">
                    {endpointUrl}
                </div>
            </div>
            
            {/* API Key Hint */}
            <div className="p-4 flex flex-col justify-center bg-amber-50/40 min-w-[220px]">
                 <div className="flex items-center gap-2 text-amber-600/90 mb-1.5 font-bold uppercase tracking-wider text-[10px]">
                    <Key size={12} /> Authentication
                </div>
                <div className="text-slate-600 leading-relaxed">
                    Replace <code className="bg-white px-1.5 py-0.5 rounded border border-amber-200 text-[10px] font-bold text-amber-700">$FUNCTORY_API_KEY</code>
                    <br/>
                    <Link
                        to="/account/api-keys"
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 mt-1 underline decoration-dotted decoration-slate-400 hover:text-black hover:decoration-black transition-all"
                    >
                        Get your credentials →
                    </Link>
                </div>
            </div>
        </div>

      {/* --- Debug Info (Payload Preview) --- */}
      <div className="px-4 pb-2 bg-slate-50/80 min-w-0 border-t border-slate-100">
          <details className="group">
              <summary className="cursor-pointer py-2 text-[10px] font-bold uppercase tracking-wider text-slate-400 hover:text-slate-600 select-none flex items-center gap-1 transition-colors w-fit focus:outline-none">
                 <span className="group-open:rotate-90 transition-transform">▸</span> Preview JSON Payload
              </summary>
              <div className="overflow-hidden w-full min-w-0">
                  <div className="mb-4 rounded-xl border border-slate-200 bg-white p-3 shadow-sm w-full min-w-0">
                      <pre className="text-[10px] text-slate-600 font-mono overflow-x-auto max-h-32 custom-scrollbar whitespace-pre-wrap break-all">
                          {payloadStr}
                      </pre>
                  </div>
              </div>
          </details>
      </div>

    </div>
  );
}