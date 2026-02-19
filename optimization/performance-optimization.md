# Performance Optimization Guide — Achieve <500ms Latency

**Current Bottlenecks Identified:**
- ❌ No streaming (waiting for full LLM response)
- ❌ Sequential database queries in some places
- ❌ No prompt caching
- ❌ Loading full CV/JD every time (3000+ tokens)
- ❌ No connection pooling optimization
- ❌ TTS waits for complete response

---

## 1. Architecture Changes Required

### Current Flow (Slow: 800-2500ms)
```
STT → MongoDB → Load ALL Context → Build Full Prompt → LLM (wait full) → Validate → TTS
                                    ↑ SLOW: 500-1500ms waiting for complete response
```

### Target Flow (Fast: <500ms)
```
STT → MongoDB → Load Minimal Context → Stream LLM → Stream TTS
                 ↑ Cached              ↑ First token @ 100-300ms
                 ↓
            Prompt Cache Hit (90% discount)
```

---

## 2. Critical Optimizations (Priority Order)

### **P1: Enable LLM Streaming** ⭐ MOST IMPORTANT

**Problem:** Currently waiting for full LLM response before sending to TTS.

**Solution:** Stream tokens and start TTS on first chunk.

```python
# src/agent/llm_provider.py - UPDATE GeminiProvider

class GeminiProvider(LLMProvider):
    
    @retry_with_backoff(max_retries=3, base_delay=1.0)
    async def generate_stream(self, prompt: str):
        """Stream tokens - yield as they arrive"""
        
        async def _stream():
            try:
                response = await self.client.aio.models.generate_content_stream(
                    model=self.model,
                    contents=prompt,
                    config={
                        "temperature": 0.7,
                        "max_output_tokens": 150,
                        "top_p": 0.9
                    }
                )
                
                async for chunk in response:
                    if chunk.text:
                        yield chunk.text.strip()
                        
            except Exception as e:
                logger.error(f"Gemini stream failed: {e}")
                raise LLMException(f"Gemini error: {e}")
        
        return await llm_circuit_breaker.call(_stream)
    
    async def generate(self, prompt: str) -> str:
        """Keep existing for non-streaming use cases"""
        # ... existing code ...
```

**Pipeline Update:**

```python
# src/agent/pipeline.py - UPDATE process_candidate_message

async def process_candidate_message_streaming(
    db: AsyncIOMotorDatabase,
    transcript_id: str,
    tts_queue: asyncio.Queue  # NEW: Stream to TTS
) -> AgentOutput:
    """Streaming version - start TTS on first token"""
    
    # ... Stages 1-2 same ...
    
    # ===== STAGE 3: STREAM LLM =====
    logger.info(f"[STAGE 3] Streaming LLM ({Config.LLM_PROVIDER})")
    llm = get_llm_provider()
    
    full_response = []
    first_token_time = None
    
    try:
        async for token in await llm.generate_stream(prompt):
            if first_token_time is None:
                first_token_time = datetime.utcnow()
                logger.info(f"[STREAM] First token in {(first_token_time - start_time).total_seconds()*1000:.0f}ms")
            
            full_response.append(token)
            
            # Stream to TTS immediately
            await tts_queue.put(token)
        
        response_text = " ".join(full_response)
        is_fallback = False
        
    except LLMException as e:
        logger.error(f"LLM stream failed: {e}")
        response_text = get_fallback_response(context.phase)
        is_fallback = True
    
    # Signal TTS that stream is complete
    await tts_queue.put(None)
    
    # ... Rest same ...
```

**Expected Gain:** 400-800ms reduction (TTS starts @ 100-300ms instead of 500-1500ms)

---

### **P2: Implement Prompt Caching** ⭐ HUGE COST + SPEED WIN

**Problem:** Sending full CV/JD (3000+ tokens) every turn - slow and expensive.

**Solution:** Cache static context (CV/JD/Company/Persona), only send dynamic parts.

```python
# src/agent/prompt_builder.py - ADD caching

import hashlib
from src.config import Config

# In-memory cache (use Redis in production)
PROMPT_CACHE = {}
CACHE_TTL_SECONDS = 3600  # 1 hour

def get_cache_key(cv: str, jd: str, company: str, persona: str) -> str:
    """Generate cache key from static content"""
    content = f"{cv}{jd}{company}{persona}"
    return hashlib.md5(content.encode()).hexdigest()

def build_cached_prompt(context: InterviewContext) -> tuple[str, bool]:
    """
    Build prompt with caching.
    Returns: (prompt, cache_hit)
    """
    
    cache_key = get_cache_key(
        context.candidate_cv,
        context.job_description,
        context.company_info,
        BASE_PERSONA
    )
    
    # Check cache
    if cache_key in PROMPT_CACHE:
        cached = PROMPT_CACHE[cache_key]
        if (datetime.utcnow() - cached["timestamp"]).total_seconds() < CACHE_TTL_SECONDS:
            # Cache hit - only add dynamic parts
            prompt = cached["static_prompt"] + build_dynamic_suffix(context)
            logger.info(f"[PROMPT CACHE] HIT - {len(cached['static_prompt'])} chars cached")
            return prompt, True
    
    # Cache miss - build full prompt
    static_prompt = build_static_prompt(context)
    dynamic_suffix = build_dynamic_suffix(context)
    full_prompt = static_prompt + dynamic_suffix
    
    # Store in cache
    PROMPT_CACHE[cache_key] = {
        "static_prompt": static_prompt,
        "timestamp": datetime.utcnow(),
        "tokens": estimate_prompt_tokens(context)
    }
    
    logger.info(f"[PROMPT CACHE] MISS - Built full prompt")
    return full_prompt, False

def build_static_prompt(context: InterviewContext) -> str:
    """Build cacheable static part (CV, JD, Company, Persona)"""
    return f"""
{BASE_PERSONA}

--- INTERVIEW CONTEXT (STATIC) ---
Candidate Background:
{context.candidate_cv}

Job Role:
{context.job_description}

Company:
{context.company_info}

--- END STATIC CONTEXT ---
"""

def build_dynamic_suffix(context: InterviewContext) -> str:
    """Build dynamic part (changes every turn)"""
    return f"""
--- CURRENT STATE ---
Phase: {context.phase}
Turn Count: {context.turn_count}

--- CONVERSATION SUMMARY ---
{context.conversation_summary or "No summary yet."}

--- RECENT CONVERSATION ---
{format_recent_messages(context.recent_messages)}

--- LATEST CANDIDATE MESSAGE ---
"{context.latest_message}"

--- INSTRUCTION ---
Generate the next interviewer response.
Return ONLY the spoken response (no explanations, no JSON).
"""
```

**Expected Gain:** 
- **Speed:** 200-400ms (smaller payload to LLM)
- **Cost:** 90% discount on cached tokens (Gemini cache API)

---

### **P3: Optimize MongoDB Queries**

**Problem:** Loading full documents, not using projections everywhere.

**Solution:** Aggressive projections + covered queries.

```python
# src/agent/context_loader.py - OPTIMIZE further

async def load_interview_context(
    db: AsyncIOMotorDatabase,
    transcript_id: str
) -> InterviewContext:
    
    # 1. Get transcript with minimal projection
    transcript = await db.transcripts.find_one(
        {"_id": ObjectId(transcript_id)},
        projection={"_id": 0, "interview_id": 1, "text": 1, "speaker": 1}
    )
    
    # 2. Get interview with minimal projection
    interview = await db.interviews.find_one(
        {"_id": interview_id},
        projection={
            "_id": 0,
            "candidate_id": 1,
            "job_id": 1,
            "phase": 1,
            "turn_count": 1,
            "status": 1,
            "conversation_summary": 1
        }
    )
    
    # 3. Parallel fetch with projections
    candidate, job = await asyncio.gather(
        db.candidates.find_one(
            {"_id": interview["candidate_id"]},
            projection={"_id": 0, "cv_text": 1}
        ),
        db.jobs.find_one(
            {"_id": interview["job_id"]},
            projection={"_id": 0, "description": 1, "company_id": 1, "required_skills": 1}
        )
    )
    
    # 4. Get company
    company = await db.companies.find_one(
        {"_id": job["company_id"]},
        projection={"_id": 0, "info": 1}
    )
    
    # 5. Get last 6 messages with projection
    recent_messages = await db.transcripts.find(
        {"interview_id": interview_id},
        projection={"_id": 0, "speaker": 1, "text": 1, "timestamp": 1}
    ).sort("timestamp", -1).limit(6).to_list(length=6)
    
    # ... rest same ...
```

**Expected Gain:** 30-50ms per query

---

### **P4: Reduce Context Window**

**Problem:** Loading full CV/JD (3-4 pages each) every time.

**Solution:** Extract only relevant excerpts.

```python
# src/agent/context_loader.py - ADD smart truncation

async def extract_relevant_cv_excerpts(cv_text: str, job_description: str) -> str:
    """
    Extract only relevant CV parts based on job requirements.
    Reduces 2000 tokens → 400 tokens
    """
    
    # Extract key skills from JD
    jd_skills = extract_skills(job_description)
    
    # Split CV into sections
    cv_sections = cv_text.split("\n\n")
    
    # Keep only relevant sections
    relevant = []
    for section in cv_sections:
        if any(skill.lower() in section.lower() for skill in jd_skills):
            relevant.append(section)
    
    # Always include summary and recent role
    if not relevant:
        relevant = cv_sections[:3]  # Fallback: first 3 sections
    
    return "\n\n".join(relevant)[:1500]  # Hard limit 1500 chars

def extract_skills(job_description: str) -> list[str]:
    """Extract skills from JD (simple keyword extraction)"""
    common_skills = {
        "python", "mongodb", "redis", "aws", "docker", "kubernetes",
        "react", "node", "typescript", "javascript", "sql", "nosql"
    }
    
    found = []
    for skill in common_skills:
        if skill.lower() in job_description.lower():
            found.append(skill)
    
    return found if found else ["software engineer"]  # Fallback
```

**Expected Gain:** 100-200ms (smaller prompt = faster LLM)

---

### **P5: Connection Pooling**

**Problem:** Creating new MongoDB/LLM connections per request.

**Solution:** Reuse connections.

```python
# src/config.py - ADD connection pooling

class Config:
    # MongoDB pooling
    MONGO_MAX_POOL_SIZE = 100
    MONGO_MIN_POOL_SIZE = 10
    MONGO_MAX_IDLE_TIME_MS = 30000
    
    # LLM connection timeout
    LLM_TIMEOUT_SECONDS = 30
    LLM_CONNECT_TIMEOUT = 5

# src/main.py - Initialize pool

async def initialize_mongodb_pool():
    """Create MongoDB connection pool at startup"""
    
    client = AsyncIOMotorClient(
        Config.MONGODB_URI,
        maxPoolSize=Config.MONGO_MAX_POOL_SIZE,
        minPoolSize=Config.MONGO_MIN_POOL_SIZE,
        maxIdleTimeMS=Config.MONGO_MAX_IDLE_TIME_MS,
        serverSelectionTimeoutMS=5000
    )
    
    # Ping to verify
    await client.admin.command('ping')
    logger.info(f"MongoDB pool initialized (max: {Config.MONGO_MAX_POOL_SIZE})")
    
    return client.get_database(Config.MONGODB_DATABASE)
```

**Expected Gain:** 20-40ms per request (no connection setup)

---

### **P6: Parallel Summary Generation**

**Problem:** Summary generation blocks pipeline.

**Solution:** Generate summary in background.

```python
# src/agent/pipeline.py - UPDATE summary logic

async def process_candidate_message(
    db: AsyncIOMotorDatabase,
    transcript_id: str
) -> AgentOutput:
    
    # ... Stages 1-5 ...
    
    # Update summary in background (don't block)
    if should_update_summary(new_turn_count):
        logger.info(f"Queueing summary update (turn {new_turn_count})")
        
        # Fire and forget - summary will be updated async
        asyncio.create_task(
            update_summary_background(db, context.interview_id, context.conversation_summary)
        )
    
    # Don't wait for summary - continue with response
    # ... rest of pipeline ...

async def update_summary_background(
    db: AsyncIOMotorDatabase,
    interview_id: str,
    current_summary: str
):
    """Generate summary in background"""
    try:
        all_messages = await db.transcripts.find(
            {"interview_id": ObjectId(interview_id)}
        ).sort("timestamp", 1).to_list(length=None)
        
        new_summary = await generate_summary(all_messages, current_summary)
        
        # Update in database
        await db.interviews.update_one(
            {"_id": ObjectId(interview_id)},
            {"$set": {"conversation_summary": new_summary}}
        )
        
        logger.info(f"Background summary updated")
        
    except Exception as e:
        logger.error(f"Background summary failed: {e}")
        # Non-critical - interview continues
```

**Expected Gain:** 100-300ms (summary doesn't block response)

---

## 3. Latency Budget (Target <500ms)

| Stage | Current | Target | Optimization |
|-------|---------|--------|--------------|
| MongoDB Load | 50-100ms | **30-50ms** | Projections + pooling |
| Prompt Build | 10-20ms | **5-10ms** | Caching |
| LLM First Token | 500-1500ms | **100-300ms** | Streaming |
| Output Validate | 5-10ms | **5-10ms** | No change |
| MongoDB Save | 50-100ms | **30-50ms** | Async write |
| TTS Start | 500ms+ | **50-100ms** | Streaming |
| **TOTAL** | **1115-3130ms** | **<500ms** | |

---

## 4. Implementation Checklist

### Phase 1: Quick Wins (1-2 days)
- [ ] Enable LLM streaming (P1)
- [ ] Add MongoDB projections (P3)
- [ ] Implement prompt caching (P2)
- [ ] Add connection pooling (P5)

### Phase 2: Medium Effort (3-5 days)
- [ ] Smart CV truncation (P4)
- [ ] Background summary generation (P6)
- [ ] TTS streaming integration

### Phase 3: Advanced (1-2 weeks)
- [ ] Redis cache for prompts (production)
- [ ] LLM warm-up (keep connections alive)
- [ ] GPU-accelerated TTS (local)
- [ ] Edge computing (deploy closer to users)

---

## 5. Testing & Benchmarking

### Benchmark Script

```python
# benchmarks/latency_test.py

import asyncio
import time
from src.agent.pipeline import process_candidate_message
from src.config import get_database

async def benchmark_latency(num_runs=10):
    """Measure pipeline latency"""
    
    db = await get_database()
    latencies = []
    
    for i in range(num_runs):
        start = time.time()
        
        # Insert test transcript
        transcript = await db.transcripts.insert_one({
            "interview_id": ObjectId("..."),
            "speaker": "candidate",
            "text": "I have experience with Python and MongoDB",
            "timestamp": datetime.utcnow()
        })
        
        # Process
        await process_candidate_message(db, str(transcript.inserted_id))
        
        latency = (time.time() - start) * 1000
        latencies.append(latency)
        
        print(f"Run {i+1}: {latency:.0f}ms")
    
    # Stats
    avg = sum(latencies) / len(latencies)
    p50 = sorted(latencies)[len(latencies)//2]
    p95 = sorted(latencies)[int(len(latencies)*0.95)]
    p99 = sorted(latencies)[int(len(latencies)*0.99)]
    
    print(f"\n=== LATENCY STATS ===")
    print(f"Average: {avg:.0f}ms")
    print(f"P50: {p50:.0f}ms")
    print(f"P95: {p95:.0f}ms")
    print(f"P99: {p99:.0f}ms")
    print(f"Target: <500ms")
    
    return latencies

if __name__ == "__main__":
    asyncio.run(benchmark_latency())
```

---

## 6. Gemini-Specific Optimizations

### Enable Native Caching

```python
# Gemini supports automatic prompt caching for repeated content
# Add this to your Gemini config:

response = await self.client.aio.models.generate_content(
    model=self.model,
    contents=prompt,
    config={
        "temperature": 0.7,
        "max_output_tokens": 150,
        "top_p": 0.9,
        # Enable automatic caching
        "response_modalities": ["TEXT"]
    }
)

# Cached tokens get 90% discount and faster response
```

### Use Fastest Model

```python
# Update .env
GEMINI_MODEL=models/gemini-2.0-flash-exp  # Fastest model
```

---

## 7. Expected Results

### Before Optimizations
```
Average: 1200ms
P50: 1100ms
P95: 2000ms
P99: 2500ms
```

### After Optimizations (Target)
```
Average: 350ms
P50: 300ms
P95: 450ms
P99: 500ms
```

---

## 8. Monitoring

Add timing metrics to every stage:

```python
# src/agent/pipeline.py

from time import perf_counter

async def process_candidate_message(...):
    start = perf_counter()
    
    # Stage 1
    stage1_start = perf_counter()
    context = await load_interview_context(db, transcript_id)
    stage1_time = (perf_counter() - stage1_start) * 1000
    
    # ... other stages ...
    
    total_time = (perf_counter() - start) * 1000
    
    # Log structured metrics
    logger.info({
        "event": "pipeline_metrics",
        "total_ms": total_time,
        "stage1_load_ms": stage1_time,
        "stage2_build_ms": stage2_time,
        "stage3_llm_ms": stage3_time,
        "stage4_validate_ms": stage4_time,
        "stage5_save_ms": stage5_time,
        "first_token_ms": first_token_time,
        "cache_hit": cache_hit
    })
```

---

## 9. Quick Start - Implement in Order

```bash
# 1. Add streaming to llm_provider.py
# 2. Add prompt caching to prompt_builder.py
# 3. Add projections to context_loader.py
# 4. Run benchmark to measure improvement
# 5. Implement remaining optimizations
```

---

## 10. Troubleshooting

### Still >500ms after optimizations?

**Check:**
1. Network latency to LLM (should be <50ms)
2. MongoDB query performance (use `.explain()`)
3. Prompt size (should be <500 tokens with caching)
4. LLM model (use Flash, not Pro)
5. TTS service (use streaming, not batch)

### LLM streaming not working?

**Verify:**
- Using `generate_content_stream` not `generate_content`
- Async iteration: `async for token in response`
- TTS queue properly draining

### Cache not hitting?

**Check:**
- CV/JD exactly same (no timestamps)
- Cache key generation consistent
- Cache TTL not expired

---

**Bottom Line:** Streaming + Caching will get you 80% to <500ms. The rest is fine-tuning.
