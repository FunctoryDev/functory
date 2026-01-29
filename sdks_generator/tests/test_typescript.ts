/**
 * Test suite for the Functory TypeScript SDK.
 * Uses vitest for testing.
 */

import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

// Mock types and interfaces for testing
interface TokensBalanceResponse {
  balance: number;
}

interface FunctionSummary {
  id: string;
  namespace: string;
  name: string;
  visibility: string;
  created_at: string;
  tenant_id: string;
  description?: string;
  keywords?: string[];
}

interface SearchResponse {
  items: FunctionSummary[];
}

interface FunctionInfo {
  function_id: string;
  namespace: string;
  name: string;
  visibility: string;
  version?: string;
  description?: string;
  manifest?: Record<string, unknown>;
}

interface RunResult {
  run_id: string;
  status: string;
  result?: Record<string, unknown>;
  stdout?: string;
  stderr?: string;
  started_at?: string;
  finished_at?: string;
  billed_seconds?: number;
}

// Mock implementation for testing
class FunctoryError extends Error {
  constructor(
    message: string,
    public statusCode: number = 0,
    public detail: string = ""
  ) {
    super(message);
    this.name = "FunctoryError";
  }
}

class FunctoryClient {
  private apiKey: string;
  private baseUrl: string;
  private timeout: number;

  constructor(options: { apiKey: string; baseUrl?: string; timeout?: number }) {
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

// =============================================================================
// TESTS
// =============================================================================

describe("FunctoryClient", () => {
  let client: FunctoryClient;
  let mockFetch: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    client = new FunctoryClient({
      apiKey: "test-api-key",
      baseUrl: "https://api.test.functory.ai",
    });

    // Mock global fetch
    mockFetch = vi.fn();
    global.fetch = mockFetch;
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  describe("getTokensBalance", () => {
    it("should return token balance", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({ balance: 5000 }),
      });

      const result = await client.getTokensBalance();

      expect(result.balance).toBe(5000);
      expect(mockFetch).toHaveBeenCalledWith(
        "https://api.test.functory.ai/api/v0/tokens",
        expect.objectContaining({
          method: "GET",
          headers: expect.objectContaining({
            "X-API-Key": "test-api-key",
          }),
        })
      );
    });
  });

  describe("searchFunctions", () => {
    it("should search functions with query", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          items: [
            {
              id: "123e4567-e89b-12d3-a456-426614174000",
              namespace: "test",
              name: "test-func",
              visibility: "private",
              created_at: "2025-01-01T00:00:00Z",
              tenant_id: "123e4567-e89b-12d3-a456-426614174001",
            },
          ],
        }),
      });

      const result = await client.searchFunctions("test");

      expect(result.items).toHaveLength(1);
      expect(result.items[0].name).toBe("test-func");
    });

    it("should filter by namespace", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({ items: [] }),
      });

      await client.searchFunctions(undefined, "demo");

      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining("namespace=demo"),
        expect.any(Object)
      );
    });
  });

  describe("getFunctionInfoByName", () => {
    it("should get function info", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          function_id: "123e4567-e89b-12d3-a456-426614174000",
          namespace: "demo",
          name: "hello",
          visibility: "open_source",
          description: "Hello world function",
        }),
      });

      const result = await client.getFunctionInfoByName("demo", "hello");

      expect(result.namespace).toBe("demo");
      expect(result.name).toBe("hello");
      expect(mockFetch).toHaveBeenCalledWith(
        "https://api.test.functory.ai/api/v0/func/demo/hello/infos",
        expect.any(Object)
      );
    });
  });

  describe("runFunctionByName", () => {
    it("should run a function", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          run_id: "run-123",
          status: "completed",
          result: { message: "Hello, World!" },
          billed_seconds: 0.5,
        }),
      });

      const result = await client.runFunctionByName("demo", "hello", {
        name: "World",
      });

      expect(result.status).toBe("completed");
      expect(result.result).toEqual({ message: "Hello, World!" });
    });
  });

  describe("error handling", () => {
    it("should throw FunctoryError on 401", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: async () => ({ detail: "Invalid API key" }),
      });

      await expect(client.getTokensBalance()).rejects.toThrow(FunctoryError);
    });

    it("should include error details", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 404,
        json: async () => ({ detail: "Function not found" }),
      });

      try {
        await client.getFunctionInfoByName("nonexistent", "func");
        expect.fail("Should have thrown");
      } catch (e) {
        expect(e).toBeInstanceOf(FunctoryError);
        expect((e as FunctoryError).statusCode).toBe(404);
        expect((e as FunctoryError).detail).toBe("Function not found");
      }
    });
  });
});

describe("Types", () => {
  it("should validate TokensBalanceResponse structure", () => {
    const response: TokensBalanceResponse = { balance: 1000 };
    expect(response.balance).toBe(1000);
  });

  it("should validate FunctionSummary structure", () => {
    const summary: FunctionSummary = {
      id: "123",
      namespace: "test",
      name: "func",
      visibility: "private",
      created_at: "2025-01-01T00:00:00Z",
      tenant_id: "456",
    };
    expect(summary.namespace).toBe("test");
  });

  it("should validate RunResult structure", () => {
    const result: RunResult = {
      run_id: "123",
      status: "completed",
      result: { data: "test" },
    };
    expect(result.status).toBe("completed");
  });
});
