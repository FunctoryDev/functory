//! Functory SDK Client - Auto-generated from OpenAPI spec.

use reqwest::Client as HttpClient;
use serde::Deserialize;
use std::collections::HashMap;
use std::time::Duration;
use thiserror::Error;

use crate::types::*;

/// Functory API error.
#[derive(Error, Debug)]
pub enum FunctoryError {
    #[error("HTTP error: {0}")]
    Http(#[from] reqwest::Error),

    #[error("API error {status_code}: {detail}")]
    Api {
        status_code: u16,
        detail: String,
    },
}

/// Functory API client.
#[derive(Clone)]
pub struct FunctoryClient {
    api_key: String,
    base_url: String,
    client: HttpClient,
}

impl FunctoryClient {
    /// Create a new Functory client.
    pub fn new(api_key: impl Into<String>) -> Self {
        Self::with_base_url(api_key, "https://api.functory.ai")
    }

    /// Create a new client with a custom base URL.
    pub fn with_base_url(api_key: impl Into<String>, base_url: impl Into<String>) -> Self {
        let client = HttpClient::builder()
            .timeout(Duration::from_secs(120))
            .build()
            .expect("Failed to create HTTP client");

        Self {
            api_key: api_key.into(),
            base_url: base_url.into().trim_end_matches('/').to_string(),
            client,
        }
    }

    async fn request<T: for<'de> Deserialize<'de>>(
        &self,
        method: reqwest::Method,
        path: &str,
        query: &[(&str, &str)],
        body: Option<serde_json::Value>,
    ) -> Result<T, FunctoryError> {
        let url = format!("{}{}", self.base_url, path);

        let mut req = self.client
            .request(method, &url)
            .header("X-API-Key", &self.api_key)
            .header("Content-Type", "application/json");

        let filtered_query: Vec<_> = query.iter()
            .filter(|(_, v)| !v.is_empty())
            .copied()
            .collect();
        if !filtered_query.is_empty() {
            req = req.query(&filtered_query);
        }

        if let Some(body) = body {
            req = req.json(&body);
        }

        let response = req.send().await?;
        let status = response.status();

        if !status.is_success() {
            #[derive(Deserialize)]
            struct ErrorResponse {
                detail: Option<String>,
            }
            let error: ErrorResponse = response.json().await.unwrap_or(ErrorResponse { detail: None });
            return Err(FunctoryError::Api {
                status_code: status.as_u16(),
                detail: error.detail.unwrap_or_default(),
            });
        }

        Ok(response.json().await?)
    }

    /// Get token balance
    pub async fn get_tokens_balance(&self) -> Result<TokensBalanceResponse, FunctoryError> {
        let path = "/api/v0/tokens";
        let query: &[(&str, &str)] = &[];
        self.request(reqwest::Method::GET, path, query, None).await
    }

    /// Search functions
    pub async fn search_functions(&self, q: &str, namespace: &str, visibility: &str) -> Result<SearchResponse, FunctoryError> {
        let path = "/api/v0/search";
        let query: &[(&str, &str)] = &[("q", q), ("namespace", namespace), ("visibility", visibility)];
        self.request(reqwest::Method::GET, path, query, None).await
    }

    /// Manifest + description
    pub async fn get_function_info_by_name(&self, namespace: &str, name: &str, version: &str) -> Result<FunctionInfo, FunctoryError> {
        let path = format!("/api/v0/func/{namespace}/{name}/infos");
        let query: &[(&str, &str)] = &[("version", version)];
        self.request(reqwest::Method::GET, &path, query, None).await
    }

    /// Run by namespace/name (simplified)
    pub async fn run_function_by_name(&self, namespace: &str, name: &str, inputs: HashMap<String, serde_json::Value>) -> Result<RunResult, FunctoryError> {
        let path = format!("/api/v0/func/{namespace}/{name}/run");
        let query: &[(&str, &str)] = &[];
        let body = serde_json::json!({ "inputs": inputs });
        self.request(reqwest::Method::POST, &path, query, Some(body)).await
    }

}
