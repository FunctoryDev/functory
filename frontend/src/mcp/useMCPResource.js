/**
 * useMCPResource Hook
 *
 * Hook for reading MCP resources with caching and refresh.
 */
import { useState, useCallback, useEffect } from 'react';
import { useMCP } from './useMCP';

/**
 * Hook for reading an MCP resource
 *
 * @param {string} uri - Resource URI (e.g., "functory://functions/abc123")
 * @param {Object} options - Options
 * @param {boolean} options.autoFetch - Auto-fetch on mount (default: true)
 * @param {boolean} options.subscribe - Subscribe to changes (default: false)
 * @returns {Object} Resource state and methods
 *
 * @example
 * function FunctionDetails({ functionId }) {
 *   const {
 *     data,
 *     loading,
 *     error,
 *     refresh,
 *   } = useMCPResource(`functory://functions/${functionId}`);
 *
 *   if (loading) return <Spinner />;
 *   if (error) return <Error message={error} />;
 *
 *   return <div>{data?.name}</div>;
 * }
 */
export function useMCPResource(uri, options = {}) {
  const { autoFetch = true, subscribe = false } = options;
  const { readResource, subscribeToResource, connected } = useMCP();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [lastFetch, setLastFetch] = useState(null);

  // Fetch the resource
  const fetch = useCallback(async () => {
    if (!uri) return;

    setLoading(true);
    setError(null);

    try {
      const result = await readResource(uri);

      // Extract data from contents
      let parsedData = null;
      if (result.contents && result.contents[0]) {
        const content = result.contents[0];
        if (content.parsed) {
          parsedData = content.parsed;
        } else if (content.text) {
          try {
            parsedData = JSON.parse(content.text);
          } catch (e) {
            parsedData = content.text;
          }
        }
      }

      setData(parsedData);
      setLastFetch(new Date());
      return parsedData;
    } catch (err) {
      setError(err.message || 'Failed to fetch resource');
      throw err;
    } finally {
      setLoading(false);
    }
  }, [uri, readResource]);

  // Refresh alias
  const refresh = fetch;

  // Auto-fetch on mount and when URI changes
  useEffect(() => {
    if (autoFetch && uri && connected) {
      fetch();
    }
  }, [uri, connected, autoFetch]);

  // Subscribe to changes
  useEffect(() => {
    if (subscribe && uri && connected) {
      subscribeToResource(uri);

      // TODO: Handle incoming notifications to refresh data
      // This would require WebSocket connection for real-time updates
    }
  }, [uri, connected, subscribe]);

  // Reset state
  const reset = useCallback(() => {
    setData(null);
    setLoading(false);
    setError(null);
    setLastFetch(null);
  }, []);

  return {
    data,
    loading,
    error,
    lastFetch,
    fetch,
    refresh,
    reset,
  };
}

export default useMCPResource;
