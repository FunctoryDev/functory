// src/pages/editor/modelCaching/useModelCaching.js
// React hook for managing model caching state and detection

import { useState, useEffect, useCallback, useMemo, useRef } from "react";
import {
  analyzeForCachingSuggestion,
  calculateCachingPrice,
} from "./detectModelUsage";
import {
  getCachingSettings,
  enableCaching,
  disableCaching,
  isSuggestionDismissed,
  dismissSuggestion,
  updateDetectionResults,
  getCachingStatusSummary,
} from "./modelCachingStore";
import { getProjectMeta } from "../projects/projectStore";

/**
 * Custom hook for model caching functionality in the editor
 *
 * @param {string} projectId - Current project ID
 * @param {object} options - Hook options
 * @param {object} options.saved - Saved files object { path: { content, lang, updatedAt } }
 * @param {boolean} options.enabled - Whether to enable detection (default true)
 * @param {number} options.debounceMs - Debounce delay for code analysis (default 1000ms)
 * @returns {object} Model caching state and handlers
 */
export function useModelCaching(projectId, options = {}) {
  const {
    saved = {},
    enabled = true,
    debounceMs = 1000,
  } = options;

  // State
  const [analysis, setAnalysis] = useState(null);
  const [settings, setSettings] = useState(null);
  const [showModal, setShowModal] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);

  // Refs for debouncing
  const analyzeTimeoutRef = useRef(null);
  const lastCodeHashRef = useRef("");

  // Load settings when project changes
  useEffect(() => {
    if (projectId) {
      setSettings(getCachingSettings(projectId));
    } else {
      setSettings(null);
    }
  }, [projectId]);

  // Combine all Python code for analysis
  const allPythonCode = useMemo(() => {
    if (!saved) return "";

    const codes = [];
    for (const [path, file] of Object.entries(saved)) {
      if (path.endsWith(".py") && file?.content) {
        codes.push(file.content);
      }
    }
    return codes.join("\n");
  }, [saved]);

  // Simple hash for change detection
  const codeHash = useMemo(() => {
    if (!allPythonCode) return "";
    // Simple hash to detect changes
    let hash = 0;
    for (let i = 0; i < allPythonCode.length; i++) {
      const char = allPythonCode.charCodeAt(i);
      hash = ((hash << 5) - hash) + char;
      hash = hash & hash;
    }
    return hash.toString();
  }, [allPythonCode]);

  // Analyze code for model patterns (debounced)
  useEffect(() => {
    console.log("[ModelCaching] useEffect triggered:", {
      enabled,
      projectId,
      codeLength: allPythonCode?.length || 0,
    });

    if (!enabled || !projectId || !allPythonCode) {
      console.log("[ModelCaching] Skipping analysis - conditions not met");
      setAnalysis(null);
      return;
    }

    // Skip if code hasn't changed
    if (codeHash === lastCodeHashRef.current) {
      return;
    }

    // Clear previous timeout
    if (analyzeTimeoutRef.current) {
      clearTimeout(analyzeTimeoutRef.current);
    }

    // Debounce analysis
    analyzeTimeoutRef.current = setTimeout(() => {
      setIsAnalyzing(true);

      try {
        const projectMeta = getProjectMeta(projectId);
        const result = analyzeForCachingSuggestion(allPythonCode, projectMeta);

        // Debug logging
        console.log("[ModelCaching] Analysis result:", {
          detected: result.detected,
          confidence: result.confidence,
          shouldSuggest: result.shouldSuggest,
          patterns: result.patterns?.length,
          categories: result.categories,
          estimatedSizeGb: result.estimatedSizeGb,
          codeLength: allPythonCode.length,
        });

        // Check if suggestion was dismissed
        const dismissed = isSuggestionDismissed(projectId);
        if (dismissed) {
          console.log("[ModelCaching] Suggestion was previously dismissed");
          result.shouldSuggest = false;
        }

        // Update detection in store if detected
        if (result.detected) {
          updateDetectionResults(projectId, result);
        }

        setAnalysis(result);
        lastCodeHashRef.current = codeHash;
      } catch (err) {
        console.error("[ModelCaching] Analysis error:", err);
        setAnalysis(null);
      } finally {
        setIsAnalyzing(false);
      }
    }, debounceMs);

    return () => {
      if (analyzeTimeoutRef.current) {
        clearTimeout(analyzeTimeoutRef.current);
      }
    };
  }, [enabled, projectId, allPythonCode, codeHash, debounceMs]);

  // Computed values
  const status = useMemo(() => {
    if (!projectId) return null;
    return getCachingStatusSummary(projectId);
  }, [settings, projectId]);

  const pricing = useMemo(() => {
    return calculateCachingPrice(analysis?.estimatedSizeGb || settings?.estimatedSizeGb || 0);
  }, [analysis?.estimatedSizeGb, settings?.estimatedSizeGb]);

  const shouldShowCallout = useMemo(() => {
    if (!analysis) return false;
    if (settings?.enabled) return false; // Don't show if already enabled
    return analysis.shouldSuggest;
  }, [analysis, settings?.enabled]);

  // Handlers
  const handleEnable = useCallback((enableOptions = {}) => {
    if (!projectId) return;

    const opts = {
      estimatedSizeGb: analysis?.estimatedSizeGb || enableOptions.estimatedSizeGb || 0,
      detectedModels: analysis?.modelHints || enableOptions.detectedModels || [],
      ...enableOptions,
    };

    enableCaching(projectId, opts);
    setSettings(getCachingSettings(projectId));
    setShowModal(false);
  }, [projectId, analysis]);

  const handleDisable = useCallback(() => {
    if (!projectId) return;

    disableCaching(projectId);
    setSettings(getCachingSettings(projectId));
  }, [projectId]);

  const handleDismiss = useCallback(() => {
    if (!projectId) return;

    dismissSuggestion(projectId);
    setAnalysis((prev) => prev ? { ...prev, shouldSuggest: false } : null);
  }, [projectId]);

  const handleOpenModal = useCallback(() => {
    setShowModal(true);
  }, []);

  const handleCloseModal = useCallback(() => {
    setShowModal(false);
  }, []);

  const refreshSettings = useCallback(() => {
    if (projectId) {
      setSettings(getCachingSettings(projectId));
    }
  }, [projectId]);

  // Re-analyze code manually
  const reanalyze = useCallback(() => {
    if (!projectId || !allPythonCode) return;

    setIsAnalyzing(true);
    lastCodeHashRef.current = ""; // Force re-analysis

    try {
      const projectMeta = getProjectMeta(projectId);
      const result = analyzeForCachingSuggestion(allPythonCode, projectMeta);

      const dismissed = isSuggestionDismissed(projectId);
      if (dismissed) {
        result.shouldSuggest = false;
      }

      if (result.detected) {
        updateDetectionResults(projectId, result);
      }

      setAnalysis(result);
      lastCodeHashRef.current = codeHash;
    } catch (err) {
      console.error("[ModelCaching] Re-analysis error:", err);
    } finally {
      setIsAnalyzing(false);
    }
  }, [projectId, allPythonCode, codeHash]);

  return {
    // State
    analysis,
    settings,
    status,
    pricing,
    isAnalyzing,
    showModal,

    // Computed
    shouldShowCallout,
    isEnabled: settings?.enabled || false,
    estimatedSizeGb: analysis?.estimatedSizeGb || settings?.estimatedSizeGb || 0,
    detectedModels: analysis?.modelHints || settings?.detectedModels || [],

    // Handlers
    handleEnable,
    handleDisable,
    handleDismiss,
    handleOpenModal,
    handleCloseModal,
    refreshSettings,
    reanalyze,
  };
}

export default useModelCaching;
