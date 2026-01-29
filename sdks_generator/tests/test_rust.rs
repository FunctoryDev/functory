//! Test suite for the Functory Rust SDK.
//!
//! Run with: cargo test

use serde::{Deserialize, Serialize};
use serde_json::json;

// =============================================================================
// MOCK TYPES (copy from generated SDK)
// =============================================================================

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Visibility {
    Private,
    Monetized,
    OpenSource,
    SourceAvailable,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum RunStatus {
    Queued,
    Running,
    Completed,
    Failed,
    Canceled,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TokensBalanceResponse {
    pub balance: i64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FunctionSummary {
    pub id: String,
    pub namespace: String,
    pub name: String,
    pub visibility: Visibility,
    pub created_at: String,
    pub tenant_id: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub description: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub keywords: Option<Vec<String>>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchResponse {
    pub items: Vec<FunctionSummary>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FunctionInfo {
    pub function_id: String,
    pub namespace: String,
    pub name: String,
    pub visibility: Visibility,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub version: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub description: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub manifest: Option<serde_json::Value>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RunResult {
    pub run_id: String,
    pub status: RunStatus,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub result: Option<serde_json::Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub stdout: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub stderr: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub started_at: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub finished_at: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub billed_seconds: Option<f64>,
}

// =============================================================================
// TYPE TESTS
// =============================================================================

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_visibility_serialization() {
        assert_eq!(
            serde_json::to_string(&Visibility::Private).unwrap(),
            "\"private\""
        );
        assert_eq!(
            serde_json::to_string(&Visibility::Monetized).unwrap(),
            "\"monetized\""
        );
        assert_eq!(
            serde_json::to_string(&Visibility::OpenSource).unwrap(),
            "\"open_source\""
        );
        assert_eq!(
            serde_json::to_string(&Visibility::SourceAvailable).unwrap(),
            "\"source_available\""
        );
    }

    #[test]
    fn test_visibility_deserialization() {
        assert_eq!(
            serde_json::from_str::<Visibility>("\"private\"").unwrap(),
            Visibility::Private
        );
        assert_eq!(
            serde_json::from_str::<Visibility>("\"open_source\"").unwrap(),
            Visibility::OpenSource
        );
    }

    #[test]
    fn test_run_status_serialization() {
        assert_eq!(
            serde_json::to_string(&RunStatus::Queued).unwrap(),
            "\"queued\""
        );
        assert_eq!(
            serde_json::to_string(&RunStatus::Completed).unwrap(),
            "\"completed\""
        );
    }

    #[test]
    fn test_tokens_balance_response() {
        let json_data = r#"{"balance": 5000}"#;
        let response: TokensBalanceResponse = serde_json::from_str(json_data).unwrap();
        assert_eq!(response.balance, 5000);
    }

    #[test]
    fn test_function_summary_deserialization() {
        let json_data = r#"{
            "id": "123e4567-e89b-12d3-a456-426614174000",
            "namespace": "test",
            "name": "test-func",
            "visibility": "private",
            "created_at": "2025-01-01T00:00:00Z",
            "tenant_id": "123e4567-e89b-12d3-a456-426614174001",
            "keywords": ["test", "hello"]
        }"#;

        let summary: FunctionSummary = serde_json::from_str(json_data).unwrap();
        assert_eq!(summary.namespace, "test");
        assert_eq!(summary.name, "test-func");
        assert_eq!(summary.visibility, Visibility::Private);
        assert_eq!(summary.keywords.unwrap().len(), 2);
    }

    #[test]
    fn test_function_summary_with_optional_fields() {
        let json_data = r#"{
            "id": "123",
            "namespace": "test",
            "name": "minimal",
            "visibility": "monetized",
            "created_at": "2025-01-01T00:00:00Z",
            "tenant_id": "456"
        }"#;

        let summary: FunctionSummary = serde_json::from_str(json_data).unwrap();
        assert!(summary.description.is_none());
        assert!(summary.keywords.is_none());
    }

    #[test]
    fn test_search_response() {
        let json_data = r#"{
            "items": [
                {
                    "id": "123",
                    "namespace": "demo",
                    "name": "hello",
                    "visibility": "open_source",
                    "created_at": "2025-01-01T00:00:00Z",
                    "tenant_id": "456"
                }
            ]
        }"#;

        let response: SearchResponse = serde_json::from_str(json_data).unwrap();
        assert_eq!(response.items.len(), 1);
        assert_eq!(response.items[0].name, "hello");
    }

    #[test]
    fn test_function_info() {
        let json_data = r#"{
            "function_id": "123e4567-e89b-12d3-a456-426614174000",
            "namespace": "demo",
            "name": "hello",
            "visibility": "open_source",
            "description": "Hello world function",
            "manifest": {"runtime": "python"}
        }"#;

        let info: FunctionInfo = serde_json::from_str(json_data).unwrap();
        assert_eq!(info.namespace, "demo");
        assert_eq!(info.name, "hello");
        assert!(info.manifest.is_some());
    }

    #[test]
    fn test_run_result_completed() {
        let json_data = r#"{
            "run_id": "run-123",
            "status": "completed",
            "result": {"message": "Hello, World!"},
            "billed_seconds": 0.5
        }"#;

        let result: RunResult = serde_json::from_str(json_data).unwrap();
        assert_eq!(result.run_id, "run-123");
        assert_eq!(result.status, RunStatus::Completed);
        assert!(result.result.is_some());
        assert_eq!(result.billed_seconds, Some(0.5));
    }

    #[test]
    fn test_run_result_queued() {
        let json_data = r#"{
            "run_id": "run-456",
            "status": "queued"
        }"#;

        let result: RunResult = serde_json::from_str(json_data).unwrap();
        assert_eq!(result.status, RunStatus::Queued);
        assert!(result.result.is_none());
    }

    #[test]
    fn test_run_result_failed_with_stderr() {
        let json_data = r#"{
            "run_id": "run-789",
            "status": "failed",
            "stderr": "Error: Something went wrong"
        }"#;

        let result: RunResult = serde_json::from_str(json_data).unwrap();
        assert_eq!(result.status, RunStatus::Failed);
        assert_eq!(result.stderr, Some("Error: Something went wrong".to_string()));
    }

    #[test]
    fn test_serialization_roundtrip() {
        let original = FunctionSummary {
            id: "123".to_string(),
            namespace: "test".to_string(),
            name: "roundtrip".to_string(),
            visibility: Visibility::Private,
            created_at: "2025-01-01T00:00:00Z".to_string(),
            tenant_id: "456".to_string(),
            description: Some("Test description".to_string()),
            keywords: Some(vec!["test".to_string()]),
        };

        let json = serde_json::to_string(&original).unwrap();
        let deserialized: FunctionSummary = serde_json::from_str(&json).unwrap();

        assert_eq!(deserialized.id, original.id);
        assert_eq!(deserialized.namespace, original.namespace);
        assert_eq!(deserialized.visibility, original.visibility);
    }

    #[test]
    fn test_request_body_format() {
        // Test that the request body format is correct
        let inputs = json!({
            "message": "Hello!",
            "count": 42
        });

        let body = json!({
            "inputs": inputs
        });

        let serialized = serde_json::to_string(&body).unwrap();
        assert!(serialized.contains("\"inputs\""));
        assert!(serialized.contains("\"message\""));
    }

    // =============================================================================
    // ERROR RESPONSE TESTS
    // =============================================================================

    #[derive(Debug, Deserialize)]
    struct ErrorResponse {
        detail: Option<String>,
    }

    #[test]
    fn test_error_response_parsing() {
        let json_data = r#"{"detail": "Not authenticated"}"#;
        let error: ErrorResponse = serde_json::from_str(json_data).unwrap();
        assert_eq!(error.detail, Some("Not authenticated".to_string()));
    }

    #[test]
    fn test_error_response_empty() {
        let json_data = r#"{}"#;
        let error: ErrorResponse = serde_json::from_str(json_data).unwrap();
        assert!(error.detail.is_none());
    }
}
