/**
 * MCPResourceBrowser Component
 *
 * Displays and allows browsing of MCP resources.
 */
import React, { useState } from 'react';
import { useMCP } from '../useMCP';
import { useMCPResource } from '../useMCPResource';

/**
 * Resource browser component
 */
export function MCPResourceBrowser({ onSelectResource, className = '' }) {
  const { resources, connected, refreshResources } = useMCP();
  const [selectedUri, setSelectedUri] = useState(null);
  const [customUri, setCustomUri] = useState('');

  if (!connected) {
    return (
      <div className={`mcp-resource-browser not-connected ${className}`}>
        <p className="text-sm text-gray-500">
          Connect to MCP server to browse resources
        </p>
      </div>
    );
  }

  const handleSelectResource = (resource) => {
    setSelectedUri(resource.uri);
    if (onSelectResource) {
      onSelectResource(resource);
    }
  };

  const handleCustomUriSubmit = (e) => {
    e.preventDefault();
    if (customUri) {
      setSelectedUri(customUri);
      if (onSelectResource) {
        onSelectResource({ uri: customUri });
      }
    }
  };

  return (
    <div className={`mcp-resource-browser ${className}`}>
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-gray-700">
          MCP Resources ({resources.length})
        </h3>
        <button
          onClick={refreshResources}
          className="text-xs text-gray-500 hover:text-gray-700"
        >
          Refresh
        </button>
      </div>

      {/* Custom URI input */}
      <form onSubmit={handleCustomUriSubmit} className="mb-4">
        <div className="flex gap-2">
          <input
            type="text"
            value={customUri}
            onChange={(e) => setCustomUri(e.target.value)}
            placeholder="functory://..."
            className="flex-1 px-2 py-1 text-sm border border-gray-300 rounded"
          />
          <button
            type="submit"
            className="px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Load
          </button>
        </div>
      </form>

      {/* Resource templates */}
      {resources.length > 0 && (
        <div className="space-y-2 mb-4">
          <h4 className="text-xs font-semibold text-gray-500 uppercase">
            Resource Templates
          </h4>
          {resources.map((resource) => (
            <ResourceCard
              key={resource.uri}
              resource={resource}
              selected={selectedUri === resource.uri}
              onSelect={() => handleSelectResource(resource)}
            />
          ))}
        </div>
      )}

      {/* Resource viewer */}
      {selectedUri && (
        <ResourceViewer uri={selectedUri} />
      )}
    </div>
  );
}

/**
 * Resource card component
 */
function ResourceCard({ resource, selected, onSelect }) {
  return (
    <div
      className={`p-2 border rounded cursor-pointer transition-colors ${
        selected
          ? 'border-blue-500 bg-blue-50'
          : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50'
      }`}
      onClick={onSelect}
    >
      <div className="font-mono text-xs text-blue-600 truncate">
        {resource.uri}
      </div>
      <div className="text-xs text-gray-500 mt-1">
        {resource.name}
      </div>
      {resource.description && (
        <div className="text-xs text-gray-400 mt-0.5 line-clamp-1">
          {resource.description}
        </div>
      )}
    </div>
  );
}

/**
 * Resource viewer component
 */
function ResourceViewer({ uri }) {
  const { data, loading, error, refresh } = useMCPResource(uri);

  if (loading) {
    return (
      <div className="p-4 bg-gray-50 rounded border border-gray-200">
        <div className="animate-pulse">
          <div className="h-4 bg-gray-200 rounded w-3/4 mb-2"></div>
          <div className="h-4 bg-gray-200 rounded w-1/2"></div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 bg-red-50 rounded border border-red-200">
        <p className="text-sm text-red-600">{error}</p>
        <button
          onClick={refresh}
          className="mt-2 text-xs text-red-500 hover:underline"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="p-4 bg-gray-50 rounded border border-gray-200">
        <p className="text-sm text-gray-500">No data</p>
      </div>
    );
  }

  return (
    <div className="bg-gray-50 rounded border border-gray-200 overflow-hidden">
      <div className="flex items-center justify-between px-3 py-2 bg-gray-100 border-b border-gray-200">
        <span className="font-mono text-xs text-gray-600 truncate">
          {uri}
        </span>
        <button
          onClick={refresh}
          className="text-xs text-gray-500 hover:text-gray-700"
        >
          Refresh
        </button>
      </div>
      <pre className="p-3 text-xs overflow-auto max-h-64">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}

export default MCPResourceBrowser;
