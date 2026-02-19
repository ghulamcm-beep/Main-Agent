# Performance Optimization - Implementation Tasks

## Overview

Detailed task breakdown for achieving <500ms response time (target: 240-320ms).
Tasks are organized by phase with dependencies clearly marked.

**Timeline**: 1-2 days
**Phases**: 3 phases (Setup → Core → Integration)

---

## Task Execution Order

```
PHASE 1: Setup & Dependencies
├── [1.1] Update requirements.txt
├── [1.2] Install new dependencies
├── [1.3] Verify installations
└── [1.4] Create configuration module

PHASE 2: Core Optimizations
├── [2.1] Integrate uvloop
├── [2.2] Migrate to google-genai SDK
├── [2.3] Replace json with orjson
├── [2.4] Implement cachetools cache
├── [2.5] Optimize prompt builder
├── [2.6] Add tenacity retry logic
└── [2.7] Integrate structlog

PHASE 3: Integration & Testing
├── [3.1] Update MongoDB Change Stream handler
├── [3.2] Implement async database operations
├── [3.3] Add performance monitoring
├── [3.4] Update tests
├── [3.5] Performance benchmark
└── [3.6] Documentation update
```

---

## Phase 1: Setup & Dependencies (30 minutes)

### Task 1.1: Update requirements.txt ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 5 minutes
**Dependencies**: None

**Acceptance Criteria:**
- [ ] Remove `google-generativeai>=0.8.0`
- [ ] Add `google-genai>=1.0.0`
- [ ] Add `uvloop>=0.20.0`
- [ ] Add `orjson>=3.10.0`
- [ ] Add `cachetools>=5.5.0`
- [ ] Add `tenacity>=9.0.0`
- [ ] Add `structlog>=24.4.0`
- [ ] Keep existing dependencies (motor, pydantic, aiohttp, etc.)

**Files Modified:**
- `requirements.txt`

**Test Plan:**
```bash
# Verify syntax
cat requirements.txt

# Check for duplicates
sort requirements.txt | uniq -d
```

---

### Task 1.2: Install New Dependencies ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 10 minutes
**Dependencies**: Task 1.1

**Acceptance Criteria:**
- [ ] All new packages installed successfully
- [ ] No version conflicts
- [ ] Virtual environment updated

**Commands:**
```bash
# Uninstall old SDK
pip uninstall google-generativeai -y

# Install new dependencies
pip install -r requirements.txt

# Verify installations
pip list | grep -E "google-genai|uvloop|orjson|cachetools|tenacity|structlog"
```

**Test Plan:**
```python
# Verify imports work
import google.genai
import uvloop
import orjson
import cachetools
import tenacity
import structlog

print("All imports successful!")
```

---

### Task 1.3: Verify Installations ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 5 minutes
**Dependencies**: Task 1.2

**Acceptance Criteria:**
- [ ] All packages import without errors
- [ ] Version numbers match requirements
- [ ] No missing dependencies

**Test Script:**
```python
# test_dependencies.py
import sys

try:
    import google.genai
    print(f"✓ google-genai: {google.genai.__version__}")
except ImportError as e:
    print(f"✗ google-genai: {e}")
    sys.exit(1)

try:
    import uvloop
    print(f"✓ uvloop: {uvloop.__version__}")
except ImportError as e:
    print(f"✗ uvloop: {e}")
    sys.exit(1)

try:
    import orjson
    print(f"✓ orjson: {orjson.__version__}")
except ImportError as e:
    print(f"✗ orjson: {e}")
    sys.exit(1)

try:
    import cachetools
    print(f"✓ cachetools: {cachetools.__version__}")
except ImportError as e:
    print(f"✗ cachetools: {e}")
    sys.exit(1)

try:
    import tenacity
    print(f"✓ tenacity: {tenacity.__version__}")
except ImportError as e:
    print(f"✗ tenacity: {e}")
    sys.exit(1)

try:
    import structlog
    print(f"✓ structlog: {structlog.__version__}")
except ImportError as e:
    print(f"✗ structlog: {e}")
    sys.exit(1)

print("\n✅ All dependencies verified!")
```

---

### Task 1.4: Create Configuration Module ✓
**Priority**: P1 (High)
**Estimated Time**: 10 minutes
**Dependencies**: Task 1.2

**Acceptance Criteria:**
- [ ] Configuration module created
- [ ] Cache settings defined
- [ ] Performance targets documented
- [ ] Environment variables loaded

**Files Created:**
- `src/config/performance.py`

**Implementation:**
```python
# src/config/performance.py
"""Performance optimization configuration"""

from cachetools import TTLCache
import os
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────────────
# Cache Configuration
# ─────────────────────────────────────────────────────
CACHE_MAX_SIZE = int(os.getenv("CACHE_MAX_SIZE", "1000"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "7200"))  # 2 hours

# Global interview context cache
interview_cache: TTLCache = TTLCache(
    maxsize=CACHE_MAX_SIZE,
    ttl=CACHE_TTL_SECONDS
)

# ─────────────────────────────────────────────────────
# Performance Targets
# ─────────────────────────────────────────────────────
TARGET_AVG_LATENCY_MS = 320
TARGET_P95_LATENCY_MS = 500
TARGET_P99_LATENCY_MS = 600

TARGET_PROMPT_TOKENS_MIN = 1200
TARGET_PROMPT_TOKENS_MAX = 1500

TARGET_CACHE_HIT_RATE = 0.99  # 99%

# ─────────────────────────────────────────────────────
# LLM Configuration
# ─────────────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL_CONVERSATION = "gemini-2.5-flash"
GEMINI_MODEL_EVALUATION = "gemini-1.5-pro"

GEMINI_MAX_OUTPUT_TOKENS = 150
GEMINI_TEMPERATURE = 0.7
GEMINI_TOP_P = 0.9

# ─────────────────────────────────────────────────────
# Retry Configuration (Tenacity)
# ─────────────────────────────────────────────────────
RETRY_MAX_ATTEMPTS = 3
RETRY_WAIT_MULTIPLIER = 1
RETRY_WAIT_MIN = 1
RETRY_WAIT_MAX = 10

# ─────────────────────────────────────────────────────
# Prompt Optimization
# ─────────────────────────────────────────────────────
MAX_CONVERSATION_HISTORY = 3  # Last 3 messages only

# Concise phase instructions
PHASE_INSTRUCTIONS = {
    "INTRO": "Greet warmly. Ask about their background.",
    "EXPERIENCE": "Dive into past roles. Ask about specific projects and achievements.",
    "TECHNICAL": "Assess technical skills. Ask about technologies and problem-solving.",
    "BEHAVIORAL": "Evaluate soft skills. Ask about teamwork and challenges.",
    "CLOSING": "Wrap up. Ask if they have questions."
}
```

**Test Plan:**
```python
from src.config.performance import (
    interview_cache,
    TARGET_AVG_LATENCY_MS,
    GEMINI_MODEL_CONVERSATION
)

assert interview_cache.maxsize == 1000
assert TARGET_AVG_LATENCY_MS == 320
assert GEMINI_MODEL_CONVERSATION == "gemini-2.5-flash"
print("✅ Configuration module working!")
```

---

## Phase 2: Core Optimizations (3-4 hours)

### Task 2.1: Integrate uvloop ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 15 minutes
**Dependencies**: Task 1.2

**Acceptance Criteria:**
- [ ] uvloop set as default event loop policy
- [ ] Agent starts with uvloop
- [ ] No compatibility issues with existing async code

**Files Modified:**
- `src/main.py`

**Implementation:**
```python
# src/main.py (top of file)
import asyncio
import uvloop

# Set uvloop as default event loop policy
asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())

# ... rest of imports and code ...

if __name__ == "__main__":
    logger.info("starting_agent_with_uvloop")
    asyncio.run(main())
```

**Test Plan:**
```python
import asyncio
import uvloop

# Verify uvloop is active
loop = asyncio.get_event_loop()
print(f"Event loop type: {type(loop)}")
assert "uvloop" in str(type(loop)).lower()
print("✅ uvloop integrated!")
```

---

### Task 2.2: Migrate to google-genai SDK ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 60 minutes
**Dependencies**: Task 1.2

**Acceptance Criteria:**
- [ ] Old `google.generativeai` imports removed
- [ ] New `google.genai` SDK integrated
- [ ] Async methods used correctly
- [ ] Error handling updated
- [ ] Tests passing

**Files Modified:**
- `src/agent/llm.py` (or equivalent)
- Any files importing old SDK

**Implementation:**
```python
# src/agent/llm.py (NEW)
from google import genai
from google.genai import types
from src.config.performance import (
    GEMINI_API_KEY,
    GEMINI_MODEL_CONVERSATION,
    GEMINI_MAX_OUTPUT_TOKENS,
    GEMINI_TEMPERATURE,
    GEMINI_TOP_P
)
import structlog
import time

logger = structlog.get_logger()

class GeminiClient:
    """Gemini API client using new google-genai SDK"""

    def __init__(self):
        self.client = genai.Client(api_key=GEMINI_API_KEY)
        self.model = GEMINI_MODEL_CONVERSATION

    async def generate_response(
        self,
        prompt: str,
        max_tokens: int = GEMINI_MAX_OUTPUT_TOKENS
    ) -> str:
        """Generate response using new async SDK"""

        start_time = time.perf_counter()

        try:
            logger.debug("gemini_request_starting", model=self.model)

            # New SDK async call
            response = await self.client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=max_tokens,
                    temperature=GEMINI_TEMPERATURE,
                    top_p=GEMINI_TOP_P
                )
            )

            # Extract text
            response_text = response.text

            # Calculate latency
            latency_ms = (time.perf_counter() - start_time) * 1000

            logger.info(
                "gemini_response_received",
                latency_ms=round(latency_ms, 2),
                response_length=len(response_text),
                model=self.model
            )

            return response_text

        except Exception as e:
            logger.error(
                "gemini_api_error",
                error=str(e),
                error_type=type(e).__name__,
                exc_info=True
            )
            raise

# Global client instance
gemini_client = GeminiClient()
```

**Test Plan:**
```python
# Test new SDK
import asyncio
from src.agent.llm import gemini_client

async def test_gemini():
    response = await gemini_client.generate_response("Say hello")
    assert len(response) > 0
    print(f"✅ Gemini response: {response}")

asyncio.run(test_gemini())
```

---

### Task 2.3: Replace json with orjson ✓
**Priority**: P1 (High)
**Estimated Time**: 30 minutes
**Dependencies**: Task 1.2

**Acceptance Criteria:**
- [ ] All `import json` replaced with `import orjson`
- [ ] All `json.loads()` replaced with `orjson.loads()`
- [ ] All `json.dumps()` replaced with `orjson.dumps()`
- [ ] Byte handling correct (orjson returns bytes)

**Files Modified:**
- All files using `json` module

**Implementation:**
```python
# Find all json usage
# grep -r "import json" src/

# Replace pattern:
# OLD:
import json
data = json.loads(json_string)
json_string = json.dumps(data)

# NEW:
import orjson
data = orjson.loads(json_bytes)  # Input can be str or bytes
json_bytes = orjson.dumps(data)   # Returns bytes
json_string = orjson.dumps(data).decode()  # If string needed
```

**Example:**
```python
# src/agent/validators.py (example)
import orjson

def validate_response(response_text: str) -> str:
    """Validate and sanitize response"""

    # Parse as JSON if needed (faster with orjson)
    try:
        # Assuming response might be JSON
        data = orjson.loads(response_text)
        # ... validation logic ...
        return orjson.dumps(data).decode()
    except:
        # Plain text response
        return response_text.strip()
```

**Test Plan:**
```python
import orjson
import time

# Benchmark
data = {"test": "data" * 1000}

start = time.perf_counter()
for _ in range(1000):
    s = orjson.dumps(data)
    d = orjson.loads(s)
orjson_time = time.perf_counter() - start

import json
start = time.perf_counter()
for _ in range(1000):
    s = json.dumps(data)
    d = json.loads(s)
json_time = time.perf_counter() - start

speedup = json_time / orjson_time
print(f"orjson is {speedup:.1f}x faster")
assert speedup > 3  # Should be 5-10x faster
print("✅ orjson working!")
```

---

### Task 2.4: Implement cachetools Cache ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 45 minutes
**Dependencies**: Task 1.4

**Acceptance Criteria:**
- [ ] InterviewContext dataclass created
- [ ] load_interview_context() function implemented
- [ ] Cache hit/miss tracking
- [ ] TTL and maxsize working correctly

**Files Created:**
- `src/cache/interview_cache.py`

**Implementation:**
```python
# src/cache/interview_cache.py
from dataclasses import dataclass
from typing import List
from datetime import datetime
from bson import ObjectId
import asyncio
import structlog

from src.config.performance import interview_cache, MAX_CONVERSATION_HISTORY
from src.database.connection import db

logger = structlog.get_logger()

@dataclass
class InterviewContext:
    """Cached interview context (loaded once per interview)"""
    interview_id: str
    candidate_name: str
    candidate_cv: str          # Full CV (800 tokens)
    job_summary: str           # Optimized JD (300 tokens)
    company_summary: str       # Brief company (50 tokens)
    phase: str
    turn_count: int
    conversation_history: List[str]
    current_summary: str
    started_at: datetime

    def update_conversation(self, message: str):
        """Add message to history, keep last N only"""
        self.conversation_history.append(message)
        if len(self.conversation_history) > MAX_CONVERSATION_HISTORY:
            self.conversation_history = self.conversation_history[-MAX_CONVERSATION_HISTORY:]

async def load_interview_context(interview_id: str) -> InterviewContext:
    """Load context ONCE and cache in memory"""

    # Check cache first (0ms if hit)
    if interview_id in interview_cache:
        logger.debug("cache_hit", interview_id=interview_id)
        return interview_cache[interview_id]

    # Cache miss - load from MongoDB (70-140ms, happens ONCE)
    logger.info("cache_miss_loading", interview_id=interview_id)

    # Parallel queries (faster than sequential)
    interview, candidate, job, company, recent_msgs = await asyncio.gather(
        db.interviews.find_one({"_id": ObjectId(interview_id)}),
        db.candidates.find_one({"_id": ...}),  # From interview.candidate_id
        db.jobs.find_one({"_id": ...}),        # From interview.job_id
        db.companies.find_one({"_id": ...}),   # From interview.company_id
        db.transcripts.find(
            {"interview_id": ObjectId(interview_id)}
        ).sort("timestamp", -1).limit(MAX_CONVERSATION_HISTORY).to_list(MAX_CONVERSATION_HISTORY)
    )

    # Build context
    context = InterviewContext(
        interview_id=interview_id,
        candidate_name=candidate["name"],
        candidate_cv=candidate["cv_text"],              # FULL 800 tokens
        job_summary=job["requirements_summary"],        # OPTIMIZED 300 tokens
        company_summary=company["company_summary"],     # BRIEF 50 tokens
        phase=interview["phase"],
        turn_count=interview["turn_count"],
        conversation_history=[m["text"] for m in reversed(recent_msgs)],
        current_summary=interview.get("current_summary", ""),
        started_at=interview["started_at"]
    )

    # Cache it (TTL = 2 hours, auto-cleanup)
    interview_cache[interview_id] = context

    logger.info(
        "context_cached",
        interview_id=interview_id,
        cache_size=len(interview_cache)
    )

    return context

def clear_interview_cache(interview_id: str):
    """Clear cache when interview ends"""
    if interview_id in interview_cache:
        del interview_cache[interview_id]
        logger.info("cache_cleared", interview_id=interview_id)

def get_cache_stats():
    """Get cache statistics"""
    return {
        "size": len(interview_cache),
        "maxsize": interview_cache.maxsize,
        "ttl": interview_cache.ttl
    }
```

**Test Plan:**
```python
from src.cache.interview_cache import load_interview_context, get_cache_stats
import asyncio

async def test_cache():
    # First load (cache miss)
    ctx1 = await load_interview_context("test_id")
    stats1 = get_cache_stats()
    assert stats1["size"] == 1

    # Second load (cache hit)
    ctx2 = await load_interview_context("test_id")
    assert ctx1 is ctx2  # Same object

    print("✅ Cache working!")

asyncio.run(test_cache())
```

---

### Task 2.5: Optimize Prompt Builder ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 45 minutes
**Dependencies**: Task 2.3, Task 2.4

**Acceptance Criteria:**
- [ ] Prompt size reduced to 1200-1500 tokens
- [ ] Full CV maintained (800 tokens)
- [ ] JD optimized (300 tokens)
- [ ] Company summary brief (50 tokens)
- [ ] Last 3 messages only

**Files Modified:**
- `src/agent/prompt_builder.py`

**Implementation:**
```python
# src/agent/prompt_builder.py
import structlog
from src.cache.interview_cache import InterviewContext
from src.config.performance import PHASE_INSTRUCTIONS

logger = structlog.get_logger()

async def build_optimized_prompt(
    context: InterviewContext,
    candidate_message: str
) -> str:
    """Build prompt with optimized structure (1200-1500 tokens)"""

    # Phase-specific system instructions (concise)
    system_instruction = PHASE_INSTRUCTIONS[context.phase]

    # Build prompt parts
    prompt_parts = [
        # System (150 tokens)
        f"You are a professional interviewer for {context.company_summary}.",
        f"Current Phase: {context.phase}",
        f"Instructions: {system_instruction}",

        # Job requirements (300 tokens, optimized)
        f"Job Requirements:\n{context.job_summary}",

        # Candidate CV (800 tokens, FULL for personalization)
        f"Candidate: {context.candidate_name}",
        f"Background:\n{context.candidate_cv}",

        # Recent conversation (200 tokens, last 3 messages)
        "Recent Conversation:",
    ]

    # Add conversation history
    for i, msg in enumerate(context.conversation_history[-3:]):
        speaker = "Interviewer" if i % 2 == 0 else "Candidate"
        prompt_parts.append(f"{speaker}: {msg}")

    # Current question (50 tokens)
    prompt_parts.append(f"Candidate: {candidate_message}")

    # Response instruction (50 tokens)
    prompt_parts.append(
        "Reply as the interviewer (1-2 sentences, natural, conversational):"
    )

    # Join with newlines
    full_prompt = "\n\n".join(prompt_parts)

    # Track token count (approximate: word count × 1.3)
    estimated_tokens = int(len(full_prompt.split()) * 1.3)

    logger.debug(
        "prompt_built",
        estimated_tokens=estimated_tokens,
        target_range="1200-1500",
        prompt_length=len(full_prompt)
    )

    # Warn if outside target range
    if estimated_tokens < 1200 or estimated_tokens > 1500:
        logger.warning(
            "prompt_tokens_outside_target",
            estimated_tokens=estimated_tokens,
            target="1200-1500"
        )

    return full_prompt
```

**Test Plan:**
```python
from src.agent.prompt_builder import build_optimized_prompt
from src.cache.interview_cache import InterviewContext

async def test_prompt():
    ctx = InterviewContext(
        interview_id="test",
        candidate_name="John Doe",
        candidate_cv="...",  # 800 tokens
        job_summary="...",   # 300 tokens
        company_summary="TechCorp Inc. - Tech company",  # 50 tokens
        phase="EXPERIENCE",
        turn_count=5,
        conversation_history=["Hello", "Hi", "Tell me about yourself"],
        current_summary="",
        started_at=datetime.now()
    )

    prompt = await build_optimized_prompt(ctx, "What's the tech stack?")
    tokens = len(prompt.split()) * 1.3

    assert 1200 <= tokens <= 1500, f"Tokens out of range: {tokens}"
    print(f"✅ Prompt optimized: {tokens} tokens")

asyncio.run(test_prompt())
```

---

### Task 2.6: Add Tenacity Retry Logic ✓
**Priority**: P1 (High)
**Estimated Time**: 30 minutes
**Dependencies**: Task 2.2

**Acceptance Criteria:**
- [ ] Retry decorator added to LLM calls
- [ ] Exponential backoff configured
- [ ] Only retries transient errors
- [ ] Logs retry attempts

**Files Modified:**
- `src/agent/llm.py`

**Implementation:**
```python
# src/agent/llm.py (update)
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)
import google.api_core.exceptions
from src.config.performance import (
    RETRY_MAX_ATTEMPTS,
    RETRY_WAIT_MULTIPLIER,
    RETRY_WAIT_MIN,
    RETRY_WAIT_MAX
)

class GeminiClient:

    @retry(
        stop=stop_after_attempt(RETRY_MAX_ATTEMPTS),
        wait=wait_exponential(
            multiplier=RETRY_WAIT_MULTIPLIER,
            min=RETRY_WAIT_MIN,
            max=RETRY_WAIT_MAX
        ),
        retry=retry_if_exception_type((
            google.api_core.exceptions.ResourceExhausted,
            google.api_core.exceptions.ServiceUnavailable,
            google.api_core.exceptions.DeadlineExceeded,
            google.api_core.exceptions.InternalServerError
        )),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True
    )
    async def generate_response(self, prompt: str) -> str:
        """Generate response with automatic retry on failures"""

        # ... existing implementation ...
        # Retry logic handled by decorator
```

**Test Plan:**
```python
# Test retry behavior
from src.agent.llm import gemini_client
from unittest.mock import patch

async def test_retry():
    # Mock to fail twice, succeed third time
    with patch.object(gemini_client.client.aio.models, 'generate_content') as mock:
        mock.side_effect = [
            google.api_core.exceptions.ServiceUnavailable("Service down"),
            google.api_core.exceptions.ServiceUnavailable("Still down"),
            MagicMock(text="Success!")
        ]

        response = await gemini_client.generate_response("test")
        assert response == "Success!"
        assert mock.call_count == 3
        print("✅ Retry logic working!")

asyncio.run(test_retry())
```

---

### Task 2.7: Integrate structlog ✓
**Priority**: P1 (High)
**Estimated Time**: 30 minutes
**Dependencies**: Task 1.2

**Acceptance Criteria:**
- [ ] structlog configured
- [ ] All logging migrated to structlog
- [ ] JSON output format
- [ ] Contextual logging (interview_id, turn_count, etc.)

**Files Modified:**
- `src/main.py` (setup)
- All files with logging

**Implementation:**
```python
# src/main.py (top of file, after imports)
import structlog
import logging

# Configure structlog
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)

logger = structlog.get_logger()

# Usage in code:
logger.info(
    "agent_response_generated",
    interview_id=interview_id,
    latency_ms=285,
    tokens_used=1200,
    phase="EXPERIENCE",
    turn_count=5
)
```

**Test Plan:**
```python
import structlog

logger = structlog.get_logger()
logger.info("test_event", key="value", number=123)

# Output should be JSON:
# {"event": "test_event", "key": "value", "number": 123, "timestamp": "2024-01-20T10:15:30.123Z", "level": "info"}
print("✅ structlog working!")
```

---

## Phase 3: Integration & Testing (2-3 hours)

### Task 3.1: Update MongoDB Change Stream Handler ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 45 minutes
**Dependencies**: Task 2.4, Task 2.5, Task 2.6

**Acceptance Criteria:**
- [ ] Change stream uses cached context
- [ ] No MongoDB reads during conversation
- [ ] Async database writes implemented
- [ ] Performance tracked

**Files Modified:**
- `src/agent/pipeline.py` (or wherever change stream is handled)

**Implementation:**
```python
# src/agent/pipeline.py (simplified for clarity)
import asyncio
import time
import structlog
from bson import ObjectId

from src.cache.interview_cache import load_interview_context
from src.agent.prompt_builder import build_optimized_prompt
from src.agent.llm import gemini_client
from src.database.connection import db

logger = structlog.get_logger()

async def handle_candidate_message(
    interview_id: str,
    candidate_message: str
):
    """
    Handle candidate message with optimized flow.
    Target latency: 240-320ms
    """

    start_time = time.perf_counter()

    try:
        # ─────────────────────────────────────────────────────
        # STEP 1: Load context from cache (0ms if cached)
        # ─────────────────────────────────────────────────────
        context = await load_interview_context(interview_id)

        # ─────────────────────────────────────────────────────
        # STEP 2: Build optimized prompt (3ms with orjson)
        # ─────────────────────────────────────────────────────
        prompt = await build_optimized_prompt(context, candidate_message)

        # ─────────────────────────────────────────────────────
        # STEP 3: Call Gemini (280-380ms with new SDK)
        # ─────────────────────────────────────────────────────
        response_text = await gemini_client.generate_response(prompt)

        # ─────────────────────────────────────────────────────
        # STEP 4: Validate response (3ms)
        # ─────────────────────────────────────────────────────
        validated = response_text.strip()

        # ─────────────────────────────────────────────────────
        # STEP 5: Save async (0ms blocking)
        # ─────────────────────────────────────────────────────
        total_latency = (time.perf_counter() - start_time) * 1000

        asyncio.create_task(save_agent_response(
            interview_id=interview_id,
            response_text=validated,
            metadata={
                "phase": context.phase,
                "turn_count": context.turn_count + 1,
                "latency_ms": round(total_latency, 2),
                "model": "gemini-2.5-flash"
            }
        ))

        # Update cache
        context.update_conversation(candidate_message)
        context.update_conversation(validated)
        context.turn_count += 1

        # ─────────────────────────────────────────────────────
        # STEP 6: Log performance
        # ─────────────────────────────────────────────────────
        logger.info(
            "message_handled",
            interview_id=interview_id,
            total_latency_ms=round(total_latency, 2),
            phase=context.phase,
            turn_count=context.turn_count,
            target_met=total_latency < 500
        )

    except Exception as e:
        logger.error(
            "message_handling_error",
            interview_id=interview_id,
            error=str(e),
            exc_info=True
        )

async def save_agent_response(
    interview_id: str,
    response_text: str,
    metadata: dict
):
    """Save agent response asynchronously (non-blocking)"""

    try:
        # Insert into transcripts
        await db.transcripts.insert_one({
            "interview_id": ObjectId(interview_id),
            "speaker": "agent",
            "text": response_text,
            "timestamp": datetime.utcnow(),
            "metadata": metadata
        })

        # Update interview state
        await db.interviews.update_one(
            {"_id": ObjectId(interview_id)},
            {
                "$inc": {"turn_count": 1},
                "$set": {"updated_at": datetime.utcnow()}
            }
        )

        logger.debug("response_saved", interview_id=interview_id)

    except Exception as e:
        logger.error(
            "save_error",
            interview_id=interview_id,
            error=str(e),
            exc_info=True
        )
```

---

### Task 3.2: Implement Async Database Operations ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 30 minutes
**Dependencies**: Task 3.1

**Acceptance Criteria:**
- [ ] All database writes are async (fire-and-forget)
- [ ] No blocking during conversation
- [ ] Error handling for async operations

**Implementation:**
```python
# Async pattern for all DB writes
asyncio.create_task(db.collection.insert_one(...))
asyncio.create_task(db.collection.update_one(...))

# With error handling
async def async_db_operation():
    try:
        await db.collection.insert_one(...)
    except Exception as e:
        logger.error("async_db_error", error=str(e))

asyncio.create_task(async_db_operation())
```

---

### Task 3.3: Add Performance Monitoring ✓
**Priority**: P1 (High)
**Estimated Time**: 30 minutes
**Dependencies**: Task 3.1

**Acceptance Criteria:**
- [ ] Latency tracked per message
- [ ] Cache hit/miss rate tracked
- [ ] Token usage tracked
- [ ] Performance metrics logged

**Files Created:**
- `src/monitoring/metrics.py`

**Implementation:**
```python
# src/monitoring/metrics.py
from dataclasses import dataclass, field
from typing import List
import statistics

@dataclass
class PerformanceMetrics:
    """Track performance metrics"""
    latencies: List[float] = field(default_factory=list)
    cache_hits: int = 0
    cache_misses: int = 0
    total_tokens_used: int = 0

    def record_latency(self, latency_ms: float):
        self.latencies.append(latency_ms)

    def record_cache_hit(self):
        self.cache_hits += 1

    def record_cache_miss(self):
        self.cache_misses += 1

    def get_stats(self):
        if not self.latencies:
            return {}

        sorted_latencies = sorted(self.latencies)
        return {
            "avg_latency_ms": statistics.mean(self.latencies),
            "p50_latency_ms": statistics.median(self.latencies),
            "p95_latency_ms": sorted_latencies[int(len(sorted_latencies) * 0.95)],
            "p99_latency_ms": sorted_latencies[int(len(sorted_latencies) * 0.99)],
            "cache_hit_rate": self.cache_hits / (self.cache_hits + self.cache_misses),
            "total_messages": len(self.latencies),
            "total_tokens": self.total_tokens_used
        }

# Global metrics
metrics = PerformanceMetrics()
```

---

### Task 3.4: Update Tests ✓
**Priority**: P1 (High)
**Estimated Time**: 45 minutes
**Dependencies**: All Phase 2 tasks

**Acceptance Criteria:**
- [ ] Unit tests updated for new SDK
- [ ] Integration tests pass
- [ ] Performance tests added
- [ ] Test coverage >80%

**Test Files:**
- `tests/test_cache.py`
- `tests/test_llm.py`
- `tests/test_prompt_builder.py`
- `tests/test_performance.py`

---

### Task 3.5: Performance Benchmark ✓
**Priority**: P0 (Blocker)
**Estimated Time**: 30 minutes
**Dependencies**: Task 3.4

**Acceptance Criteria:**
- [ ] Benchmark script created
- [ ] 100 messages tested
- [ ] Average latency <320ms
- [ ] P95 latency <500ms

**Files Created:**
- `tests/benchmark_performance.py`

**Implementation:**
```python
# tests/benchmark_performance.py
import asyncio
import time
from src.agent.pipeline import handle_candidate_message

async def benchmark():
    """Benchmark 100 messages"""

    interview_id = "test_interview_id"
    latencies = []

    for i in range(100):
        start = time.perf_counter()
        await handle_candidate_message(
            interview_id,
            f"Test message {i}"
        )
        latency = (time.perf_counter() - start) * 1000
        latencies.append(latency)

    # Calculate stats
    avg = sum(latencies) / len(latencies)
    p95 = sorted(latencies)[95]
    p99 = sorted(latencies)[99]

    print(f"Average latency: {avg:.2f}ms (target: <320ms)")
    print(f"P95 latency: {p95:.2f}ms (target: <500ms)")
    print(f"P99 latency: {p99:.2f}ms (target: <600ms)")

    assert avg < 320, f"Average latency too high: {avg}ms"
    assert p95 < 500, f"P95 latency too high: {p95}ms"
    print("✅ Performance targets met!")

if __name__ == "__main__":
    asyncio.run(benchmark())
```

---

### Task 3.6: Documentation Update ✓
**Priority**: P2 (Low)
**Estimated Time**: 30 minutes
**Dependencies**: All tasks

**Acceptance Criteria:**
- [ ] README updated with new performance specs
- [ ] Architecture diagram updated
- [ ] Configuration documented

**Files Modified:**
- `README.md`
- `OPTIMIZED_DATABASE_DESIGN.md`

---

## Task Summary

| Phase | Tasks | Estimated Time | Priority |
|-------|-------|----------------|----------|
| Phase 1 | 4 tasks | 30 minutes | P0 |
| Phase 2 | 7 tasks | 3-4 hours | P0-P1 |
| Phase 3 | 6 tasks | 2-3 hours | P0-P2 |
| **Total** | **17 tasks** | **6-8 hours** | **P0-P2** |

---

## Definition of Done

### Per Task
- [ ] Code implemented and working
- [ ] Tests passing
- [ ] Code reviewed (if pair programming)
- [ ] No linting errors
- [ ] Documented (if needed)

### Overall Feature
- [ ] All 17 tasks completed
- [ ] Performance benchmark: <320ms average
- [ ] Performance benchmark: <500ms P95
- [ ] Cache hit rate: >99%
- [ ] Prompt tokens: 1200-1500
- [ ] All tests passing
- [ ] Production-ready logging
- [ ] Documentation updated

---

## Rollback Plan

If performance targets not met or regressions found:
1. Revert to branch `ai-interview-agent` (before optimization)
2. Restore old dependencies
3. MongoDB schema unchanged (no migration needed)
4. Investigate specific bottleneck
5. Fix and retest

---

## Success Metrics (Post-Deployment)

After 7 days of production use:
- Average latency: <320ms ✓
- P95 latency: <500ms ✓
- Cache hit rate: >99% ✓
- Error rate: <0.5% ✓
- Cost per interview: ~50% reduction ✓