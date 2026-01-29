// src/pages/editor/RawLogsPane.jsx
import React, { useEffect, useRef, useState } from "react";

/**
 * RawLogsPane — console texte non filtrée, alimentée via un "bus" fourni par props.
 * - busRef.current.append(chunk: string) → ajoute du texte (écrit directement dans <pre>)
 * - busRef.current.clear()               → efface tout
 *
 * Notes perf:
 * - Pas de setState pour le flux: on écrit dans textContent du <pre> (zéro batching React).
 * - Micro-batching optionnel via setTimeout(16/30ms) pour regrouper les tout petits chunks.
 * - Auto-scroll collé en bas tant que l'utilisateur n'a pas scrol­lé vers le haut.
 */
export default function RawLogsPane({ open, busRef }) {
  const preRef = useRef(null);

  // Buffer local + timer pour micro-batching (évite d'écrire caractère par caractère)
  const bufRef = useRef("");
  const flushTimerRef = useRef(0);

  // Badge "auto-scroll off" si l'utilisateur a scrollé vers le haut
  const [stick, setStick] = useState(true);

  // --- flush: pousse le buffer dans le <pre>, et reste collé si stick === true
  const flush = () => {
    const el = preRef.current;
    if (!el) return;
    const chunk = bufRef.current;
    if (!chunk) return;
    bufRef.current = "";
    // Append direct (no React state)
    el.textContent += String(chunk);
    // Auto-scroll si pas décollé
    if (stick) el.scrollTop = el.scrollHeight;
  };

  // --- scheduler: un seul timer à la fois ; 16ms (onglet actif) / 30ms (onglet BG)
  const scheduleFlush = () => {
    if (flushTimerRef.current) return;
    const delay = document.hidden ? 30 : 16;
    flushTimerRef.current = window.setTimeout(() => {
      flushTimerRef.current = 0;
      flush();
    }, delay);
  };

  // --- API bus: append / clear (mutations sur ref fournie)
  useEffect(() => {
    if (!busRef) return;

    if (!busRef.current) busRef.current = {};

    busRef.current.append = (s) => {
      bufRef.current += String(s ?? "");
      scheduleFlush();
    };

    busRef.current.clear = () => {
      bufRef.current = "";
      const el = preRef.current;
      if (el) el.textContent = "";
      setStick(true);
    };

    return () => {
      if (busRef.current) {
        delete busRef.current.append;
        delete busRef.current.clear;
      }
    };
  }, [busRef]);

  // --- sticky scroll: détecte si l'utilisateur est "collé" en bas
  useEffect(() => {
    const el = preRef.current;
    if (!el) return;

    const onScroll = () => {
      const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight <= 8;
      // setState uniquement si ça change (limite les re-renders)
      setStick((prev) => (prev !== atBottom ? atBottom : prev));
    };

    el.addEventListener("scroll", onScroll, { passive: true });
    // init
    onScroll();

    return () => el.removeEventListener("scroll", onScroll);
  }, [open]); // se ré-attache quand le pane est (re)ouvert

  // --- quand on (ré)ouvre le pane, flusher immédiatement ce qui traîne dans le buffer
  useEffect(() => {
    if (!open) return;
    // Attendre le mount du <pre>
    const t = setTimeout(() => flush(), 0);
    return () => clearTimeout(t);
  }, [open]);

  // --- cleanup du timer au démontage
  useEffect(() => {
    return () => {
      if (flushTimerRef.current) {
        clearTimeout(flushTimerRef.current);
        flushTimerRef.current = 0;
      }
    };
  }, []);

  if (!open) return null;

  return (
    <div className="mt-3 card border-amber-200">
      <div className="flex items-center gap-2">
        <h4 className="font-semibold text-sm">raw logs (unfiltered SSE)</h4>
        {!stick && (
          <span
            className="ml-2 text-[10px] px-2 py-0.5 rounded bg-slate-100 text-slate-600"
            title="Vous avez défilé; revenez en bas pour recoller."
          >
            auto-scroll off
          </span>
        )}

        <div className="ml-auto flex items-center gap-2">
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => busRef?.current?.clear?.()}
            title="Clear console"
          >
            Clear
          </button>

          <button
            type="button"
            className="btn btn-sm"
            onClick={async () => {
              try {
                const text = preRef.current?.textContent ?? "";
                await navigator.clipboard.writeText(text);
              } catch {}
            }}
            title="Copy to clipboard"
          >
            Copy
          </button>
        </div>
      </div>

      <pre
        ref={preRef}
        className="mt-2 text-xs overflow-auto max-h-64 whitespace-pre-wrap"
      />
    </div>
  );
}
