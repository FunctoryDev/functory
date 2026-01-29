# Functory PHP SDK

Official PHP SDK for the Functory API.

## Installation

```bash
composer require functory/sdk
```

## Quick Start

```php
<?php
require 'vendor/autoload.php';

use Functory\Sdk\FunctoryClient;

$client = new FunctoryClient('your-api-key');

// Get token balance
$balance = $client->getTokensBalance();
echo "Balance: " . $balance->balance . "\n";

// Search functions
$results = $client->searchFunctions(q: 'hello');
foreach ($results['items'] as $func) {
    echo $func['namespace'] . '/' . $func['name'] . "\n";
}

// Run a function
$result = $client->runFunctionByName('demo', 'hello-world', ['message' => 'Hello!']);
echo "Status: " . $result->status . "\n";
```

## License

MIT
