// src/components/GlobalFeedbackWidget.jsx
import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useToast, apiFetch, useAuth } from "@/app-ctx";
import { trackEvent } from "@/lib/analytics";
import { 
  MessageSquarePlus, X, Camera, Trash2, Send, 
  Loader2, CheckCircle2, AlertCircle, FileText 
} from "lucide-react";

/* -------------------- Utils -------------------- */
function cls(...xs) { return xs.filter(Boolean).join(" "); }
function stringify(val) {
  try { return typeof val === "string" ? val : JSON.stringify(val); }
  catch { return String(val); }
}
function nowIso() { return new Date().toISOString(); }
function approxBase64Bytes(dataUrl) {
  if (!dataUrl) return 0;
  const i = dataUrl.indexOf(",");
  const b64 = i >= 0 ? dataUrl.slice(i + 1) : dataUrl;
  return Math.floor((b64.length * 3) / 4);
}
function kb(n) { return Math.round((n || 0) / 1024); }

/* -------------------- UI Atoms (Sky Blue Theme) -------------------- */
function Label({ children }) {
    return <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wide mb-1.5">{children}</label>;
}

function TextInput({
  label,
  value,
  onChange,
  placeholder,
  type = "text",
  disabled = false,
  required = false,
  className,
  inputClassName,
  autoFocus = false,
}) {
  return (
    <div className={cls("grid", className)}>
      {label && <Label>{label}</Label>}
      <input
        type={type}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        disabled={disabled}
        required={required}
        autoFocus={autoFocus}
        className={cls(
          "w-full rounded-xl border border-slate-200 bg-slate-50",
          "px-3.5 py-2.5 text-sm text-slate-900 outline-none transition-all duration-200",
          "placeholder:text-slate-400 disabled:opacity-60 disabled:cursor-not-allowed",
          // Focus ring en Sky Blue
          "focus:bg-white focus:border-sky-500 focus:ring-4 focus:ring-sky-500/10",
          inputClassName
        )}
      />
    </div>
  );
}

function Textarea({
  label,
  value,
  onChange,
  rows = 5,
  placeholder,
  disabled = false,
  required = false,
  className,
  textareaClassName,
}) {
  return (
    <div className={cls("grid", className)}>
      {label && <Label>{label}</Label>}
      <textarea
        value={value}
        onChange={onChange}
        rows={rows}
        placeholder={placeholder}
        disabled={disabled}
        required={required}
        className={cls(
          "w-full rounded-xl border border-slate-200 bg-slate-50",
          "px-3.5 py-2.5 text-sm text-slate-900 outline-none transition-all duration-200",
          "placeholder:text-slate-400 disabled:opacity-60 disabled:cursor-not-allowed",
          // Focus ring en Sky Blue
          "focus:bg-white focus:border-sky-500 focus:ring-4 focus:ring-sky-500/10",
          textareaClassName
        )}
      />
    </div>
  );
}

function Button({ children, onClick, disabled, variant = "primary", className, type="button" }) {
    const base = "inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium transition-all duration-200 disabled:opacity-70 disabled:cursor-not-allowed active:scale-[0.98]";
    
    const variants = {
        // Sky Blue Button
        primary: "bg-sky-500 text-white hover:bg-sky-600 shadow-md shadow-sky-500/20 hover:shadow-lg hover:shadow-sky-500/30",
        secondary: "bg-white border border-slate-200 text-slate-700 hover:border-slate-300 hover:bg-slate-50 shadow-sm",
        ghost: "bg-transparent text-slate-500 hover:text-slate-900 hover:bg-slate-100",
        danger: "bg-red-50 text-red-600 hover:bg-red-100 border border-red-100"
    };

    return (
        <button 
            type={type}
            onClick={onClick} 
            disabled={disabled} 
            className={cls(base, variants[variant], className)}
        >
            {children}
        </button>
    );
}

/* -------------------- Local Modal -------------------- */
function Modal({ title, children, onClose, closeOnBackdrop = true, closeOnEsc = true }) {
  const [mounted, setMounted] = useState(false);
  const panelRef = useRef(null);

  useEffect(() => { setMounted(true); }, []);
  useEffect(() => {
    const onKey = (e) => { if (e.key === "Escape" && closeOnEsc) onClose?.(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose, closeOnEsc]);

  useEffect(() => {
    const prev = document.documentElement.style.overflow;
    document.documentElement.style.overflow = "hidden";
    return () => { document.documentElement.style.overflow = prev || ""; };
  }, []);

  const handleBackdrop = (e) => {
    if (!panelRef.current) return;
    if (closeOnBackdrop && !panelRef.current.contains(e.target)) onClose?.();
  };

  const node = (
    <div
      aria-modal="true"
      role="dialog"
      className="fixed inset-0 z-[100] flex items-end sm:items-center justify-center p-4 sm:p-6"
      onMouseDown={handleBackdrop}
    >
      <div className="absolute inset-0 bg-slate-900/10 backdrop-blur-[2px] transition-opacity" />
      
      <div
        ref={panelRef}
        className="relative z-[101] w-full sm:max-w-xl mx-auto rounded-2xl bg-white border border-slate-100 shadow-2xl flex flex-col max-h-[90vh] overflow-hidden animate-in fade-in zoom-in-95 duration-200"
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100 bg-white">
          <h2 className="text-lg font-bold tracking-tight text-slate-900">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-50 hover:text-slate-600 transition-colors"
            aria-label="Close"
          >
            <X size={20} />
          </button>
        </div>
        <div className="p-5 overflow-y-auto custom-scrollbar">
            {children}
        </div>
      </div>
    </div>
  );

  if (!mounted) return null;
  return createPortal(node, document.body);
}

/* -------------------- Recent logs capture -------------------- */
function useRecentLogs(max = 150) {
  const bufRef = useRef([]);
  const hookedRef = useRef(false);

  useEffect(() => {
    if (hookedRef.current) return;
    hookedRef.current = true;

    const push = (kind, ...args) => {
      const line = `[${kind}] ${nowIso()} ${args.map(stringify).join(" ")}`;
      bufRef.current.push(line);
      if (bufRef.current.length > max) bufRef.current.splice(0, bufRef.current.length - max);
      window.__FEEDBACK_LOGS__ = bufRef.current;
    };

    const orig = { error: console.error, warn: console.warn, info: console.info };
    console.error = (...args) => { push("console.error", ...args); orig.error(...args); };
    console.warn  = (...args) => { push("console.warn",  ...args); orig.warn(...args);  };
    console.info  = (...args) => { push("console.info",  ...args); orig.info(...args);  };

    const onErr = (ev) => push("window.error", ev.message, ev.filename, ev.lineno, ev.colno);
    const onRej = (ev) => push("promise.rejection", ev.reason);
    window.addEventListener("error", onErr);
    window.addEventListener("unhandledrejection", onRej);

    return () => {
      window.removeEventListener("error", onErr);
      window.removeEventListener("unhandledrejection", onRej);
    };
  }, [max]);

  const get = () => bufRef.current.slice();
  return { get };
}

function inferFeatureFromPath(pathname) {
  const p = (pathname || "").toLowerCase();
  if (/\/runs?/.test(p)) return "runs";
  if (/\/editor/.test(p)) return "editor";
  if (/\/profiles?/.test(p)) return "profile";
  if (/\/catalog|\/functions?/.test(p)) return "catalog";
  if (/\/waitlist/.test(p)) return "waitlist";
  return "";
}

function trimLogs(lines, maxLines = 2000, maxChars = 180_000) {
  const arr = Array.isArray(lines) ? lines : String(lines || "").split("\n");
  let tail = arr.slice(-maxLines).join("\n");
  if (tail.length > maxChars) tail = tail.slice(tail.length - maxChars);
  return tail;
}

/* -------------------- Main component -------------------- */
export default function GlobalFeedbackWidget() {
  const { jwt } = useAuth() || {};
  const { push: toastPush } = useToast();

  const [open, setOpen] = useState(false);
  const [feature, setFeature] = useState(inferFeatureFromPath(window.location.pathname));
  const [message, setMessage] = useState("");
  const [includeLogs] = useState(true);
  const [shotDataUrl, setShotDataUrl] = useState(null);
  const [sending, setSending] = useState(false);
  const [captureBusy, setCaptureBusy] = useState(false);
  const [showThanks, setShowThanks] = useState(false);

  const logs = useRecentLogs(150);
  const charCount = message.length;
  const canSend = message.trim().length > 0 && !sending;

  async function captureScreenshot() {
    setCaptureBusy(true);
    try {
      const { default: html2canvas } = await import("html2canvas");
      const root = document.getElementById("global-feedback-widget-root");
      const prev = root?.style?.display;
      if (root) root.style.display = "none";
      
      await new Promise((r) => setTimeout(r, 80));
      const canvas = await html2canvas(document.body, {
        windowWidth: document.documentElement.clientWidth,
        windowHeight: document.documentElement.clientHeight,
        scale: 1,
        useCORS: true,
        backgroundColor: null,
      });

      let quality = 0.8;
      let dataUrl = canvas.toDataURL("image/jpeg", quality);
      for (let i = 0; i < 3 && approxBase64Bytes(dataUrl) > 3_000_000; i++) {
        quality -= 0.1;
        dataUrl = canvas.toDataURL("image/jpeg", Math.max(0.5, quality));
      }

      setShotDataUrl(dataUrl);
      toastPush("Screenshot captured", "success");
      if (root) root.style.display = prev || "";
    } catch (e) {
      console.error("[feedback] capture error", e);
      toastPush("Unable to capture screen", "error");
    } finally {
      setCaptureBusy(false);
    }
  }

  function isDuplicateLocal(msg) {
    try {
      const key = "fb_last_hash";
      const sig = `${msg}::${window.location.pathname}::${feature}::${shotDataUrl ? shotDataUrl.length : 0}`;
      const h = btoa(unescape(encodeURIComponent(sig))).slice(0, 120);
      const raw = localStorage.getItem(key);
      if (raw) {
        const { hash, at } = JSON.parse(raw);
        const age = Date.now() - (at || 0);
        if (age < 3 * 60 * 1000 && hash === h) return true;
      }
      localStorage.setItem(key, JSON.stringify({ hash: h, at: Date.now() }));
      return false;
    } catch {
      return false;
    }
  }

  async function submit() {
    if (!canSend) return;
    if (isDuplicateLocal(message)) {
      toastPush("Feedback already sent recently.", "info");
      return;
    }

    setSending(true);
    try {
      const logsText = includeLogs ? trimLogs(logs.get()) : null;
      const payload = {
        page: window.location.pathname,
        feature: feature || null,
        message: message.trim(),
        logs: logsText,
        screenshot_base64: shotDataUrl ? shotDataUrl : null,
      };
      
      await apiFetch("/feedback/", {
        method: "POST",
        json: payload,
        jwt,
        headers: jwt ? { Authorization: `Bearer ${jwt}` } : undefined,
      });

      trackEvent("feedback_submit", {
        has_screenshot: !!shotDataUrl,
        has_feature: !!feature,
        page: window.location.pathname,
      });
      toastPush("Feedback sent!", "success");
      setMessage("");
      setShotDataUrl(null);
      setOpen(false);
      setShowThanks(true);
    } catch (e) {
      console.error("[feedback] submit failed", e);
      const detail =
        e?.data?.detail || e?.response?.data?.detail || e?.message || "Submission failed.";
      trackEvent("feedback_error", { error: detail });
      toastPush(detail, "error");
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      {/* FLOATING ACTION BUTTON (Compact & Unfolding)
        - w-10 au repos (rond)
        - w-32 au hover (pillule)
        - Sky Blue
      */}
      <div id="global-feedback-widget-root" className="fixed right-6 bottom-6 z-40 print:hidden">
        <button
          title="Send feedback"
          onClick={() => setOpen(true)}
          className={cls(
            "group flex items-center shadow-lg shadow-sky-900/10",
            "bg-sky-500 text-white hover:bg-sky-600 active:scale-95",
            // Dimensions & Animation
            "h-10 w-10 hover:w-32 rounded-full overflow-hidden transition-all duration-300 ease-out",
            "border border-sky-400/50"
          )}
          type="button"
        >
          {/* Container Icon + Text */}
          <div className="flex items-center w-full">
            {/* Icon - Toujours centré dans le premier bloc de 40px */}
            <div className="w-10 h-10 flex items-center justify-center flex-shrink-0">
                <MessageSquarePlus size={18} className="stroke-[2.5px]" />
            </div>
            {/* Texte - Apparaît au hover */}
            <span className="font-semibold text-sm whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity duration-300 delay-75 pl-1">
              Feedback
            </span>
          </div>
        </button>
      </div>

      {/* Main Form Modal */}
      {open && (
        <Modal title="Share your feedback" onClose={() => setOpen(false)}>
          <div className="flex flex-col gap-6">
            
            {/* Header Context */}
            <div className="rounded-lg bg-slate-50 border border-slate-100 p-3 flex items-center gap-3">
                <div className="p-2 bg-white rounded-md border border-slate-100 shadow-sm text-slate-500">
                    <AlertCircle size={16} />
                </div>
                <div className="text-xs text-slate-500">
                    <span className="block font-medium text-slate-900 mb-0.5">Context</span>
                    Page: <code className="font-mono text-sky-600">{window.location.pathname}</code>
                </div>
            </div>

            {/* Inputs */}
            <div className="grid gap-5">
                <TextInput
                    label="Feature / Area"
                    value={feature}
                    onChange={(e) => setFeature(e.target.value)}
                    placeholder="e.g. Editor, Profile, Billing..."
                    autoFocus
                />
                
                <div>
                    <Textarea
                        label="Message"
                        value={message}
                        onChange={(e) => setMessage(e.target.value)}
                        rows={4}
                        placeholder="What happened? What did you expect?"
                    />
                    <div className="mt-2 flex justify-between items-center text-xs text-slate-400 px-1">
                        <span>Be specific for faster resolution.</span>
                        <span className={cls(charCount > 0 ? "text-sky-600 font-medium" : "")}>{charCount} chars</span>
                    </div>
                </div>
            </div>

            {/* Attachments Section */}
            <div className="pt-2">
                 <Label>Attachments</Label>
                 <div className="mt-2 flex flex-col gap-3">
                    
                    {/* Screenshot Area */}
                    {!shotDataUrl ? (
                        <button 
                            type="button"
                            onClick={captureScreenshot}
                            disabled={captureBusy}
                            className="group flex items-center justify-between w-full p-3 rounded-xl border border-dashed border-slate-300 bg-slate-50/50 hover:bg-slate-50 hover:border-sky-400 transition-all text-sm text-slate-600"
                        >
                            <span className="flex items-center gap-2.5">
                                {captureBusy ? <Loader2 size={16} className="animate-spin text-sky-600" /> : <Camera size={16} className="text-slate-400 group-hover:text-sky-600" />}
                                <span>{captureBusy ? "Capturing screen..." : "Attach a screenshot"}</span>
                            </span>
                            <span className="text-xs bg-white border border-slate-200 px-2 py-1 rounded text-slate-400 group-hover:text-sky-600 transition-colors">Capture</span>
                        </button>
                    ) : (
                        <div className="relative group rounded-xl overflow-hidden border border-slate-200 shadow-sm bg-slate-50">
                            <img 
                                src={shotDataUrl} 
                                alt="Preview" 
                                className="w-full h-32 object-cover object-top opacity-90 group-hover:opacity-100 transition-opacity" 
                            />
                            <div className="absolute inset-0 bg-black/0 group-hover:bg-black/5 transition-colors" />
                            <div className="absolute bottom-2 right-2 flex gap-2">
                                <span className="bg-black/60 backdrop-blur text-white text-[10px] px-2 py-1 rounded-md font-medium">
                                    {kb(approxBase64Bytes(shotDataUrl))} KB
                                </span>
                                <button 
                                    onClick={() => setShotDataUrl(null)}
                                    className="p-1.5 bg-white text-red-500 rounded-md shadow-sm hover:bg-red-50 transition-colors"
                                    title="Remove screenshot"
                                >
                                    <Trash2 size={14} />
                                </button>
                            </div>
                        </div>
                    )}

                    {/* Logs Details (Collapsed) */}
                    <details className="group/logs">
                        <summary className="list-none cursor-pointer flex items-center gap-2 text-xs text-slate-500 hover:text-sky-600 transition-colors select-none">
                            <FileText size={14} />
                            <span>Technical logs will be included automatically.</span>
                            <span className="underline decoration-dashed decoration-slate-300 group-hover/logs:decoration-sky-400">View preview</span>
                        </summary>
                        <div className="mt-2 bg-slate-900 text-slate-200 p-3 rounded-lg border border-slate-800 shadow-inner">
                            <pre className="text-[10px] font-mono leading-relaxed overflow-x-auto custom-scrollbar max-h-32 opacity-80">
                                {trimLogs(logs.get()).split("\n").slice(-20).join("\n") || "No logs captured yet."}
                            </pre>
                        </div>
                    </details>
                 </div>
            </div>

            {/* Actions Footer */}
            <div className="pt-4 border-t border-slate-100 flex items-center justify-end gap-3">
                <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
                <Button 
                    variant="primary" 
                    onClick={submit} 
                    disabled={!canSend || sending}
                >
                    {sending ? (
                        <>
                            <Loader2 size={16} className="animate-spin" />
                            <span>Sending...</span>
                        </>
                    ) : (
                        <>
                            <span>Send Feedback</span>
                            <Send size={16} className={cls("ml-1", canSend ? "opacity-100" : "opacity-50")} />
                        </>
                    )}
                </Button>
            </div>

          </div>
        </Modal>
      )}

      {/* Thank-you Popup */}
      {showThanks && (
        <Modal title="Sent!" onClose={() => setShowThanks(false)} closeOnBackdrop={true}>
          <div className="text-center py-6 px-4">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-sky-50 mb-6">
                <CheckCircle2 size={32} className="text-sky-600" />
            </div>
            <h3 className="text-lg font-bold text-slate-900 mb-2">Thanks for your help!</h3>
            <p className="text-slate-500 text-sm max-w-xs mx-auto mb-8 leading-relaxed">
              We've received your feedback. It helps us make Functory better for everyone.
            </p>
            <Button variant="secondary" onClick={() => setShowThanks(false)} className="w-full">
              Close
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}