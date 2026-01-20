#!/bin/bash

echo "Testing with MOCK route (No API Key needed)..."
echo "Sending request to http://localhost:9080/v1/mock/chat/completions..."

curl -i -X POST http://localhost:9080/v1/mock/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "mock-gpt-3.5",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'

echo ""
echo ""
echo "---------------------------------------------------"
echo "✅ Request sent!"
echo "You should see a mock response above."
echo "Now check Grafana at http://localhost:3000 to see the metrics update."
echo "(It might take 15-30 seconds for Prometheus to scrape the data)"
