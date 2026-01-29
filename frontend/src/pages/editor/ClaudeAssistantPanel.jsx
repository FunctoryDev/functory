// ClaudeAssistantPanel.jsx — Admin-only Claude CLI integration panel
import React, { useState, useRef, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Bot, Send, Loader2, History, RotateCcw, ChevronDown, ChevronRight,
  FileText, FilePlus, FileX, FilePen, X, Check, AlertCircle, Sparkles,
  Clock, Undo2
} from "lucide-react";
import { useAuth, apiFetch, useToast } from "@/App";
import { backendURL } from "@/lib/config";

// ====== Main Panel Component ======
export default function ClaudeAssistantPanel({
  projectId,
  onFilesUpdated,   // Callback when files are updated by Claude
  className = "",
}) {
  const { jwt, apiKey } = useAuth();
  const { push } = useToast();

  const [prompt, setPrompt] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [logs, setLogs] = useState([]);
  const [changes, setChanges] = useState(null);
  const [currentSnapshotId, setCurrentSnapshotId] = useState(null);
  const [showHistory, setShowHistory] = useState(false);
  const [snapshots, setSnapshots] = useState([]);
  const [loadingSnapshots, setLoadingSnapshots] = useState(false);

  const logsEndRef = useRef(null);
  const abortRef = useRef(null);

  // Auto-scroll logs
  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  // Load snapshots history
  const loadSnapshots = useCallback(async () => {
    if (!projectId || !jwt) return;
    setLoadingSnapshots(true);
    try {
      const data = await apiFetch(`/editor/projects/${projectId}/claude-assist/snapshots`, { jwt });
      setSnapshots(data || []);
    } catch (err) {
      console.error("Failed to load snapshots:", err);
    } finally {
      setLoadingSnapshots(false);
    }
  }, [projectId, jwt]);

  useEffect(() => {
    if (showHistory) {
      loadSnapshots();
    }
  }, [showHistory, loadSnapshots]);

  // Submit prompt to Claude
  const handleSubmit = async () => {
    if (!prompt.trim() || isRunning || !projectId) return;

    setIsRunning(true);
    setLogs([]);
    setChanges(null);
    setCurrentSnapshotId(null);

    try {
      const controller = new AbortController();
      abortRef.current = controller;

      const response = await fetch(backendURL(`/editor/projects/${projectId}/claude-assist`), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${jwt}`,
          ...(apiKey && { "X-API-Key": apiKey }),
        },
        body: JSON.stringify({ prompt: prompt.trim() }),
        signal: controller.signal,
        credentials: "include",
      });

      if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        throw new Error(err.detail || `HTTP ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const json = JSON.parse(line.slice(6));
            handleSSEEvent(json);
          } catch {}
        }
      }

      // Process remaining buffer
      if (buffer.startsWith("data: ")) {
        try {
          const json = JSON.parse(buffer.slice(6));
          handleSSEEvent(json);
        } catch {}
      }

    } catch (err) {
      if (err.name !== "AbortError") {
        setLogs(prev => [...prev, { type: "error", message: err.message }]);
      }
    } finally {
      setIsRunning(false);
      abortRef.current = null;
    }
  };

  // Handle SSE events
  const handleSSEEvent = (event) => {
    const { type, data } = event;

    switch (type) {
      case "start":
        setCurrentSnapshotId(data.snapshot_id);
        setLogs(prev => [...prev, { type: "info", message: data.message }]);
        break;
      case "log":
        setLogs(prev => [...prev, { type: "log", message: data.message }]);
        break;
      case "assistant":
        setLogs(prev => [...prev, { type: "assistant", message: data.text }]);
        break;
      case "tool":
        setLogs(prev => [...prev, {
          type: "tool",
          tool: data.tool,
          input: data.input
        }]);
        break;
      case "stderr":
        setLogs(prev => [...prev, { type: "warning", message: data.message }]);
        break;
      case "changes":
        setChanges(data.changes);
        break;
      case "complete":
        setLogs(prev => [...prev, {
          type: data.success ? "success" : "error",
          message: data.message
        }]);
        break;
      case "done":
        if (onFilesUpdated) onFilesUpdated();
        loadSnapshots();
        break;
      case "error":
        setLogs(prev => [...prev, { type: "error", message: data.message }]);
        break;
      default:
        console.log("Unknown SSE event:", type, data);
    }
  };

  // Cancel running request
  const handleCancel = () => {
    if (abortRef.current) {
      abortRef.current.abort();
      setIsRunning(false);
      setLogs(prev => [...prev, { type: "warning", message: "Cancelled by user" }]);
    }
  };

  // Rollback to a snapshot
  const handleRollback = async (snapshotId) => {
    if (!confirm("Restore project to this snapshot? Current changes will be lost.")) return;

    try {
      await apiFetch(`/editor/projects/${projectId}/claude-assist/rollback`, {
        method: "POST",
        jwt,
        json: { snapshot_id: snapshotId },
      });
      push("Project rolled back successfully!", "success");
      if (onFilesUpdated) onFilesUpdated();
      loadSnapshots();
    } catch (err) {
      push(`Rollback failed: ${err.message}`, "error");
    }
  };

  return (
    <div className={`flex flex-col h-full ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between p-3 border-b border-slate-200/60 bg-gradient-to-r from-violet-50 to-purple-50">
        <div className="flex items-center gap-2">
          <div className="p-1.5 bg-gradient-to-br from-violet-500 to-purple-600 rounded-lg shadow-sm">
            <Bot className="w-4 h-4 text-white" />
          </div>
          <span className="font-semibold text-slate-700">Claude Assistant</span>
          <span className="text-[10px] px-1.5 py-0.5 bg-violet-100 text-violet-600 rounded-full font-medium">
            Admin
          </span>
        </div>
        <button
          type="button"
          onClick={() => setShowHistory(!showHistory)}
          className={`p-1.5 rounded-lg transition-colors ${
            showHistory
              ? "bg-violet-100 text-violet-600"
              : "text-slate-400 hover:text-slate-600 hover:bg-slate-100"
          }`}
          title="Snapshot History"
        >
          <History className="w-4 h-4" />
        </button>
      </div>

      {/* Content Area */}
      <div className="flex-1 overflow-hidden flex flex-col">
        <AnimatePresence mode="wait">
          {showHistory ? (
            <SnapshotHistory
              key="history"
              snapshots={snapshots}
              loading={loadingSnapshots}
              onRollback={handleRollback}
              onClose={() => setShowHistory(false)}
            />
          ) : (
            <motion.div
              key="main"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex-1 flex flex-col overflow-hidden"
            >
              {/* Logs Area */}
              <div className="flex-1 overflow-y-auto p-3 space-y-2 bg-slate-50/50">
                {logs.length === 0 && !isRunning && (
                  <div className="flex flex-col items-center justify-center h-full text-slate-400">
                    <Sparkles className="w-8 h-8 mb-2 opacity-50" />
                    <p className="text-sm">Ask Claude to modify your project</p>
                    <p className="text-xs mt-1">e.g., "Add error handling" or "Create tests"</p>
                  </div>
                )}

                {logs.map((log, i) => (
                  <LogEntry key={i} log={log} />
                ))}

                {isRunning && (
                  <div className="flex items-center gap-2 text-violet-600 text-sm">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Claude is working...</span>
                  </div>
                )}

                <div ref={logsEndRef} />
              </div>

              {/* Changes Summary */}
              {changes && changes.length > 0 && (
                <ChangesSummary changes={changes} />
              )}

              {/* Input Area */}
              <div className="p-3 border-t border-slate-200/60 bg-white">
                <div className="flex gap-2">
                  <textarea
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    placeholder="Describe what you want Claude to do..."
                    className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-xl resize-none focus:outline-none focus:ring-2 focus:ring-violet-500/30 focus:border-violet-400 transition-all"
                    rows={2}
                    disabled={isRunning}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                        e.preventDefault();
                        handleSubmit();
                      }
                    }}
                  />
                  {isRunning ? (
                    <button
                      type="button"
                      onClick={handleCancel}
                      className="self-end px-4 py-2 bg-red-500 hover:bg-red-600 text-white rounded-xl font-medium text-sm transition-colors flex items-center gap-2"
                    >
                      <X className="w-4 h-4" />
                      Stop
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={handleSubmit}
                      disabled={!prompt.trim()}
                      className="self-end px-4 py-2 bg-gradient-to-r from-violet-500 to-purple-600 hover:from-violet-600 hover:to-purple-700 disabled:from-slate-300 disabled:to-slate-400 text-white rounded-xl font-medium text-sm transition-all flex items-center gap-2 shadow-sm disabled:shadow-none"
                    >
                      <Send className="w-4 h-4" />
                      Run
                    </button>
                  )}
                </div>
                <p className="text-[10px] text-slate-400 mt-1.5">
                  Press <kbd className="px-1 py-0.5 bg-slate-100 rounded text-[9px]">Cmd+Enter</kbd> to send
                </p>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

// ====== Log Entry Component ======
function LogEntry({ log }) {
  const { type, message, tool, input } = log;

  const styles = {
    info: "bg-blue-50 border-blue-200 text-blue-700",
    log: "bg-slate-50 border-slate-200 text-slate-600",
    assistant: "bg-violet-50 border-violet-200 text-violet-700",
    tool: "bg-amber-50 border-amber-200 text-amber-700",
    warning: "bg-orange-50 border-orange-200 text-orange-700",
    error: "bg-red-50 border-red-200 text-red-700",
    success: "bg-emerald-50 border-emerald-200 text-emerald-700",
  };

  const icons = {
    info: <AlertCircle className="w-3.5 h-3.5" />,
    log: <FileText className="w-3.5 h-3.5" />,
    assistant: <Bot className="w-3.5 h-3.5" />,
    tool: <Sparkles className="w-3.5 h-3.5" />,
    warning: <AlertCircle className="w-3.5 h-3.5" />,
    error: <X className="w-3.5 h-3.5" />,
    success: <Check className="w-3.5 h-3.5" />,
  };

  if (type === "tool") {
    return (
      <motion.div
        initial={{ opacity: 0, y: 5 }}
        animate={{ opacity: 1, y: 0 }}
        className={`p-2 rounded-lg border text-xs ${styles.tool}`}
      >
        <div className="flex items-center gap-1.5 font-medium">
          {icons.tool}
          <span>Tool: {tool}</span>
        </div>
        {input && (
          <pre className="mt-1 text-[10px] opacity-75 overflow-x-auto">
            {JSON.stringify(input, null, 2).slice(0, 200)}
            {JSON.stringify(input).length > 200 && "..."}
          </pre>
        )}
      </motion.div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 5 }}
      animate={{ opacity: 1, y: 0 }}
      className={`p-2 rounded-lg border text-xs ${styles[type] || styles.log}`}
    >
      <div className="flex items-start gap-1.5">
        <span className="mt-0.5 shrink-0">{icons[type] || icons.log}</span>
        <span className="whitespace-pre-wrap break-words">{message}</span>
      </div>
    </motion.div>
  );
}

// ====== Changes Summary Component ======
function ChangesSummary({ changes }) {
  const [expanded, setExpanded] = useState(true);

  const icons = {
    created: <FilePlus className="w-3.5 h-3.5 text-emerald-500" />,
    modified: <FilePen className="w-3.5 h-3.5 text-amber-500" />,
    deleted: <FileX className="w-3.5 h-3.5 text-red-500" />,
  };

  const created = changes.filter(c => c.action === "created").length;
  const modified = changes.filter(c => c.action === "modified").length;
  const deleted = changes.filter(c => c.action === "deleted").length;

  return (
    <div className="border-t border-slate-200/60 bg-white">
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        className="w-full px-3 py-2 flex items-center justify-between text-sm font-medium text-slate-700 hover:bg-slate-50 transition-colors"
      >
        <div className="flex items-center gap-2">
          {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          <span>Changes Summary</span>
        </div>
        <div className="flex items-center gap-2 text-xs">
          {created > 0 && (
            <span className="px-1.5 py-0.5 bg-emerald-100 text-emerald-700 rounded">
              +{created}
            </span>
          )}
          {modified > 0 && (
            <span className="px-1.5 py-0.5 bg-amber-100 text-amber-700 rounded">
              ~{modified}
            </span>
          )}
          {deleted > 0 && (
            <span className="px-1.5 py-0.5 bg-red-100 text-red-700 rounded">
              -{deleted}
            </span>
          )}
        </div>
      </button>

      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <div className="px-3 pb-3 space-y-1 max-h-32 overflow-y-auto">
              {changes.map((change, i) => (
                <div key={i} className="flex items-center gap-2 text-xs text-slate-600">
                  {icons[change.action]}
                  <span className="font-mono truncate flex-1">{change.path}</span>
                  {change.lines_added > 0 && (
                    <span className="text-emerald-600">+{change.lines_added}</span>
                  )}
                  {change.lines_removed > 0 && (
                    <span className="text-red-600">-{change.lines_removed}</span>
                  )}
                </div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ====== Snapshot History Component ======
function SnapshotHistory({ snapshots, loading, onRollback, onClose }) {
  const formatDate = (date) => {
    if (!date) return "—";
    return new Date(date).toLocaleString("en-US", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  const statusColors = {
    completed: "bg-emerald-100 text-emerald-700",
    failed: "bg-red-100 text-red-700",
    running: "bg-blue-100 text-blue-700",
    rolled_back: "bg-slate-100 text-slate-600",
    pending: "bg-amber-100 text-amber-700",
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="flex-1 flex flex-col overflow-hidden"
    >
      <div className="p-3 border-b border-slate-200/60 flex items-center justify-between bg-slate-50">
        <div className="flex items-center gap-2 text-sm font-medium text-slate-700">
          <History className="w-4 h-4" />
          Snapshot History
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1 text-slate-400 hover:text-slate-600 rounded transition-colors"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-3">
        {loading ? (
          <div className="flex items-center justify-center h-20 text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin" />
          </div>
        ) : snapshots.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-20 text-slate-400 text-sm">
            <Clock className="w-6 h-6 mb-1 opacity-50" />
            <p>No snapshots yet</p>
          </div>
        ) : (
          <div className="space-y-2">
            {snapshots.map((snap) => (
              <div
                key={snap.id}
                className="p-3 bg-white rounded-xl border border-slate-200 hover:border-slate-300 transition-colors"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex-1 min-w-0">
                    <p className="text-xs text-slate-500 mb-1">
                      {formatDate(snap.created_at)}
                    </p>
                    <p className="text-sm text-slate-700 line-clamp-2">
                      {snap.prompt}
                    </p>
                  </div>
                  <span className={`text-[10px] px-1.5 py-0.5 rounded font-medium shrink-0 ${statusColors[snap.status] || statusColors.pending}`}>
                    {snap.status}
                  </span>
                </div>

                {snap.changes_summary && snap.changes_summary.length > 0 && (
                  <div className="mt-2 flex items-center gap-2 text-xs text-slate-500">
                    <span>{snap.changes_summary.length} file(s) changed</span>
                  </div>
                )}

                {snap.status === "completed" && (
                  <button
                    type="button"
                    onClick={() => onRollback(snap.id)}
                    className="mt-2 w-full px-3 py-1.5 text-xs font-medium text-violet-600 bg-violet-50 hover:bg-violet-100 rounded-lg transition-colors flex items-center justify-center gap-1.5"
                  >
                    <Undo2 className="w-3.5 h-3.5" />
                    Rollback to before this change
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </motion.div>
  );
}
