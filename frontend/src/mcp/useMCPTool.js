/**
 * useMCPTool Hook
 *
 * Hook for calling a specific MCP tool with loading state management.
 */
import { useState, useCallback, useMemo } from 'react';
import { useMCP } from './useMCP';

/**
 * Hook for calling a specific MCP tool
 *
 * @param {string} toolName - Name of the tool to call
 * @returns {Object} Tool call state and methods
 *
 * @example
 * function ExecuteButton({ functionId }) {
 *   const {
 *     execute,
 *     loading,
 *     error,
 *     result,
 *   } = useMCPTool('execute_function');
 *
 *   const handleClick = () => {
 *     execute({ function_id: functionId, inputs: {} });
 *   };
 *
 *   return (
 *     <button onClick={handleClick} disabled={loading}>
 *       {loading ? 'Executing...' : 'Execute'}
 *     </button>
 *   );
 * }
 */
export function useMCPTool(toolName) {
  const { callTool, tools } = useMCP();

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  // Get tool definition
  const tool = useMemo(() => {
    return tools.find((t) => t.name === toolName);
  }, [tools, toolName]);

  // Execute the tool
  const execute = useCallback(async (args = {}) => {
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await callTool(toolName, args);

      // Extract result from content
      let parsedResult = response;
      if (response.parsed) {
        parsedResult = response.parsed;
      } else if (response.content && response.content[0]?.text) {
        try {
          parsedResult = JSON.parse(response.content[0].text);
        } catch (e) {
          parsedResult = response.content[0].text;
        }
      }

      setResult(parsedResult);
      return parsedResult;
    } catch (err) {
      setError(err.message || 'Tool execution failed');
      throw err;
    } finally {
      setLoading(false);
    }
  }, [callTool, toolName]);

  // Reset state
  const reset = useCallback(() => {
    setLoading(false);
    setError(null);
    setResult(null);
  }, []);

  return {
    tool,
    execute,
    loading,
    error,
    result,
    reset,
  };
}

export default useMCPTool;
