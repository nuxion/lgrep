#!/bin/bash
# Build lgrep binary using PyInstaller

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

# Ensure dependencies are installed
echo "Installing dependencies..."
pip install -e ".[dev]" --quiet

# Clean previous builds
echo "Cleaning previous builds..."
rm -rf build dist *.spec

# Build the binary
echo "Building binary with PyInstaller..."
pyinstaller \
    --onefile \
    --name lgrep \
    --clean \
    --noconfirm \
    src/lgrep/cli.py

# Check if build succeeded
if [ -f "dist/lgrep" ]; then
    echo ""
    echo "Build successful!"
    echo "Binary location: dist/lgrep"
    echo ""
    echo "Test it with: ./dist/lgrep --version"
else
    echo "Build failed!"
    exit 1
fi
