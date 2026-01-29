/**
 * useMCPDatastore Hook
 *
 * Hook for interacting with the MCP datastore.
 */
import { useState, useCallback, useMemo } from 'react';
import { useMCP } from './useMCP';

/**
 * Hook for MCP datastore operations
 *
 * @param {string} namespace - Datastore namespace
 * @returns {Object} Datastore operations and state
 *
 * @example
 * function SettingsManager() {
 *   const {
 *     get,
 *     set,
 *     remove,
 *     list,
 *     loading,
 *     error,
 *   } = useMCPDatastore(`user:${userId}:settings`);
 *
 *   const handleSave = async () => {
 *     await set('theme', 'dark');
 *   };
 *
 *   return <button onClick={handleSave}>Save Settings</button>;
 * }
 */
export function useMCPDatastore(namespace) {
  const { datastore, connected } = useMCP();

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [cache, setCache] = useState({});

  // Get a value
  const get = useCallback(async (key, options = {}) => {
    const { useCache = true } = options;

    // Check cache first
    if (useCache && cache[key] !== undefined) {
      return cache[key];
    }

    setLoading(true);
    setError(null);

    try {
      const value = await datastore.get(namespace, key);

      // Update cache
      setCache((prev) => ({ ...prev, [key]: value }));

      return value;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [namespace, datastore, cache]);

  // Set a value
  const set = useCallback(async (key, value, options = {}) => {
    setLoading(true);
    setError(null);

    try {
      await datastore.set(namespace, key, value, options);

      // Update cache
      setCache((prev) => ({ ...prev, [key]: value }));

      return true;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [namespace, datastore]);

  // Delete a value
  const remove = useCallback(async (key) => {
    setLoading(true);
    setError(null);

    try {
      const result = await datastore.delete(namespace, key);

      // Remove from cache
      setCache((prev) => {
        const newCache = { ...prev };
        delete newCache[key];
        return newCache;
      });

      return result;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [namespace, datastore]);

  // List keys
  const list = useCallback(async (options = {}) => {
    setLoading(true);
    setError(null);

    try {
      const result = await datastore.list(namespace, options);
      return result.keys || [];
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [namespace, datastore]);

  // Clear local cache
  const clearCache = useCallback(() => {
    setCache({});
  }, []);

  // Clear error
  const clearError = useCallback(() => {
    setError(null);
  }, []);

  // Batch get multiple keys
  const getMany = useCallback(async (keys) => {
    const results = {};
    for (const key of keys) {
      try {
        results[key] = await get(key);
      } catch (e) {
        results[key] = null;
      }
    }
    return results;
  }, [get]);

  // Batch set multiple values
  const setMany = useCallback(async (entries) => {
    const results = {};
    for (const [key, value] of Object.entries(entries)) {
      try {
        await set(key, value);
        results[key] = true;
      } catch (e) {
        results[key] = false;
      }
    }
    return results;
  }, [set]);

  return {
    // Operations
    get,
    set,
    remove,
    list,
    getMany,
    setMany,

    // State
    loading,
    error,
    cache,

    // Utilities
    clearCache,
    clearError,
    connected,
    namespace,
  };
}

export default useMCPDatastore;
