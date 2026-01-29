# Functory Python SDK

Official Python SDK for the Functory API.

## Installation

```bash
pip install functory-sdk
```

## Quick Start

```python
from functory_sdk import FunctoryClient

# Initialize the client
client = FunctoryClient(api_key="your-api-key")

# Get your token balance
balance = client.get_tokens_balance()
print(f"Balance: {balance.balance}")

# Search for functions
results = client.search_functions(q="image processing")
for func in results.items:
    print(f"{func.namespace}/{func.name}")

# Run a function
result = client.run_function_by_name(
    namespace="demo",
    name="hello-world",
    inputs={"message": "Hello!"}
)
print(f"Status: {result.status}")
print(f"Result: {result.result}")
```

## API Reference

### FunctoryClient

- `get_tokens_balance()` - Get your current token balance
- `search_functions(q=None, namespace=None, visibility=None)` - Search for functions
- `get_function_info_by_name(namespace, name, version=None)` - Get function details
- `run_function_by_name(namespace, name, inputs)` - Execute a function

## License

MIT
