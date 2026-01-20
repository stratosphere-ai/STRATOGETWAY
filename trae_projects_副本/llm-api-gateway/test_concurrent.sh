#!/bin/bash

# Base URL
BASE_URL="http://localhost:9080"

# Routes to test
ROUTES=(
  "/v1/app_alpha/chat/completions"
  "/v1/app_beta/chat/completions"
  "/v1/app_gamma/chat/completions"
  "/v1/app_delta/chat/completions"
  "/v1/app_epsilon/chat/completions"
)

echo "🚀 Starting concurrent test for 5 different APIs..."

# Function to send request
send_request() {
  local route=$1
  local name=$(basename $(dirname $(dirname $route))) # extract app name like app_alpha
  
  # Send request in background
  curl -s -X POST "$BASE_URL$route" \
    -H 'Content-Type: application/json' \
    -d '{
      "messages": [{"role": "user", "content": "Hello concurrent world!"}]
    }' > /dev/null
    
  echo "✅ Request sent to $name"
}

# Loop to send multiple batches
for i in {1..5}; do
  echo "--- Batch $i ---"
  for route in "${ROUTES[@]}"; do
    send_request "$route" &
  done
  wait # Wait for parallel requests to finish before next batch (optional, but good for demo)
done

echo ""
echo "🎉 All requests sent!"
echo "Checking metrics..."
echo "---------------------------------------------------"

sleep 2 # Wait a bit for metrics to be recorded

# Check metrics
curl -s http://localhost:9091/apisix/prometheus/metrics | grep "llm_total_tokens" | grep "route_name"
