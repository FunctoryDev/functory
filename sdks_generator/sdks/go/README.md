# Functory Go SDK

Official Go SDK for the Functory API.

## Installation

```bash
go get github.com/functory/functory-go
```

## Quick Start

```go
package main

import (
    "context"
    "fmt"
    "log"

    "github.com/functory/functory-go"
)

func main() {
    // Initialize the client
    client := functory.NewClient("your-api-key")

    ctx := context.Background()

    // Get your token balance
    balance, err := client.GetTokensBalance(ctx)
    if err != nil {
        log.Fatal(err)
    }
    fmt.Printf("Balance: %d\n", balance.Balance)

    // Search for functions
    results, err := client.SearchFunctions(ctx, "image processing", "", "")
    if err != nil {
        log.Fatal(err)
    }
    for _, f := range results.Items {
        fmt.Printf("%s/%s\n", f.Namespace, f.Name)
    }

    // Run a function
    result, err := client.RunFunctionByName(ctx, "demo", "hello-world", map[string]interface{}{
        "message": "Hello!",
    })
    if err != nil {
        log.Fatal(err)
    }
    fmt.Printf("Status: %s\n", result.Status)
}
```

## API Reference

### Client Methods

- `GetTokensBalance(ctx)` - Get your current token balance
- `SearchFunctions(ctx, q, namespace, visibility)` - Search for functions
- `GetFunctionInfoByName(ctx, namespace, name, version)` - Get function details
- `RunFunctionByName(ctx, namespace, name, inputs)` - Execute a function

## License

MIT
