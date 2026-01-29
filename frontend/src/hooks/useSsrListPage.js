// src/hooks/useSsrListPage.js
import { useEffect, useState, useCallback, useRef } from "react";

export function useSsrListPage({
  hasInitial,
  initialItems,
  initialNextOffset,
  initialModeFromProps,
  initialQFromProps,
  mode,
  debouncedQ,
  fetchFirst,
  fetchMore,
  push,
}) {
  const [items, setItems] = useState(() => initialItems || []);
  const [loading, setLoading] = useState(() => !hasInitial);
  const [nextOffset, setNextOffset] = useState(() => initialNextOffset ?? null);

  // IMPORTANT : ref (ne retriggere PAS le useEffect)
  const hasSkippedInitialOnceRef = useRef(false);

  useEffect(() => {
    let cancelled = false;

    const currentQ = (debouncedQ || "").trim();
    const initialQTrimmed = (initialQFromProps || "").trim();

    // 👉 Cas 1 : première navigation /catalog avec SSR qui matche
    if (
      hasInitial &&
      !hasSkippedInitialOnceRef.current &&
      initialModeFromProps === mode &&
      initialQTrimmed === currentQ
    ) {
      // On marque qu'on a consommé le SSR UNE fois (sans re-render)
      hasSkippedInitialOnceRef.current = true;
      // Pas de fetch, pas de skeleton → on garde les données SSR
      return () => { cancelled = true; };
    }

    // 👉 Cas 2 : navigation interne / changement q/tab
    (async () => {
      setLoading(true);
      try {
        const res = await fetchFirst({ mode, q: debouncedQ });
        if (cancelled) return;
        setItems(res.items || []);
        setNextOffset(res.nextOffset ?? null);
      } catch (e) {
        if (!cancelled) {
          setItems([]);
          setNextOffset(null);
          push?.(`Failed to load: ${e?.message || e}`, "error");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [
    mode,
    debouncedQ,
    hasInitial,
    initialModeFromProps,
    initialQFromProps,
    push,
    fetchFirst,
  ]);

  const loadMore = useCallback(async () => {
    if (nextOffset == null) return null;
    const res = await fetchMore({
      mode,
      q: debouncedQ,
      offset: nextOffset,
    });
    setItems((prev) => [...prev, ...(res.items || [])]);
    setNextOffset(res.nextOffset ?? null);
    return res;
  }, [mode, debouncedQ, nextOffset, fetchMore]);

  return { items, loading, nextOffset, loadMore };
}
