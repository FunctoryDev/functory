# Functory TypeScript SDK

Official TypeScript/JavaScript SDK for the Functory API.

## Installation

```bash
npm install functory-sdk
# or
yarn add functory-sdk
# or
pnpm add functory-sdk
```

## Quick Start

```typescript
import { FunctoryClient } from "functory-sdk";

// Initialize the client
const client = new FunctoryClient({ apiKey: "your-api-key" });

// Get your token balance
const balance = await client.getTokensBalance();
console.log(`Balance: ${balance.balance}`);

// Search for functions
const results = await client.searchFunctions("image processing");
for (const func of results.items) {
  console.log(`${func.namespace}/${func.name}`);
}

// Run a function
const result = await client.runFunctionByName("demo", "hello-world", {
  message: "Hello!",
});
console.log(`Status: ${result.status}`);
console.log(`Result:`, result.result);
```

## API Reference

### FunctoryClient

- `getTokensBalance()` - Get your current token balance
- `searchFunctions(q?, namespace?, visibility?)` - Search for functions
- `getFunctionInfoByName(namespace, name, version?)` - Get function details
- `runFunctionByName(namespace, name, inputs)` - Execute a function

## License

MIT
