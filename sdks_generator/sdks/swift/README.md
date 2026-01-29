# Functory Swift SDK

Official Swift SDK for the Functory API.

## Installation

Swift Package Manager:
```swift
.package(url: "https://github.com/functory/functory-swift", from: "0.1.0")
```

## Quick Start

```swift
import FunctorySdk

let client = FunctoryClient(apiKey: "your-api-key")

// Get token balance
let balance = try await client.getTokensBalance()
print("Balance: \(balance.balance)")

// Search functions
let results = try await client.searchFunctions(q: "hello")
for func in results.items {
    print("\(func.namespace)/\(func.name)")
}

// Run a function
let result = try await client.runFunctionByName(
    namespace: "demo",
    name: "hello-world",
    inputs: ["message": "Hello!"]
)
print("Status: \(result.status)")
```

## License

MIT
