/**
 * Functory SDK Types - Auto-generated from OpenAPI spec.
 */

export type Visibility = "private" | "monetized" | "open_source" | "source_available";

export type RunStatus = "queued" | "running" | "completed" | "failed" | "canceled";

export interface TokensBalanceResponse {
  balance: number;
}

export interface SearchResponse {
  items: FunctionSummary[];
}

export interface FunctionSummary {
  id: string;
  namespace: string;
  name: string;
  visibility: Visibility;
  created_at: string;
  tenant_id: string;
  description?: string | null;
  keywords?: unknown[];
}

export interface FunctionInfo {
  function_id: string;
  namespace: string;
  name: string;
  visibility: Visibility;
  version?: string | null;
  description?: string | null;
  manifest?: Record<string, unknown>;
}

export interface RunByNameRequest {
  inputs: Record<string, unknown>;
}

export interface RunResult {
  run_id: string;
  status: RunStatus;
  result?: Record<string, unknown> | null;
  stdout?: string | null;
  stderr?: string | null;
  started_at?: string;
  finished_at?: string;
  billed_seconds?: number | null;
}

