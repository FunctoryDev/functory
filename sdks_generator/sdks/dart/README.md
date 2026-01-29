# Functory Dart SDK

Official Dart SDK for the Functory API.

## Installation

```yaml
dependencies:
  functory_sdk: ^0.1.0
```

## Quick Start

```dart
import 'package:functory_sdk/functory_sdk.dart';

void main() async {
  final client = FunctoryClient(apiKey: 'your-api-key');

  // Get token balance
  final balance = await client.getTokensBalance();
  print('Balance: ${balance.balance}');

  // Search functions
  final results = await client.searchFunctions(q: 'hello');
  for (final func in results.items) {
    print('${func.namespace}/${func.name}');
  }

  // Run a function
  final result = await client.runFunctionByName(
    namespace: 'demo',
    name: 'hello-world',
    inputs: {'message': 'Hello!'},
  );
  print('Status: ${result.status}');
}
```

## License

MIT
