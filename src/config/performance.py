"""Performance optimization configuration"""

from cachetools import TTLCache
import os
from dotenv import load_dotenv

load_dotenv()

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

# LLM Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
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
