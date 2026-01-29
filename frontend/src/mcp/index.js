/**
 * MCP (Model Context Protocol) Client Module for Functory
 *
 * This module provides React integration for MCP, enabling:
 * - Tool discovery and execution
 * - Resource browsing and reading
 * - Event streaming via SSE and WebSocket
 * - Datastore operations
 */

// Context and Provider
export { MCPClientProvider, MCPClientContext } from './MCPClientProvider';

// Hooks
export { useMCP } from './useMCP';
export { useMCPTool } from './useMCPTool';
export { useMCPResource } from './useMCPResource';
export { useMCPDatastore } from './useMCPDatastore';

// Components
export { MCPToolsList } from './components/MCPToolsList';
export { MCPResourceBrowser } from './components/MCPResourceBrowser';
export { MCPConnectionStatus } from './components/MCPConnectionStatus';
export { MCPDatastoreViewer } from './components/MCPDatastoreViewer';

// Client
export { MCPClient, createMCPClient } from './mcpClient';

// Constants
export const MCP_VERSION = '1.0.0';
export const MCP_PROTOCOL_VERSION = '2025-11-25';
