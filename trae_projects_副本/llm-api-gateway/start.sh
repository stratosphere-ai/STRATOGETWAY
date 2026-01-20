apisix_llm_total_tokens{...} 80apisix_llm_total_tokens{...} 80#!/bin/bash

# Ensure directories exist (redundant but safe)
mkdir -p apisix/conf apisix/plugins prometheus grafana/provisioning/datasources grafana/provisioning/dashboards

# Check if docker is running
if ! command -v docker >/dev/null 2>&1; then
  echo "Error: Docker is not installed."
  echo "Please install Docker Desktop for Mac: https://www.docker.com/products/docker-desktop/"
  exit 1
fi

if ! docker info > /dev/null 2>&1; then
  echo "Error: Docker is not running."
  echo "Please start Docker Desktop and try again."
  exit 1
fi

echo "Starting LLM API Gateway..."
docker-compose up -d

echo "Services started:"
echo "- APISIX Gateway: http://localhost:9080"
echo "- APISIX Metrics: http://localhost:9080/apisix/prometheus/metrics"
echo "- Prometheus: http://localhost:9090"
echo "- Grafana: http://localhost:3000 (admin/admin)"

echo ""
echo "To test the gateway (requires valid OpenAI key in header or change upstream):"
echo "curl -i -X POST http://localhost:9080/v1/chat/completions \\"
echo "  -H 'Content-Type: application/json' \\"
echo "  -H 'Authorization: Bearer YOUR_OPENAI_KEY' \\"
echo "  -d '{\"model\": \"gpt-3.5-turbo\", \"messages\": [{\"role\": \"user\", \"content\": \"Hello!\"}]}'"
