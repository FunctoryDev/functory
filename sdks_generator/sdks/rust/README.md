# Functory Rust SDK

Official Rust SDK for the Functory API.

## Installation

Add to your `Cargo.toml`:

```toml
[dependencies]
functory-sdk = "0.1"
```

## Quick Start

```rust
use functory_sdk::FunctoryClient;
use std::collections::HashMap;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    // Initialize the client
    let client = FunctoryClient::new("your-api-key");

    // Get your token balance
    let balance = client.get_tokens_balance().await?;
    println!("Balance: {}", balance.balance);

    // Search for functions
    let results = client.search_functions("image processing", "", "").await?;
    for func in results.items {
        println!("{}/{}", func.namespace, func.name);
    }

    // Run a function
    let mut inputs = HashMap::new();
    inputs.insert("message".to_string(), serde_json::json!("Hello!"));
    let result = client.run_function_by_name("demo", "hello-world", inputs).await?;
    println!("Status: {:?}", result.status);
    println!("Result: {:?}", result.result);

    Ok(())
}
```

## API Reference

### FunctoryClient Methods

- `get_tokens_balance()` - Get your current token balance
- `search_functions(q, namespace, visibility)` - Search for functions
- `get_function_info_by_name(namespace, name, version)` - Get function details
- `run_function_by_name(namespace, name, inputs)` - Execute a function

## License

MIT
