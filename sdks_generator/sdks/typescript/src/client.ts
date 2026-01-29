/**
 * Functory SDK Client - Auto-generated from OpenAPI spec.
 */

import type {
  Visibility,
  RunStatus,
  TokensBalanceResponse,
  SearchResponse,
  FunctionInfo,
  RunResult,
} from "./types";

export class FunctoryError extends Error {
  constructor(
    message: string,
    public statusCode: number = 0,
    public detail: string = ""
  ) {
    super(message);
    this.name = "FunctoryError";
  }
}

export interface FunctoryClientOptions {
  apiKey: string;
  baseUrl?: string;
  timeout?: number;
}

export class FunctoryClient {
  private apiKey: string;
  private baseUrl: string;
  private timeout: number;

  constructor(options: FunctoryClientOptions) {
    this.apiKey = options.apiKey;
    this.baseUrl = (options.baseUrl || "https://api.functory.ai").replace(/\/$/, "");
    this.timeout = options.timeout || 120000;
  }

  private async request<T>(
    method: string,
    path: string,
    options: { params?: Record<string, string | undefined>; body?: unknown } = {}
  ): Promise<T> {
    let url = `${this.baseUrl}${path}`;

    if (options.params) {
      const searchParams = new URLSearchParams();
      for (const [key, value] of Object.entries(options.params)) {
        if (value !== undefined) {
          searchParams.append(key, value);
        }
      }
      const queryString = searchParams.toString();
      if (queryString) {
        url += `?${queryString}`;
      }
    }

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(url, {
        method,
        headers: {
          "X-API-Key": this.apiKey,
          "Content-Type": "application/json",
        },
        body: options.body ? JSON.stringify(options.body) : undefined,
        signal: controller.signal,
      });

      if (!response.ok) {
        let detail = "";
        try {
          const errorBody = await response.json();
          detail = errorBody.detail || "";
        } catch {
          // ignore
        }
        throw new FunctoryError(
          `API error: ${response.status}`,
          response.status,
          detail
        );
      }

      return await response.json();
    } finally {
      clearTimeout(timeoutId);
    }
  }

  async getTokensBalance(): Promise<TokensBalanceResponse> {
    return this.request<TokensBalanceResponse>("GET", "/api/v0/tokens");
  }

  async searchFunctions(q?: string, namespace?: string, visibility?: string): Promise<SearchResponse> {
    return this.request<SearchResponse>("GET", "/api/v0/search", { params: { q, namespace, visibility } });
  }

  async getFunctionInfoByName(namespace: string, name: string, version?: string): Promise<FunctionInfo> {
    return this.request<FunctionInfo>("GET", `/api/v0/func/${namespace}/${name}/infos`, { params: { version } });
  }

  async runFunctionByName(namespace: string, name: string, inputs: Record<string, unknown>): Promise<RunResult> {
    return this.request<RunResult>("POST", `/api/v0/func/${namespace}/${name}/run`, { body: { inputs } });
  }

}
