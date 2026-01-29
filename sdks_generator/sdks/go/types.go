// Package functory provides a Go client for the Functory API.
//
// Auto-generated from OpenAPI spec.
package functory

import (
	"time"
)

// Visibility represents function visibility levels.
type Visibility string

const (
	VisibilityPrivate        Visibility = "private"
	VisibilityMonetized      Visibility = "monetized"
	VisibilityOpenSource     Visibility = "open_source"
	VisibilitySourceAvailable Visibility = "source_available"
)

// RunStatus represents run execution status.
type RunStatus string

const (
	RunStatusQueued    RunStatus = "queued"
	RunStatusRunning   RunStatus = "running"
	RunStatusCompleted RunStatus = "completed"
	RunStatusFailed    RunStatus = "failed"
	RunStatusCanceled  RunStatus = "canceled"
)

// TokensBalanceResponse represents the TokensBalanceResponse model.
type TokensBalanceResponse struct {
	Balance int64 `json:"balance"`
}

// SearchResponse represents the SearchResponse model.
type SearchResponse struct {
	Items []FunctionSummary `json:"items"`
}

// FunctionSummary represents the FunctionSummary model.
type FunctionSummary struct {
	ID string `json:"id"`
	Namespace string `json:"namespace"`
	Name string `json:"name"`
	Visibility Visibility `json:"visibility"`
	CreatedAt time.Time `json:"created_at"`
	TenantID string `json:"tenant_id"`
	Description string `json:"description,omitempty"`
	Keywords []interface{} `json:"keywords,omitempty"`
}

// FunctionInfo represents the FunctionInfo model.
type FunctionInfo struct {
	FunctionID string `json:"function_id"`
	Namespace string `json:"namespace"`
	Name string `json:"name"`
	Visibility Visibility `json:"visibility"`
	Version string `json:"version,omitempty"`
	Description string `json:"description,omitempty"`
	Manifest map[string]interface{} `json:"manifest,omitempty"`
}

// RunByNameRequest represents the RunByNameRequest model.
type RunByNameRequest struct {
	Inputs map[string]interface{} `json:"inputs"`
}

// RunResult represents the RunResult model.
type RunResult struct {
	RunID string `json:"run_id"`
	Status RunStatus `json:"status"`
	Result map[string]interface{} `json:"result,omitempty"`
	Stdout string `json:"stdout,omitempty"`
	Stderr string `json:"stderr,omitempty"`
	StartedAt *time.Time `json:"started_at,omitempty"`
	FinishedAt *time.Time `json:"finished_at,omitempty"`
	BilledSeconds *float64 `json:"billed_seconds,omitempty"`
}

