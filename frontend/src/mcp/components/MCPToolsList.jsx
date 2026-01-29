/**
 * MCPToolsList Component
 *
 * Displays available MCP tools with their descriptions and input schemas.
 */
import React, { useState } from 'react';
import { useMCP } from '../useMCP';

/**
 * Renders a list of available MCP tools
 */
export function MCPToolsList({ onSelectTool, className = '' }) {
  const { tools, connected, refreshTools } = useMCP();
  const [expandedTool, setExpandedTool] = useState(null);

  if (!connected) {
    return (
      <div className={`mcp-tools-list not-connected ${className}`}>
        <p className="text-sm text-gray-500">
          Connect to MCP server to view available tools
        </p>
      </div>
    );
  }

  if (tools.length === 0) {
    return (
      <div className={`mcp-tools-list empty ${className}`}>
        <p className="text-sm text-gray-500">No tools available</p>
        <button
          onClick={refreshTools}
          className="text-sm text-blue-600 hover:underline mt-2"
        >
          Refresh
        </button>
      </div>
    );
  }

  return (
    <div className={`mcp-tools-list ${className}`}>
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-gray-700">
          MCP Tools ({tools.length})
        </h3>
        <button
          onClick={refreshTools}
          className="text-xs text-gray-500 hover:text-gray-700"
        >
          Refresh
        </button>
      </div>

      <div className="space-y-2">
        {tools.map((tool) => (
          <ToolCard
            key={tool.name}
            tool={tool}
            expanded={expandedTool === tool.name}
            onToggle={() => setExpandedTool(
              expandedTool === tool.name ? null : tool.name
            )}
            onSelect={() => onSelectTool && onSelectTool(tool)}
          />
        ))}
      </div>
    </div>
  );
}

/**
 * Individual tool card component
 */
function ToolCard({ tool, expanded, onToggle, onSelect }) {
  const inputSchema = tool.inputSchema || {};
  const properties = inputSchema.properties || {};
  const required = inputSchema.required || [];

  return (
    <div className="border border-gray-200 rounded-lg overflow-hidden">
      <div
        className="flex items-center justify-between p-3 bg-gray-50 cursor-pointer hover:bg-gray-100"
        onClick={onToggle}
      >
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <span className="font-mono text-sm font-medium text-gray-800">
              {tool.name}
            </span>
            {required.length > 0 && (
              <span className="text-xs text-gray-400">
                ({required.length} required)
              </span>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {onSelect && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onSelect();
              }}
              className="px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 rounded"
            >
              Use
            </button>
          )}
          <svg
            className={`w-4 h-4 text-gray-400 transition-transform ${
              expanded ? 'rotate-180' : ''
            }`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M19 9l-7 7-7-7"
            />
          </svg>
        </div>
      </div>

      {expanded && (
        <div className="p-3 bg-white border-t border-gray-200">
          <p className="text-sm text-gray-600 mb-3">{tool.description}</p>

          {Object.keys(properties).length > 0 && (
            <div className="space-y-2">
              <h4 className="text-xs font-semibold text-gray-500 uppercase">
                Parameters
              </h4>
              {Object.entries(properties).map(([name, schema]) => (
                <ParameterRow
                  key={name}
                  name={name}
                  schema={schema}
                  required={required.includes(name)}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * Parameter row component
 */
function ParameterRow({ name, schema, required }) {
  return (
    <div className="flex items-start gap-2 text-sm">
      <code className="font-mono text-xs bg-gray-100 px-1.5 py-0.5 rounded text-gray-700">
        {name}
      </code>
      <span className="text-xs text-gray-400">{schema.type}</span>
      {required && (
        <span className="text-xs text-red-500">*</span>
      )}
      {schema.description && (
        <span className="text-xs text-gray-500 flex-1">
          {schema.description}
        </span>
      )}
    </div>
  );
}

export default MCPToolsList;
