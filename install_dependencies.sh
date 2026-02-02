#!/bin/bash
# Install dependencies for metrics server

echo "Installing Flask dependencies..."

# Try uv first
if command -v uv &> /dev/null; then
    echo "Using uv..."
    uv pip install flask flask-cors || pip3 install flask flask-cors
else
    echo "Using pip3..."
    pip3 install flask flask-cors
fi

echo "✅ Dependencies installed!"
echo ""
echo "Now run: uv run metrics_server.py"
