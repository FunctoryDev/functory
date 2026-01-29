# Functory Kotlin SDK

Official Kotlin SDK for the Functory API.

## Installation

Gradle:
```kotlin
implementation("dev.functory:functory-sdk:0.1.0")
```

## Quick Start

```kotlin
import dev.functory.sdk.*

val client = FunctoryClient("your-api-key")

// Get token balance
val balance = client.getTokensBalance()
println("Balance: ${balance.balance}")

// Search functions
val results = client.searchFunctions(q = "hello")
results.items.forEach { println("${it.namespace}/${it.name}") }

// Run a function
val result = client.runFunctionByName("demo", "hello-world", mapOf("message" to "Hello!"))
println("Status: ${result.status}")
```

## License

MIT
