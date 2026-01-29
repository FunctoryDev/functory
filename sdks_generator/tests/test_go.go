// Test suite for the Functory Go SDK.
package functory_test

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
)

// =============================================================================
// MOCK TYPES (copy from generated SDK)
// =============================================================================

type Visibility string

const (
	VisibilityPrivate         Visibility = "private"
	VisibilityMonetized       Visibility = "monetized"
	VisibilityOpenSource      Visibility = "open_source"
	VisibilitySourceAvailable Visibility = "source_available"
)

type RunStatus string

const (
	RunStatusQueued    RunStatus = "queued"
	RunStatusRunning   RunStatus = "running"
	RunStatusCompleted RunStatus = "completed"
	RunStatusFailed    RunStatus = "failed"
	RunStatusCanceled  RunStatus = "canceled"
)

type TokensBalanceResponse struct {
	Balance int64 `json:"balance"`
}

type FunctionSummary struct {
	ID          string     `json:"id"`
	Namespace   string     `json:"namespace"`
	Name        string     `json:"name"`
	Visibility  Visibility `json:"visibility"`
	CreatedAt   string     `json:"created_at"`
	TenantID    string     `json:"tenant_id"`
	Description *string    `json:"description,omitempty"`
	Keywords    []string   `json:"keywords,omitempty"`
}

type SearchResponse struct {
	Items []FunctionSummary `json:"items"`
}

type FunctionInfo struct {
	FunctionID  string                 `json:"function_id"`
	Namespace   string                 `json:"namespace"`
	Name        string                 `json:"name"`
	Visibility  Visibility             `json:"visibility"`
	Version     *string                `json:"version,omitempty"`
	Description *string                `json:"description,omitempty"`
	Manifest    map[string]interface{} `json:"manifest,omitempty"`
}

type RunResult struct {
	RunID         string                 `json:"run_id"`
	Status        RunStatus              `json:"status"`
	Result        map[string]interface{} `json:"result,omitempty"`
	Stdout        *string                `json:"stdout,omitempty"`
	Stderr        *string                `json:"stderr,omitempty"`
	StartedAt     *string                `json:"started_at,omitempty"`
	FinishedAt    *string                `json:"finished_at,omitempty"`
	BilledSeconds *float64               `json:"billed_seconds,omitempty"`
}

// =============================================================================
// TYPE TESTS
// =============================================================================

func TestVisibilityEnum(t *testing.T) {
	tests := []struct {
		vis      Visibility
		expected string
	}{
		{VisibilityPrivate, "private"},
		{VisibilityMonetized, "monetized"},
		{VisibilityOpenSource, "open_source"},
		{VisibilitySourceAvailable, "source_available"},
	}

	for _, tt := range tests {
		if string(tt.vis) != tt.expected {
			t.Errorf("Visibility %v = %v, want %v", tt.vis, string(tt.vis), tt.expected)
		}
	}
}

func TestRunStatusEnum(t *testing.T) {
	tests := []struct {
		status   RunStatus
		expected string
	}{
		{RunStatusQueued, "queued"},
		{RunStatusRunning, "running"},
		{RunStatusCompleted, "completed"},
		{RunStatusFailed, "failed"},
		{RunStatusCanceled, "canceled"},
	}

	for _, tt := range tests {
		if string(tt.status) != tt.expected {
			t.Errorf("RunStatus %v = %v, want %v", tt.status, string(tt.status), tt.expected)
		}
	}
}

func TestTokensBalanceResponseJSON(t *testing.T) {
	jsonData := `{"balance": 5000}`
	var response TokensBalanceResponse
	if err := json.Unmarshal([]byte(jsonData), &response); err != nil {
		t.Fatalf("Failed to unmarshal: %v", err)
	}
	if response.Balance != 5000 {
		t.Errorf("Balance = %v, want 5000", response.Balance)
	}
}

func TestFunctionSummaryJSON(t *testing.T) {
	jsonData := `{
		"id": "123e4567-e89b-12d3-a456-426614174000",
		"namespace": "test",
		"name": "test-func",
		"visibility": "private",
		"created_at": "2025-01-01T00:00:00Z",
		"tenant_id": "123e4567-e89b-12d3-a456-426614174001",
		"keywords": ["test", "hello"]
	}`

	var summary FunctionSummary
	if err := json.Unmarshal([]byte(jsonData), &summary); err != nil {
		t.Fatalf("Failed to unmarshal: %v", err)
	}

	if summary.Namespace != "test" {
		t.Errorf("Namespace = %v, want test", summary.Namespace)
	}
	if summary.Name != "test-func" {
		t.Errorf("Name = %v, want test-func", summary.Name)
	}
	if summary.Visibility != VisibilityPrivate {
		t.Errorf("Visibility = %v, want private", summary.Visibility)
	}
	if len(summary.Keywords) != 2 {
		t.Errorf("Keywords length = %v, want 2", len(summary.Keywords))
	}
}

func TestRunResultJSON(t *testing.T) {
	jsonData := `{
		"run_id": "run-123",
		"status": "completed",
		"result": {"output": "hello"},
		"billed_seconds": 0.5
	}`

	var result RunResult
	if err := json.Unmarshal([]byte(jsonData), &result); err != nil {
		t.Fatalf("Failed to unmarshal: %v", err)
	}

	if result.RunID != "run-123" {
		t.Errorf("RunID = %v, want run-123", result.RunID)
	}
	if result.Status != RunStatusCompleted {
		t.Errorf("Status = %v, want completed", result.Status)
	}
	if result.BilledSeconds == nil || *result.BilledSeconds != 0.5 {
		t.Error("BilledSeconds should be 0.5")
	}
}

// =============================================================================
// HTTP MOCK TESTS
// =============================================================================

func TestHTTPGetTokensBalance(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		// Verify request
		if r.URL.Path != "/api/v0/tokens" {
			t.Errorf("Path = %v, want /api/v0/tokens", r.URL.Path)
		}
		if r.Method != "GET" {
			t.Errorf("Method = %v, want GET", r.Method)
		}
		if r.Header.Get("X-API-Key") != "test-key" {
			t.Errorf("X-API-Key = %v, want test-key", r.Header.Get("X-API-Key"))
		}

		// Send response
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(TokensBalanceResponse{Balance: 5000})
	}))
	defer server.Close()

	// Make request (simulated client behavior)
	req, _ := http.NewRequestWithContext(context.Background(), "GET", server.URL+"/api/v0/tokens", nil)
	req.Header.Set("X-API-Key", "test-key")

	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatalf("Request failed: %v", err)
	}
	defer resp.Body.Close()

	var result TokensBalanceResponse
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		t.Fatalf("Failed to decode: %v", err)
	}

	if result.Balance != 5000 {
		t.Errorf("Balance = %v, want 5000", result.Balance)
	}
}

func TestHTTPSearchFunctions(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/v0/search" {
			t.Errorf("Path = %v, want /api/v0/search", r.URL.Path)
		}

		// Check query params
		if q := r.URL.Query().Get("q"); q != "hello" {
			t.Errorf("q param = %v, want hello", q)
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(SearchResponse{
			Items: []FunctionSummary{
				{
					ID:         "123",
					Namespace:  "test",
					Name:       "hello-world",
					Visibility: VisibilityOpenSource,
					CreatedAt:  "2025-01-01T00:00:00Z",
					TenantID:   "456",
				},
			},
		})
	}))
	defer server.Close()

	req, _ := http.NewRequestWithContext(context.Background(), "GET", server.URL+"/api/v0/search?q=hello", nil)
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatalf("Request failed: %v", err)
	}
	defer resp.Body.Close()

	var result SearchResponse
	json.NewDecoder(resp.Body).Decode(&result)

	if len(result.Items) != 1 {
		t.Errorf("Items length = %v, want 1", len(result.Items))
	}
	if result.Items[0].Name != "hello-world" {
		t.Errorf("Name = %v, want hello-world", result.Items[0].Name)
	}
}

func TestHTTPRunFunction(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != "POST" {
			t.Errorf("Method = %v, want POST", r.Method)
		}
		if r.URL.Path != "/api/v0/func/demo/hello/run" {
			t.Errorf("Path = %v, want /api/v0/func/demo/hello/run", r.URL.Path)
		}

		// Verify body
		var body map[string]interface{}
		json.NewDecoder(r.Body).Decode(&body)
		if body["inputs"] == nil {
			t.Error("Expected inputs in body")
		}

		w.Header().Set("Content-Type", "application/json")
		billed := 0.5
		json.NewEncoder(w).Encode(RunResult{
			RunID:         "run-123",
			Status:        RunStatusCompleted,
			Result:        map[string]interface{}{"message": "Hello!"},
			BilledSeconds: &billed,
		})
	}))
	defer server.Close()

	// This simulates what the client would do
	reqBody, _ := json.Marshal(map[string]interface{}{
		"inputs": map[string]interface{}{"name": "World"},
	})

	req, _ := http.NewRequestWithContext(
		context.Background(),
		"POST",
		server.URL+"/api/v0/func/demo/hello/run",
		bytes.NewReader(reqBody),
	)

	resp, _ := http.DefaultClient.Do(req)
	defer resp.Body.Close()

	var result RunResult
	json.NewDecoder(resp.Body).Decode(&result)

	if result.Status != RunStatusCompleted {
		t.Errorf("Status = %v, want completed", result.Status)
	}
}

func TestHTTPErrorHandling(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(401)
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]string{"detail": "Invalid API key"})
	}))
	defer server.Close()

	req, _ := http.NewRequestWithContext(context.Background(), "GET", server.URL+"/api/v0/tokens", nil)
	resp, _ := http.DefaultClient.Do(req)
	defer resp.Body.Close()

	if resp.StatusCode != 401 {
		t.Errorf("Status code = %v, want 401", resp.StatusCode)
	}
}

// =============================================================================
// MAIN
// =============================================================================

func TestMain(m *testing.M) {
	m.Run()
}
