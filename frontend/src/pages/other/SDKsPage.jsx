// src/pages/other/SDKsPage.jsx
import React, { useState, useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { Page, cls } from "@/App";

// Syntax Highlighting
import hljs from 'highlight.js/lib/core';
import python from 'highlight.js/lib/languages/python';
import javascript from 'highlight.js/lib/languages/javascript';
import go from 'highlight.js/lib/languages/go';
import rust from 'highlight.js/lib/languages/rust';
import ruby from 'highlight.js/lib/languages/ruby';
import php from 'highlight.js/lib/languages/php';
import java from 'highlight.js/lib/languages/java';
import kotlin from 'highlight.js/lib/languages/kotlin';
import swift from 'highlight.js/lib/languages/swift';
import dart from 'highlight.js/lib/languages/dart';
import bash from 'highlight.js/lib/languages/bash';
import 'highlight.js/styles/atom-one-dark.css';

hljs.registerLanguage('python', python);
hljs.registerLanguage('javascript', javascript);
hljs.registerLanguage('typescript', javascript);
hljs.registerLanguage('go', go);
hljs.registerLanguage('rust', rust);
hljs.registerLanguage('ruby', ruby);
hljs.registerLanguage('php', php);
hljs.registerLanguage('java', java);
hljs.registerLanguage('kotlin', kotlin);
hljs.registerLanguage('swift', swift);
hljs.registerLanguage('dart', dart);
hljs.registerLanguage('bash', bash);

// Framer Motion
import { motion, useScroll, useTransform, useInView } from "framer-motion";

// Icons
import {
  Terminal, Copy, Check, ArrowRight, Key, Zap, Globe,
  ChevronRight, Search, FileJson, Download, ExternalLink,
  Book, Code2, Package, Layers, Shield, Clock, CheckCircle2
} from "lucide-react";

/* -------------------- Animation Constants -------------------- */
const EASE_OUT_EXPO = [0.16, 1, 0.3, 1];

const isFirefox = typeof navigator !== 'undefined' && navigator.userAgent.toLowerCase().includes('firefox');

const FADE_UP = {
  hidden: { opacity: 0, y: 40, ...(isFirefox ? {} : { filter: "blur(10px)" }) },
  visible: {
    opacity: 1,
    y: 0,
    ...(isFirefox ? {} : { filter: "blur(0px)" }),
    transition: { duration: 0.8, ease: EASE_OUT_EXPO }
  }
};

/* -------------------- SDK Data -------------------- */
const SDKS = [
  {
    id: "python",
    name: "Python",
    icon: "🐍",
    color: "from-blue-500 to-blue-600",
    installCmd: "pip install functory-sdk",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/python",
    docsUrl: "/docs/sdks/python",
    lang: "python",
    example: `from functory_sdk import FunctoryClient

# Initialize with your API key
client = FunctoryClient(api_key="your-api-key")

# Search for functions
results = client.search_functions(q="image processing")
for func in results.items:
    print(f"{func.namespace}/{func.name}")

# Run a function by namespace/name
result = client.run_function_by_name(
    namespace="demo",
    name="hello-world",
    inputs={"message": "Hello from Python!"}
)

print(f"Status: {result.status}")
print(f"Result: {result.result}")

# Run with file input
with open("input.pdf", "rb") as f:
    result = client.run_function_by_name(
        namespace="utils",
        name="pdf-to-text",
        files={"document": f}
    )`,
    features: ["Async support", "Type hints", "File uploads", "Streaming responses"],
  },
  {
    id: "typescript",
    name: "TypeScript / JavaScript",
    icon: "📘",
    color: "from-blue-400 to-cyan-500",
    installCmd: "npm install functory-sdk",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/typescript",
    docsUrl: "/docs/sdks/typescript",
    lang: "typescript",
    example: `import { FunctoryClient } from "functory-sdk";

// Initialize with your API key
const client = new FunctoryClient({ apiKey: "your-api-key" });

// Search for functions
const results = await client.searchFunctions("image processing");
for (const func of results.items) {
  console.log(\`\${func.namespace}/\${func.name}\`);
}

// Run a function by namespace/name
const result = await client.runFunctionByName(
  "demo",
  "hello-world",
  { message: "Hello from TypeScript!" }
);

console.log(\`Status: \${result.status}\`);
console.log(\`Result:\`, result.result);

// Run with file input (Node.js)
import fs from "fs";
const file = fs.readFileSync("input.pdf");
const fileResult = await client.runFunctionByName(
  "utils",
  "pdf-to-text",
  {},
  { document: file }
);`,
    features: ["Full TypeScript types", "Browser & Node.js", "Promise-based", "ESM & CJS"],
  },
  {
    id: "go",
    name: "Go",
    icon: "🐹",
    color: "from-cyan-500 to-teal-500",
    installCmd: "go get github.com/FunctoryDev/sdks/sdks/go",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/go",
    docsUrl: "/docs/sdks/go",
    lang: "go",
    example: `package main

import (
    "fmt"
    "github.com/FunctoryDev/sdks/sdks/go/functory"
)

func main() {
    // Initialize client
    client := functory.NewClient("your-api-key")

    // Search for functions
    results, _ := client.SearchFunctions("image processing")
    for _, fn := range results.Items {
        fmt.Printf("%s/%s\\n", fn.Namespace, fn.Name)
    }

    // Run a function
    result, err := client.RunFunctionByName(
        "demo",
        "hello-world",
        map[string]interface{}{
            "message": "Hello from Go!",
        },
    )
    if err != nil {
        panic(err)
    }

    fmt.Printf("Status: %s\\n", result.Status)
    fmt.Printf("Result: %v\\n", result.Result)
}`,
    features: ["Idiomatic Go", "Context support", "Streaming", "Zero dependencies"],
  },
  {
    id: "rust",
    name: "Rust",
    icon: "🦀",
    color: "from-orange-500 to-red-500",
    installCmd: "cargo add functory-sdk",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/rust",
    docsUrl: "/docs/sdks/rust",
    lang: "rust",
    example: `use functory_sdk::FunctoryClient;
use serde_json::json;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    // Initialize client
    let client = FunctoryClient::new("your-api-key");

    // Search for functions
    let results = client.search_functions("image processing").await?;
    for func in results.items {
        println!("{}/{}", func.namespace, func.name);
    }

    // Run a function
    let result = client.run_function_by_name(
        "demo",
        "hello-world",
        json!({ "message": "Hello from Rust!" }),
    ).await?;

    println!("Status: {}", result.status);
    println!("Result: {:?}", result.result);

    Ok(())
}`,
    features: ["Async/await", "Type-safe", "Serde integration", "Tokio runtime"],
  },
  {
    id: "ruby",
    name: "Ruby",
    icon: "💎",
    color: "from-red-500 to-pink-500",
    installCmd: "gem install functory_sdk",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/ruby",
    docsUrl: "/docs/sdks/ruby",
    lang: "ruby",
    example: `require 'functory_sdk'

# Initialize client
client = Functory::Client.new(api_key: 'your-api-key')

# Search for functions
results = client.search_functions(q: 'image processing')
results.items.each do |func|
  puts "#{func.namespace}/#{func.name}"
end

# Run a function
result = client.run_function_by_name(
  namespace: 'demo',
  name: 'hello-world',
  inputs: { message: 'Hello from Ruby!' }
)

puts "Status: #{result.status}"
puts "Result: #{result.result}"`,
    features: ["Ruby 3.0+", "Gem package", "File uploads", "Streaming"],
  },
  {
    id: "php",
    name: "PHP",
    icon: "🐘",
    color: "from-purple-500 to-indigo-500",
    installCmd: "composer require functory/sdk",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/php",
    docsUrl: "/docs/sdks/php",
    lang: "php",
    example: `<?php
require 'vendor/autoload.php';

use Functory\\Client;

// Initialize client
$client = new Client('your-api-key');

// Search for functions
$results = $client->searchFunctions('image processing');
foreach ($results->items as $func) {
    echo "{$func->namespace}/{$func->name}\\n";
}

// Run a function
$result = $client->runFunctionByName(
    'demo',
    'hello-world',
    ['message' => 'Hello from PHP!']
);

echo "Status: {$result->status}\\n";
echo "Result: " . json_encode($result->result) . "\\n";`,
    features: ["PHP 8.0+", "Composer", "PSR-18 HTTP", "Laravel compatible"],
  },
  {
    id: "java",
    name: "Java",
    icon: "☕",
    color: "from-amber-600 to-orange-600",
    installCmd: "// Maven\n<dependency>\n  <groupId>dev.functory</groupId>\n  <artifactId>sdk</artifactId>\n  <version>1.0.0</version>\n</dependency>",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/java",
    docsUrl: "/docs/sdks/java",
    lang: "java",
    example: `import dev.functory.FunctoryClient;
import java.util.Map;

public class Main {
    public static void main(String[] args) {
        // Initialize client
        FunctoryClient client = new FunctoryClient("your-api-key");

        // Search for functions
        var results = client.searchFunctions("image processing");
        for (var func : results.getItems()) {
            System.out.printf("%s/%s%n", func.getNamespace(), func.getName());
        }

        // Run a function
        var result = client.runFunctionByName(
            "demo",
            "hello-world",
            Map.of("message", "Hello from Java!")
        );

        System.out.printf("Status: %s%n", result.getStatus());
        System.out.printf("Result: %s%n", result.getResult());
    }
}`,
    features: ["Java 11+", "Maven/Gradle", "Reactive support", "Spring Boot starter"],
  },
  {
    id: "kotlin",
    name: "Kotlin",
    icon: "🎯",
    color: "from-violet-500 to-purple-600",
    installCmd: "implementation(\"dev.functory:sdk:1.0.0\")",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/kotlin",
    docsUrl: "/docs/sdks/kotlin",
    lang: "kotlin",
    example: `import dev.functory.FunctoryClient

suspend fun main() {
    // Initialize client
    val client = FunctoryClient("your-api-key")

    // Search for functions
    val results = client.searchFunctions("image processing")
    results.items.forEach { func ->
        println("\${func.namespace}/\${func.name}")
    }

    // Run a function
    val result = client.runFunctionByName(
        namespace = "demo",
        name = "hello-world",
        inputs = mapOf("message" to "Hello from Kotlin!")
    )

    println("Status: \${result.status}")
    println("Result: \${result.result}")
}`,
    features: ["Coroutines", "DSL builder", "Multiplatform", "Android support"],
  },
  {
    id: "swift",
    name: "Swift",
    icon: "🦅",
    color: "from-orange-500 to-amber-500",
    installCmd: "// Swift Package Manager\n.package(url: \"https://github.com/FunctoryDev/sdks\", from: \"1.0.0\")",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/swift",
    docsUrl: "/docs/sdks/swift",
    lang: "swift",
    example: `import FunctorySDK

// Initialize client
let client = FunctoryClient(apiKey: "your-api-key")

// Search for functions
let results = try await client.searchFunctions(query: "image processing")
for func in results.items {
    print("\\(func.namespace)/\\(func.name)")
}

// Run a function
let result = try await client.runFunctionByName(
    namespace: "demo",
    name: "hello-world",
    inputs: ["message": "Hello from Swift!"]
)

print("Status: \\(result.status)")
print("Result: \\(result.result)")`,
    features: ["Swift 5.5+", "async/await", "Codable", "iOS/macOS"],
  },
  {
    id: "dart",
    name: "Dart / Flutter",
    icon: "🎯",
    color: "from-sky-400 to-blue-500",
    installCmd: "dart pub add functory_sdk",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/dart",
    docsUrl: "/docs/sdks/dart",
    lang: "dart",
    example: `import 'package:functory_sdk/functory_sdk.dart';

void main() async {
  // Initialize client
  final client = FunctoryClient(apiKey: 'your-api-key');

  // Search for functions
  final results = await client.searchFunctions('image processing');
  for (final func in results.items) {
    print('\${func.namespace}/\${func.name}');
  }

  // Run a function
  final result = await client.runFunctionByName(
    namespace: 'demo',
    name: 'hello-world',
    inputs: {'message': 'Hello from Dart!'},
  );

  print('Status: \${result.status}');
  print('Result: \${result.result}');
}`,
    features: ["Null safety", "Flutter support", "Dio HTTP", "Code generation"],
  },
  {
    id: "csharp",
    name: "C#",
    icon: "🟣",
    color: "from-purple-600 to-violet-600",
    installCmd: "dotnet add package Functory.Sdk",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/csharp",
    docsUrl: "/docs/sdks/csharp",
    lang: "csharp",
    example: `using Functory;

// Initialize client
var client = new FunctoryClient("your-api-key");

// Search for functions
var results = await client.SearchFunctionsAsync("image processing");
foreach (var func in results.Items)
{
    Console.WriteLine($"{func.Namespace}/{func.Name}");
}

// Run a function
var result = await client.RunFunctionByNameAsync(
    "demo",
    "hello-world",
    new { message = "Hello from C#!" }
);

Console.WriteLine($"Status: {result.Status}");
Console.WriteLine($"Result: {result.Result}");`,
    features: [".NET 6+", "NuGet package", "Async/await", "LINQ support"],
  },
  {
    id: "cpp",
    name: "C++",
    icon: "⚡",
    color: "from-blue-600 to-indigo-600",
    installCmd: "// CMake\nfind_package(FunctorySDK REQUIRED)",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/cpp",
    docsUrl: "/docs/sdks/cpp",
    lang: "cpp",
    example: `#include <functory/client.hpp>
#include <iostream>

int main() {
    // Initialize client
    functory::Client client("your-api-key");

    // Search for functions
    auto results = client.search_functions("image processing");
    for (const auto& func : results.items) {
        std::cout << func.ns << "/" << func.name << std::endl;
    }

    // Run a function
    auto result = client.run_function_by_name(
        "demo",
        "hello-world",
        {{"message", "Hello from C++!"}}
    );

    std::cout << "Status: " << result.status << std::endl;
    std::cout << "Result: " << result.result << std::endl;

    return 0;
}`,
    features: ["C++17", "CMake", "Header-only option", "Cross-platform"],
  },
  {
    id: "elixir",
    name: "Elixir",
    icon: "💧",
    color: "from-purple-500 to-pink-500",
    installCmd: "# mix.exs\n{:functory_sdk, \"~> 1.0\"}",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/elixir",
    docsUrl: "/docs/sdks/elixir",
    lang: "elixir",
    example: `defmodule MyApp do
  alias Functory.Client

  def run do
    # Initialize client
    client = Client.new(api_key: "your-api-key")

    # Search for functions
    {:ok, results} = Client.search_functions(client, "image processing")
    Enum.each(results.items, fn func ->
      IO.puts("\#{func.namespace}/\#{func.name}")
    end)

    # Run a function
    {:ok, result} = Client.run_function_by_name(
      client,
      "demo",
      "hello-world",
      %{message: "Hello from Elixir!"}
    )

    IO.puts("Status: \#{result.status}")
    IO.puts("Result: \#{inspect(result.result)}")
  end
end`,
    features: ["OTP compatible", "Hex package", "Pattern matching", "Supervision trees"],
  },
  {
    id: "lua",
    name: "Lua",
    icon: "🌙",
    color: "from-blue-500 to-cyan-500",
    installCmd: "luarocks install functory-sdk",
    packageUrl: "https://github.com/FunctoryDev/sdks/tree/main/sdks/lua",
    docsUrl: "/docs/sdks/lua",
    lang: "lua",
    example: `local functory = require("functory")

-- Initialize client
local client = functory.Client.new("your-api-key")

-- Search for functions
local results = client:search_functions("image processing")
for _, func in ipairs(results.items) do
    print(func.namespace .. "/" .. func.name)
end

-- Run a function
local result = client:run_function_by_name(
    "demo",
    "hello-world",
    { message = "Hello from Lua!" }
)

print("Status: " .. result.status)
print("Result: " .. tostring(result.result))`,
    features: ["Lua 5.3+", "LuaRocks", "Coroutines", "Lightweight"],
  },
];

const REST_API_EXAMPLE = `# Search for functions
curl -X GET "https://api.functory.dev/v0/functions/search?q=image" \\
  -H "X-API-Key: $FUNCTORY_API_KEY"

# Get function details
curl -X GET "https://api.functory.dev/v0/functions/@demo/hello-world" \\
  -H "X-API-Key: $FUNCTORY_API_KEY"

# Run a function
curl -X POST "https://api.functory.dev/v0/functions/@demo/hello-world/run" \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: $FUNCTORY_API_KEY" \\
  -d '{"inputs": {"message": "Hello from cURL!"}}'

# Run with file upload
curl -X POST "https://api.functory.dev/v0/functions/@utils/pdf-to-text/run" \\
  -H "X-API-Key: $FUNCTORY_API_KEY" \\
  -F "inputs={}" \\
  -F "document=@input.pdf"`;

/* -------------------- Components -------------------- */

const GridPattern = () => {
  const { scrollYProgress } = useScroll();
  const opacity = useTransform(scrollYProgress, [0, 0.3], [1, 0]);

  return (
    <motion.div style={{ opacity }} className="absolute inset-0 -z-10 h-full w-full overflow-hidden">
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_80%_at_50%_-20%,rgba(0,0,0,0.03),transparent)]" />
      <div
        className="absolute h-full w-full"
        style={{
          backgroundImage: `
            linear-gradient(to right, rgba(0,0,0,0.04) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(0,0,0,0.04) 1px, transparent 1px)
          `,
          backgroundSize: '40px 40px',
          maskImage: 'radial-gradient(ellipse 80% 50% at 50% 0%, black 40%, transparent 100%)'
        }}
      />
    </motion.div>
  );
};

function CodeBlock({ code, language, filename }) {
  const [copied, setCopied] = useState(false);
  const [highlighted, setHighlighted] = useState("");

  useEffect(() => {
    try {
      const result = hljs.highlight(code, { language: language === "curl" ? "bash" : language });
      setHighlighted(result.value);
    } catch {
      setHighlighted(code);
    }
  }, [code, language]);

  const doCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = code;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy"); } catch {}
      document.body.removeChild(ta);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="rounded-xl border border-neutral-200 bg-white overflow-hidden shadow-sm">
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-neutral-100 bg-neutral-50/50">
        <div className="flex items-center gap-2 text-xs font-medium text-neutral-500">
          <Code2 size={14} />
          <span>{filename || language}</span>
        </div>
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={doCopy}
          className="flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-md text-neutral-500 hover:bg-neutral-100 hover:text-black transition-all"
        >
          {copied ? <Check size={12} className="text-emerald-500" /> : <Copy size={12} />}
          {copied ? "Copied!" : "Copy"}
        </motion.button>
      </div>
      <div className="bg-[#282c34] overflow-x-auto">
        <pre className="p-4 text-[13px] leading-relaxed">
          <code className="font-mono hljs" dangerouslySetInnerHTML={{ __html: highlighted }} />
        </pre>
      </div>
    </div>
  );
}

function SDKCard({ sdk, isActive, onClick }) {
  return (
    <motion.button
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className={cls(
        "group relative p-4 rounded-xl border text-left transition-all duration-300 w-full",
        isActive
          ? "bg-white border-black shadow-lg"
          : "bg-white border-neutral-200 hover:border-neutral-300 hover:shadow-md"
      )}
    >
      <div className={`absolute inset-0 bg-gradient-to-br ${sdk.color} opacity-0 group-hover:opacity-5 rounded-xl transition-opacity duration-300`} />
      <div className="relative z-10 flex items-center gap-3">
        <span className="text-2xl">{sdk.icon}</span>
        <div>
          <div className="font-semibold text-black">{sdk.name}</div>
          <div className="text-xs text-neutral-500 font-mono mt-0.5 truncate max-w-[180px]">
            {sdk.installCmd.split('\n')[0]}
          </div>
        </div>
      </div>
      {isActive && (
        <motion.div
          layoutId="activeIndicator"
          className="absolute right-3 top-1/2 -translate-y-1/2"
        >
          <ChevronRight size={16} className="text-black" />
        </motion.div>
      )}
    </motion.button>
  );
}

function SDKDetail({ sdk }) {
  const ref = useRef(null);
  const isInView = useInView(ref, { once: true });

  return (
    <motion.div
      ref={ref}
      key={sdk.id}
      initial={{ opacity: 0, y: 20 }}
      animate={isInView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, ease: EASE_OUT_EXPO }}
      className="space-y-6"
    >
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-3xl">{sdk.icon}</span>
          <div>
            <h2 className="text-xl font-bold text-black">{sdk.name} SDK</h2>
            <p className="text-sm text-neutral-500">Official Functory client library</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <a
            href={sdk.packageUrl}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-neutral-100 hover:bg-neutral-200 text-neutral-700 transition-colors"
          >
            <Package size={12} />
            Package
            <ExternalLink size={10} />
          </a>
        </div>
      </div>

      {/* Installation */}
      <div>
        <h3 className="text-sm font-semibold text-neutral-600 mb-2 flex items-center gap-2">
          <Terminal size={14} />
          Installation
        </h3>
        <CodeBlock code={sdk.installCmd} language="bash" filename="Terminal" />
      </div>

      {/* Features */}
      <div className="flex flex-wrap gap-2">
        {sdk.features.map((feature, i) => (
          <span
            key={i}
            className="inline-flex items-center gap-1.5 px-3 py-1 text-xs font-medium rounded-full bg-neutral-100 text-neutral-600"
          >
            <CheckCircle2 size={12} className="text-emerald-500" />
            {feature}
          </span>
        ))}
      </div>

      {/* Example */}
      <div>
        <h3 className="text-sm font-semibold text-neutral-600 mb-2 flex items-center gap-2">
          <Code2 size={14} />
          Example Usage
        </h3>
        <CodeBlock code={sdk.example} language={sdk.lang} filename={`example.${sdk.lang === "typescript" ? "ts" : sdk.lang}`} />
      </div>
    </motion.div>
  );
}

/* -------------------- Main Page -------------------- */

export default function SDKsPage() {
  const [activeSDK, setActiveSDK] = useState("python");
  const currentSDK = SDKS.find(s => s.id === activeSDK) || SDKS[0];

  return (
    <Page
      title="SDKs & API - Functory"
      description="Official SDKs and REST API documentation for integrating Functory functions into your applications."
    >
      <div className="relative min-h-screen bg-white">
        <GridPattern />

        <div className="max-w-7xl mx-auto px-6 pt-32 pb-24">
          {/* Hero */}
          <motion.div
            variants={FADE_UP}
            initial="hidden"
            animate="visible"
            className="text-center mb-16"
          >
            <motion.div
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              transition={{ delay: 0.2, type: "spring", stiffness: 200 }}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-neutral-100 text-sm font-medium text-neutral-700 mb-6"
            >
              <Code2 size={16} />
              Developer Documentation
            </motion.div>
            <h1 className="text-4xl md:text-6xl font-bold tracking-tight text-black mb-4">
              SDKs & API
            </h1>
            <p className="text-lg md:text-xl text-neutral-600 max-w-2xl mx-auto">
              Integrate Functory functions into any application with our official SDKs for{" "}
              <span className="font-semibold text-black">14+ languages</span> or use the REST API directly.
            </p>
          </motion.div>

          {/* Quick links */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3 }}
            className="flex flex-wrap justify-center gap-3 mb-16"
          >
            <Link to="/account/api-keys">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="flex items-center gap-2 px-5 py-2.5 rounded-full bg-black text-white font-medium text-sm hover:bg-neutral-800 transition-colors shadow-lg"
              >
                <Key size={16} />
                Get API Key
              </motion.button>
            </Link>
            <a href="/api-doc" target="_blank" rel="noreferrer">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="flex items-center gap-2 px-5 py-2.5 rounded-full bg-neutral-100 text-black font-medium text-sm hover:bg-neutral-200 transition-colors"
              >
                <FileJson size={16} />
                OpenAPI Spec
                <ExternalLink size={12} />
              </motion.button>
            </a>
          </motion.div>

          {/* Main content grid */}
          <div className="grid lg:grid-cols-[320px_1fr] gap-8">
            {/* Sidebar - SDK list */}
            <motion.div
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.4 }}
              className="space-y-3"
            >
              <h3 className="text-xs font-bold uppercase tracking-wider text-neutral-400 px-1 mb-4">
                Choose SDK
              </h3>
              {SDKS.map((sdk) => (
                <SDKCard
                  key={sdk.id}
                  sdk={sdk}
                  isActive={activeSDK === sdk.id}
                  onClick={() => setActiveSDK(sdk.id)}
                />
              ))}
            </motion.div>

            {/* Main content */}
            <motion.div
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.5 }}
              className="bg-neutral-50 rounded-2xl border border-neutral-200 p-6 md:p-8"
            >
              <SDKDetail sdk={currentSDK} />
            </motion.div>
          </div>

          {/* REST API Section */}
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6 }}
            className="mt-24"
          >
            <div className="text-center mb-10">
              <h2 className="text-2xl md:text-3xl font-bold text-black mb-3">REST API</h2>
              <p className="text-neutral-600 max-w-xl mx-auto">
                Prefer direct HTTP calls? Use our REST API with any language or tool.
              </p>
            </div>

            <div className="max-w-4xl mx-auto">
              <CodeBlock code={REST_API_EXAMPLE} language="bash" filename="Terminal (cURL)" />
            </div>

            <div className="flex justify-center mt-6">
              <a href="/api-doc" target="_blank" rel="noreferrer">
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  className="flex items-center gap-2 px-5 py-2.5 rounded-full bg-neutral-100 text-black font-medium text-sm hover:bg-neutral-200 transition-colors"
                >
                  <Book size={16} />
                  Full API Documentation
                  <ArrowRight size={14} />
                </motion.button>
              </a>
            </div>
          </motion.div>

          {/* API Key Section */}
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6 }}
            className="mt-24 max-w-3xl mx-auto"
          >
            <div className="p-8 rounded-2xl bg-gradient-to-br from-amber-50 to-orange-50 border border-amber-200">
              <div className="flex items-start gap-4">
                <div className="p-3 rounded-xl bg-amber-100">
                  <Key size={24} className="text-amber-600" />
                </div>
                <div className="flex-1">
                  <h3 className="text-xl font-bold text-amber-900 mb-2">Getting Started</h3>
                  <p className="text-amber-800 mb-4">
                    To use any SDK or the REST API, you need an API key from your Functory account.
                    API keys are free and give you access to all published functions.
                  </p>
                  <div className="flex flex-wrap gap-3">
                    <Link to="/account/api-keys">
                      <motion.button
                        whileHover={{ scale: 1.02 }}
                        whileTap={{ scale: 0.98 }}
                        className="flex items-center gap-2 px-5 py-2.5 rounded-full bg-amber-600 text-white font-medium text-sm hover:bg-amber-700 transition-colors shadow-md"
                      >
                        <Key size={16} />
                        Create API Key
                        <ArrowRight size={14} />
                      </motion.button>
                    </Link>
                  </div>
                </div>
              </div>
            </div>
          </motion.div>

          {/* Features grid */}
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.6 }}
            className="mt-24"
          >
            <h2 className="text-2xl font-bold text-black text-center mb-10">Why Use Functory SDKs?</h2>
            <div className="grid md:grid-cols-3 gap-6">
              {[
                {
                  icon: Zap,
                  title: "Type-Safe",
                  desc: "Full type definitions and IntelliSense support for better developer experience.",
                },
                {
                  icon: Shield,
                  title: "Secure",
                  desc: "API keys are never exposed in client-side code. Server-side calls recommended.",
                },
                {
                  icon: Clock,
                  title: "Async Support",
                  desc: "All SDKs support async/await patterns for non-blocking function calls.",
                },
                {
                  icon: Download,
                  title: "File Handling",
                  desc: "Built-in support for file uploads and downloading result files.",
                },
                {
                  icon: Layers,
                  title: "Streaming",
                  desc: "Stream responses for long-running functions with real-time output.",
                },
                {
                  icon: Globe,
                  title: "Cross-Platform",
                  desc: "Works on servers, browsers, mobile apps, and edge functions.",
                },
              ].map((feature, i) => (
                <motion.div
                  key={feature.title}
                  initial={{ opacity: 0, y: 20 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ delay: i * 0.1 }}
                  className="p-6 rounded-2xl bg-white border border-neutral-200 hover:border-neutral-300 hover:shadow-lg transition-all group"
                >
                  <div className="p-3 rounded-xl bg-neutral-100 w-fit mb-4 group-hover:bg-black group-hover:text-white transition-colors">
                    <feature.icon size={20} />
                  </div>
                  <h3 className="font-semibold text-black mb-2">{feature.title}</h3>
                  <p className="text-sm text-neutral-600">{feature.desc}</p>
                </motion.div>
              ))}
            </div>
          </motion.div>
        </div>
      </div>
    </Page>
  );
}
