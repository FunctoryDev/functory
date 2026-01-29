# Functory C++ SDK

Official C++ SDK for the Functory API.

## Dependencies

- libcurl
- nlohmann/json

## Installation

```cmake
add_subdirectory(functory_sdk)
target_link_libraries(your_target PRIVATE functory_sdk)
```

## Quick Start

```cpp
#include <functory/client.hpp>
#include <iostream>

int main() {
    functory::Client client("your-api-key");

    // Get token balance
    auto balance = client.get_tokens_balance();
    std::cout << "Balance: " << balance.balance << std::endl;

    // Search functions
    auto results = client.search_functions("hello");
    for (const auto& func : results.items) {
        std::cout << func.namespace_ << "/" << func.name << std::endl;
    }

    // Run a function
    auto result = client.run_function_by_name("demo", "hello-world", {{"message", "Hello!"}});
    std::cout << "Status: " << result.status << std::endl;

    return 0;
}
```

## License

MIT
