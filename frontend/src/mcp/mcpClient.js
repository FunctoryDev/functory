/**
 * MCP Client Implementation
 *
 * Handles communication with the Functory MCP server via:
 * - HTTP/JSON-RPC for standard requests
 * - SSE for event streaming
 * - WebSocket for bidirectional real-time communication
 */

const DEFAULT_BASE_URL = '/mcp';

/**
 * MCP Client class for communicating with Functory MCP server
 */
export class MCPClient {
  constructor(options = {}) {
    this.baseUrl = options.baseUrl || DEFAULT_BASE_URL;
    this.apiKey = options.apiKey || null;
    this.token = options.token || null;
    this.onEvent = options.onEvent || null;
    this.onConnectionChange = options.onConnectionChange || null;

    // Connection state
    this.connected = false;
    this.websocket = null;
    this.eventSource = null;

    // Cached data
    this.tools = [];
    this.resources = [];

    // Request ID counter for JSON-RPC
    this._requestId = 0;
    this._pendingRequests = new Map();
  }

  /**
   * Get authorization headers
   */
  _getHeaders() {
    const headers = {
      'Content-Type': 'application/json',
    };

    if (this.apiKey) {
      headers['X-API-Key'] = this.apiKey;
    } else if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }

    return headers;
  }

  /**
   * Make a JSON-RPC request
   */
  async _jsonrpc(method, params = {}) {
    const id = String(++this._requestId);

    const response = await fetch(`${this.baseUrl}/jsonrpc`, {
      method: 'POST',
      headers: this._getHeaders(),
      body: JSON.stringify({
        jsonrpc: '2.0',
        id,
        method,
        params,
      }),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail?.message || error.message || `HTTP ${response.status}`);
    }

    const data = await response.json();

    if (data.error) {
      throw new Error(data.error.message || 'JSON-RPC error');
    }

    return data.result;
  }

  /**
   * Initialize the MCP connection
   */
  async initialize() {
    try {
      const result = await this._jsonrpc('initialize', {
        protocolVersion: '2025-11-25',
        clientInfo: {
          name: 'Functory Web Client',
          version: '1.0.0',
        },
        capabilities: {
          tools: {},
          resources: { subscribe: true },
        },
      });

      this.connected = true;
      this.serverInfo = result.serverInfo;
      this.capabilities = result.capabilities;

      // Notify initialized
      await this._jsonrpc('notifications/initialized', {});

      // Load tools and resources
      await this.refreshTools();
      await this.refreshResources();

      if (this.onConnectionChange) {
        this.onConnectionChange(true, this.serverInfo);
      }

      return result;
    } catch (error) {
      console.error('[MCP] Initialize error:', error);
      this.connected = false;
      if (this.onConnectionChange) {
        this.onConnectionChange(false, null);
      }
      throw error;
    }
  }

  /**
   * Refresh the list of available tools
   */
  async refreshTools() {
    try {
      const result = await this._jsonrpc('tools/list', {});
      this.tools = result.tools || [];
      return this.tools;
    } catch (error) {
      console.error('[MCP] Error fetching tools:', error);
      return [];
    }
  }

  /**
   * Refresh the list of available resources
   */
  async refreshResources() {
    try {
      const result = await this._jsonrpc('resources/list', {});
      this.resources = result.resources || [];
      return this.resources;
    } catch (error) {
      console.error('[MCP] Error fetching resources:', error);
      return [];
    }
  }

  /**
   * Call an MCP tool
   */
  async callTool(name, args = {}) {
    const result = await this._jsonrpc('tools/call', {
      name,
      arguments: args,
    });

    // Parse content if it's JSON
    if (result.content && result.content[0]?.type === 'text') {
      try {
        const parsed = JSON.parse(result.content[0].text);
        return { ...result, parsed };
      } catch (e) {
        // Not JSON, return as-is
      }
    }

    return result;
  }

  /**
   * Read an MCP resource
   */
  async readResource(uri) {
    const result = await this._jsonrpc('resources/read', { uri });

    // Parse content if JSON
    if (result.contents && result.contents[0]) {
      const content = result.contents[0];
      if (content.text && content.mimeType === 'application/json') {
        try {
          content.parsed = JSON.parse(content.text);
        } catch (e) {
          // Not valid JSON
        }
      }
    }

    return result;
  }

  /**
   * Subscribe to resource changes
   */
  async subscribeResource(uri) {
    return this._jsonrpc('resources/subscribe', { uri });
  }

  /**
   * Unsubscribe from resource changes
   */
  async unsubscribeResource(uri) {
    return this._jsonrpc('resources/unsubscribe', { uri });
  }

  // ========================= REST API Methods =========================

  /**
   * Get MCP server info
   */
  async getInfo() {
    const response = await fetch(`${this.baseUrl}/info`, {
      headers: this._getHeaders(),
    });
    return response.json();
  }

  /**
   * List tools via REST API
   */
  async listTools() {
    const response = await fetch(`${this.baseUrl}/tools`, {
      headers: this._getHeaders(),
    });
    const data = await response.json();
    this.tools = data.tools || [];
    return data;
  }

  /**
   * Call tool via REST API
   */
  async callToolRest(name, args = {}) {
    const response = await fetch(`${this.baseUrl}/tools/${name}/call`, {
      method: 'POST',
      headers: this._getHeaders(),
      body: JSON.stringify({ arguments: args }),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail?.error || error.message || `HTTP ${response.status}`);
    }

    return response.json();
  }

  /**
   * List resources via REST API
   */
  async listResources() {
    const response = await fetch(`${this.baseUrl}/resources`, {
      headers: this._getHeaders(),
    });
    const data = await response.json();
    this.resources = data.resources || [];
    return data;
  }

  /**
   * Read resource via REST API
   */
  async readResourceRest(uri) {
    // Remove protocol prefix for REST endpoint
    const path = uri.replace(/^functory:\/\//, '');
    const response = await fetch(`${this.baseUrl}/resources/${path}`, {
      headers: this._getHeaders(),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail || error.message || `HTTP ${response.status}`);
    }

    return response.json();
  }

  // ========================= Datastore Methods =========================

  /**
   * Get value from datastore
   */
  async datastoreGet(namespace, key) {
    const response = await fetch(`${this.baseUrl}/datastore/${namespace}/${key}`, {
      headers: this._getHeaders(),
    });

    if (response.status === 404) {
      return null;
    }

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    const data = await response.json();
    return data.value;
  }

  /**
   * Set value in datastore
   */
  async datastoreSet(namespace, key, value, options = {}) {
    const response = await fetch(`${this.baseUrl}/datastore/${namespace}/${key}`, {
      method: 'POST',
      headers: this._getHeaders(),
      body: JSON.stringify({
        value,
        ttl_seconds: options.ttlSeconds,
        content_type: options.contentType,
      }),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    return response.json();
  }

  /**
   * Delete value from datastore
   */
  async datastoreDelete(namespace, key) {
    const response = await fetch(`${this.baseUrl}/datastore/${namespace}/${key}`, {
      method: 'DELETE',
      headers: this._getHeaders(),
    });

    if (response.status === 404) {
      return false;
    }

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    return true;
  }

  /**
   * List keys in datastore namespace
   */
  async datastoreList(namespace, options = {}) {
    const params = new URLSearchParams();
    if (options.prefix) params.set('prefix', options.prefix);
    if (options.limit) params.set('limit', String(options.limit));
    if (options.offset) params.set('offset', String(options.offset));

    const url = `${this.baseUrl}/datastore/${namespace}?${params}`;
    const response = await fetch(url, {
      headers: this._getHeaders(),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    return response.json();
  }

  // ========================= Streaming Methods =========================

  /**
   * Connect to SSE stream for run events
   */
  streamRunEvents(runId, onEvent, onError) {
    const url = `${this.baseUrl}/stream/runs/${runId}`;

    // Build URL with auth params if needed
    const urlObj = new URL(url, window.location.origin);
    if (this.apiKey) {
      urlObj.searchParams.set('api_key', this.apiKey);
    } else if (this.token) {
      urlObj.searchParams.set('token', this.token);
    }

    const eventSource = new EventSource(urlObj.toString());

    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (onEvent) onEvent(data);
        if (this.onEvent) this.onEvent(data);
      } catch (e) {
        console.error('[MCP] Error parsing SSE event:', e);
      }
    };

    eventSource.onerror = (error) => {
      console.error('[MCP] SSE error:', error);
      if (onError) onError(error);
      eventSource.close();
    };

    return () => eventSource.close();
  }

  /**
   * Connect to WebSocket for real-time events
   */
  connectWebSocket(onMessage, onError) {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    let url = `${protocol}//${window.location.host}${this.baseUrl}/ws`;

    // Add auth params
    const params = new URLSearchParams();
    if (this.apiKey) {
      params.set('api_key', this.apiKey);
    } else if (this.token) {
      params.set('token', this.token);
    }

    if (params.toString()) {
      url += `?${params}`;
    }

    this.websocket = new WebSocket(url);

    this.websocket.onopen = () => {
      console.log('[MCP] WebSocket connected');
      if (this.onConnectionChange) {
        this.onConnectionChange(true, this.serverInfo);
      }
    };

    this.websocket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (onMessage) onMessage(data);
        if (this.onEvent) this.onEvent(data);
      } catch (e) {
        console.error('[MCP] Error parsing WebSocket message:', e);
      }
    };

    this.websocket.onerror = (error) => {
      console.error('[MCP] WebSocket error:', error);
      if (onError) onError(error);
    };

    this.websocket.onclose = () => {
      console.log('[MCP] WebSocket closed');
      this.websocket = null;
      if (this.onConnectionChange) {
        this.onConnectionChange(false, null);
      }
    };

    return () => {
      if (this.websocket) {
        this.websocket.close();
      }
    };
  }

  /**
   * Send message via WebSocket
   */
  sendWebSocketMessage(message) {
    if (!this.websocket || this.websocket.readyState !== WebSocket.OPEN) {
      throw new Error('WebSocket not connected');
    }

    this.websocket.send(JSON.stringify(message));
  }

  /**
   * Disconnect and cleanup
   */
  disconnect() {
    if (this.websocket) {
      this.websocket.close();
      this.websocket = null;
    }
    if (this.eventSource) {
      this.eventSource.close();
      this.eventSource = null;
    }
    this.connected = false;
    if (this.onConnectionChange) {
      this.onConnectionChange(false, null);
    }
  }
}

/**
 * Factory function to create an MCP client
 */
export function createMCPClient(options = {}) {
  return new MCPClient(options);
}

export default MCPClient;
