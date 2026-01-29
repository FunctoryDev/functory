#!/bin/bash
# Release script for Functory SDKs
# Usage: ./scripts/release.sh <version> [--testnet]
# Example: ./scripts/release.sh 1.0.0           # Live release
# Example: ./scripts/release.sh 1.0.0 --testnet # Beta release

set -e

VERSION=$1
TESTNET=$2

if [ -z "$VERSION" ]; then
    echo "Usage: ./scripts/release.sh <version> [--testnet]"
    echo "Example: ./scripts/release.sh 1.0.0"
    echo "Example: ./scripts/release.sh 1.0.0 --testnet"
    exit 1
fi

# Determine tag format
if [ "$TESTNET" == "--testnet" ] || [ "$TESTNET" == "--beta" ]; then
    TAG="v${VERSION}-beta.$(date +%Y%m%d%H%M)"
    echo "Creating TESTNET release: $TAG"
else
    TAG="v${VERSION}"
    echo "Creating LIVE release: $TAG"
fi

# Confirm
read -p "Are you sure you want to release $TAG? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Cancelled."
    exit 1
fi

# Regenerate SDKs to ensure they're up to date
echo "Regenerating SDKs..."
python generate.py

# Run tests
echo "Running tests..."
python test_all.py

# Git operations
echo "Creating git tag..."
git add -A
git commit -m "Release $TAG" || true  # May fail if nothing to commit
git tag -a "$TAG" -m "Release $TAG"

echo "Pushing to GitHub..."
git push origin main
git push origin "$TAG"

echo ""
echo "=========================================="
echo "Release $TAG created and pushed!"
echo "=========================================="
echo ""
echo "GitHub Actions will now publish to:"
if [ "$TESTNET" == "--testnet" ] || [ "$TESTNET" == "--beta" ]; then
    echo "  - TestPyPI (Python)"
    echo "  - npm with @beta tag (TypeScript)"
    echo "  - crates.io (Rust)"
    echo "  - NuGet preview (C#)"
    echo "  - etc."
else
    echo "  - PyPI (Python)"
    echo "  - npm (TypeScript)"
    echo "  - crates.io (Rust)"
    echo "  - NuGet (C#)"
    echo "  - Maven Central (Java, Kotlin)"
    echo "  - RubyGems (Ruby)"
    echo "  - pub.dev (Dart)"
    echo "  - Hex.pm (Elixir)"
    echo "  - LuaRocks (Lua)"
    echo "  - Packagist (PHP)"
fi
echo ""
echo "Monitor progress at: https://github.com/functory-dev/sdks/actions"
