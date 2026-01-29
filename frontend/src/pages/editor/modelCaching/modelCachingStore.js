// src/pages/editor/modelCaching/modelCachingStore.js
// Hybrid storage management for Model Caching settings
// Uses API for authenticated users, falls back to localStorage for unauthenticated

import {
  apiEnableCaching,
  apiDisableCaching,
  apiGetCachingStatus,
  isAuthenticated,
} from "./modelCachingApi";

const CACHE_SETTINGS_KEY = (projectId) => `ws_${projectId}_modelCaching`;
const CACHE_DISMISSED_KEY = (projectId) => `ws_${projectId}_cachingDismissed`;
const GLOBAL_CACHE_PREFS_KEY = "functory_modelCaching_prefs";

/**
 * Safe localStorage helpers
 */
const lsGet = (key, defaultVal) => {
  try {
    const v = localStorage.getItem(key);
    return v ? JSON.parse(v) : defaultVal;
  } catch {
    return defaultVal;
  }
};

const lsSet = (key, val) => {
  try {
    localStorage.setItem(key, JSON.stringify(val));
  } catch { /* ignore localStorage errors */ }
};

const lsRemove = (key) => {
  try {
    localStorage.removeItem(key);
  } catch { /* ignore localStorage errors */ }
};

/**
 * Default caching settings for a project
 */
export const DEFAULT_CACHING_SETTINGS = {
  enabled: false,
  estimatedSizeGb: 0,
  detectedModels: [],
  lastDetectionAt: null,
  activatedAt: null,
  status: "inactive", // "inactive" | "pending" | "active" | "error"
  userConfirmedPricing: false,
  autoDetectEnabled: true,
};

/**
 * Get model caching settings for a project
 * Synchronous version - uses localStorage cache
 * @param {string} projectId - Project ID
 * @returns {object} Caching settings
 */
export function getCachingSettings(projectId) {
  if (!projectId) return { ...DEFAULT_CACHING_SETTINGS };

  const stored = lsGet(CACHE_SETTINGS_KEY(projectId), null);

  if (!stored) {
    return { ...DEFAULT_CACHING_SETTINGS };
  }

  // Merge with defaults to ensure all fields exist
  return {
    ...DEFAULT_CACHING_SETTINGS,
    ...stored,
  };
}

/**
 * Get model caching settings from API (async)
 * Falls back to localStorage if not authenticated
 * @param {string} projectId - Project ID
 * @returns {Promise<object>} Caching settings
 */
export async function getCachingSettingsAsync(projectId) {
  if (!projectId) return { ...DEFAULT_CACHING_SETTINGS };

  // Try API first if authenticated
  if (isAuthenticated()) {
    try {
      const response = await apiGetCachingStatus(projectId);

      // Convert API response to local format and cache it
      const settings = {
        enabled: response.enabled,
        estimatedSizeGb: response.estimated_size_gb || 0,
        detectedModels: response.detected_models || [],
        status: response.status || "inactive",
        statusMessage: response.status_message,
        pricing: response.pricing,
        lastUpdatedAt: new Date().toISOString(),
      };

      // Cache in localStorage for offline/sync access
      lsSet(CACHE_SETTINGS_KEY(projectId), settings);

      return {
        ...DEFAULT_CACHING_SETTINGS,
        ...settings,
      };
    } catch (err) {
      console.warn("[ModelCaching] API error, falling back to localStorage:", err.message);
    }
  }

  // Fallback to localStorage
  return getCachingSettings(projectId);
}

/**
 * Update model caching settings for a project (localStorage only)
 * @param {string} projectId - Project ID
 * @param {object} updates - Settings to update
 * @returns {object} Updated settings
 */
export function setCachingSettings(projectId, updates) {
  if (!projectId) return null;

  const current = getCachingSettings(projectId);
  const next = {
    ...current,
    ...updates,
    lastUpdatedAt: new Date().toISOString(),
  };

  lsSet(CACHE_SETTINGS_KEY(projectId), next);
  return next;
}

/**
 * Enable model caching for a project
 * Uses API if authenticated, otherwise localStorage only
 * @param {string} projectId - Project ID
 * @param {object} options - Enable options
 * @returns {Promise<object>} Updated settings or API response
 */
export async function enableCachingAsync(projectId, options = {}) {
  const {
    estimatedSizeGb = 0,
    detectedModels = [],
    userConfirmedPricing = true,
  } = options;

  // Try API first if authenticated
  if (isAuthenticated()) {
    try {
      const response = await apiEnableCaching(projectId, {
        detectedModels,
        estimatedSizeGb,
      });

      // Update localStorage cache with API response
      const settings = {
        enabled: true,
        estimatedSizeGb: response.settings?.estimated_size_gb || estimatedSizeGb,
        detectedModels: response.settings?.detected_models || detectedModels,
        status: response.settings?.status || "pending",
        statusMessage: response.settings?.status_message,
        activatedAt: response.settings?.enabled_at || new Date().toISOString(),
        userConfirmedPricing: true,
        apiResponse: response,
        lastUpdatedAt: new Date().toISOString(),
      };

      lsSet(CACHE_SETTINGS_KEY(projectId), settings);

      return {
        success: true,
        settings,
        pricing: response.pricing,
        message: response.message,
      };
    } catch (err) {
      console.error("[ModelCaching] API enable error:", err);
      throw err;
    }
  }

  // Fallback to localStorage only (unauthenticated)
  const settings = setCachingSettings(projectId, {
    enabled: true,
    estimatedSizeGb,
    detectedModels,
    userConfirmedPricing,
    activatedAt: new Date().toISOString(),
    status: "pending",
  });

  return {
    success: true,
    settings,
    message: "Settings saved locally. Log in to sync with backend.",
  };
}

/**
 * Enable caching - synchronous version for compatibility
 * @deprecated Use enableCachingAsync instead
 */
export function enableCaching(projectId, options = {}) {
  const {
    estimatedSizeGb = 0,
    detectedModels = [],
    userConfirmedPricing = true,
  } = options;

  // Synchronous localStorage update
  const settings = setCachingSettings(projectId, {
    enabled: true,
    estimatedSizeGb,
    detectedModels,
    userConfirmedPricing,
    activatedAt: new Date().toISOString(),
    status: "pending",
  });

  // Fire and forget API call if authenticated
  if (isAuthenticated()) {
    apiEnableCaching(projectId, { detectedModels, estimatedSizeGb })
      .then((response) => {
        // Update localStorage with API response
        setCachingSettings(projectId, {
          status: response.settings?.status || "pending",
          statusMessage: response.settings?.status_message,
        });
      })
      .catch((err) => {
        console.error("[ModelCaching] Background API enable error:", err);
      });
  }

  return settings;
}

/**
 * Disable model caching for a project
 * Uses API if authenticated
 * @param {string} projectId - Project ID
 * @returns {Promise<object>} Updated settings
 */
export async function disableCachingAsync(projectId) {
  // Try API first if authenticated
  if (isAuthenticated()) {
    try {
      const response = await apiDisableCaching(projectId);

      // Update localStorage cache
      const settings = {
        enabled: false,
        status: "inactive",
        statusMessage: response.settings?.status_message,
        activatedAt: null,
        disabledAt: new Date().toISOString(),
        lastUpdatedAt: new Date().toISOString(),
      };

      setCachingSettings(projectId, settings);

      return {
        success: true,
        settings: getCachingSettings(projectId),
        message: response.message,
      };
    } catch (err) {
      console.error("[ModelCaching] API disable error:", err);
      throw err;
    }
  }

  // Fallback to localStorage only
  const settings = setCachingSettings(projectId, {
    enabled: false,
    status: "inactive",
    activatedAt: null,
  });

  return {
    success: true,
    settings,
    message: "Settings saved locally.",
  };
}

/**
 * Disable caching - synchronous version for compatibility
 * @deprecated Use disableCachingAsync instead
 */
export function disableCaching(projectId) {
  // Synchronous localStorage update
  const settings = setCachingSettings(projectId, {
    enabled: false,
    status: "inactive",
    activatedAt: null,
  });

  // Fire and forget API call if authenticated
  if (isAuthenticated()) {
    apiDisableCaching(projectId)
      .catch((err) => {
        console.error("[ModelCaching] Background API disable error:", err);
      });
  }

  return settings;
}

/**
 * Check if the caching suggestion has been dismissed for a project
 * @param {string} projectId - Project ID
 * @returns {boolean}
 */
export function isSuggestionDismissed(projectId) {
  if (!projectId) return false;

  const dismissed = lsGet(CACHE_DISMISSED_KEY(projectId), null);

  if (!dismissed) return false;

  // Allow re-showing after 7 days
  const dismissedAt = new Date(dismissed.dismissedAt);
  const now = new Date();
  const daysSinceDismissed = (now - dismissedAt) / (1000 * 60 * 60 * 24);

  return daysSinceDismissed < 7;
}

/**
 * Dismiss the caching suggestion for a project
 * @param {string} projectId - Project ID
 */
export function dismissSuggestion(projectId) {
  if (!projectId) return;

  lsSet(CACHE_DISMISSED_KEY(projectId), {
    dismissedAt: new Date().toISOString(),
  });
}

/**
 * Clear dismissal to show suggestion again
 * @param {string} projectId - Project ID
 */
export function clearDismissal(projectId) {
  if (!projectId) return;
  lsRemove(CACHE_DISMISSED_KEY(projectId));
}

/**
 * Update detection results in settings
 * @param {string} projectId - Project ID
 * @param {object} detection - Detection result from detectModelUsage
 */
export function updateDetectionResults(projectId, detection) {
  if (!projectId || !detection) return;

  setCachingSettings(projectId, {
    estimatedSizeGb: detection.estimatedSizeGb || 0,
    detectedModels: detection.modelHints || [],
    detectedCategories: detection.categories || [],
    lastDetectionAt: new Date().toISOString(),
    detectionConfidence: detection.confidence || 0,
  });
}

/**
 * Get global caching preferences (across all projects)
 * @returns {object} Global preferences
 */
export function getGlobalCachingPrefs() {
  return lsGet(GLOBAL_CACHE_PREFS_KEY, {
    neverShowSuggestion: false,
    preferredSizeUnit: "GB",
    showPricingInUSD: true,
  });
}

/**
 * Set global caching preferences
 * @param {object} prefs - Preferences to update
 */
export function setGlobalCachingPrefs(prefs) {
  const current = getGlobalCachingPrefs();
  lsSet(GLOBAL_CACHE_PREFS_KEY, { ...current, ...prefs });
}

/**
 * Clean up caching data when a project is deleted
 * @param {string} projectId - Project ID
 */
export function cleanupProjectCaching(projectId) {
  if (!projectId) return;
  lsRemove(CACHE_SETTINGS_KEY(projectId));
  lsRemove(CACHE_DISMISSED_KEY(projectId));
}

/**
 * Get a summary of caching status for display
 * @param {string} projectId - Project ID
 * @returns {object} Status summary
 */
export function getCachingStatusSummary(projectId) {
  const settings = getCachingSettings(projectId);

  const statusLabels = {
    inactive: "Not enabled",
    pending: "Activating...",
    active: "Active",
    error: "Error - check settings",
  };

  return {
    isEnabled: settings.enabled,
    status: settings.status,
    statusLabel: statusLabels[settings.status] || "Unknown",
    estimatedSizeGb: settings.estimatedSizeGb,
    activatedAt: settings.activatedAt,
    lastDetectionAt: settings.lastDetectionAt,
  };
}

/**
 * Sync local settings with backend
 * Call this on login or when settings page loads
 * @param {string} projectId - Project ID
 */
export async function syncWithBackend(projectId) {
  if (!projectId || !isAuthenticated()) return;

  try {
    await getCachingSettingsAsync(projectId);
  } catch (err) {
    console.warn("[ModelCaching] Sync failed:", err.message);
  }
}

export default {
  getCachingSettings,
  getCachingSettingsAsync,
  setCachingSettings,
  enableCaching,
  enableCachingAsync,
  disableCaching,
  disableCachingAsync,
  isSuggestionDismissed,
  dismissSuggestion,
  clearDismissal,
  updateDetectionResults,
  getGlobalCachingPrefs,
  setGlobalCachingPrefs,
  cleanupProjectCaching,
  getCachingStatusSummary,
  syncWithBackend,
  DEFAULT_CACHING_SETTINGS,
};
