# Functory Java SDK

Official Java SDK for the Functory API.

## Installation

Maven:
```xml
<dependency>
    <groupId>dev.functory</groupId>
    <artifactId>functory-sdk</artifactId>
    <version>0.1.0</version>
</dependency>
```

## Quick Start

```java
import dev.functory.sdk.*;

var client = new FunctoryClient("your-api-key");

// Get token balance
var balance = client.getTokensBalance();
System.out.println("Balance: " + balance.getBalance());

// Search functions
var results = client.searchFunctions("hello", null, null);
for (var func : results.getItems()) {
    System.out.println(func.getNamespace() + "/" + func.getName());
}
```

## License

MIT
