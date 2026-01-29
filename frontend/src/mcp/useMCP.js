/**
 * useMCP Hook
 *
 * Main hook for accessing MCP functionality in React components.
 */
import { useContext } from 'react';
import { MCPClientContext } from './MCPClientProvider';

/**
 * Hook to access the MCP client context
 *
 * @returns {Object} MCP context with all methods and state
 *
 * @example
 * function MyComponent() {
 *   const {
 *     connected,
 *     tools,
 *     resources,
 *     callTool,
 *     readResource,
 *     datastore,
 *   } = useMCP();
 *
 *   const handleExecute = async () => {
 *     const result = await callTool('execute_function', {
 *       function_id: 'abc123',
 *       inputs: { text: 'hello' },
 *     });
 *     console.log(result);
 *   };
 *
 *   return <button onClick={handleExecute}>Execute</button>;
 * }
 */
export function useMCP() {
  const context = useContext(MCPClientContext);

  if (!context) {
    throw new Error('useMCP must be used within a MCPClientProvider');
  }

  return context;
}

export default useMCP;
