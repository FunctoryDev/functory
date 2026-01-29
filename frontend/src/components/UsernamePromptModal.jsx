// src/components/UsernamePromptModal.jsx
import React from "react";
import { apiFetch } from "@/App";

/**
 * Username modal with live availability check.
 * - If value equals initial username -> treated as "no change": no request, no status, save disabled.
 * - When available -> no green border or "Available" label; keep neutral.
 * - Errors (taken/reserved/invalid/etc.) show red border + message.
 */
export default function UsernamePromptModal({
  open,
  initial,
  onClose,
  onSave,
  welcomeName,
}) {
  const normalize = (s = "") =>
    s.toLowerCase().replace(/[^a-z0-9_]/g, "").slice(0, 20);

  const [value, setValue] = React.useState(initial || "");
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState("");

  // availability state
  const [checking, setChecking] = React.useState(false);
  // null | "available" | "taken" | "too_short" | "reserved" | "invalid" | "error" | "self"
  const [avail, setAvail] = React.useState(null);
  const [suggestions, setSuggestions] = React.useState([]);

  const initialNorm = React.useMemo(() => normalize(initial || ""), [initial]);

  React.useEffect(() => {
    if (open) {
      setValue(initial || "");
      setError("");
      setSaving(false);
      setChecking(false);
      setAvail(null);
      setSuggestions([]);
    }
  }, [open, initial]);

  // Regex for local format validation
  const RX = /^[a-z0-9_]{3,20}$/;

  const vNorm = normalize(value || "");
  const isValid = RX.test(vNorm);

  // "No change" if equals current username
  const isSelf = vNorm.length > 0 && vNorm === initialNorm;

  // Save button enabled only if:
  // - valid format
  // - available (server says ok)
  // - NOT unchanged
  const canSave = isValid && avail === "available" && !isSelf && !saving;

  // ESC / Enter behavior
  React.useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === "Escape" && !saving) onClose?.();
      if (e.key === "Enter" && canSave) handleSave();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, saving, vNorm, avail, isSelf]);

  // Debounced availability check
  React.useEffect(() => {
    if (!open) return;

    setSuggestions([]);

    // Empty field -> reset state
    if (!vNorm) {
      setChecking(false);
      setAvail(null);
      return;
    }

    // If same as initial -> treat as "self/no change": skip network, neutral UI
    if (isSelf) {
      setChecking(false);
      setAvail("self");
      return;
    }

    // Invalid format -> show invalid locally, skip network
    if (!RX.test(vNorm)) {
      setChecking(false);
      setAvail("invalid");
      return;
    }

    let cancelled = false;
    const t = setTimeout(async () => {
      try {
        setChecking(true);
        const res = await apiFetch(
          `/usernames/availability?username=${encodeURIComponent(vNorm)}`
        );
        if (cancelled) return;
        if (res?.available) {
          setAvail("available");        // UI stays neutral (no green)
          setSuggestions([]);
        } else {
          const reason =
            res?.reason === "too_short" ||
            res?.reason === "reserved" ||
            res?.reason === "taken"
              ? res.reason
              : "taken";
          setAvail(reason);
          setSuggestions(Array.isArray(res?.suggestions) ? res.suggestions : []);
        }
      } catch (_) {
        if (!cancelled) setAvail("error");
      } finally {
        if (!cancelled) setChecking(false);
      }
    }, 350);

    return () => {
      cancelled = true;
      clearTimeout(t);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vNorm, open, isSelf]);

  const focusModern =
    "focus:outline-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-neutral-300 focus-visible:ring-offset-2 ring-offset-white";

  const isErrorAvail =
    !!vNorm &&
    (avail === "invalid" ||
      avail === "taken" ||
      avail === "reserved" ||
      avail === "too_short" ||
      avail === "error");

  // Border:
  // - error -> red
  // - available/self/neutral -> neutral (no green)
  const inputBorderClass = isErrorAvail ? "border-red-300" : "border-neutral-200";

  const handleSave = async () => {
    setSaving(true);
    setError("");
    try {
      await onSave(vNorm);
    } catch (e) {
      setError(e?.data?.detail || e?.message || "Failed");
    } finally {
      setSaving(false);
    }
  };

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[120] p-4 overflow-y-auto overscroll-contain selection:bg-black selection:text-white"
      role="dialog"
      aria-modal="true"
      aria-label="Choose your username"
      style={{ scrollbarGutter: "stable", WebkitTapHighlightColor: "transparent" }}
    >
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm z-0"
        onClick={saving ? undefined : onClose}
      />

      {/* Centering */}
      <div className="relative z-10 mx-auto flex min-h-[calc(100svh-2rem)] items-center justify-center">
        {/* Card */}
        <div className="w-full max-w-xl max-h-[calc(100svh-2rem)] overflow-y-auto rounded-2xl border border-transparent bg-white shadow-xl">
          {/* Header */}
          <div className="px-6 md:px-7 py-5 border-b border-neutral-200 relative">
            <h3 className="text-lg font-semibold tracking-tight">
              Welcome{welcomeName ? `, ${welcomeName}` : ""} 👋
            </h3>
            <p className="text-xs text-neutral-600 mt-1">
              Pick your <span className="font-medium">@username</span>. This will be your public handle.
              You can also think about it and set it <span className="font-medium">later</span> — no pressure ✨
            </p>

            {/* Close (X) */}
            <button
              onClick={onClose}
              aria-label="Close"
              className={`absolute right-2 top-2 rounded-full p-2 text-xl leading-none text-neutral-500
                         cursor-pointer transition-all duration-200 ease-out
                         hover:bg-neutral-100 hover:text-neutral-700 hover:shadow-sm hover:-translate-y-0.5
                         active:translate-y-0 active:scale-95 ${focusModern}`}
              disabled={saving}
              type="button"
            >
              ×
            </button>

            {/* API error on save */}
            {error && (
              <div
                className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
                role="alert"
                aria-live="assertive"
              >
                {String(error)}
              </div>
            )}
          </div>

          {/* Body */}
          <div className="px-6 md:px-7 py-6 space-y-5 text-sm">
            {/* Username field with @ prefix */}
            <label className="block">
              <span className="text-xs font-medium">Your @</span>
              <div className="mt-1 relative">
                <div className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-neutral-400 select-none">
                  @
                </div>
                <input
                  className={`
                    w-full text-base md:text-lg leading-6 md:leading-7 py-3 md:py-3.5 pl-8 pr-3
                    rounded-xl border ${inputBorderClass}
                    bg-white placeholder-neutral-400
                    transition-all duration-150 hover:border-neutral-300 focus:border-neutral-300 focus:ring-0
                    ${focusModern}
                  `}
                  value={value}
                  onChange={(e) => setValue(normalize(e.target.value))}
                  placeholder="e.g. johndoe, john_doe, johndoe01"
                  autoFocus
                  disabled={saving}
                  inputMode="latin"
                  autoComplete="off"
                  spellCheck={false}
                  aria-invalid={!!vNorm && isErrorAvail}
                  aria-describedby="username-hint username-status"
                />

                {/* Right-side inline status: only show when checking or error-ish.
                    For available/self -> keep UI neutral (no label). */}
                <div className="absolute right-3 top-1/2 -translate-y-1/2 text-[11px] text-neutral-500">
                  {checking ? (
                    <span className="inline-flex items-center gap-1">
                      <span className="inline-block w-1.5 h-1.5 rounded-full animate-pulse bg-neutral-400" />
                      Checking…
                    </span>
                  ) : isErrorAvail ? (
                    avail === "taken" ? (
                      <span className="inline-flex items-center gap-1 text-red-600">
                        <span className="inline-block w-1.5 h-1.5 rounded-full bg-red-500" />
                        Taken
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-red-600">
                        <span className="inline-block w-1.5 h-1.5 rounded-full bg-red-500" />
                        Not available
                      </span>
                    )
                  ) : null}
                </div>
              </div>

              <div id="username-hint" className="mt-2 text-[11px] text-neutral-600">
                Lowercase letters, digits, and underscores only (3–20 characters).
              </div>

              {/* Validation messages */}
              <div id="username-status" className="mt-1 text-[11px]">
                {!!vNorm && avail === "invalid" && (
                  <div className="text-red-600">
                    Invalid format — use only <code>a–z</code>, <code>0–9</code>, and <code>_</code> (3–20).
                  </div>
                )}
                {!!vNorm && avail === "reserved" && (
                  <div className="text-red-600">
                    This handle is reserved. Try something slightly different.
                  </div>
                )}
                {!!vNorm && avail === "too_short" && (
                  <div className="text-red-600">Too short — minimum is 3 characters.</div>
                )}
                {!!vNorm && avail === "error" && (
                  <div className="text-red-600">Couldn’t check availability. Please try again.</div>
                )}
                {!!vNorm && avail === "taken" && (
                  <div className="text-red-600">
                    Already taken. {suggestions?.length ? "Suggestions:" : ""}
                  </div>
                )}
                {/* For "available" or "self" -> keep neutral, no success message */}
              </div>

              {/* Suggestions (click to fill) */}
              {!!vNorm && avail === "taken" && suggestions?.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {suggestions.slice(0, 5).map((s) => (
                    <button
                      key={s}
                      type="button"
                      className="px-2 py-1 rounded-lg border border-neutral-200 bg-white text-[11px] text-neutral-800 hover:bg-neutral-50 transition"
                      onClick={() => setValue(normalize(s))}
                      disabled={saving}
                    >
                      @{s}
                    </button>
                  ))}
                </div>
              )}
            </label>

            {/* Gentle info */}
            <div className="rounded-xl border border-transparent bg-neutral-50 px-4 py-3 text-[11px] text-neutral-600">
              You can change this @ later from your account.
            </div>
          </div>

          {/* Footer */}
          <div className="px-6 md:px-7 py-4 border-t border-neutral-200 flex items-center justify-end gap-2">
            <button
              className={`cursor-pointer inline-flex items-center justify-center rounded-xl px-3.5 py-2.5 text-sm font-medium
                          bg-white text-neutral-800 border border-neutral-200 shadow-sm
                          transition-all duration-200 ease-out
                          hover:bg-neutral-50 hover:shadow-md hover:-translate-y-0.5
                          active:translate-y-0 active:scale-95 disabled:opacity-60 ${focusModern}`}
              onClick={onClose}
              disabled={saving}
              type="button"
            >
              Decide later
            </button>
            <button
              className={`cursor-pointer inline-flex items-center justify-center rounded-xl px-4 py-2.5 text-sm font-medium
                          bg-black text-white shadow-sm
                          transition-all duration-200 ease-out
                          hover:bg-black/90 hover:shadow-lg hover:-translate-y-0.5
                          active:translate-y-0 active:scale-[0.99]
                          disabled:opacity-60 disabled:hover:shadow-none disabled:hover:translate-y-0 ${focusModern}`}
              onClick={handleSave}
              disabled={!canSave}
              type="button"
            >
              {saving ? "Saving…" : "Use this @"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
