// src/pages/editor/modelCaching/modelCachingApi.js
// API client for Model Caching backend endpoints

import { apiFetch } from "@/app-ctx";

/**
 * Get the JWT token from localStorage
 */
function getJwt() {
  try {
    return localStorage.getItem("jwt") || null;
  } catch {
    return null;
  }
}

/**
 * Enable model caching for a project
 * @param {string} projectId - Editor project ID
 * @param {object} options - Options (detected_models, estimated_size_gb)
 * @returns {Promise<object>} Response with settings and pricing
 */
export async function apiEnableCaching(projectId, options = {}) {
  const jwt = getJwt();
  if (!jwt) {
    throw new Error("Not authenticated");
  }

  const response = await apiFetch("/me/model-caching/enable", {
    method: "POST",
    json: {
      project_id: projectId,
      detected_models: options.detectedModels || options.detected_models || [],
      estimated_size_gb: options.estimatedSizeGb || options.estimated_size_gb || 0,
    },
    jwt,
  });

  return response;
}

/**
 * Disable model caching for a project
 * @param {string} projectId - Editor project ID
 * @returns {Promise<object>} Response with updated settings
 */
export async function apiDisableCaching(projectId) {
  const jwt = getJwt();
  if (!jwt) {
    throw new Error("Not authenticated");
  }

  const response = await apiFetch(`/me/model-caching/disable?project_id=${encodeURIComponent(projectId)}`, {
    method: "POST",
    jwt,
  });

  return response;
}

/**
 * Get caching status for a project
 * @param {string} projectId - Editor project ID
 * @returns {Promise<object>} Status including enabled, status, pricing
 */
export async function apiGetCachingStatus(projectId) {
  const jwt = getJwt();
  if (!jwt) {
    throw new Error("Not authenticated");
  }

  const response = await apiFetch(`/me/model-caching/status?project_id=${encodeURIComponent(projectId)}`, {
    method: "GET",
    jwt,
  });

  return response;
}

/**
 * Get full caching settings for a project
 * @param {string} projectId - Editor project ID
 * @returns {Promise<object>} Full settings
 */
export async function apiGetCachingSettings(projectId) {
  const jwt = getJwt();
  if (!jwt) {
    throw new Error("Not authenticated");
  }

  const response = await apiFetch(`/me/model-caching/settings/${encodeURIComponent(projectId)}`, {
    method: "GET",
    jwt,
  });

  return response;
}

/**
 * List all caching settings for the user
 * @param {boolean} enabledOnly - Only return enabled caching
 * @returns {Promise<array>} List of settings
 */
export async function apiListCachingSettings(enabledOnly = false) {
  const jwt = getJwt();
  if (!jwt) {
    throw new Error("Not authenticated");
  }

  const response = await apiFetch(`/me/model-caching/list?enabled_only=${enabledOnly}`, {
    method: "GET",
    jwt,
  });

  return response;
}

/**
 * Get caching usage summary for the user
 * @returns {Promise<object>} Usage summary including total GB, costs, free tier remaining
 */
export async function apiGetCachingUsage() {
  const jwt = getJwt();
  if (!jwt) {
    throw new Error("Not authenticated");
  }

  const response = await apiFetch("/me/model-caching/usage", {
    method: "GET",
    jwt,
  });

  return response;
}

/**
 * Calculate pricing for a given size (public endpoint, no auth needed)
 * @param {number} sizeGb - Size in GB
 * @returns {Promise<object>} Pricing info
 */
export async function apiGetPricing(sizeGb = 0) {
  const response = await apiFetch(`/me/model-caching/pricing?size_gb=${sizeGb}`, {
    method: "GET",
  });

  return response;
}

/**
 * Update caching settings (detected models, size estimate)
 * @param {string} projectId - Editor project ID
 * @param {object} updates - Updates to apply
 * @returns {Promise<object>} Updated settings
 */
export async function apiUpdateCachingSettings(projectId, updates = {}) {
  const jwt = getJwt();
  if (!jwt) {
    throw new Error("Not authenticated");
  }

  const params = new URLSearchParams({ project_id: projectId });
  if (updates.detected_models !== undefined) {
    // Use JSON for array
  }
  if (updates.estimated_size_gb !== undefined) {
    params.append("estimated_size_gb", updates.estimated_size_gb);
  }

  const response = await apiFetch(`/me/model-caching/update?project_id=${encodeURIComponent(projectId)}`, {
    method: "PUT",
    json: updates,
    jwt,
  });

  return response;
}

/**
 * Check if authenticated (has JWT)
 */
export function isAuthenticated() {
  return !!getJwt();
}

export default {
  apiEnableCaching,
  apiDisableCaching,
  apiGetCachingStatus,
  apiGetCachingSettings,
  apiListCachingSettings,
  apiGetCachingUsage,
  apiGetPricing,
  apiUpdateCachingSettings,
  isAuthenticated,
};
