/**
 * MCPDatastoreViewer Component
 *
 * Interface for viewing and editing datastore entries.
 */
import React, { useState, useEffect } from 'react';
import { useMCPDatastore } from '../useMCPDatastore';

/**
 * Datastore viewer component
 */
export function MCPDatastoreViewer({ namespace: initialNamespace, className = '' }) {
  const [namespace, setNamespace] = useState(initialNamespace || '');
  const [activeNamespace, setActiveNamespace] = useState('');
  const [selectedKey, setSelectedKey] = useState(null);

  const handleNamespaceSubmit = (e) => {
    e.preventDefault();
    if (namespace) {
      setActiveNamespace(namespace);
      setSelectedKey(null);
    }
  };

  return (
    <div className={`mcp-datastore-viewer ${className}`}>
      {/* Namespace selector */}
      <form onSubmit={handleNamespaceSubmit} className="mb-4">
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Namespace
        </label>
        <div className="flex gap-2">
          <input
            type="text"
            value={namespace}
            onChange={(e) => setNamespace(e.target.value)}
            placeholder="user:abc123:settings"
            className="flex-1 px-3 py-2 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          />
          <button
            type="submit"
            className="px-4 py-2 text-sm bg-blue-600 text-white rounded-lg hover:bg-blue-700"
          >
            Browse
          </button>
        </div>
        <p className="mt-1 text-xs text-gray-500">
          Format: user:USER_ID:scope, function:FUNC_ID:scope, or public:scope
        </p>
      </form>

      {/* Keys list and value viewer */}
      {activeNamespace && (
        <DatastoreContent
          namespace={activeNamespace}
          selectedKey={selectedKey}
          onSelectKey={setSelectedKey}
        />
      )}
    </div>
  );
}

/**
 * Datastore content component
 */
function DatastoreContent({ namespace, selectedKey, onSelectKey }) {
  const {
    list,
    get,
    set,
    remove,
    loading,
    error,
    clearError,
  } = useMCPDatastore(namespace);

  const [keys, setKeys] = useState([]);
  const [keyValue, setKeyValue] = useState(null);
  const [editMode, setEditMode] = useState(false);
  const [editValue, setEditValue] = useState('');
  const [newKeyName, setNewKeyName] = useState('');

  // Load keys on mount
  useEffect(() => {
    loadKeys();
  }, [namespace]);

  // Load selected key value
  useEffect(() => {
    if (selectedKey) {
      loadValue(selectedKey);
    } else {
      setKeyValue(null);
      setEditMode(false);
    }
  }, [selectedKey]);

  const loadKeys = async () => {
    try {
      const result = await list();
      setKeys(result);
    } catch (e) {
      console.error('Failed to load keys:', e);
    }
  };

  const loadValue = async (key) => {
    try {
      const value = await get(key, { useCache: false });
      setKeyValue(value);
      setEditValue(typeof value === 'string' ? value : JSON.stringify(value, null, 2));
      setEditMode(false);
    } catch (e) {
      console.error('Failed to load value:', e);
      setKeyValue(null);
    }
  };

  const handleSave = async () => {
    try {
      let valueToSave = editValue;
      // Try to parse as JSON
      try {
        valueToSave = JSON.parse(editValue);
      } catch (e) {
        // Keep as string
      }

      await set(selectedKey, valueToSave);
      setEditMode(false);
      loadValue(selectedKey);
    } catch (e) {
      console.error('Failed to save value:', e);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm(`Delete key "${selectedKey}"?`)) return;

    try {
      await remove(selectedKey);
      onSelectKey(null);
      loadKeys();
    } catch (e) {
      console.error('Failed to delete key:', e);
    }
  };

  const handleAddKey = async () => {
    if (!newKeyName) return;

    try {
      await set(newKeyName, '');
      setNewKeyName('');
      loadKeys();
      onSelectKey(newKeyName);
    } catch (e) {
      console.error('Failed to add key:', e);
    }
  };

  return (
    <div className="grid grid-cols-3 gap-4">
      {/* Keys list */}
      <div className="col-span-1 border border-gray-200 rounded-lg overflow-hidden">
        <div className="px-3 py-2 bg-gray-50 border-b border-gray-200">
          <h4 className="text-sm font-medium text-gray-700">Keys</h4>
        </div>

        {/* Add new key */}
        <div className="p-2 border-b border-gray-200">
          <div className="flex gap-1">
            <input
              type="text"
              value={newKeyName}
              onChange={(e) => setNewKeyName(e.target.value)}
              placeholder="new_key"
              className="flex-1 px-2 py-1 text-xs border border-gray-300 rounded"
              onKeyDown={(e) => e.key === 'Enter' && handleAddKey()}
            />
            <button
              onClick={handleAddKey}
              className="px-2 py-1 text-xs bg-green-600 text-white rounded hover:bg-green-700"
            >
              Add
            </button>
          </div>
        </div>

        {/* Keys list */}
        <div className="max-h-64 overflow-auto">
          {loading ? (
            <div className="p-3 text-sm text-gray-500">Loading...</div>
          ) : keys.length === 0 ? (
            <div className="p-3 text-sm text-gray-500">No keys</div>
          ) : (
            <ul className="divide-y divide-gray-100">
              {keys.map((key) => (
                <li
                  key={key}
                  className={`px-3 py-2 text-sm cursor-pointer hover:bg-gray-50 ${
                    selectedKey === key ? 'bg-blue-50 text-blue-700' : 'text-gray-700'
                  }`}
                  onClick={() => onSelectKey(key)}
                >
                  <code className="text-xs">{key}</code>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="px-3 py-2 bg-gray-50 border-t border-gray-200">
          <button
            onClick={loadKeys}
            className="text-xs text-gray-500 hover:text-gray-700"
          >
            Refresh
          </button>
        </div>
      </div>

      {/* Value viewer/editor */}
      <div className="col-span-2 border border-gray-200 rounded-lg overflow-hidden">
        {selectedKey ? (
          <>
            <div className="px-3 py-2 bg-gray-50 border-b border-gray-200 flex items-center justify-between">
              <h4 className="text-sm font-medium text-gray-700">
                <code>{selectedKey}</code>
              </h4>
              <div className="flex items-center gap-2">
                {!editMode ? (
                  <button
                    onClick={() => setEditMode(true)}
                    className="px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 rounded"
                  >
                    Edit
                  </button>
                ) : (
                  <>
                    <button
                      onClick={() => setEditMode(false)}
                      className="px-2 py-1 text-xs text-gray-600 hover:bg-gray-100 rounded"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleSave}
                      className="px-2 py-1 text-xs bg-blue-600 text-white rounded hover:bg-blue-700"
                    >
                      Save
                    </button>
                  </>
                )}
                <button
                  onClick={handleDelete}
                  className="px-2 py-1 text-xs text-red-600 hover:bg-red-50 rounded"
                >
                  Delete
                </button>
              </div>
            </div>

            <div className="p-3">
              {editMode ? (
                <textarea
                  value={editValue}
                  onChange={(e) => setEditValue(e.target.value)}
                  className="w-full h-48 px-3 py-2 font-mono text-xs border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500"
                />
              ) : (
                <pre className="text-xs overflow-auto max-h-48 bg-gray-50 p-2 rounded">
                  {keyValue === null
                    ? 'null'
                    : typeof keyValue === 'string'
                    ? keyValue
                    : JSON.stringify(keyValue, null, 2)}
                </pre>
              )}
            </div>
          </>
        ) : (
          <div className="p-6 text-center text-gray-500">
            <p className="text-sm">Select a key to view its value</p>
          </div>
        )}
      </div>

      {/* Error display */}
      {error && (
        <div className="col-span-3 p-3 bg-red-50 text-red-600 text-sm rounded-lg">
          {error}
          <button
            onClick={clearError}
            className="ml-2 text-red-500 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}
    </div>
  );
}

export default MCPDatastoreViewer;
