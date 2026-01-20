#!/bin/bash

if [ -z "$1" ]; then
  echo "Usage: ./test_real.sh <YOUR_OPENAI_API_KEY>"
  echo "Example: ./test_real.sh sk-abcdef123456..."
  exit 1
fi

API_KEY=$1

echo "Testing with REAL OpenAI API..."
echo "Sending request to http://localhost:9080/v1/chat/completions..."

curl -i -X POST http://localhost:9080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $API_KEY" \
  -d '{
    "model": "gpt-3.5-turbo",
    "messages": [{"role": "user", "content": "Say hello to Trae!"}],
    "max_tokens": 10
  }'

echo ""
echo ""
echo "---------------------------------------------------"
echo "✅ Request sent!"
echo "Check Grafana at http://localhost:3000 to see the metrics update."
