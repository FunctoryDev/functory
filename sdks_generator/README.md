# Functory SDKs

Official SDKs for the [Functory](https://functory.dev) API - the serverless function marketplace.

## Available SDKs

| Language | Package | Install |
|----------|---------|---------|
| **Python** | `functory-sdk` | `pip install functory-sdk` |
| **TypeScript** | `@functory/sdk` | `npm install @functory/sdk` |
| **Go** | `github.com/FunctoryDev/sdks/sdks/go` | `go get github.com/FunctoryDev/sdks/sdks/go` |
| **Rust** | `functory-sdk` | `cargo add functory-sdk` |
| **C#** | `FunctorySdk` | `dotnet add package FunctorySdk` |
| **Java** | `dev.functory:functory-sdk` | Maven Central |
| **Kotlin** | `dev.functory:functory-sdk-kotlin` | Maven Central |
| **Swift** | `FunctorySdk` | Swift Package Manager |
| **PHP** | `functory/sdk` | `composer require functory/sdk` |
| **Ruby** | `functory_sdk` | `gem install functory_sdk` |
| **Dart** | `functory_sdk` | `dart pub add functory_sdk` |
| **Elixir** | `functory_sdk` | `{:functory_sdk, "~> 0.1.0"}` |
| **C++** | Header-only | Include from this repo |
| **Lua** | `functory` | `luarocks install functory` |

## Quick Start

### Python

```python
from functory_sdk import FunctoryClient

client = FunctoryClient("your-api-key")

# Search functions
results = client.search_functions(q="hello")
print(f"Found {results.total} functions")

# Run a function
result = client.run_function_by_name(
    namespace="demo",
    name="hello-world",
    inputs={"message": "Hello!"}
)
print(f"Result: {result.result}")
```

### TypeScript

```typescript
import { FunctoryClient } from '@functory/sdk';

const client = new FunctoryClient('your-api-key');

// Search functions
const results = await client.searchFunctions({ q: 'hello' });
console.log(`Found ${results.total} functions`);

// Run a function
const result = await client.runFunctionByName('demo', 'hello-world', {
  message: 'Hello!'
});
console.log(`Result: ${result.result}`);
```

### Go

```go
package main

import (
    "fmt"
    functory "github.com/FunctoryDev/sdks/sdks/go"
)

func main() {
    client := functory.NewClient("your-api-key")

    // Search functions
    results, _ := client.SearchFunctions("hello", "", "")
    fmt.Printf("Found %d functions\n", results.Total)

    // Run a function
    result, _ := client.RunFunctionByName("demo", "hello-world", map[string]any{
        "message": "Hello!",
    })
    fmt.Printf("Result: %v\n", result.Result)
}
```

### Rust

```rust
use functory_sdk::FunctoryClient;

#[tokio::main]
async fn main() {
    let client = FunctoryClient::new("your-api-key");

    // Search functions
    let results = client.search_functions(Some("hello"), None, None).await.unwrap();
    println!("Found {} functions", results.total);

    // Run a function
    let result = client.run_function_by_name(
        "demo",
        "hello-world",
        serde_json::json!({"message": "Hello!"})
    ).await.unwrap();
    println!("Result: {:?}", result.result);
}
```

## API Documentation

Full API documentation is available at [https://functory.dev/docs](https://functory.dev/docs)

## Getting an API Key

1. Sign up at [https://functory.dev](https://functory.dev)
2. Go to Settings > API Keys
3. Create a new API key

## Development

### Regenerating SDKs

The SDKs are auto-generated from the OpenAPI specification:

```bash
python generate.py
```

### Running Tests

```bash
python test_all.py
```

### Integration Tests

```bash
FUNCTORY_API_KEY=your-key python tests/integration_test.py
```

## License

MIT License - see [LICENSE](LICENSE) for details.

## Support

- Documentation: [https://functory.dev/docs](https://functory.dev/docs)
- Issues: [GitHub Issues](https://github.com/FunctoryDev/sdks/issues)
- Email: support@functory.ai
