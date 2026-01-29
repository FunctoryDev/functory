# Functory C# SDK

Official C# SDK for the Functory API.

## Installation

```bash
dotnet add package FunctorySdk
```

## Quick Start

```csharp
using FunctorySdk;

var client = new FunctoryClient("your-api-key");

// Get token balance
var balance = await client.GetTokensBalanceAsync();
Console.WriteLine($"Balance: {balance.Balance}");

// Search functions
var results = await client.SearchFunctionsAsync(q: "hello");
foreach (var func in results.Items)
{
    Console.WriteLine($"{func.Namespace}/{func.Name}");
}

// Run a function
var result = await client.RunFunctionByNameAsync(
    "demo", "hello-world",
    new Dictionary<string, object> { { "message", "Hello!" } });
Console.WriteLine($"Status: {result.Status}");
```

## License

MIT
