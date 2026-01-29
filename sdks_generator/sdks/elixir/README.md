# Functory Elixir SDK

Official Elixir SDK for the Functory API.

## Installation

```elixir
def deps do
  [{:functory_sdk, "~> 0.1.0"}]
end
```

## Quick Start

```elixir
client = FunctorySdk.Client.new("your-api-key")

# Get token balance
{:ok, balance} = FunctorySdk.Client.get_tokens_balance(client)
IO.puts("Balance: #{balance.balance}")

# Search functions
{:ok, results} = FunctorySdk.Client.search_functions(client, "hello")
Enum.each(results["items"], fn func ->
  IO.puts("#{func["namespace"]}/#{func["name"]}")
end)

# Run a function
{:ok, result} = FunctorySdk.Client.run_function_by_name(
  client, "demo", "hello-world", %{"message" => "Hello!"}
)
IO.puts("Status: #{result.status}")
```

## License

MIT
