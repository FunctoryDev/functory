// src/components/GitHubImportModal.jsx
import React, { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { apiFetch } from "../App";

const STEPS = {
  INPUT: "input",
  ANALYZING: "analyzing",
  SELECT_FUNCTION: "select_function",
  GENERATING: "generating",
  COMPLETE: "complete",
  ERROR: "error",
};

const SpinnerIcon = ({ className = "w-5 h-5" }) => (
  <motion.svg
    className={className}
    viewBox="0 0 24 24"
    fill="none"
    animate={{ rotate: 360 }}
    transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
  >
    <circle
      cx="12"
      cy="12"
      r="10"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      className="opacity-25"
    />
    <path
      d="M12 2a10 10 0 0 1 10 10"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      className="opacity-75"
    />
  </motion.svg>
);

const GitHubIcon = ({ className = "w-5 h-5" }) => (
  <svg className={className} fill="currentColor" viewBox="0 0 24 24">
    <path
      fillRule="evenodd"
      d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"
      clipRule="evenodd"
    />
  </svg>
);

const CheckIcon = ({ className = "w-5 h-5" }) => (
  <svg className={className} fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
  </svg>
);

const CloseIcon = ({ className = "w-5 h-5" }) => (
  <svg className={className} fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
  </svg>
);

const FunctionCard = ({ fn, selected, onClick, compact = false }) => (
  <motion.button
    type="button"
    onClick={onClick}
    whileHover={{ scale: 1.01 }}
    whileTap={{ scale: 0.99 }}
    className={`w-full ${compact ? "p-3" : "p-4"} text-left rounded-xl border-2 transition-all duration-200 ${
      selected
        ? "border-slate-900 bg-slate-900 text-white"
        : "border-slate-200 bg-white hover:border-slate-300"
    }`}
  >
    <div className="flex items-start justify-between gap-2">
      <div className="flex-1 min-w-0">
        <p
          className={`${compact ? "text-xs" : "text-sm"} font-semibold ${
            selected ? "text-white" : "text-slate-900"
          }`}
        >
          {fn.name}
        </p>
        <p
          className={`text-xs mt-1 ${compact ? "line-clamp-1" : "line-clamp-2"} ${
            selected ? "text-slate-300" : "text-slate-500"
          }`}
        >
          {fn.description}
        </p>
        {!compact && fn.parameters?.length > 0 && (
          <div className="flex flex-wrap gap-1 mt-2">
            {fn.parameters.map((p, i) => (
              <span
                key={i}
                className={`text-[10px] px-1.5 py-0.5 rounded-full ${
                  selected ? "bg-white/20 text-white" : "bg-slate-100 text-slate-600"
                }`}
              >
                {p.name}: {p.type}
              </span>
            ))}
          </div>
        )}
      </div>
      <span
        className={`text-[10px] px-2 py-1 rounded-full font-medium flex-shrink-0 ${
          fn.complexity === "simple"
            ? selected
              ? "bg-green-500/20 text-green-200"
              : "bg-green-100 text-green-700"
            : fn.complexity === "medium"
            ? selected
              ? "bg-yellow-500/20 text-yellow-200"
              : "bg-yellow-100 text-yellow-700"
            : selected
            ? "bg-red-500/20 text-red-200"
            : "bg-red-100 text-red-700"
        }`}
      >
        {fn.complexity}
      </span>
    </div>
  </motion.button>
);

export default function GitHubImportModal({ isOpen, onClose, onImportComplete, jwt }) {
  const [step, setStep] = useState(STEPS.INPUT);
  const [repoUrl, setRepoUrl] = useState("");
  const [urlError, setUrlError] = useState("");
  const [repoInfo, setRepoInfo] = useState(null);
  const [functions, setFunctions] = useState([]);
  const [selectedFunction, setSelectedFunction] = useState(null);
  const [generationStatus, setGenerationStatus] = useState("");
  const [generatedResult, setGeneratedResult] = useState(null);
  const [error, setError] = useState("");
  const [analysisLogs, setAnalysisLogs] = useState([]);
  const [quota, setQuota] = useState(null); // { used, limit, remaining, resets_at }
  const [quotaLoading, setQuotaLoading] = useState(false);
  const inputRef = useRef(null);
  const logsEndRef = useRef(null);

  // Load quota when modal opens
  useEffect(() => {
    if (isOpen && jwt) {
      setQuotaLoading(true);
      fetch(`${import.meta.env.VITE_API_URL || ""}/github/quota`, {
        headers: { Authorization: `Bearer ${jwt}` },
      })
        .then((res) => res.json())
        .then((data) => {
          setQuota(data);
          setQuotaLoading(false);
        })
        .catch(() => {
          setQuota(null);
          setQuotaLoading(false);
        });
    }
  }, [isOpen, jwt]);

  useEffect(() => {
    if (isOpen && step === STEPS.INPUT) {
      setTimeout(() => inputRef.current?.focus(), 300);
    }
  }, [isOpen, step]);

  const isQuotaExhausted = quota && quota.remaining <= 0;

  // Auto-scroll logs
  useEffect(() => {
    if (logsEndRef.current) {
      logsEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [analysisLogs]);

  const validateGitHubUrl = (url) => {
    const trimmed = url.trim();
    if (!trimmed) {
      setUrlError("");
      return false;
    }
    const githubPattern = /^(https?:\/\/)?(www\.)?github\.com\/[\w-]+\/[\w.-]+\/?$/i;
    const sshPattern = /^git@github\.com:[\w-]+\/[\w.-]+\.git$/i;
    if (!githubPattern.test(trimmed) && !sshPattern.test(trimmed)) {
      setUrlError("Please enter a valid GitHub repository URL");
      return false;
    }
    setUrlError("");
    return true;
  };

  const handleUrlChange = (e) => {
    const val = e.target.value;
    setRepoUrl(val);
    validateGitHubUrl(val);
  };

  const handleAnalyze = async () => {
    if (!validateGitHubUrl(repoUrl)) return;

    setStep(STEPS.ANALYZING);
    setError("");
    setAnalysisLogs([]);

    try {
      // Use streaming endpoint for real-time logs
      const headers = {
        "Content-Type": "application/json",
      };
      if (jwt) {
        headers["Authorization"] = `Bearer ${jwt}`;
      }

      const response = await fetch(`${import.meta.env.VITE_API_URL || ""}/github/analyze-stream`, {
        method: "POST",
        headers,
        body: JSON.stringify({ repo_url: repoUrl.trim() }),
      });

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split("\n").filter((line) => line.trim());

        for (const line of lines) {
          try {
            const data = JSON.parse(line);

            if (data.type === "error") {
              throw new Error(data.message);
            } else if (data.type === "status") {
              setAnalysisLogs((prev) => [...prev, { type: "status", message: data.message }]);
            } else if (data.type === "log") {
              setAnalysisLogs((prev) => [...prev, { type: "log", message: data.message }]);
            } else if (data.type === "complete" && data.result) {
              setRepoInfo({
                name: data.result.repo_name,
                description: data.result.repo_description,
                readme_summary: data.result.readme_summary,
              });
              setFunctions(data.result.functions || []);
              setStep(STEPS.SELECT_FUNCTION);
            }
          } catch (parseErr) {
            if (parseErr.message && !parseErr.message.includes("JSON")) {
              throw parseErr;
            }
          }
        }
      }
    } catch (err) {
      setError(err.message || "Failed to analyze repository");
      setStep(STEPS.ERROR);
    }
  };

  const handleGenerate = async () => {
    if (!selectedFunction) return;

    setStep(STEPS.GENERATING);
    setGenerationStatus("Cloning repository...");
    setError("");

    try {
      // Use streaming endpoint for progress updates
      const headers = {
        "Content-Type": "application/json",
      };
      if (jwt) {
        headers["Authorization"] = `Bearer ${jwt}`;
      }
      const response = await fetch(`${import.meta.env.VITE_API_URL || ""}/github/generate-stream`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          repo_url: repoUrl.trim(),
          function_id: selectedFunction.id,
          function_name: selectedFunction.name,
          function_description: selectedFunction.description,
          parameters: selectedFunction.parameters,
        }),
      });

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split("\n").filter((line) => line.trim());

        for (const line of lines) {
          try {
            const data = JSON.parse(line);
            if (data.status === "error") {
              throw new Error(data.message);
            }
            setGenerationStatus(data.message || "Processing...");
            if (data.status === "complete" && data.result) {
              setGeneratedResult(data.result);
              setStep(STEPS.COMPLETE);
            }
          } catch (parseErr) {
            // Ignore parse errors for incomplete chunks
          }
        }
      }
    } catch (err) {
      setError(err.message || "Failed to generate function");
      setStep(STEPS.ERROR);
    }
  };

  const handleComplete = () => {
    if (generatedResult && onImportComplete) {
      onImportComplete(generatedResult);
    }
    handleClose();
  };

  const handleClose = () => {
    setStep(STEPS.INPUT);
    setRepoUrl("");
    setUrlError("");
    setRepoInfo(null);
    setFunctions([]);
    setSelectedFunction(null);
    setGenerationStatus("");
    setGeneratedResult(null);
    setError("");
    setAnalysisLogs([]);
    setQuota(null);
    onClose();
  };

  const handleRetry = () => {
    setStep(STEPS.INPUT);
    setError("");
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="absolute inset-0 bg-black/50 backdrop-blur-sm"
        onClick={handleClose}
      />

      {/* Modal */}
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.95, y: 20 }}
        transition={{ type: "spring", damping: 25, stiffness: 300 }}
        className={`relative w-full mx-4 bg-white rounded-2xl shadow-2xl border border-slate-200/60 overflow-hidden transition-all duration-300 ${
          step === STEPS.SELECT_FUNCTION ? "max-w-2xl" : "max-w-lg"
        }`}
      >
        {/* Close button */}
        <button
          onClick={handleClose}
          className="absolute top-4 right-4 p-1.5 rounded-lg hover:bg-slate-100 transition-colors z-10"
        >
          <CloseIcon className="w-5 h-5 text-slate-400" />
        </button>

        {/* Header */}
        <div className="px-6 py-5 border-b border-slate-100 bg-gradient-to-r from-slate-50 to-white">
          <div className="flex items-center gap-4">
            <motion.div
              initial={{ rotate: -180, scale: 0 }}
              animate={{ rotate: 0, scale: 1 }}
              transition={{ type: "spring", damping: 15, stiffness: 200, delay: 0.1 }}
              className="p-2.5 bg-slate-900 rounded-xl text-white shadow-lg shadow-slate-900/25"
            >
              <GitHubIcon className="w-5 h-5" />
            </motion.div>
            <div>
              <h3 className="text-lg font-bold text-slate-900">Import from GitHub</h3>
              <p className="text-xs text-slate-500">
                {step === STEPS.INPUT && "Enter a repository URL to analyze"}
                {step === STEPS.ANALYZING && "Functory is analyzing the repository..."}
                {step === STEPS.SELECT_FUNCTION && "Select a function to create"}
                {step === STEPS.GENERATING && "Functory is generating the function..."}
                {step === STEPS.COMPLETE && "Function ready!"}
                {step === STEPS.ERROR && "Something went wrong"}
              </p>
            </div>
          </div>
        </div>

        {/* Body */}
        <div className="px-6 py-6">
          <AnimatePresence mode="wait">
            {/* Step: Input URL */}
            {step === STEPS.INPUT && (
              <motion.div
                key="input"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                className="space-y-4"
              >
                {/* Quota exhausted banner */}
                {isQuotaExhausted && (
                  <motion.div
                    initial={{ opacity: 0, y: -10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="p-3 bg-slate-100 border border-slate-200 rounded-xl"
                  >
                    <p className="text-xs text-slate-600">
                      Automatic GitHub import is limited until tomorrow.
                    </p>
                  </motion.div>
                )}

                <div className={isQuotaExhausted ? "opacity-50 pointer-events-none" : ""}>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                    GitHub Repository URL
                  </label>
                  <input
                    ref={inputRef}
                    type="text"
                    disabled={isQuotaExhausted}
                    className={`w-full bg-slate-50 border-2 rounded-xl px-4 py-3 text-sm font-medium text-slate-900 placeholder:text-slate-400 focus:outline-none focus:bg-white transition-all duration-200 ${
                      urlError
                        ? "border-red-400 focus:border-red-500"
                        : "border-slate-200 focus:border-slate-900"
                    } ${isQuotaExhausted ? "cursor-not-allowed" : ""}`}
                    value={repoUrl}
                    onChange={handleUrlChange}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !urlError && repoUrl.trim() && !isQuotaExhausted) handleAnalyze();
                    }}
                    placeholder="https://github.com/owner/repo"
                  />
                  {urlError && (
                    <p className="mt-2 text-xs font-medium text-red-500">{urlError}</p>
                  )}
                </div>

                {!isQuotaExhausted && (
                  <p className="text-xs text-slate-500">
                    Functory will analyze the repository and suggest functions that can be created.
                  </p>
                )}
              </motion.div>
            )}

            {/* Step: Analyzing */}
            {step === STEPS.ANALYZING && (
              <motion.div
                key="analyzing"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                className="space-y-4"
              >
                <div className="flex items-center gap-3">
                  <SpinnerIcon className="w-6 h-6 text-slate-900" />
                  <div>
                    <p className="text-sm font-semibold text-slate-900">Analyzing repository...</p>
                    <p className="text-xs text-slate-500">
                      Exploring the codebase to find potential functions
                    </p>
                  </div>
                </div>

                {/* Logs display */}
                <div className="bg-slate-900 rounded-xl p-3 max-h-48 overflow-y-auto font-mono text-xs">
                  {analysisLogs.length === 0 ? (
                    <div className="text-slate-500 animate-pulse">Initializing...</div>
                  ) : (
                    analysisLogs.map((log, idx) => (
                      <motion.div
                        key={idx}
                        initial={{ opacity: 0, x: -10 }}
                        animate={{ opacity: 1, x: 0 }}
                        className={`py-0.5 ${
                          log.type === "status"
                            ? "text-blue-400"
                            : "text-slate-400"
                        }`}
                      >
                        <span className="text-slate-600 mr-2">{">"}</span>
                        {log.message}
                      </motion.div>
                    ))
                  )}
                  <div ref={logsEndRef} />
                </div>
              </motion.div>
            )}

            {/* Step: Select Function */}
            {step === STEPS.SELECT_FUNCTION && (
              <motion.div
                key="select"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                className="space-y-4"
              >
                {repoInfo && (
                  <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                    <p className="text-sm font-semibold text-slate-900">{repoInfo.name}</p>
                    <p className="text-xs text-slate-500 mt-1">{repoInfo.description}</p>
                  </div>
                )}

                <div className="max-h-[400px] overflow-y-auto space-y-4 pr-1">
                  {/* Complete Functions */}
                  {functions.filter((f) => f.category === "complete").length > 0 && (
                    <div>
                      <div className="flex items-center gap-2 mb-3">
                        <div className="p-1 bg-purple-100 rounded">
                          <svg className="w-3.5 h-3.5 text-purple-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
                          </svg>
                        </div>
                        <label className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                          Complete Workflows
                        </label>
                        <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-purple-100 text-purple-700">
                          Full pipeline
                        </span>
                      </div>
                      <div className="space-y-2">
                        {functions
                          .filter((f) => f.category === "complete")
                          .map((fn) => (
                            <FunctionCard
                              key={fn.id}
                              fn={fn}
                              selected={selectedFunction?.id === fn.id}
                              onClick={() => setSelectedFunction(fn)}
                            />
                          ))}
                      </div>
                    </div>
                  )}

                  {/* Partial Functions */}
                  {functions.filter((f) => f.category !== "complete").length > 0 && (
                    <div>
                      <div className="flex items-center gap-2 mb-3">
                        <div className="p-1 bg-blue-100 rounded">
                          <svg className="w-3.5 h-3.5 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5zM4 13a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1v-6zM16 13a1 1 0 011-1h2a1 1 0 011 1v6a1 1 0 01-1 1h-2a1 1 0 01-1-1v-6z" />
                          </svg>
                        </div>
                        <label className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                          Individual Operations
                        </label>
                        <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-blue-100 text-blue-700">
                          Focused tasks
                        </span>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {functions
                          .filter((f) => f.category !== "complete")
                          .map((fn) => (
                            <FunctionCard
                              key={fn.id}
                              fn={fn}
                              selected={selectedFunction?.id === fn.id}
                              onClick={() => setSelectedFunction(fn)}
                              compact
                            />
                          ))}
                      </div>
                    </div>
                  )}
                </div>
              </motion.div>
            )}

            {/* Step: Generating */}
            {step === STEPS.GENERATING && (
              <motion.div
                key="generating"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                className="flex flex-col items-center justify-center py-12 space-y-4"
              >
                <SpinnerIcon className="w-12 h-12 text-slate-900" />
                <div className="text-center">
                  <p className="text-sm font-semibold text-slate-900">Generating function...</p>
                  <p className="text-xs text-slate-500 mt-1">{generationStatus}</p>
                </div>

                {selectedFunction && (
                  <div className="mt-4 p-3 bg-slate-50 rounded-xl border border-slate-200 w-full">
                    <p className="text-xs text-slate-400 uppercase tracking-wider mb-1">
                      Creating
                    </p>
                    <p className="text-sm font-semibold text-slate-900">{selectedFunction.name}</p>
                  </div>
                )}
              </motion.div>
            )}

            {/* Step: Complete */}
            {step === STEPS.COMPLETE && (
              <motion.div
                key="complete"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                className="space-y-4"
              >
                <div className="flex flex-col items-center justify-center py-6">
                  <motion.div
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    transition={{ type: "spring", damping: 15, stiffness: 200 }}
                    className="p-3 bg-green-100 rounded-full text-green-600 mb-4"
                  >
                    <CheckIcon className="w-8 h-8" />
                  </motion.div>
                  <p className="text-lg font-bold text-slate-900">Function Ready!</p>
                  <p className="text-sm text-slate-500 mt-1">
                    Your function has been generated successfully
                  </p>
                </div>

                {generatedResult && (
                  <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 space-y-3">
                    <div>
                      <p className="text-xs text-slate-400 uppercase tracking-wider">Project Name</p>
                      <p className="text-sm font-semibold text-slate-900">
                        {generatedResult.project_name}
                      </p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-400 uppercase tracking-wider">Python</p>
                      <p className="text-sm font-medium text-slate-700">
                        {generatedResult.python_version}
                      </p>
                    </div>
                    {generatedResult.requirements?.length > 0 && (
                      <div>
                        <p className="text-xs text-slate-400 uppercase tracking-wider">
                          Dependencies
                        </p>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {generatedResult.requirements.map((r, i) => (
                            <span
                              key={i}
                              className="text-xs px-2 py-0.5 rounded-full bg-slate-200 text-slate-700"
                            >
                              {r.name}=={r.version}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </motion.div>
            )}

            {/* Step: Error */}
            {step === STEPS.ERROR && (
              <motion.div
                key="error"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                className="flex flex-col items-center justify-center py-12 space-y-4"
              >
                <div className="p-3 bg-red-100 rounded-full text-red-600">
                  <CloseIcon className="w-8 h-8" />
                </div>
                <div className="text-center">
                  <p className="text-sm font-semibold text-slate-900">Something went wrong</p>
                  <p className="text-xs text-red-500 mt-2 max-w-xs">{error}</p>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-slate-100 bg-slate-50/80 flex items-center justify-between">
          {step === STEPS.INPUT && (
            <>
              <button
                onClick={handleClose}
                className="px-4 py-2 text-sm font-medium text-slate-500 hover:text-slate-700 transition-colors"
              >
                Cancel
              </button>
              <motion.button
                whileHover={repoUrl.trim() && !urlError && !isQuotaExhausted ? { scale: 1.02 } : {}}
                whileTap={repoUrl.trim() && !urlError && !isQuotaExhausted ? { scale: 0.98 } : {}}
                onClick={handleAnalyze}
                disabled={!repoUrl.trim() || !!urlError || isQuotaExhausted}
                className={`px-6 py-2.5 text-sm font-semibold rounded-xl transition-all duration-200 ${
                  repoUrl.trim() && !urlError && !isQuotaExhausted
                    ? "text-white bg-slate-900 hover:bg-slate-800 shadow-lg shadow-slate-900/25"
                    : "text-slate-400 bg-slate-200 cursor-not-allowed"
                }`}
              >
                Analyze Repository
              </motion.button>
            </>
          )}

          {step === STEPS.ANALYZING && (
            <button
              onClick={handleClose}
              className="ml-auto px-4 py-2 text-sm font-medium text-slate-500 hover:text-slate-700 transition-colors"
            >
              Cancel
            </button>
          )}

          {step === STEPS.SELECT_FUNCTION && (
            <>
              <button
                onClick={() => setStep(STEPS.INPUT)}
                className="px-4 py-2 text-sm font-medium text-slate-500 hover:text-slate-700 transition-colors"
              >
                Back
              </button>
              <motion.button
                whileHover={selectedFunction ? { scale: 1.02 } : {}}
                whileTap={selectedFunction ? { scale: 0.98 } : {}}
                onClick={handleGenerate}
                disabled={!selectedFunction}
                className={`px-6 py-2.5 text-sm font-semibold rounded-xl transition-all duration-200 ${
                  selectedFunction
                    ? "text-white bg-slate-900 hover:bg-slate-800 shadow-lg shadow-slate-900/25"
                    : "text-slate-400 bg-slate-200 cursor-not-allowed"
                }`}
              >
                Generate Function
              </motion.button>
            </>
          )}

          {step === STEPS.GENERATING && (
            <button
              onClick={handleClose}
              className="ml-auto px-4 py-2 text-sm font-medium text-slate-500 hover:text-slate-700 transition-colors"
            >
              Cancel
            </button>
          )}

          {step === STEPS.COMPLETE && (
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={handleComplete}
              className="ml-auto px-6 py-2.5 text-sm font-semibold rounded-xl text-white bg-slate-900 hover:bg-slate-800 shadow-lg shadow-slate-900/25 transition-all duration-200"
            >
              Open in Editor
            </motion.button>
          )}

          {step === STEPS.ERROR && (
            <>
              <button
                onClick={handleClose}
                className="px-4 py-2 text-sm font-medium text-slate-500 hover:text-slate-700 transition-colors"
              >
                Close
              </button>
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={handleRetry}
                className="px-6 py-2.5 text-sm font-semibold rounded-xl text-white bg-slate-900 hover:bg-slate-800 shadow-lg shadow-slate-900/25 transition-all duration-200"
              >
                Try Again
              </motion.button>
            </>
          )}
        </div>
      </motion.div>
    </div>
  );
}
