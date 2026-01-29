// src/pages/editor/modelCaching/index.js
// Model Caching feature exports

// Detection utilities
export {
  detectModelUsage,
  isModalBackend,
  calculateCachingPrice,
  analyzeForCachingSuggestion,
} from "./detectModelUsage";

// Store (state management)
export {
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
} from "./modelCachingStore";

// API client
export {
  apiEnableCaching,
  apiDisableCaching,
  apiGetCachingStatus,
  apiGetCachingSettings,
  apiListCachingSettings,
  apiGetCachingUsage,
  apiGetPricing,
  apiUpdateCachingSettings,
  isAuthenticated,
} from "./modelCachingApi";

// Hook
export { useModelCaching, default as useModelCachingDefault } from "./useModelCaching";

// Components
export { default as ModelCachingCallout, ModelCachingCalloutCompact } from "./ModelCachingCallout";
export { default as ModelCachingModal, DisableCachingModal } from "./ModelCachingModal";
export { default as ModelCachingPanel, ModelCachingStatusBadge } from "./ModelCachingPanel";
