# Functory Lua SDK

Official Lua SDK for the Functory API.

## Dependencies

- LuaSocket
- dkjson

```bash
luarocks install luasocket
luarocks install dkjson
```

## Quick Start

```lua
local Functory = require("functory")

local client = Functory.new("your-api-key")

-- Get token balance
local balance = client:get_tokens_balance()
print("Balance: " .. balance.balance)

-- Search functions
local results = client:search_functions("hello")
for _, func in ipairs(results.items) do
    print(func.namespace .. "/" .. func.name)
end

-- Run a function
local result = client:run_function_by_name("demo", "hello-world", { message = "Hello!" })
print("Status: " .. result.status)
```

## License

MIT
