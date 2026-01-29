/**
 * MCPConnectionStatus Component
 *
 * Displays the current MCP connection status.
 */
import React from 'react';
import { useMCP } from '../useMCP';

/**
 * Connection status indicator
 */
export function MCPConnectionStatus({
  showDetails = false,
  showActions = true,
  compact = false,
  className = '',
}) {
  const {
    connected,
    connecting,
    serverInfo,
    error,
    connect,
    disconnect,
    tools,
    resources,
  } = useMCP();

  // Compact mode: just a dot indicator
  if (compact) {
    return (
      <div className={`mcp-connection-status compact ${className}`}>
        <div
          className={`w-2 h-2 rounded-full ${
            connecting
              ? 'bg-yellow-400 animate-pulse'
              : connected
              ? 'bg-green-500'
              : 'bg-gray-400'
          }`}
          title={
            connecting
              ? 'Connecting...'
              : connected
              ? 'MCP Connected'
              : 'MCP Disconnected'
          }
        />
      </div>
    );
  }

  return (
    <div className={`mcp-connection-status ${className}`}>
      <div className="flex items-center gap-3">
        {/* Status indicator */}
        <div className="flex items-center gap-2">
          <div
            className={`w-2.5 h-2.5 rounded-full ${
              connecting
                ? 'bg-yellow-400 animate-pulse'
                : connected
                ? 'bg-green-500'
                : error
                ? 'bg-red-500'
                : 'bg-gray-400'
            }`}
          />
          <span className="text-sm font-medium text-gray-700">
            {connecting
              ? 'Connecting...'
              : connected
              ? 'MCP Connected'
              : error
              ? 'Connection Error'
              : 'Disconnected'}
          </span>
        </div>

        {/* Actions */}
        {showActions && (
          <div className="flex items-center gap-2">
            {!connected && !connecting && (
              <button
                onClick={connect}
                className="px-2 py-1 text-xs bg-blue-600 text-white rounded hover:bg-blue-700"
              >
                Connect
              </button>
            )}
            {connected && (
              <button
                onClick={disconnect}
                className="px-2 py-1 text-xs text-gray-600 border border-gray-300 rounded hover:bg-gray-50"
              >
                Disconnect
              </button>
            )}
          </div>
        )}
      </div>

      {/* Error message */}
      {error && (
        <div className="mt-2 text-xs text-red-600 bg-red-50 px-2 py-1 rounded">
          {error}
        </div>
      )}

      {/* Details */}
      {showDetails && connected && serverInfo && (
        <div className="mt-3 p-2 bg-gray-50 rounded text-xs">
          <div className="grid grid-cols-2 gap-2">
            <div>
              <span className="text-gray-500">Server:</span>
              <span className="ml-1 font-medium">{serverInfo.name}</span>
            </div>
            <div>
              <span className="text-gray-500">Version:</span>
              <span className="ml-1 font-medium">{serverInfo.version}</span>
            </div>
            <div>
              <span className="text-gray-500">Tools:</span>
              <span className="ml-1 font-medium">{tools.length}</span>
            </div>
            <div>
              <span className="text-gray-500">Resources:</span>
              <span className="ml-1 font-medium">{resources.length}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * Inline status badge
 */
export function MCPStatusBadge({ className = '' }) {
  const { connected, connecting } = useMCP();

  if (connecting) {
    return (
      <span className={`inline-flex items-center gap-1 text-xs ${className}`}>
        <span className="w-1.5 h-1.5 rounded-full bg-yellow-400 animate-pulse" />
        <span className="text-yellow-600">MCP...</span>
      </span>
    );
  }

  if (connected) {
    return (
      <span className={`inline-flex items-center gap-1 text-xs ${className}`}>
        <span className="w-1.5 h-1.5 rounded-full bg-green-500" />
        <span className="text-green-600">MCP</span>
      </span>
    );
  }

  return (
    <span className={`inline-flex items-center gap-1 text-xs ${className}`}>
      <span className="w-1.5 h-1.5 rounded-full bg-gray-400" />
      <span className="text-gray-400">MCP</span>
    </span>
  );
}

export default MCPConnectionStatus;
