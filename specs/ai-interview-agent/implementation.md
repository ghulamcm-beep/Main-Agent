# Implementation Guide: AI Interview Agent

**Purpose**: Practical guide for developers implementing tasks from tasks.md

**Prerequisites**: Read spec.md and plan.md first

---

## Quick Start

### 1. Environment Setup

```bash
# Clone repo
cd Main-Agent

# Install dependencies
poetry install

# Copy environment template
cp .env.example .env

# Edit .env with your credentials
nano .env
```

**Required in .env**:
```bash
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=interviews
ANTHROPIC_API_KEY=sk-ant-your-key-here
TTS_SERVICE_URL=http://localhost:8080/synthesize
```

### 2. Run Tests

```bash
# Run all tests
poetry run pytest

# Run with coverage
poetry run pytest --cov=src --cov-report=html

# Run specific test file
poetry run pytest tests/unit/test_prompt_builder.py -v
```

### 3. Run Agent Locally

```bash
# Start MongoDB (if not running)
docker run -d -p 27017:27017 --name mongodb mongo:6.0

# Run agent
poetry run python src/main.py
```

---

## Core Concepts

### 1. MongoDB Change Streams (Event-Driven)

**What**: Real-time event stream for database changes
**Why**: No polling, instant response to candidate messages

**Implementation** (src/main.py):

```python
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient

async def watch_transcripts():
    """Listen to change stream for new candidate messages"""
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[MONGODB_DB]

    # Open change stream on transcripts collection
    async with db.transcripts.watch(
        [{"$match": {"operationType": "insert", "fullDocument.speaker": "candidate"}}]
    ) as stream:
        async for change in stream:
            transcript = change["fullDocument"]
            transcript_id = transcript["_id"]

            # Process in background (fire and forget)
            asyncio.create_task(process_candidate_message(transcript_id))
```

**Key Points**:
- Filter for `speaker="candidate"` only (ignore agent's own messages)
- Use `fullDocument` to get complete transcript document
- Process async (don't block the stream)
- Change streams require MongoDB replica set (not standalone)

---

### 2. Prompt Caching Structure (62% Cost Reduction)

**What**: Structure prompts so static content (CV/JD/Company) is cached
**Why**: Avoid sending 3,050 tokens on every turn, save 62% on costs

**Implementation** (src/agent/prompt_builder.py):

```python
def build_prompt(context: InterviewContext) -> list:
    """Build prompt with cacheable structure for Anthropic API"""

    # CACHEABLE SECTION - marked with cache_control
    cacheable_messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": BASE_PERSONA,  # 100 tokens
                    "cache_control": {"type": "ephemeral"}  # Mark for caching
                },
                {
                    "type": "text",
                    "text": f"--- CANDIDATE CV ---\n{context.candidate_cv}",  # 1,700 tokens
                    "cache_control": {"type": "ephemeral"}
                },
                {
                    "type": "text",
                    "text": f"--- JOB DESCRIPTION ---\n{context.job_description}",  # 900 tokens
                    "cache_control": {"type": "ephemeral"}
                },
                {
                    "type": "text",
                    "text": f"--- COMPANY INFO ---\n{context.company_info}",  # 350 tokens
                    "cache_control": {"type": "ephemeral"}
                }
            ]
        }
    ]

    # DYNAMIC SECTION - not cached, changes every turn
    dynamic_content = f"""
--- CURRENT STATE ---
Phase: {context.phase}
Turn Count: {context.turn_count}

--- CONVERSATION SUMMARY ---
{context.conversation_summary}

--- RECENT CONVERSATION ---
{format_recent_messages(context.recent_messages)}

--- LATEST CANDIDATE MESSAGE ---
"{context.latest_message}"

--- INSTRUCTION ---
Generate the next interviewer response.
Requirements:
- Build on the candidate's answer
- Ask one relevant follow-up question
- Reference their CV or job requirements when relevant
- Keep it conversational and natural (under 50 words)

Return ONLY the spoken response (no explanations, no JSON).
"""

    dynamic_message = {
        "role": "user",
        "content": dynamic_content  # 435 tokens, NOT cached
    }

    return cacheable_messages + [dynamic_message]
```

**Key Points**:
- Use `cache_control: {"type": "ephemeral"}` to mark cacheable blocks
- Cache lasts 5 minutes (auto-refresh on use)
- First turn: full cost ($3/MTok)
- Subsequent turns: cache read cost ($0.30/MTok) = 90% discount
- Dynamic content goes AFTER cached content

**Cost Breakdown**:
```
Turn 1: 3,050 cached @ $3/MTok + 435 dynamic @ $3/MTok = $0.0105
Turn 2: 3,050 cached @ $0.30/MTok + 435 dynamic @ $3/MTok = $0.0022
Turn 3: 3,050 cached @ $0.30/MTok + 435 dynamic @ $3/MTok = $0.0022
...
90 turns total cost: $0.43 (vs $1.14 without caching)
```

---

### 3. Context Loading (References, Not Duplicates)

**What**: Load CV/JD/Company from separate collections via ObjectId references
**Why**: No data duplication, one CV used for all interviews

**Implementation** (src/agent/context_loader.py):

```python
from motor.motor_asyncio import AsyncIOMotorDatabase
import asyncio

async def load_interview_context(
    db: AsyncIOMotorDatabase,
    transcript_id: str
) -> InterviewContext:
    """Load all context needed to generate agent response"""

    # 1. Get the transcript that triggered this
    transcript = await db.transcripts.find_one({"_id": transcript_id})
    interview_id = transcript["interview_id"]

    # 2. Get interview metadata
    interview = await db.interviews.find_one(
        {"_id": interview_id},
        projection={
            "candidate_id": 1,
            "job_id": 1,
            "phase": 1,
            "turn_count": 1,
            "conversation_summary": 1,
            "started_at": 1
        }
    )

    # 3. Parallel fetch: candidate, job (saves ~50ms)
    candidate, job = await asyncio.gather(
        db.candidates.find_one(
            {"_id": interview["candidate_id"]},
            projection={"cv_text": 1}  # Only need CV text
        ),
        db.jobs.find_one(
            {"_id": interview["job_id"]},
            projection={"description": 1, "company_id": 1, "required_skills": 1}
        )
    )

    # 4. Get company (now that we have company_id from job)
    company = await db.companies.find_one(
        {"_id": job["company_id"]},
        projection={"info": 1}
    )

    # 5. Get last 6 messages (3 candidate + 3 agent)
    recent_messages = await db.transcripts.find(
        {"interview_id": interview_id}
    ).sort("timestamp", -1).limit(6).to_list(length=6)

    recent_messages.reverse()  # Oldest first for chronological order

    # 6. Build InterviewContext
    return InterviewContext(
        interview_id=interview_id,
        candidate_cv=candidate["cv_text"],  # From candidates collection
        job_description=job["description"],  # From jobs collection
        company_info=company["info"],        # From companies collection
        required_skills=job.get("required_skills", []),
        phase=interview["phase"],
        turn_count=interview["turn_count"],
        conversation_summary=interview.get("conversation_summary", ""),
        recent_messages=recent_messages,
        latest_message=transcript["text"],
        started_at=interview["started_at"]
    )
```

**Key Points**:
- Use `projection` to fetch only needed fields (faster)
- Use `asyncio.gather()` for parallel queries (candidate + job)
- Load company AFTER job (need company_id)
- Reverse recent messages (MongoDB returns newest first)
- Total: 5 queries, parallelized to ~50-100ms

**Storage Efficiency**:
```
Without normalization (duplicated):
- 1 interview = 90 KB (CV) + 30 KB (JD) + 5 KB (company) = 125 KB
- 1,000 interviews = 125 MB
- 100,000 interviews = 12.5 GB

With normalization (references):
- 1 CV (90 KB) used by 10 interviews = 90 KB / 10 = 9 KB per interview
- 1 JD (30 KB) used by 100 candidates = 30 KB / 100 = 0.3 KB per interview
- Storage: ~10 KB per interview vs 125 KB (12.5x reduction!)
```

---

### 4. LLM Streaming (Fast Perceived Latency)

**What**: Stream LLM tokens, start TTS on first chunk
**Why**: 400-700ms faster perceived latency (agent starts speaking sooner)

**Implementation** (src/agent/llm_client.py):

```python
from anthropic import AsyncAnthropic

async def generate_response_streaming(prompt: list) -> str:
    """Generate response with streaming for lower latency"""

    client = AsyncAnthropic(api_key=ANTHROPIC_API_KEY)

    full_response = ""
    first_chunk_received = False

    async with client.messages.stream(
        model="claude-sonnet-3-5-20241022",
        messages=prompt,
        max_tokens=150,  # Agent responses are short
        temperature=0.7
    ) as stream:
        async for chunk in stream.text_stream:
            full_response += chunk

            # Start TTS on first chunk (reduces perceived latency)
            if not first_chunk_received and len(full_response) > 20:
                first_chunk_received = True
                # Send partial response to TTS (starts generating audio)
                asyncio.create_task(tts_client.start_synthesis(full_response))

    return full_response
```

**Latency Comparison**:
```
Batch (wait for full response):
  LLM generation: 500ms
  → Wait for completion
  → Send to TTS: 200ms
  Total: 700ms before TTS starts

Streaming (start TTS early):
  LLM first tokens: 100ms
  → Send to TTS immediately: 0ms (parallel)
  → TTS starts at 100ms
  Total: 100ms before TTS starts (600ms faster!)
```

**Key Points**:
- Use `async with client.messages.stream()` for streaming
- Start TTS after ~20 characters (balance quality vs latency)
- Continue collecting full response for database save
- Handle timeouts (collect partial response, retry)

---

### 5. Conversation Summary (Memory Management)

**What**: Summarize conversation every 5 turns to avoid context overflow
**Why**: Keep context window <4,000 tokens, maintain memory of earlier turns

**Implementation** (src/agent/summary_generator.py):

```python
async def generate_summary(
    db: AsyncIOMotorDatabase,
    interview_id: str,
    current_summary: str
) -> str:
    """Generate or update conversation summary"""

    # Get last 10 messages for summary
    messages = await db.transcripts.find(
        {"interview_id": interview_id}
    ).sort("timestamp", -1).limit(10).to_list(length=10)

    messages.reverse()  # Chronological order

    # Build summary prompt
    summary_prompt = f"""
Previous Summary: {current_summary or "None"}

Recent Messages:
{format_messages(messages)}

Generate updated summary (MAX 100 WORDS):
- Key topics discussed
- Candidate strengths observed
- Candidate weaknesses or gaps
- Notable moments

Summary:"""

    client = AsyncAnthropic(api_key=ANTHROPIC_API_KEY)

    response = await client.messages.create(
        model="claude-sonnet-3-5-20241022",
        messages=[{"role": "user", "content": summary_prompt}],
        max_tokens=150
    )

    summary = response.content[0].text.strip()

    # Enforce 500-char limit
    if len(summary) > 500:
        summary = summary[:497] + "..."

    return summary
```

**Update Logic** (in pipeline):

```python
async def process_candidate_message(transcript_id: str):
    # ... load context, generate response ...

    # Update summary every 5 turns
    if (interview["turn_count"] + 1) % 5 == 0:
        new_summary = await generate_summary(
            db,
            interview_id,
            interview["conversation_summary"]
        )

        await db.interviews.update_one(
            {"_id": interview_id},
            {"$set": {"conversation_summary": new_summary}}
        )
```

**Key Points**:
- Update every 5 turns (not every turn - expensive)
- Include previous summary (continuity)
- Use last 10 messages (not all messages - too long)
- Enforce 500-char limit (prevent growth)
- Cost: ~$0.002 per summary update

**Context Growth Without Summaries**:
```
Turn 1: 3,485 tokens
Turn 20: 3,485 + (20 messages × 50 tokens) = 4,485 tokens
Turn 50: 3,485 + (50 × 50) = 5,985 tokens
Turn 100: 3,485 + (100 × 50) = 8,485 tokens (OVERFLOW!)

With summaries (last 6 messages + summary):
Turn 1: 3,485 tokens
Turn 20: 3,485 + (6 × 50) + 50 (summary) = 3,835 tokens
Turn 50: 3,485 + (6 × 50) + 50 = 3,835 tokens
Turn 100: 3,485 + (6 × 50) + 50 = 3,835 tokens (STABLE!)
```

---

### 6. Safeguards (Cost Control)

**What**: Monitor duration and context, force end if limits exceeded
**Why**: Prevent runaway interviews from causing cost overruns

**Implementation** (src/agent/safeguards.py):

```python
from datetime import datetime, timedelta

def check_interview_safeguards(interview: dict) -> SafeguardStatus:
    """Check if interview should continue or be forced to end"""

    status = SafeguardStatus(
        should_continue=True,
        warnings=[],
        actions=[]
    )

    # 1. Duration check
    if interview.get("started_at"):
        duration = datetime.utcnow() - interview["started_at"]
        duration_minutes = duration.total_seconds() / 60

        if duration_minutes >= HARD_DURATION_LIMIT_MINUTES and HARD_DURATION_LIMIT_MINUTES > 0:
            status.should_continue = False
            status.actions.append("FORCE_END_DURATION")
            status.warnings.append(f"Hard duration limit hit: {duration_minutes:.1f} min")

        elif duration_minutes >= SOFT_DURATION_LIMIT_MINUTES:
            status.warnings.append(f"Soft duration limit hit: {duration_minutes:.1f} min")
            status.actions.append("SUGGEST_WRAP_UP")

    # 2. Context window check (estimate)
    estimated_tokens = estimate_context_size(interview)

    if estimated_tokens >= CONTEXT_MAX_TOKENS:
        status.should_continue = False
        status.actions.append("FORCE_END_CONTEXT")
        status.warnings.append(f"Context overflow: {estimated_tokens} tokens")

    elif estimated_tokens >= CONTEXT_WARNING_TOKENS:
        status.warnings.append(f"Context warning: {estimated_tokens} tokens")

    # 3. Abandonment check
    # (Handled separately by background job)

    return status

def estimate_context_size(interview: dict) -> int:
    """Rough estimation of context window usage"""
    static_tokens = 3050  # CV + JD + Company + Persona (cached but still in window)
    summary_tokens = len(interview.get("conversation_summary", "")) // 4
    recent_messages_tokens = 150  # Last 6 messages
    state_tokens = 30

    return static_tokens + summary_tokens + recent_messages_tokens + state_tokens
```

**Force End Logic** (in pipeline):

```python
async def process_candidate_message(transcript_id: str):
    # ... load context ...

    # Check safeguards
    safeguards = check_interview_safeguards(interview)

    # Log all warnings
    for warning in safeguards.warnings:
        logger.warning(f"Interview {interview_id}: {warning}")

    # Force end if needed
    if not safeguards.should_continue:
        reason = "duration" if "FORCE_END_DURATION" in safeguards.actions else "context"
        await force_end_interview(db, interview_id, reason)
        return  # Stop processing

    # Otherwise continue normally
    # ... generate response ...
```

**Graceful Closing**:

```python
async def force_end_interview(db, interview_id: str, reason: str):
    """Gracefully end interview when limits hit"""

    # Generate natural closing message
    closing_messages = {
        "duration": "Thank you so much for your time today. We've covered a lot of ground and I have everything I need. We'll be in touch soon with next steps.",
        "context": "This has been a great conversation. I have all the information I need to make a thorough evaluation. Thanks again for your time."
    }

    closing = closing_messages.get(reason, closing_messages["duration"])

    # Save agent's closing message
    await db.transcripts.insert_one({
        "interview_id": interview_id,
        "speaker": "agent",
        "text": closing,
        "timestamp": datetime.utcnow()
    })

    # Update interview status
    await db.interviews.update_one(
        {"_id": interview_id},
        {
            "$set": {
                "status": "completed",
                "ended_at": datetime.utcnow(),
                f"limits.{reason}_hit": True,
                "limits.forced_end_reason": reason
            }
        }
    )

    logger.warning(f"Interview {interview_id} force-ended: {reason}")
```

**Key Points**:
- Check safeguards on EVERY turn (before generating response)
- Force end gracefully (generate closing message)
- Log all limit triggers for analytics
- Make hard limits configurable (0 = disabled)
- Estimate context size (don't need exact count)

---

### 7. Exception Handling (Circuit Breakers + Fallbacks)

**What**: Retry transient errors, use fallbacks when LLM unavailable
**Why**: Keep interview running even during LLM outages

**Implementation** (src/agent/llm_client.py):

```python
from circuitbreaker import circuit

class LLMClient:

    @circuit(failure_threshold=5, recovery_timeout=60)
    async def generate_response(self, prompt: list) -> str:
        """Generate response with circuit breaker protection"""

        try:
            return await self._generate_with_retry(prompt)

        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            raise  # Circuit breaker will catch

    async def _generate_with_retry(self, prompt: list, max_retries=3) -> str:
        """Retry with exponential backoff"""

        for attempt in range(max_retries):
            try:
                response = await self.client.messages.create(
                    model="claude-sonnet-3-5-20241022",
                    messages=prompt,
                    max_tokens=150,
                    timeout=5.0
                )
                return response.content[0].text

            except (TimeoutError, ConnectionError) as e:
                if attempt == max_retries - 1:
                    raise  # Last attempt, give up

                # Exponential backoff: 1s, 2s, 4s
                delay = 2 ** attempt
                logger.warning(f"LLM retry {attempt+1}/{max_retries} after {delay}s: {e}")
                await asyncio.sleep(delay)
```

**Fallback Handling** (in pipeline):

```python
import random

FALLBACK_RESPONSES = [
    "I'm sorry, could you please clarify that?",
    "Interesting. Can you tell me more about that?",
    "Let's continue. What's your experience with this?",
    "I see. How did you approach that challenge?",
    "Thank you for sharing. Let's move on to the next topic."
]

async def process_candidate_message(transcript_id: str):
    # ... load context, build prompt ...

    try:
        # Try LLM generation
        response_text = await llm_client.generate_response(prompt)
        is_fallback = False

    except Exception as e:
        # LLM failed (circuit open or max retries exceeded)
        logger.error(f"LLM failed, using fallback: {e}")
        response_text = random.choice(FALLBACK_RESPONSES)
        is_fallback = True

    # ... validate, save ...

    output = AgentOutput(
        response_text=response_text,
        phase=interview["phase"],
        should_advance=False,
        is_fallback=is_fallback
    )

    return output
```

**Circuit Breaker States**:

```
CLOSED (normal):
  ✅ All requests go through
  ✅ Failures counted
  ❌ After 5 failures → OPEN

OPEN (broken):
  ❌ All requests immediately fail
  ❌ No LLM calls made
  ✅ Use fallback responses
  ⏱  After 60s → HALF_OPEN

HALF_OPEN (testing):
  ✅ Next request tries LLM
  ✅ If success → CLOSED
  ❌ If failure → OPEN
```

**Key Points**:
- Circuit breaker prevents retry storms (stops calling broken service)
- Fallback responses keep interview running
- Mark fallback responses in output (for metrics)
- Log all failures with context (interview_id, turn_count)
- Auto-recovery after timeout (circuit closes)

---

## Testing Strategies

### 1. Unit Tests (Pure Functions)

**Test prompt builder**:
```python
def test_prompt_builder_structure():
    context = InterviewContext(
        candidate_cv="Sample CV...",
        job_description="Sample JD...",
        # ... other fields
    )

    prompt = build_prompt(context)

    # Verify cacheable section
    assert prompt[0]["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert "Sample CV" in prompt[0]["content"][1]["text"]

    # Verify dynamic section
    assert "LATEST CANDIDATE MESSAGE" in prompt[1]["content"]

    # Verify token count (approximate)
    total_text = "".join(msg["content"] for msg in prompt if isinstance(msg["content"], str))
    estimated_tokens = len(total_text) // 4
    assert 3000 < estimated_tokens < 4000
```

### 2. Integration Tests (With Mocks)

**Test full pipeline**:
```python
@pytest.mark.asyncio
async def test_pipeline_end_to_end(mocker):
    # Mock MongoDB
    mock_db = mocker.Mock()
    mock_db.transcripts.find_one.return_value = {"interview_id": "123", "text": "Hello"}
    mock_db.interviews.find_one.return_value = {"phase": "INTRO", "turn_count": 0}
    # ... mock other queries

    # Mock LLM
    mock_llm = mocker.patch("src.agent.llm_client.generate_response")
    mock_llm.return_value = "Nice to meet you! Tell me about your background."

    # Run pipeline
    output = await process_candidate_message("transcript_123")

    # Assertions
    assert output.response_text == "Nice to meet you! Tell me about your background."
    assert not output.is_fallback
    mock_db.transcripts.insert_one.assert_called_once()  # Saved response
```

### 3. Load Tests

**100 concurrent interviews**:
```python
@pytest.mark.asyncio
async def test_100_concurrent_interviews(mocker):
    # Mock DB and LLM
    # ...

    # Launch 100 pipelines
    tasks = [
        process_candidate_message(f"transcript_{i}")
        for i in range(100)
    ]

    start = time.time()
    results = await asyncio.gather(*tasks)
    duration = time.time() - start

    # All succeeded
    assert len(results) == 100
    assert all(not r.is_fallback for r in results)

    # No excessive queuing
    assert duration < 2.0  # Should complete in ~1-2s (parallel)
```

---

## Deployment

### Docker

**Dockerfile**:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install Poetry
RUN pip install poetry

# Copy dependency files
COPY pyproject.toml poetry.lock ./

# Install dependencies (no dev deps)
RUN poetry install --no-dev --no-root

# Copy source code
COPY src/ ./src/

# Run agent
CMD ["poetry", "run", "python", "src/main.py"]
```

### Kubernetes

**deployment.yaml**:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: interview-agent
spec:
  replicas: 3  # Start with 3 pods
  selector:
    matchLabels:
      app: interview-agent
  template:
    metadata:
      labels:
        app: interview-agent
    spec:
      containers:
      - name: agent
        image: interview-agent:latest
        env:
        - name: MONGODB_URI
          valueFrom:
            secretKeyRef:
              name: mongodb-secret
              key: uri
        - name: ANTHROPIC_API_KEY
          valueFrom:
            secretKeyRef:
              name: anthropic-secret
              key: api-key
        resources:
          requests:
            cpu: 500m
            memory: 512Mi
          limits:
            cpu: 2000m
            memory: 2Gi
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: interview-agent-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: interview-agent
  minReplicas: 3
  maxReplicas: 20
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

---

## Monitoring

### Metrics to Track

```python
from prometheus_client import Counter, Histogram, Gauge

# Latency
pipeline_latency = Histogram(
    "agent_pipeline_latency_seconds",
    "Time to process candidate message",
    buckets=[0.1, 0.3, 0.5, 0.7, 0.9, 1.2, 2.0]
)

# Costs
token_usage = Counter(
    "agent_tokens_used_total",
    "Total tokens used",
    ["type"]  # "full" or "cached"
)

cost = Counter(
    "agent_cost_dollars_total",
    "Total cost in dollars"
)

# Cache efficiency
cache_hits = Counter("agent_cache_hits_total", "Cache hits")
cache_misses = Counter("agent_cache_misses_total", "Cache misses")

# Errors
fallback_responses = Counter("agent_fallback_responses_total", "Fallback responses used")
validation_failures = Counter("agent_validation_failures_total", "Validation failures")

# Active interviews
active_interviews = Gauge("agent_active_interviews", "Currently processing interviews")
```

### Dashboards

**Grafana queries**:
```
# P95 latency
histogram_quantile(0.95, sum(rate(agent_pipeline_latency_seconds_bucket[5m])) by (le))

# Cache hit rate
rate(agent_cache_hits_total[5m]) / (rate(agent_cache_hits_total[5m]) + rate(agent_cache_misses_total[5m]))

# Cost per hour
rate(agent_cost_dollars_total[1h]) * 3600

# Fallback rate
rate(agent_fallback_responses_total[5m]) / rate(agent_pipeline_latency_seconds_count[5m])
```

---

## Troubleshooting

### Issue: High Latency (>900ms P95)

**Diagnosis**:
```python
# Add timing logs
logger.info(f"Stage 1 (load context): {stage1_duration}ms")
logger.info(f"Stage 2 (build prompt): {stage2_duration}ms")
logger.info(f"Stage 3 (LLM): {stage3_duration}ms")
logger.info(f"Stage 4 (validate): {stage4_duration}ms")
logger.info(f"Stage 5 (save): {stage5_duration}ms")
```

**Solutions**:
- If Stage 1 slow: Check MongoDB indexes, use projections
- If Stage 3 slow: Check LLM model (use Haiku?), verify streaming
- If Stage 5 slow: Async writes, don't wait for confirmation

---

### Issue: Low Cache Hit Rate (<90%)

**Diagnosis**:
```python
# Log cache status
logger.info(f"Cache status - hit: {cache_hit}, usage: {usage}")
```

**Solutions**:
- Verify `cache_control` markers in prompt
- Check cache expiration (5 min limit)
- Verify CV/JD haven't changed mid-interview

---

### Issue: High Fallback Rate (>5%)

**Diagnosis**:
```python
# Log LLM failures
logger.error(f"LLM failed: {exception_type}, {error_message}")
```

**Solutions**:
- Check Anthropic API status
- Increase timeout (currently 5s)
- Check rate limits
- Verify API key is valid

---

## Summary

This implementation guide covers:
1. ✅ Environment setup and quick start
2. ✅ Core concepts (change streams, caching, context loading, streaming, summaries, safeguards, exceptions)
3. ✅ Testing strategies (unit, integration, load)
4. ✅ Deployment (Docker, Kubernetes)
5. ✅ Monitoring (Prometheus, Grafana)
6. ✅ Troubleshooting common issues

**Next Steps**:
1. Follow tasks.md in order
2. Write tests FIRST (TDD)
3. Implement MVP (US1 + US5)
4. Validate performance (<900ms, <$0.50)
5. Add US2 + US4 for production
6. Deploy!
