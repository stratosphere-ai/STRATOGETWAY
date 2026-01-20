import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Model Configuration
    MODEL_ID: str = os.getenv("MODEL_ID", "Qwen/Qwen2.5-7B-Instruct")
    TENSOR_PARALLEL_SIZE: int = int(os.getenv("TENSOR_PARALLEL_SIZE", "1"))
    MAX_MODEL_LEN: int = int(os.getenv("MAX_MODEL_LEN", "4096"))
    GPU_MEMORY_UTILIZATION: float = float(os.getenv("GPU_MEMORY_UTILIZATION", "0.9"))
    
    # Server Configuration
    PORT: int = int(os.getenv("PORT", "8000"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # Security
    INTERNAL_API_KEY: str = os.getenv("INTERNAL_API_KEY", "sk-internal-secret")
    
    # Dev/Test
    MOCK_VLLM: bool = os.getenv("MOCK_VLLM", "false").lower() == "true"

settings = Settings()
