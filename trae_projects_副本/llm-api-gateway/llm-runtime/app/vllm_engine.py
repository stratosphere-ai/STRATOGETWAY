import asyncio
import time
import uuid
import logging
from typing import AsyncGenerator, Dict, Any, Optional
from app.config import settings
from app.metrics import TTFT, TOKENS_IN, TOKENS_OUT, TOKENS_PER_SECOND, QUEUE_LENGTH, INFLIGHT_REQUESTS, GPU_CACHE_USAGE

logger = logging.getLogger("uvicorn")

class VLLMEngine:
    def __init__(self):
        self.model_id = settings.MODEL_ID
        self.is_mock = settings.MOCK_VLLM
        self.engine = None
        self.tokenizer = None
        
        if self.is_mock:
            logger.warning("⚠️ RUNNING IN MOCK MODE (No GPU required) ⚠️")
        else:
            try:
                from vllm import AsyncLLMEngine, AsyncEngineArgs, SamplingParams
                # Initialize vLLM
                engine_args = AsyncEngineArgs(
                    model=self.model_id,
                    tensor_parallel_size=settings.TENSOR_PARALLEL_SIZE,
                    max_model_len=settings.MAX_MODEL_LEN,
                    gpu_memory_utilization=settings.GPU_MEMORY_UTILIZATION,
                    trust_remote_code=True
                )
                self.engine = AsyncLLMEngine.from_engine_args(engine_args)
                logger.info(f"✅ vLLM Engine initialized for {self.model_id}")
            except ImportError:
                logger.error("❌ vLLM not found. Please install vllm or set MOCK_VLLM=true.")
                raise
            except Exception as e:
                logger.error(f"❌ Failed to initialize vLLM: {e}")
                # Fallback to mock if initialization fails (optional, but good for stability)
                if os.environ.get("FALLBACK_TO_MOCK_ON_ERROR") == "true":
                    logger.warning("⚠️ Falling back to MOCK mode due to initialization error")
                    self.is_mock = True
                else:
                    raise

    async def generate(self, prompt: str, sampling_params: Dict[str, Any], request_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Unified generation interface that yields chunks of data.
        Returns a dict containing:
        - text: generated text delta
        - finish_reason: if finished
        - usage: usage stats (only in final chunk)
        - ttft: time to first token (only in first chunk)
        """
        start_time = time.time()
        first_token_time = None
        
        INFLIGHT_REQUESTS.labels(model=self.model_id).inc()
        
        try:
            if self.is_mock:
                # --- MOCK GENERATION ---
                # Simulate TTFT
                await asyncio.sleep(0.5) 
                first_token_time = time.time()
                ttft = first_token_time - start_time
                TTFT.labels(model=self.model_id, endpoint="chat").observe(ttft)
                
                mock_response = " This is a mock response from the runtime layer."
                tokens = mock_response.split(" ")
                
                total_generated = 0
                for i, token in enumerate(tokens):
                    await asyncio.sleep(0.1) # Simulate generation time
                    chunk = " " + token if i > 0 else token
                    total_generated += 1
                    
                    yield {
                        "text": chunk,
                        "finish_reason": None,
                        "usage": None
                    }
                
                # Final chunk with usage
                prompt_tokens = len(prompt.split()) # Rough approximation
                completion_tokens = total_generated
                
                # Record Metrics
                TOKENS_IN.labels(model=self.model_id, endpoint="chat").inc(prompt_tokens)
                TOKENS_OUT.labels(model=self.model_id, endpoint="chat").inc(completion_tokens)
                
                duration = time.time() - start_time
                if duration > 0:
                    tps = completion_tokens / duration
                    TOKENS_PER_SECOND.labels(model=self.model_id, endpoint="chat").observe(tps)
                
                yield {
                    "text": "",
                    "finish_reason": "stop",
                    "usage": {
                        "prompt_tokens": prompt_tokens,
                        "completion_tokens": completion_tokens,
                        "total_tokens": prompt_tokens + completion_tokens
                    }
                }
                
            else:
                # --- REAL vLLM GENERATION ---
                from vllm import SamplingParams
                
                # Map dict to SamplingParams
                sp = SamplingParams(
                    temperature=sampling_params.get("temperature", 0.7),
                    top_p=sampling_params.get("top_p", 1.0),
                    max_tokens=sampling_params.get("max_tokens"),
                    n=1
                )
                
                results_generator = self.engine.generate(prompt, sp, request_id)
                
                previous_text = ""
                tokens_generated = 0
                prompt_tokens = 0
                
                async for request_output in results_generator:
                    # Calculate TTFT
                    if first_token_time is None:
                        first_token_time = time.time()
                        ttft = first_token_time - start_time
                        TTFT.labels(model=self.model_id, endpoint="chat").observe(ttft)
                        
                        # Capture prompt tokens on first output
                        if request_output.prompt_token_ids:
                            prompt_tokens = len(request_output.prompt_token_ids)
                    
                    # Get delta
                    current_text = request_output.outputs[0].text
                    delta_text = current_text[len(previous_text):]
                    previous_text = current_text
                    
                    finish_reason = request_output.outputs[0].finish_reason
                    
                    if delta_text:
                        tokens_generated += 1
                        yield {
                            "text": delta_text,
                            "finish_reason": finish_reason,
                            "usage": None
                        }
                        
                    if request_output.finished:
                        completion_tokens = len(request_output.outputs[0].token_ids)
                        
                        # Record Metrics
                        TOKENS_IN.labels(model=self.model_id, endpoint="chat").inc(prompt_tokens)
                        TOKENS_OUT.labels(model=self.model_id, endpoint="chat").inc(completion_tokens)
                        
                        duration = time.time() - start_time
                        if duration > 0:
                            tps = completion_tokens / duration
                            TOKENS_PER_SECOND.labels(model=self.model_id, endpoint="chat").observe(tps)

                        yield {
                            "text": "",
                            "finish_reason": request_output.outputs[0].finish_reason,
                            "usage": {
                                "prompt_tokens": prompt_tokens,
                                "completion_tokens": completion_tokens,
                                "total_tokens": prompt_tokens + completion_tokens
                            }
                        }

        finally:
            INFLIGHT_REQUESTS.labels(model=self.model_id).dec()

    async def get_stats(self):
        """Return system stats"""
        if self.is_mock:
            return {
                "num_running": 1,
                "num_waiting": 0,
                "gpu_cache_usage": 0.5
            }
        
        # Get vLLM stats
        stats = await self.engine.get_stats()
        # Update Prometheus Gauges
        QUEUE_LENGTH.labels(model=self.model_id).set(stats.num_waiting)
        # vLLM stats often include num_running, num_waiting, num_swapped
        # Also gpu_cache_usage_sys, gpu_cache_usage_gpu
        
        # Note: Accessing cache usage might require accessing private attributes or specific stat fields 
        # depending on vLLM version. Here we try standard fields.
        if hasattr(stats, "gpu_cache_usage_sys"):
             GPU_CACHE_USAGE.labels(model=self.model_id, type="cpu").set(stats.gpu_cache_usage_sys)
        if hasattr(stats, "gpu_cache_usage_gpu"):
             GPU_CACHE_USAGE.labels(model=self.model_id, type="gpu").set(stats.gpu_cache_usage_gpu)
             
        return stats

engine_wrapper = VLLMEngine()
