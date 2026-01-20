from prometheus_client import Counter, Histogram, Gauge

# Labels used across metrics
LABELS = ["model", "endpoint"]

# 1. Request Count
REQUEST_COUNT = Counter(
    "request_count_total", 
    "Total number of requests", 
    LABELS + ["status_code"]
)

# 2. Latency
REQUEST_LATENCY = Histogram(
    "request_latency_seconds", 
    "End-to-end request latency", 
    LABELS,
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0]
)

# 3. Time To First Token (TTFT)
TTFT = Histogram(
    "ttft_seconds", 
    "Time to first token", 
    LABELS,
    buckets=[0.01, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0]
)

# 4. Token Counters
TOKENS_IN = Counter(
    "tokens_in_total", 
    "Total prompt tokens processed", 
    LABELS
)
TOKENS_OUT = Counter(
    "tokens_out_total", 
    "Total generation tokens produced", 
    LABELS
)

# 5. Generation Speed (Tokens Per Second)
# Note: Since TPS is per-request, using a Histogram is often better to see distribution
TOKENS_PER_SECOND = Histogram(
    "tokens_per_second",
    "Generation speed in tokens/sec",
    LABELS,
    buckets=[5, 10, 20, 50, 100, 200]
)

# 6. Inflight Requests
INFLIGHT_REQUESTS = Gauge(
    "inflight_requests", 
    "Number of requests currently being processed", 
    ["model"]
)

# 7. Queue Length
QUEUE_LENGTH = Gauge(
    "queue_length", 
    "Number of requests waiting in vLLM queue", 
    ["model"]
)

# 8. GPU Metrics (Application layer approximation)
GPU_CACHE_USAGE = Gauge(
    "gpu_cache_usage_ratio",
    "KV Cache usage ratio (0.0 to 1.0)",
    ["model", "type"] # type=gpu or cpu
)
