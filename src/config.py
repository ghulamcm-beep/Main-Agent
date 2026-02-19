"""
Configuration management and MongoDB connection setup.
Includes performance optimization settings.
"""
import os
import logging
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from cachetools import TTLCache

# Load environment variables
load_dotenv()

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('agent.log')
    ]
)

logger = logging.getLogger(__name__)

# ============================================================
# PERFORMANCE OPTIMIZATION SETTINGS
# ============================================================

# Cache Configuration
CACHE_MAX_SIZE = int(os.getenv("CACHE_MAX_SIZE", "1000"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "7200"))  # 2 hours

# Global interview context cache
interview_cache: TTLCache = TTLCache(
    maxsize=CACHE_MAX_SIZE,
    ttl=CACHE_TTL_SECONDS
)

# Performance Targets
TARGET_AVG_LATENCY_MS = 320
TARGET_P95_LATENCY_MS = 500
TARGET_P99_LATENCY_MS = 600

TARGET_PROMPT_TOKENS_MIN = 1200
TARGET_PROMPT_TOKENS_MAX = 1500
TARGET_CACHE_HIT_RATE = 0.99  # 99%

# LLM Configuration (Optimized)
GEMINI_MODEL_CONVERSATION = "gemini-2.5-flash"
GEMINI_MODEL_EVALUATION = "gemini-1.5-pro"
GEMINI_MAX_OUTPUT_TOKENS = 150
GEMINI_TEMPERATURE = 0.7
GEMINI_TOP_P = 0.9

# Retry Configuration (Tenacity)
RETRY_MAX_ATTEMPTS = 3
RETRY_WAIT_MULTIPLIER = 1
RETRY_WAIT_MIN = 1
RETRY_WAIT_MAX = 10

# Prompt Optimization
MAX_CONVERSATION_HISTORY = 3  # Last 3 messages only

# Concise phase instructions (150 tokens total, down from 400)
PHASE_INSTRUCTIONS = {
    "INTRO": "Greet warmly. Ask about their background.",
    "EXPERIENCE": "Dive into past roles. Ask about specific projects and achievements.",
    "TECHNICAL": "Assess technical skills. Ask about technologies and problem-solving.",
    "BEHAVIORAL": "Evaluate soft skills. Ask about teamwork and challenges.",
    "CLOSING": "Wrap up. Ask if they have questions."
}

# ============================================================


class Config:
    """Application configuration"""

    # MongoDB
    MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    MONGODB_DB = os.getenv("MONGODB_DB", "interviews")

    # LLM Provider
    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")

    # OpenAI (for future)
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4-turbo")

    # Anthropic (for future)
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
    ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4")

    # TTS Service
    TTS_SERVICE_URL = os.getenv("TTS_SERVICE_URL", "http://localhost:8080/synthesize")

    # Safeguards
    SOFT_DURATION_LIMIT_MINUTES = int(os.getenv("SOFT_DURATION_LIMIT_MINUTES", "90"))
    HARD_DURATION_LIMIT_MINUTES = int(os.getenv("HARD_DURATION_LIMIT_MINUTES", "0"))  # 0 = disabled
    CONTEXT_WARNING_TOKENS = int(os.getenv("CONTEXT_WARNING_TOKENS", "150000"))
    CONTEXT_MAX_TOKENS = int(os.getenv("CONTEXT_MAX_TOKENS", "180000"))
    SILENCE_TIMEOUT_SECONDS = int(os.getenv("SILENCE_TIMEOUT_SECONDS", "180"))

    # Performance
    MAX_CONCURRENT_INTERVIEWS = int(os.getenv("MAX_CONCURRENT_INTERVIEWS", "50"))
    LLM_TIMEOUT_SECONDS = int(os.getenv("LLM_TIMEOUT_SECONDS", "10"))

    @classmethod
    def validate(cls):
        """Validate required configuration"""
        errors = []

        if not cls.MONGODB_URI:
            errors.append("MONGODB_URI is required")

        if cls.LLM_PROVIDER == "gemini" and not cls.GEMINI_API_KEY:
            errors.append("GEMINI_API_KEY is required when using Gemini provider")

        if cls.LLM_PROVIDER == "openai" and not cls.OPENAI_API_KEY:
            errors.append("OPENAI_API_KEY is required when using OpenAI provider")

        if cls.LLM_PROVIDER == "anthropic" and not cls.ANTHROPIC_API_KEY:
            errors.append("ANTHROPIC_API_KEY is required when using Anthropic provider")

        if errors:
            raise ValueError(f"Configuration errors: {', '.join(errors)}")

        logger.info(f"Configuration validated - using {cls.LLM_PROVIDER} provider")


class MongoDB:
    """MongoDB connection manager"""

    _client: AsyncIOMotorClient | None = None
    _db = None

    @classmethod
    async def connect(cls):
        """Connect to MongoDB"""
        if cls._client is None:
            cls._client = AsyncIOMotorClient(Config.MONGODB_URI)
            cls._db = cls._client[Config.MONGODB_DB]
            logger.info(f"Connected to MongoDB: {Config.MONGODB_DB}")

    @classmethod
    async def disconnect(cls):
        """Disconnect from MongoDB"""
        if cls._client:
            cls._client.close()
            cls._client = None
            cls._db = None
            logger.info("Disconnected from MongoDB")

    @classmethod
    def get_db(cls):
        """Get database instance"""
        if cls._db is None:
            raise RuntimeError("MongoDB not connected. Call MongoDB.connect() first")
        return cls._db

    @classmethod
    def get_collection(cls, name: str):
        """Get collection by name"""
        return cls.get_db()[name]
