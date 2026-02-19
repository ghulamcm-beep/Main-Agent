# Performance Optimization - Implementation Plan

## Overview

Step-by-step execution plan for achieving <500ms response time (target: 240-320ms).
This plan follows the tasks defined in [tasks.md](./tasks.md).

**Branch**: branch-2 (checked out)
**Timeline**: 1-2 days
**Current Status**: Ready to begin

---

## Pre-Implementation Checklist

- [x] Branch created (branch-2)
- [x] Research completed (FINAL_APPROACH_COMPARISON.md, OPTIMIZED_DATABASE_DESIGN.md)
- [x] Spec written (spec.md)
- [x] Plan written (plan.md)
- [x] Tasks defined (tasks.md)
- [ ] Ready to start coding

---

## Phase 1: Setup & Dependencies (30 minutes)

### Step 1.1: Update requirements.txt (5 min)

```bash
# Open requirements.txt
code requirements.txt
```

**Remove:**
```txt
google-generativeai>=0.8.0
```

**Add:**
```txt
# Performance Optimization Dependencies
google-genai>=1.0.0           # New Gemini SDK (30-50% faster)
uvloop>=0.20.0                # Event loop optimization (20-40% faster)
orjson>=3.10.0                # Fast JSON parsing (5-10x faster)
cachetools>=5.5.0             # In-memory caching
tenacity>=9.0.0               # Retry logic
structlog>=24.4.0             # Structured logging
```

**Verify:**
```bash
cat requirements.txt | grep -E "google-genai|uvloop|orjson|cachetools|tenacity|structlog"
```

---

### Step 1.2: Install new dependencies (10 min)

```bash
# Uninstall old SDK
pip uninstall google-generativeai -y

# Install new dependencies
pip install -r requirements.txt

# Verify installations
pip list | grep -E "google-genai|uvloop|orjson|cachetools|tenacity|structlog"
```

**Expected output:**
```
google-genai       1.x.x
uvloop             0.20.x
orjson             3.10.x
cachetools         5.5.x
tenacity           9.0.x
structlog          24.4.x
```

---

### Step 1.3: Verify installations (5 min)

**Create test script:**
```bash
cat > test_dependencies.py << 'EOF'
"""Verify all new dependencies work"""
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
EOF

# Run test
python test_dependencies.py

# Clean up
rm test_dependencies.py
```

---

### Step 1.4: Create configuration module (10 min)

```bash
# Create config directory if needed
mkdir -p src/config

# Create performance config
cat > src/config/performance.py << 'EOF'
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

# Concise phase instructions (150 tokens total, down from 400)
PHASE_INSTRUCTIONS = {
    "INTRO": "Greet warmly. Ask about their background.",
    "EXPERIENCE": "Dive into past roles. Ask about specific projects and achievements.",
    "TECHNICAL": "Assess technical skills. Ask about technologies and problem-solving.",
    "BEHAVIORAL": "Evaluate soft skills. Ask about teamwork and challenges.",
    "CLOSING": "Wrap up. Ask if they have questions."
}
EOF
```

**Commit Phase 1:**
```bash
git add requirements.txt src/config/performance.py
git commit -m "Phase 1: Setup dependencies and configuration"
```

---

## Phase 2: Core Optimizations (3-4 hours)

### Step 2.1: Integrate uvloop (15 min)

**Edit src/main.py:**
```bash
code src/main.py
```

**Add at the top (before other imports):**
```python
import asyncio
import uvloop

# Set uvloop as default event loop policy
asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())
```

**Test:**
```python
# Quick test script
cat > test_uvloop.py << 'EOF'
import asyncio
import uvloop

asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())

loop = asyncio.get_event_loop()
print(f"Event loop type: {type(loop)}")
assert "uvloop" in str(type(loop)).lower()
print("✅ uvloop active!")
EOF

python test_uvloop.py
rm test_uvloop.py
```

**Commit:**
```bash
git add src/main.py
git commit -m "Phase 2.1: Integrate uvloop for 20-40% faster async"
```

---

### Step 2.2: Create cache module (45 min)

```bash
# Create cache directory
mkdir -p src/cache

# Create interview cache module
code src/cache/interview_cache.py
```

**Copy implementation from tasks.md (Task 2.4)**

**Key functions to implement:**
1. `InterviewContext` dataclass
2. `load_interview_context(interview_id: str) -> InterviewContext`
3. `clear_interview_cache(interview_id: str)`
4. `get_cache_stats() -> dict`

**Test:**
```bash
# Add simple test in test_cache.py
pytest tests/test_cache.py -v
```

**Commit:**
```bash
git add src/cache/
git commit -m "Phase 2.2: Implement cachetools in-memory cache"
```

---

### Step 2.3: Optimize prompt builder (45 min)

```bash
# Create or update prompt builder
code src/agent/prompt_builder.py
```

**Copy implementation from tasks.md (Task 2.5)**

**Key changes:**
- Reduce system instructions to 150 tokens (down from 400)
- Use optimized JD (300 tokens)
- Keep full CV (800 tokens)
- Last 3 messages only (200 tokens)
- Total: 1200-1500 tokens

**Test:**
```bash
pytest tests/test_prompt_builder.py -v
```

**Commit:**
```bash
git add src/agent/prompt_builder.py
git commit -m "Phase 2.3: Optimize prompt structure (2700 -> 1200-1500 tokens)"
```

---

### Step 2.4: Migrate to google-genai SDK (60 min)

**Create new LLM client:**
```bash
code src/agent/llm.py
```

**Copy implementation from tasks.md (Task 2.2)**

**Key changes:**
```python
# OLD (remove):
# import google.generativeai as genai
# model = genai.GenerativeModel('gemini-2.5-flash')

# NEW (use):
from google import genai
from google.genai import types

client = genai.Client(api_key=GEMINI_API_KEY)
response = await client.aio.models.generate_content(...)
```

**Test:**
```bash
# Test new SDK
pytest tests/test_llm.py -v
```

**Commit:**
```bash
git add src/agent/llm.py
git commit -m "Phase 2.4: Migrate to google-genai SDK (30-50% faster)"
```

---

### Step 2.5: Replace json with orjson (30 min)

**Find all json usage:**
```bash
grep -r "import json" src/ --include="*.py"
```

**Replace pattern in each file:**
```python
# OLD:
import json
data = json.loads(json_string)
json_string = json.dumps(data)

# NEW:
import orjson
data = orjson.loads(json_bytes)  # Accepts str or bytes
json_bytes = orjson.dumps(data)   # Returns bytes
json_string = orjson.dumps(data).decode()  # If string needed
```

**Files to update:**
- `src/agent/validators.py` (if exists)
- `src/database/operations.py` (if exists)
- Any file using `json.loads` or `json.dumps`

**Test:**
```bash
# Verify all tests still pass
pytest tests/ -v
```

**Commit:**
```bash
git add src/
git commit -m "Phase 2.5: Replace json with orjson (5-10x faster)"
```

---

### Step 2.6: Add tenacity retry logic (30 min)

**Update LLM client:**
```bash
code src/agent/llm.py
```

**Add retry decorator to `generate_response()`:**
```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)
import google.api_core.exceptions
import logging

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((
        google.api_core.exceptions.ResourceExhausted,
        google.api_core.exceptions.ServiceUnavailable,
        google.api_core.exceptions.DeadlineExceeded
    )),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True
)
async def generate_response(self, prompt: str) -> str:
    # ... existing implementation ...
```

**Test:**
```bash
pytest tests/test_llm.py::test_retry_logic -v
```

**Commit:**
```bash
git add src/agent/llm.py
git commit -m "Phase 2.6: Add tenacity retry logic with exponential backoff"
```

---

### Step 2.7: Integrate structlog (30 min)

**Configure structlog in main.py:**
```bash
code src/main.py
```

**Add configuration (after uvloop setup):**
```python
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
```

**Replace logging in all files:**
```bash
# Find all files using logging
grep -r "import logging" src/ --include="*.py"

# Replace:
# import logging
# logger = logging.getLogger(__name__)

# With:
# import structlog
# logger = structlog.get_logger()
```

**Commit:**
```bash
git add src/
git commit -m "Phase 2.7: Integrate structlog for structured logging"
```

**Phase 2 Complete! Commit summary:**
```bash
git log --oneline -7
# Should show 7 commits (2.1 through 2.7)
```

---

## Phase 3: Integration & Testing (2-3 hours)

### Step 3.1: Update MongoDB Change Stream handler (45 min)

**Edit pipeline or main message handler:**
```bash
code src/agent/pipeline.py
```

**Update `handle_candidate_message()` function:**
```python
async def handle_candidate_message(interview_id: str, candidate_message: str):
    """
    Optimized message handler.
    Target: 240-320ms
    """
    start_time = time.perf_counter()

    # STEP 1: Load from cache (0ms if cached)
    context = await load_interview_context(interview_id)

    # STEP 2: Build prompt (3ms)
    prompt = await build_optimized_prompt(context, candidate_message)

    # STEP 3: Call Gemini (280-380ms)
    response_text = await gemini_client.generate_response(prompt)

    # STEP 4: Validate (3ms)
    validated = response_text.strip()

    # STEP 5: Save async (0ms blocking)
    total_latency = (time.perf_counter() - start_time) * 1000

    asyncio.create_task(save_agent_response(
        interview_id, validated,
        metadata={"latency_ms": round(total_latency, 2), ...}
    ))

    # Update cache
    context.update_conversation(candidate_message)
    context.update_conversation(validated)
    context.turn_count += 1

    logger.info(
        "message_handled",
        interview_id=interview_id,
        latency_ms=round(total_latency, 2),
        target_met=total_latency < 500
    )
```

**Test:**
```bash
# Run integration test
pytest tests/test_integration.py -v
```

**Commit:**
```bash
git add src/agent/pipeline.py
git commit -m "Phase 3.1: Update change stream handler with optimized flow"
```

---

### Step 3.2: Implement async database operations (30 min)

**Update database save operations:**
```bash
code src/database/operations.py  # Or wherever DB operations are
```

**Make all writes async (fire-and-forget):**
```python
async def save_agent_response(interview_id, text, metadata):
    """Save response asynchronously"""
    try:
        await db.transcripts.insert_one({...})
        await db.interviews.update_one({...})
    except Exception as e:
        logger.error("save_error", error=str(e))

# Call with:
asyncio.create_task(save_agent_response(...))
```

**Commit:**
```bash
git add src/database/
git commit -m "Phase 3.2: Implement async database operations"
```

---

### Step 3.3: Add performance monitoring (30 min)

**Create monitoring module:**
```bash
mkdir -p src/monitoring
code src/monitoring/metrics.py
```

**Copy implementation from tasks.md (Task 3.3)**

**Integrate into pipeline:**
```python
from src.monitoring.metrics import metrics

# In handle_candidate_message:
metrics.record_latency(total_latency)
metrics.record_cache_hit()  # or cache_miss

# Periodically log stats:
stats = metrics.get_stats()
logger.info("performance_stats", **stats)
```

**Commit:**
```bash
git add src/monitoring/
git commit -m "Phase 3.3: Add performance monitoring and metrics"
```

---

### Step 3.4: Update tests (45 min)

**Update existing tests:**
```bash
# Update tests for new SDK
code tests/test_llm.py

# Update tests for cache
code tests/test_cache.py

# Update tests for prompt builder
code tests/test_prompt_builder.py
```

**Run all tests:**
```bash
pytest tests/ -v --cov=src --cov-report=term-missing
```

**Fix any failing tests**

**Commit:**
```bash
git add tests/
git commit -m "Phase 3.4: Update all tests for optimized system"
```

---

### Step 3.5: Performance benchmark (30 min)

**Create benchmark script:**
```bash
code tests/benchmark_performance.py
```

**Copy implementation from tasks.md (Task 3.5)**

**Run benchmark:**
```bash
python tests/benchmark_performance.py
```

**Expected output:**
```
Average latency: 285.3ms (target: <320ms) ✓
P95 latency: 412.7ms (target: <500ms) ✓
P99 latency: 523.1ms (target: <600ms) ✓
✅ Performance targets met!
```

**If targets NOT met:**
1. Check which step is slow (add timing logs)
2. Verify cache is working (check hit rate)
3. Verify new SDK is being used
4. Check prompt size (should be 1200-1500 tokens)

**Commit:**
```bash
git add tests/benchmark_performance.py
git commit -m "Phase 3.5: Add performance benchmark (targets met!)"
```

---

### Step 3.6: Documentation update (30 min)

**Update README.md:**
```bash
code README.md
```

**Add performance section:**
```markdown
## Performance

Optimized for <500ms response time:
- Average: 240-320ms
- P95: <500ms
- P99: <600ms

Tech stack:
- google-genai SDK (30-50% faster than old SDK)
- uvloop (20-40% faster event loop)
- orjson (5-10x faster JSON parsing)
- cachetools (0ms context loading)

See [OPTIMIZED_DATABASE_DESIGN.md](./OPTIMIZED_DATABASE_DESIGN.md) for details.
```

**Commit:**
```bash
git add README.md
git commit -m "Phase 3.6: Update documentation with performance specs"
```

---

## Final Steps

### Step 1: Final testing

```bash
# Run all tests
pytest tests/ -v --cov=src --cov-report=html

# Run benchmark
python tests/benchmark_performance.py

# Manual test with test_quick.py
python test_quick.py
```

### Step 2: Code cleanup

```bash
# Check for any debug prints
grep -r "print(" src/ --include="*.py"

# Check for old imports
grep -r "google.generativeai" src/ --include="*.py"
grep -r "import json" src/ --include="*.py" | grep -v orjson

# Fix any issues found
```

### Step 3: Final commit

```bash
git status
git add .
git commit -m "Performance optimization complete: <500ms target achieved"
```

---

## Verification Checklist

Before merging to main:

### Functionality
- [ ] Agent starts without errors
- [ ] MongoDB Change Stream connection works
- [ ] Agent responds to candidate messages
- [ ] Responses are personalized (mentions CV details)
- [ ] Interview phases transition correctly
- [ ] Final evaluation generated correctly

### Performance
- [ ] Average latency <320ms
- [ ] P95 latency <500ms
- [ ] Cache hit rate >99%
- [ ] Prompt tokens 1200-1500
- [ ] No blocking DB operations during conversation

### Code Quality
- [ ] All tests passing
- [ ] Test coverage >80%
- [ ] No linting errors
- [ ] Structured logging working
- [ ] Error handling in place

### Documentation
- [ ] README updated
- [ ] Code comments clear
- [ ] Configuration documented

---

## Deployment Plan

### Local deployment (for testing):
```bash
# On branch-2
python src/main.py
```

### Production deployment (when ready):
```bash
# Merge to main
git checkout main
git merge branch-2

# Tag release
git tag -a v2.0.0-optimized -m "Performance optimization: <500ms response time"
git push origin main --tags

# Deploy (depends on your setup)
# Docker, systemd, supervisor, etc.
```

---

## Rollback Plan

If issues found in production:

```bash
# Quick rollback to previous version
git checkout ai-interview-agent

# Or revert specific commits
git revert <commit-hash>

# MongoDB schema unchanged, no migration needed
```

---

## Monitoring (Post-Deployment)

### Key metrics to watch:

1. **Latency metrics**
   - avg_latency_ms (target: <320ms)
   - p95_latency_ms (target: <500ms)
   - p99_latency_ms (target: <600ms)

2. **Cache metrics**
   - cache_hit_rate (target: >99%)
   - cache_size (monitor growth)

3. **Error metrics**
   - error_rate (target: <0.5%)
   - retry_count (Gemini API failures)

4. **Business metrics**
   - cost_per_interview (target: 50% reduction)
   - token_usage (should be ~45% lower)

### Alerting thresholds:

- Alert if avg_latency > 500ms for 5 minutes
- Alert if error_rate > 1% for 10 minutes
- Alert if cache_hit_rate < 90% for 5 minutes

---

## Success Criteria

After 7 days in production:

- [ ] Average latency <320ms ✓
- [ ] P95 latency <500ms ✓
- [ ] Error rate <0.5% ✓
- [ ] Cache hit rate >99% ✓
- [ ] Cost reduction ~50% ✓
- [ ] No user complaints about response time ✓
- [ ] Personalization quality maintained ✓

If all criteria met: **Optimization successful!** 🎉

---

## Next Steps (Future Enhancements)

After successful deployment:

1. **Phase 4: Gemini Live API** - For <200ms latency
2. **Phase 5: Local LLM Fallback** - Ollama integration
3. **Phase 6: Adaptive Compression** - Smart prompt sizing
4. **Phase 7: Docker Containerization** - Production deployment
5. **Phase 8: Cloud Scaling** - MongoDB Atlas + GCP/AWS

---

## Questions & Troubleshooting

### Q: Benchmark shows >500ms latency?
**A**: Check:
1. Cache hit rate (should be >99%)
2. Prompt size (should be 1200-1500 tokens)
3. New SDK being used (verify import)
4. uvloop active (check event loop type)

### Q: Cache hit rate low?
**A**: Check:
1. TTL not too short (should be 2 hours)
2. interview_id consistent
3. Cache not being cleared prematurely

### Q: Tests failing after migration?
**A**: Check:
1. Old `google.generativeai` imports removed
2. `orjson` returns bytes (may need `.decode()`)
3. Async functions awaited correctly

### Q: Gemini API errors?
**A**: Check:
1. API key correct
2. Quota not exceeded
3. Retry logic working (tenacity decorator)

---

## Contact & Support

For issues or questions:
- Check logs (structlog JSON output)
- Review performance metrics
- Check GitHub issues
- See [FINAL_APPROACH_COMPARISON.md](../../FINAL_APPROACH_COMPARISON.md) for design rationale

**Good luck with implementation!** 🚀
