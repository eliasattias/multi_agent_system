#!/bin/bash
# Start the metrics server for viewing bot conversation metrics

echo "🚀 Starting Metrics Server..."
echo "📊 Open http://localhost:8080 in your browser"
echo "="

uv run metrics_server.py
