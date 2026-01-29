/**
 * Functory SDK - TypeScript/JavaScript client for the Functory API.
 *
 * @example
 * ```typescript
 * import { FunctoryClient } from "functory-sdk";
 *
 * const client = new FunctoryClient({ apiKey: "your-api-key" });
 *
 * // Get token balance
 * const balance = await client.getTokensBalance();
 *
 * // Search functions
 * const results = await client.searchFunctions({ q: "hello" });
 *
 * // Run a function
 * const result = await client.runFunctionByName("demo", "hello-world", { message: "Hi!" });
 * ```
 */

export { FunctoryClient, FunctoryError } from "./client";
export type { FunctoryClientOptions } from "./client";
export type {
  Visibility,
  RunStatus,
  TokensBalanceResponse,
  SearchResponse,
  FunctionSummary,
  FunctionInfo,
  RunByNameRequest,
  RunResult,
} from "./types";
