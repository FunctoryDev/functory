/**
 * MCP Client Provider
 *
 * Provides MCP client functionality to the React component tree.
 */
import React, { createContext, useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { MCPClient } from './mcpClient';

export const MCPClientContext = createContext(null);

/**
 * MCP Client Provider Component
 */
export function MCPClientProvider({
  children,
  apiKey,
  token,
  baseUrl = '/mcp',
  autoConnect = false,
  useWebSocket = false,
}) {
  const [connected, setConnected] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [serverInfo, setServerInfo] = useState(null);
  const [tools, setTools] = useState([]);
  const [resources, setResources] = useState([]);
  const [error, setError] = useState(null);
  const [events, setEvents] = useState([]);

  const clientRef = useRef(null);

  // Create client instance
  useEffect(() => {
    const client = new MCPClient({
      baseUrl,
      apiKey,
      token,
      onConnectionChange: (isConnected, info) => {
        setConnected(isConnected);
        setServerInfo(info);
      },
      onEvent: (event) => {
        setEvents((prev) => [...prev.slice(-99), event]);
      },
    });

    clientRef.current = client;

    // Auto-connect if enabled
    if (autoConnect && (apiKey || token)) {
      connect();
    }

    return () => {
      client.disconnect();
    };
  }, [baseUrl, apiKey, token]);

  // Connect to MCP server
  const connect = useCallback(async () => {
    const client = clientRef.current;
    if (!client || connecting) return;

    setConnecting(true);
    setError(null);

    try {
      await client.initialize();
      setTools(client.tools);
      setResources(client.resources);

      // Connect WebSocket if requested
      if (useWebSocket) {
        client.connectWebSocket();
      }
    } catch (err) {
      setError(err.message);
      console.error('[MCP Provider] Connection error:', err);
    } finally {
      setConnecting(false);
    }
  }, [connecting, useWebSocket]);

  // Disconnect
  const disconnect = useCallback(() => {
    const client = clientRef.current;
    if (client) {
      client.disconnect();
    }
    setConnected(false);
    setServerInfo(null);
  }, []);

  // Refresh tools
  const refreshTools = useCallback(async () => {
    const client = clientRef.current;
    if (client) {
      const updated = await client.refreshTools();
      setTools(updated);
      return updated;
    }
    return [];
  }, []);

  // Refresh resources
  const refreshResources = useCallback(async () => {
    const client = clientRef.current;
    if (client) {
      const updated = await client.refreshResources();
      setResources(updated);
      return updated;
    }
    return [];
  }, []);

  // Call a tool
  const callTool = useCallback(async (name, args = {}) => {
    const client = clientRef.current;
    if (!client) throw new Error('MCP client not initialized');
    return client.callTool(name, args);
  }, []);

  // Read a resource
  const readResource = useCallback(async (uri) => {
    const client = clientRef.current;
    if (!client) throw new Error('MCP client not initialized');
    return client.readResource(uri);
  }, []);

  // Subscribe to resource
  const subscribeToResource = useCallback(async (uri) => {
    const client = clientRef.current;
    if (!client) throw new Error('MCP client not initialized');
    return client.subscribeResource(uri);
  }, []);

  // Datastore operations
  const datastore = useMemo(() => ({
    get: async (namespace, key) => {
      const client = clientRef.current;
      if (!client) throw new Error('MCP client not initialized');
      return client.datastoreGet(namespace, key);
    },
    set: async (namespace, key, value, options) => {
      const client = clientRef.current;
      if (!client) throw new Error('MCP client not initialized');
      return client.datastoreSet(namespace, key, value, options);
    },
    delete: async (namespace, key) => {
      const client = clientRef.current;
      if (!client) throw new Error('MCP client not initialized');
      return client.datastoreDelete(namespace, key);
    },
    list: async (namespace, options) => {
      const client = clientRef.current;
      if (!client) throw new Error('MCP client not initialized');
      return client.datastoreList(namespace, options);
    },
  }), []);

  // Stream run events
  const streamRunEvents = useCallback((runId, onEvent, onError) => {
    const client = clientRef.current;
    if (!client) throw new Error('MCP client not initialized');
    return client.streamRunEvents(runId, onEvent, onError);
  }, []);

  // Clear events
  const clearEvents = useCallback(() => {
    setEvents([]);
  }, []);

  // Get raw client
  const getClient = useCallback(() => clientRef.current, []);

  const contextValue = useMemo(() => ({
    // Connection state
    connected,
    connecting,
    serverInfo,
    error,

    // Data
    tools,
    resources,
    events,

    // Methods
    connect,
    disconnect,
    refreshTools,
    refreshResources,
    callTool,
    readResource,
    subscribeToResource,
    datastore,
    streamRunEvents,
    clearEvents,
    getClient,
  }), [
    connected,
    connecting,
    serverInfo,
    error,
    tools,
    resources,
    events,
    connect,
    disconnect,
    refreshTools,
    refreshResources,
    callTool,
    readResource,
    subscribeToResource,
    datastore,
    streamRunEvents,
    clearEvents,
    getClient,
  ]);

  return (
    <MCPClientContext.Provider value={contextValue}>
      {children}
    </MCPClientContext.Provider>
  );
}

export default MCPClientProvider;
