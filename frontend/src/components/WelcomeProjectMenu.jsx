// src/components/WelcomeProjectMenu.jsx
import React, { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";

const GitHubIcon = ({ className = "w-5 h-5" }) => (
  <svg className={className} fill="currentColor" viewBox="0 0 24 24">
    <path
      fillRule="evenodd"
      d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"
      clipRule="evenodd"
    />
  </svg>
);

export default function WelcomeProjectMenu({ onCreateProject, onOpenGitHubImport, isCreating = false }) {
  const [selectedKind, setSelectedKind] = useState("single");
  const [projectName, setProjectName] = useState("");
  const [nameError, setNameError] = useState("");
  const inputRef = useRef(null);

  useEffect(() => {
    setTimeout(() => inputRef.current?.focus(), 300);
  }, []);

  const handleNameChange = (e) => {
    const val = e.target.value;
    setProjectName(val);

    if (!val.trim()) {
      setNameError("");
    } else if (!/^[a-zA-Z0-9_-]+$/.test(val)) {
      setNameError("Only letters, numbers, - and _ allowed");
    } else if (val.length > 50) {
      setNameError("Name too long (max 50 chars)");
    } else {
      setNameError("");
    }
  };

  const handleCreate = () => {
    if (nameError || !projectName.trim()) return;
    onCreateProject({ name: projectName.trim(), kind: selectedKind });
  };

  return (
    <div className="min-h-[calc(100vh-8rem)] w-full bg-gradient-to-br from-slate-50 via-white to-slate-100 flex items-center justify-center py-8 px-4 relative overflow-hidden">
      {/* Subtle animated background */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <motion.div
          animate={{
            scale: [1, 1.2, 1],
            opacity: [0.03, 0.06, 0.03],
          }}
          transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
          className="absolute -top-1/2 -left-1/2 w-full h-full bg-gradient-radial from-slate-400 to-transparent rounded-full blur-3xl"
        />
        <motion.div
          animate={{
            scale: [1.2, 1, 1.2],
            opacity: [0.02, 0.05, 0.02],
          }}
          transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 2 }}
          className="absolute -bottom-1/2 -right-1/2 w-full h-full bg-gradient-radial from-slate-300 to-transparent rounded-full blur-3xl"
        />
      </div>

      {/* Main Card */}
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ type: "spring", damping: 25, stiffness: 300 }}
        className="relative w-full max-w-md mx-4 bg-white rounded-2xl shadow-2xl border border-slate-200/60 overflow-hidden"
      >
        {/* Header */}
        <div className="px-6 py-5 border-b border-slate-100 bg-gradient-to-r from-slate-50 to-white">
          <div className="flex items-center gap-4">
            <motion.div
              initial={{ rotate: -180, scale: 0 }}
              animate={{ rotate: 0, scale: 1 }}
              transition={{ type: "spring", damping: 15, stiffness: 200, delay: 0.1 }}
              className="p-2.5 bg-slate-900 rounded-xl text-white shadow-lg shadow-slate-900/25"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
              </svg>
            </motion.div>
            <div>
              <motion.h3
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.15 }}
                className="text-lg font-bold text-slate-900"
              >
                Create your first project
              </motion.h3>
              <motion.p
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.2 }}
                className="text-xs text-slate-500"
              >
                Start building something amazing
              </motion.p>
            </div>
          </div>
        </div>

        {/* Body */}
        <div className="px-6 py-6 space-y-6">
          {/* Project Name Input */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
          >
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Project Name
            </label>
            <div className="relative">
              <motion.input
                ref={inputRef}
                animate={nameError ? { x: [0, -6, 6, -4, 4, -2, 2, 0] } : {}}
                transition={{ duration: 0.4, ease: "easeInOut" }}
                className={`w-full bg-slate-50 border-2 rounded-xl px-4 py-3 text-sm font-medium text-slate-900 placeholder:text-slate-400 focus:outline-none focus:bg-white transition-all duration-200 ${
                  nameError
                    ? "border-red-400 focus:border-red-500 bg-red-50/50"
                    : "border-slate-200 focus:border-slate-900"
                }`}
                value={projectName}
                onChange={handleNameChange}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !nameError && projectName.trim()) handleCreate();
                }}
                placeholder="my-awesome-project"
              />
              <AnimatePresence mode="wait">
                {nameError && (
                  <motion.div
                    initial={{ opacity: 0, y: -8, scale: 0.95 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: -4, scale: 0.95 }}
                    transition={{ type: "spring", stiffness: 500, damping: 30 }}
                    className="absolute right-3 top-1/2 -translate-y-1/2"
                  >
                    <motion.div
                      animate={{ rotate: [0, -10, 10, -5, 5, 0] }}
                      transition={{ duration: 0.5, delay: 0.1 }}
                      className="p-1.5 bg-red-100 rounded-lg"
                    >
                      <svg className="w-4 h-4 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                      </svg>
                    </motion.div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
            <AnimatePresence mode="wait">
              {nameError && (
                <motion.p
                  initial={{ opacity: 0, height: 0, y: -4 }}
                  animate={{ opacity: 1, height: "auto", y: 0 }}
                  exit={{ opacity: 0, height: 0, y: -4 }}
                  transition={{ type: "spring", stiffness: 400, damping: 25 }}
                  className="mt-2 text-xs font-medium text-red-500 flex items-center gap-1.5 overflow-hidden"
                >
                  <motion.span
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    transition={{ type: "spring", stiffness: 500, damping: 20, delay: 0.1 }}
                    className="inline-flex items-center justify-center w-4 h-4 bg-red-100 rounded-full"
                  >
                    <span className="text-red-500 text-[10px] font-bold">!</span>
                  </motion.span>
                  {nameError}
                </motion.p>
              )}
            </AnimatePresence>
          </motion.div>

          {/* Project Type Selection */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.25 }}
          >
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
              Project Type
            </label>
            <div className="grid grid-cols-2 gap-4">
              {/* Single File Option */}
              <motion.button
                type="button"
                onClick={() => setSelectedKind("single")}
                whileHover={{ scale: 1.02, y: -2 }}
                whileTap={{ scale: 0.98 }}
                className={`group relative p-5 rounded-2xl border-2 transition-all duration-300 text-left overflow-hidden ${
                  selectedKind === "single"
                    ? "border-slate-900 bg-slate-900 text-white shadow-lg shadow-slate-900/25"
                    : "border-slate-200 hover:border-slate-300 hover:shadow-md bg-white"
                }`}
              >
                {/* Easiest badge */}
                <motion.div
                  initial={{ opacity: 0, scale: 0.8, y: -5 }}
                  animate={{ opacity: 1, scale: 1, y: 0 }}
                  transition={{ delay: 0.3, type: "spring", stiffness: 400 }}
                  className={`absolute top-3 left-3 px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wide ${
                    selectedKind === "single"
                      ? "bg-white/20 text-white"
                      : "bg-slate-900 text-white"
                  }`}
                >
                  Easiest
                </motion.div>
                <motion.div
                  animate={{ scale: selectedKind === "single" ? [1, 1.2, 1] : 1 }}
                  transition={{ duration: 0.3 }}
                  className="text-3xl mb-3 mt-6"
                >
                  📝
                </motion.div>
                <div className={`text-sm font-bold ${selectedKind === "single" ? "text-white" : "text-slate-900"}`}>
                  Single File
                </div>
                <div className={`text-xs mt-1 ${selectedKind === "single" ? "text-slate-300" : "text-slate-500"}`}>
                  Quick scripts & functions
                </div>
                {selectedKind === "single" && (
                  <motion.div
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    className="absolute top-3 right-3"
                  >
                    <svg className="w-5 h-5 text-white" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                    </svg>
                  </motion.div>
                )}
              </motion.button>

              {/* Multi File Option */}
              <motion.button
                type="button"
                onClick={() => setSelectedKind("multi")}
                whileHover={{ scale: 1.02, y: -2 }}
                whileTap={{ scale: 0.98 }}
                className={`group relative p-5 rounded-2xl border-2 transition-all duration-300 text-left overflow-hidden ${
                  selectedKind === "multi"
                    ? "border-slate-900 bg-slate-900 text-white shadow-lg shadow-slate-900/25"
                    : "border-slate-200 hover:border-slate-300 hover:shadow-md bg-white"
                }`}
              >
                <motion.div
                  animate={{ scale: selectedKind === "multi" ? [1, 1.2, 1] : 1 }}
                  transition={{ duration: 0.3 }}
                  className="text-3xl mb-3"
                >
                  📁
                </motion.div>
                <div className={`text-sm font-bold ${selectedKind === "multi" ? "text-white" : "text-slate-900"}`}>
                  Multi File
                </div>
                <div className={`text-xs mt-1 ${selectedKind === "multi" ? "text-slate-300" : "text-slate-500"}`}>
                  Complex projects
                </div>
                {selectedKind === "multi" && (
                  <motion.div
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    className="absolute top-3 right-3"
                  >
                    <svg className="w-5 h-5 text-white" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                    </svg>
                  </motion.div>
                )}
              </motion.button>
            </div>

            {/* GitHub Import Option - Full Width */}
            {onOpenGitHubImport && (
              <motion.button
                type="button"
                onClick={onOpenGitHubImport}
                whileHover={{ scale: 1.01, y: -2 }}
                whileTap={{ scale: 0.99 }}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.35 }}
                className="w-full mt-4 group relative p-4 rounded-2xl border-2 border-dashed border-slate-300 hover:border-slate-400 bg-white hover:bg-slate-50 transition-all duration-300 text-left overflow-hidden"
              >
                <div className="flex items-center gap-4">
                  <div className="p-2.5 bg-slate-900 rounded-xl text-white">
                    <GitHubIcon className="w-5 h-5" />
                  </div>
                  <div className="flex-1">
                    <div className="text-sm font-bold text-slate-900">Import from GitHub</div>
                    <div className="text-xs text-slate-500">
                      Analyze a repo and create a Functory function
                    </div>
                  </div>
                  <motion.div
                    initial={{ x: 0 }}
                    whileHover={{ x: 4 }}
                    className="text-slate-400"
                  >
                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                    </svg>
                  </motion.div>
                </div>
              </motion.button>
            )}
          </motion.div>
        </div>

        {/* Footer */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          className="px-6 py-4 border-t border-slate-100 bg-slate-50/80 flex items-center justify-end"
        >
          <motion.button
            whileHover={!nameError && projectName.trim() ? { scale: 1.03, y: -1 } : {}}
            whileTap={!nameError && projectName.trim() ? { scale: 0.97 } : {}}
            className={`group relative inline-flex items-center gap-2 px-6 py-2.5 text-sm font-semibold rounded-xl transition-all duration-300 overflow-hidden ${
              nameError || !projectName.trim()
                ? "text-slate-400 bg-slate-200 cursor-not-allowed"
                : "text-white bg-slate-900 shadow-lg shadow-slate-900/25 hover:shadow-xl hover:shadow-slate-900/30"
            }`}
            onClick={handleCreate}
            disabled={!!nameError || !projectName.trim() || isCreating}
            type="button"
          >
            {!nameError && projectName.trim() && (
              <span className="absolute inset-0 bg-gradient-to-r from-slate-800 via-slate-700 to-slate-800 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
            )}
            {isCreating ? (
              <>
                <motion.div
                  animate={{ rotate: 360 }}
                  transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                  className="relative w-4 h-4 border-2 border-white/30 border-t-white rounded-full"
                />
                <span className="relative">Creating...</span>
              </>
            ) : (
              <>
                <motion.svg
                  className="relative w-4 h-4"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  animate={!nameError && projectName.trim() ? {} : { opacity: 0.5 }}
                  whileHover={!nameError && projectName.trim() ? { rotate: 90 } : {}}
                  transition={{ duration: 0.2 }}
                >
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                </motion.svg>
                <span className="relative">Create Project</span>
              </>
            )}
          </motion.button>
        </motion.div>
      </motion.div>
    </div>
  );
}
