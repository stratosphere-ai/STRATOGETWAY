# Base image with vLLM installed
FROM vllm/vllm-openai:latest

WORKDIR /workspace

# Install additional dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app ./app

# Expose port
EXPOSE 8000

# Set entrypoint to our custom FastAPI app
# We use python -m app.main to run it
CMD ["python3", "-m", "app.main"]
