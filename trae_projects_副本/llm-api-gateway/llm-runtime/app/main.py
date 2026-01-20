import time
import uuid
import logging
import asyncio
from fastapi import FastAPI, Request, HTTPException, Security, Depends
from fastapi.security import APIKeyHeader
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.middleware.base import BaseHTTPMiddleware
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

from app.config import settings
from app.schemas import (
    ChatCompletionRequest, ChatCompletionResponse, 
    ChatCompletionStreamResponse, ChatCompletionResponseChoice,
    ChatCompletionStreamChoice, ChatMessage, DeltaMessage, Usage
)
from app.vllm_engine import engine_wrapper
from app.metrics import REQUEST_COUNT, REQUEST_LATENCY

# Setup Logging
logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] [Req:%(request_id)s] %(message)s",
)
logger = logging.getLogger("app")

# Context var for request_id (simplified for MVP using logger adapter or passing explicit arg)
# For this MVP, we'll manually include request_id in log messages

app = FastAPI(title="LLM Runtime MVP", version="0.1.0")

# --- Middleware ---

class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # Get or Generate Request ID
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id
        
        # Log Start
        logger.info(f"[Req:{request_id}] Started {request.method} {request.url.path}", extra={"request_id": request_id})
        
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception as e:
            status_code = 500
            logger.error(f"[Req:{request_id}] Failed: {str(e)}", extra={"request_id": request_id})
            raise e
        
        # Calculate Latency
        latency = time.time() - start_time
        
        # Record Metrics
        # Extract model from path or body is hard in middleware, so we use "unknown" or specific logic
        # For simple MVP, we label endpoints
        endpoint = request.url.path
        REQUEST_COUNT.labels(model=settings.MODEL_ID, endpoint=endpoint, status_code=status_code).inc()
        REQUEST_LATENCY.labels(model=settings.MODEL_ID, endpoint=endpoint).observe(latency)
        
        logger.info(f"[Req:{request_id}] Completed {status_code} in {latency:.4f}s", extra={"request_id": request_id})
        
        return response

app.add_middleware(MetricsMiddleware)

# --- Security ---

api_key_header = APIKeyHeader(name="X-Internal-Key", auto_error=False)

async def verify_internal_key(api_key: str = Security(api_key_header)):
    if not settings.INTERNAL_API_KEY:
        return # Auth disabled if no key set
        
    if api_key != settings.INTERNAL_API_KEY:
        raise HTTPException(
            status_code=403,
            detail="Invalid Internal API Key"
        )

# --- Routes ---

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    stats = await engine_wrapper.get_stats()
    return {
        "status": "healthy",
        "version": "0.1.0",
        "model": settings.MODEL_ID,
        "engine": "mock" if engine_wrapper.is_mock else "vllm",
        "uptime_seconds": time.time(), # Simplified
        "stats": stats if isinstance(stats, dict) else str(stats)
    }

@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    return StreamingResponse(
        content=generate_latest(), 
        media_type=CONTENT_TYPE_LATEST
    )

@app.post("/v1/chat/completions", dependencies=[Depends(verify_internal_key)])
async def chat_completions(request: Request, body: ChatCompletionRequest):
    request_id = request.state.request_id
    logger.info(f"[Req:{request_id}] Chat request for model {body.model}", extra={"request_id": request_id})

    # Prepare prompt (simplified: just joining content)
    # In real world, use tokenizer.apply_chat_template
    prompt = "\n".join([f"{m.role}: {m.content}" for m in body.messages])
    
    sampling_params = {
        "temperature": body.temperature,
        "top_p": body.top_p,
        "max_tokens": body.max_tokens
    }

    generator = engine_wrapper.generate(prompt, sampling_params, request_id)

    if body.stream:
        return StreamingResponse(
            stream_response_generator(generator, body.model, request_id),
            media_type="text/event-stream"
        )
    else:
        # Collect all chunks
        full_text = ""
        final_usage = None
        finish_reason = "stop"
        
        async for chunk in generator:
            full_text += chunk["text"]
            if chunk["usage"]:
                final_usage = chunk["usage"]
            if chunk["finish_reason"]:
                finish_reason = chunk["finish_reason"]
        
        response = ChatCompletionResponse(
            id=request_id,
            model=body.model,
            choices=[
                ChatCompletionResponseChoice(
                    index=0,
                    message=ChatMessage(role="assistant", content=full_text),
                    finish_reason=finish_reason
                )
            ],
            usage=Usage(**final_usage) if final_usage else Usage(prompt_tokens=0, completion_tokens=0, total_tokens=0)
        )
        return response

async def stream_response_generator(generator, model_id, request_id):
    """Yields SSE events"""
    async for chunk in generator:
        delta = DeltaMessage(content=chunk["text"])
        # If finished, send final empty delta with finish reason? 
        # OpenAI sends delta content usually, and final chunk has finish_reason
        
        choice = ChatCompletionStreamChoice(
            index=0,
            delta=delta,
            finish_reason=chunk["finish_reason"]
        )
        
        response = ChatCompletionStreamResponse(
            id=request_id,
            model=model_id,
            choices=[choice]
        )
        
        yield f"data: {response.model_dump_json()}\n\n"
        
        # If usage exists (final chunk), maybe send an extra event?
        # Some clients expect [DONE]
    
    yield "data: [DONE]\n\n"

# Background task to update periodic metrics
@app.on_event("startup")
async def startup_event():
    asyncio.create_task(update_metrics_loop())

async def update_metrics_loop():
    while True:
        try:
            await engine_wrapper.get_stats()
        except Exception as e:
            logger.error(f"Failed to update metrics: {e}")
        await asyncio.sleep(5)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=settings.PORT)
