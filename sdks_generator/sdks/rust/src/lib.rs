//! Functory SDK - Rust client for the Functory API.
//!
//! # Example
//!
//! ```rust,no_run
//! use functory_sdk::FunctoryClient;
//! use std::collections::HashMap;
//!
//! #[tokio::main]
//! async fn main() -> Result<(), Box<dyn std::error::Error>> {
//!     let client = FunctoryClient::new("your-api-key");
//!
//!     // Get token balance
//!     let balance = client.get_tokens_balance().await?;
//!     println!("Balance: {:?}", balance.balance);
//!
//!     // Search functions
//!     let results = client.search_functions("hello", "", "").await?;
//!     for func in results.items {
//!         println!("{}/{}", func.namespace, func.name);
//!     }
//!
//!     // Run a function
//!     let mut inputs = HashMap::new();
//!     inputs.insert("message".to_string(), serde_json::json!("Hello!"));
//!     let result = client.run_function_by_name("demo", "hello-world", inputs).await?;
//!     println!("Status: {:?}", result.status);
//!
//!     Ok(())
//! }
//! ```

pub mod client;
pub mod types;

pub use client::{FunctoryClient, FunctoryError};
pub use types::*;
