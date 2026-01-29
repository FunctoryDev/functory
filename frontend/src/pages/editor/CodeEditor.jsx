import React, { useMemo, useEffect, useRef, forwardRef } from "react";
import CodeMirror from "@uiw/react-codemirror";
import { python } from "@codemirror/lang-python";
import { keymap, EditorView } from "@codemirror/view";

const CodeEditor = forwardRef(function CodeEditor(
  { value, language = "text", onChange, onSave, height = "50vh" },
  ref
) {
  // Stabilise onSave pour éviter de recréer les extensions à chaque render
  const onSaveRef = useRef(onSave);
  useEffect(() => {
    onSaveRef.current = onSave;
  }, [onSave]);

  // Keymap stable (ne dépend pas de onSave directement)
  const cmSaveKeymap = useMemo(() => {
    return keymap.of([
      {
        key: "Mod-s",
        preventDefault: true,
        run: () => {
          onSaveRef.current?.();
          return true;
        },
      },
    ]);
  }, []);

  // --- DESIGN SYSTEM & FIREFOX OPTIMIZATION ---
  const epicTheme = useMemo(() => {
    return EditorView.theme({
      "&": {
        fontSize: "14px",
        borderRadius: "1rem", // Arrondi cohérent avec tes Bento grids
        border: "1px solid #e2e8f0", // slate-200
        backgroundColor: "#ffffff",
        boxShadow: "0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.03)", // Shadow-md
        transition: "border-color 0.2s ease, box-shadow 0.2s ease",
        outline: "none !important",
      },
      // État focus pour rappeler tes inputs
      "&.cm-focused": {
        borderColor: "#000000", // Devient noir au focus comme tes boutons
        boxShadow: "0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05)",
      },
      // Optimisation Scrollbar (Spécial Firefox & Chrome)
      ".cm-scroller": {
        fontFamily: "'JetBrains Mono', 'Fira Code', 'Menlo', monospace", // Font plus "Code"
        lineHeight: "1.6",
        padding: "10px 0",
        overflow: "auto",
        // Force hardware acceleration pour éviter le lag Firefox sur le scroll
        transform: "translate3d(0,0,0)",
        willChange: "transform",
      },
      // Styling de la scrollbar pour qu'elle soit discrète
      ".cm-scroller::-webkit-scrollbar": {
        width: "12px",
        height: "12px",
      },
      ".cm-scroller::-webkit-scrollbar-track": {
        background: "transparent",
      },
      ".cm-scroller::-webkit-scrollbar-thumb": {
        backgroundColor: "#cbd5e1", // slate-300
        borderRadius: "6px",
        border: "3px solid transparent",
        backgroundClip: "content-box",
      },
      // Gutters (Numéros de ligne) : style épuré
      ".cm-gutters": {
        backgroundColor: "transparent", 
        color: "#94a3b8", // slate-400
        borderRight: "none",
        paddingRight: "10px",
        marginLeft: "5px",
      },
      ".cm-activeLineGutter": {
        backgroundColor: "transparent",
        color: "#000000", // Noir quand actif
        fontWeight: "bold",
      },
      // Contenu du code
      ".cm-content": {
        caretColor: "#0ea5e9", // Curseur Sky-500 pour matcher ton thème
      },
      ".cm-line": {
        paddingLeft: "10px",
      },
      ".cm-activeLine": {
        backgroundColor: "rgba(14, 165, 233, 0.05)", // Très léger highlight bleu (sky-500/5)
      },
      ".cm-selectionBackground": {
        backgroundColor: "rgba(14, 165, 233, 0.2) !important", // Sélection Sky-500/20
      },
      // Fix spécifique Firefox pour la sélection
      "&.cm-focused .cm-selectionBackground": {
        backgroundColor: "rgba(14, 165, 233, 0.2) !important", 
      },
    });
  }, []);

  // Extensions ne changent que si le langage change
  const cmExtensions = useMemo(() => {
    const arr = [cmSaveKeymap, epicTheme]; // Ajout du thème ici
    if (language === "python") arr.push(python());
    return arr;
  }, [language, cmSaveKeymap, epicTheme]);

  return (
    // Wrapper externe pour garantir l'espacement et l'isolation du contexte de rendu
    <div className="w-full relative isolate group">
      {/* Petit effet de glow décoratif optionnel derrière (très subtil) */}
      <div className="absolute -inset-0.5 bg-gradient-to-r from-slate-200 to-slate-100 rounded-[1.1rem] opacity-0 group-hover:opacity-100 transition duration-500 blur-sm -z-10" />
      
      <CodeMirror
        ref={ref}
        value={value}
        height={height}
        theme="light" // On garde la base light
        basicSetup={{
            highlightActiveLine: false, // On gère le highlight via CSS pour la perf
            drawSelection: true,
            dropCursor: true,
            allowMultipleSelections: true,
            indentOnInput: true,
            bracketMatching: true,
            closeBrackets: true,
            autocompletion: true,
            rectangularSelection: true,
            crosshairCursor: true,
            highlightActiveLineGutter: true,
            highlightSelectionMatches: true,
            closeBracketsKeymap: true,
            defaultKeymap: true,
            searchKeymap: true,
            historyKeymap: true,
            foldKeymap: true,
            completionKeymap: true,
            lintKeymap: true,
        }}
        extensions={cmExtensions}
        onChange={onChange}
        className="rounded-[1rem] overflow-hidden bg-white text-base"
      />
    </div>
  );
});

export default CodeEditor;