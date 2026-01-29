# Functory Ruby SDK

Official Ruby SDK for the Functory API.

## Installation

```bash
gem install functory_sdk
```

Or add to Gemfile:
```ruby
gem 'functory_sdk'
```

## Quick Start

```ruby
require 'functory_sdk'

client = FunctorySdk::Client.new(api_key: 'your-api-key')

# Get token balance
balance = client.get_tokens_balance
puts "Balance: #{balance.balance}"

# Search functions
results = client.search_functions(q: 'hello')
results['items'].each do |func|
  puts "#{func['namespace']}/#{func['name']}"
end

# Run a function
result = client.run_function_by_name(
  namespace: 'demo',
  name: 'hello-world',
  inputs: { message: 'Hello!' }
)
puts "Status: #{result.status}"
```

## License

MIT
