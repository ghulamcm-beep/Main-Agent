# Implementation Plan: AI Interview Agent

**Branch**: `ai-interview-agent` | **Date**: 2026-02-18 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/ai-interview-agent/spec.md`

## Summary

Build a real-time AI interview agent that generates contextual responses within 500-900ms by listening to MongoDB change streams, loading interview context via references (not duplicates), calling **Gemini Flash 2.5** with streaming API, and implementing safeguards to prevent runaway costs. The agent uses a simple async pipeline for conversation management and supports easy model switching (Gemini → OpenAI → Anthropic).

**Key Technical Approach**:
- **Simple async pipeline** (5 stages: load → build → generate → validate → save)
- **Gemini Flash 2.5** as primary LLM (with multi-model abstraction layer)
- Async Python with Motor (async MongoDB driver)
- MongoDB change streams for event-driven architecture
- Local development setup (MongoDB already installed)
- Direct Gemini SDK (no LangChain/LangGraph overhead)
- No STT/TTS implementation (out of scope - handled by external services)

## Technical Context

**Language/Version**: Python 3.13 (with uv package manager)
**Primary Dependencies**:
- `google-generativeai` (Gemini Flash 2.5 SDK)
- `motor` (async MongoDB driver)
- `pydantic` (data validation)
- `python-dotenv` (environment config)
- `aiohttp` (async HTTP client for TTS)

**Storage**: MongoDB (local installation, change streams)
**Testing**: `pytest`, `pytest-asyncio`
**Target Platform**: Local development (Windows/Linux)
**Project Type**: Async pipeline with multi-model support
**Performance Goals**:
- <900ms perceived latency (P95)
- Support 10-50 concurrent interviews (local development)
- Efficient token usage with context caching

**Constraints**:
- <900ms P95 latency (natural conversation timing)
- Minimal cost per interview (using Gemini Flash 2.5 - free tier initially)
- <2M token context window (Gemini 2.0 Flash supports up to 1M tokens)

**Scale/Scope**:
- Local development and testing
- 10-50 concurrent interviews initially
- Easy model switching (Gemini → OpenAI → Anthropic)
- Agent-based architecture using LangGraph

## Simple Pipeline Architecture

### Why Simple Pipeline (No LangGraph)?

**Direct async pipeline** - No framework overhead, just clean Python async code:

1. **Simplicity**: 5-stage pipeline is easier to understand and debug
2. **Performance**: No framework overhead, direct control over execution
3. **Flexibility**: Easy to modify and extend
4. **Transparency**: Clear flow from input to output

### Pipeline Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    SIMPLE ASYNC PIPELINE                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  MongoDB Change Stream (New Candidate Message)                  │
│         ↓                                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 1: LOAD CONTEXT (50-100ms)                       │   │
│  │    • Fetch interview document                           │   │
│  │    • Parallel fetch: candidate, job, company            │   │
│  │    • Fetch last 6 messages                              │   │
│  │    • Check safeguards (duration, context)               │   │
│  └─────────────────────────────────────────────────────────┘   │
│         ↓                                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 2: BUILD PROMPT (10-20ms)                        │   │
│  │    • Structure prompt with static context               │   │
│  │    • Add dynamic context (summary, messages)            │   │
│  │    • Add current candidate message                      │   │
│  └─────────────────────────────────────────────────────────┘   │
│         ↓                                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 3: CALL GEMINI (100-500ms)                       │   │
│  │    • Stream response from Gemini Flash 2.5              │   │
│  │    • First chunk arrives in 100-300ms                   │   │
│  │    • Start TTS immediately                              │   │
│  └─────────────────────────────────────────────────────────┘   │
│         ↓                                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 4: VALIDATE OUTPUT (5-10ms)                      │   │
│  │    • Check length <500 chars                            │   │
│  │    • Detect JSON/metadata                               │   │
│  │    • Detect prompt leaks                                │   │
│  └─────────────────────────────────────────────────────────┘   │
│         ↓                                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 5: SAVE & SEND (50-100ms)                        │   │
│  │    • Save agent response to MongoDB                     │   │
│  │    • Update interview state (turn_count, phase)         │   │
│  │    • Update summary (every 5 turns)                     │   │
│  │    • Send text to TTS service                           │   │
│  └─────────────────────────────────────────────────────────┘   │
│         ↓                                                       │
│  TTS Service → Candidate Hears Response                         │
│                                                                 │
│  TOTAL: 215-730ms (Agent Only)                                  │
│  PERCEIVED: 500-900ms (Including STT/TTS)                       │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Multi-Model Support Design

**Abstraction Layer** - Easy to switch LLM providers:

```python
from abc import ABC, abstractmethod
import google.generativeai as genai

class LLMProvider(ABC):
    """Abstract base for LLM providers"""

    @abstractmethod
    async def generate(self, prompt: str) -> str:
        """Generate response from LLM"""
        pass

class GeminiProvider(LLMProvider):
    """Gemini Flash 2.5 implementation"""

    def __init__(self, api_key: str, model: str = "gemini-2.0-flash-exp"):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(model)

    async def generate(self, prompt: str) -> str:
        response = await self.model.generate_content_async(
            prompt,
            generation_config=genai.GenerationConfig(
                temperature=0.7,
                max_output_tokens=150
            )
        )
        return response.text

class OpenAIProvider(LLMProvider):
    """OpenAI GPT-4 implementation (for future)"""

    def __init__(self, api_key: str, model: str = "gpt-4-turbo"):
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model

    async def generate(self, prompt: str) -> str:
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=150,
            temperature=0.7
        )
        return response.choices[0].message.content

class AnthropicProvider(LLMProvider):
    """Anthropic Claude implementation (for future)"""

    def __init__(self, api_key: str, model: str = "claude-sonnet-4"):
        from anthropic import AsyncAnthropic
        self.client = AsyncAnthropic(api_key=api_key)
        self.model = model

    async def generate(self, prompt: str) -> str:
        response = await self.client.messages.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=150,
            temperature=0.7
        )
        return response.content[0].text

# Factory pattern
def get_llm_provider(provider: str) -> LLMProvider:
    import os

    if provider == "gemini":
        return GeminiProvider(
            api_key=os.getenv("GEMINI_API_KEY"),
            model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")
        )
    elif provider == "openai":
        return OpenAIProvider(
            api_key=os.getenv("OPENAI_API_KEY"),
            model=os.getenv("OPENAI_MODEL", "gpt-4-turbo")
        )
    elif provider == "anthropic":
        return AnthropicProvider(
            api_key=os.getenv("ANTHROPIC_API_KEY"),
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4")
        )
    else:
        raise ValueError(f"Unknown provider: {provider}")
```

**Configuration** (.env):
```bash
# Model selection
LLM_PROVIDER=gemini  # "gemini" | "openai" | "anthropic"
GEMINI_MODEL=gemini-2.0-flash-exp
GEMINI_API_KEY=your-key-here

# Future models (for easy switching)
# OPENAI_MODEL=gpt-4-turbo
# OPENAI_API_KEY=sk-...
# ANTHROPIC_MODEL=claude-sonnet-4
# ANTHROPIC_API_KEY=sk-ant-...
```

## System Outputs

### What the Agent Produces

**1. Agent Responses** (saved to MongoDB transcripts collection)

```javascript
{
  _id: ObjectId("..."),
  interview_id: ObjectId("..."),
  speaker: "agent",
  text: "That's impressive experience! Can you tell me more about how you handled scaling challenges with MongoDB?",
  timestamp: ISODate("2026-02-18T10:30:45Z"),
  audio_url: null,  // TTS service will populate this
  metadata: {
    phase: "TECHNICAL",
    turn_count: 12,
    is_fallback: false,
    llm_provider: "gemini",
    generation_time_ms: 450,
    tokens_used: 120
  }
}
```

**2. Updated Interview State** (updates to interviews collection)

```javascript
{
  _id: ObjectId("..."),
  candidate_id: ObjectId("..."),
  job_id: ObjectId("..."),
  status: "in_progress",  // Updated
  phase: "TECHNICAL",     // Updated on phase transitions
  turn_count: 12,         // Incremented each turn
  conversation_summary: "Candidate has 5 years backend experience...",  // Updated every 5 turns
  started_at: ISODate("..."),
  ended_at: null,
  limits: {
    max_duration_hit: false,
    context_overflow: false,
    forced_end_reason: null
  },
  metrics: {  // NEW: tracking metrics
    total_tokens_used: 48500,
    avg_response_time_ms: 650,
    cache_hit_rate: 0.94,
    llm_provider: "gemini"
  },
  updated_at: ISODate("2026-02-18T10:30:45Z")
}
```

**3. Conversation Summary** (generated every 5 turns)

```
Example summary after 15 turns:
"Candidate discussed 5 years of backend development experience with Python and MongoDB. Led a team of 4 engineers at previous company. Strong on system design and microservices architecture. Mentioned experience with Redis caching and Kubernetes deployments. Weakness: limited experience with real-time systems (only basic WebSocket knowledge). Currently working on scaling challenges for 10M+ users."
```

**4. TTS Handoff** (HTTP POST to TTS service)

```json
POST http://localhost:8080/synthesize
{
  "interview_id": "65f1a2b3c4d5e6f7g8h9i0j1",
  "text": "That's impressive experience! Can you tell me more about how you handled scaling challenges with MongoDB?",
  "speaker": "agent",
  "voice_id": "interviewer_professional",
  "speed": 1.0
}
```

**5. Phase Transitions** (logged and updated in state)

```
Turn 4: INTRO → EXPERIENCE
  Reason: Rapport established, min turns met, LLM signaled should_advance

Turn 12: EXPERIENCE → TECHNICAL
  Reason: Work history covered, max turns approaching

Turn 25: TECHNICAL → BEHAVIORAL
  Reason: Core skills assessed, LLM signaled should_advance
```

**6. Safeguard Triggers** (logged to console/file)

```
[WARNING] Interview 65f1a2b3... | Turn 45 | Duration: 62 minutes (approaching soft limit 90 min)
[WARNING] Interview 65f1a2b3... | Turn 78 | Context: 145,000 tokens (warning threshold 150K)
[CRITICAL] Interview 65f1a2b3... | Turn 95 | Duration: 122 minutes (HARD LIMIT HIT - forcing end)
```

**7. LangGraph State Snapshots** (for debugging/resume)

```python
# State at any point in the graph
{
  "interview_id": "65f1a2b3c4d5e6f7g8h9i0j1",
  "phase": "TECHNICAL",
  "turn_count": 12,
  "agent_response": "That's impressive experience!...",
  "should_advance_phase": false,
  "should_end_interview": false,
  "estimated_context_tokens": 3850,
  "recent_messages": [
    {"speaker": "candidate", "text": "I worked with MongoDB for 3 years..."},
    {"speaker": "agent", "text": "What was your biggest challenge?"},
    {"speaker": "candidate", "text": "Scaling to 10M users..."},
    # ... last 6 messages
  ]
}
```

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Principles from `.specify/memory/constitution.md`:**
- ✅ **Simplicity**: Single-purpose service, minimal abstractions
- ✅ **No over-engineering**: Direct MongoDB access (no ORM), simple retry logic
- ✅ **Testability**: Pure functions for prompt building, validation, summary generation
- ✅ **Performance**: Async throughout, prompt caching, indexed queries
- ✅ **Cost-consciousness**: Prompt caching mandatory, token usage monitored
- ✅ **Security**: Input sanitization, output filtering, role locking

**No violations**: This design follows SDD principles - simple, testable, cost-effective.

## Project Structure

### Documentation (this feature)

```text
specs/ai-interview-agent/
├── spec.md              # Feature requirements and user stories
├── plan.md              # This file - architecture and technical decisions
└── tasks.md             # Implementation tasks (created by /sp.tasks)
```

### Source Code (repository root)

```text
Main-Agent/
├── src/
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── pipeline.py          # Main agent pipeline class
│   │   ├── context_loader.py    # Load interview context from MongoDB
│   │   ├── prompt_builder.py    # Build cacheable prompts
│   │   ├── llm_client.py        # Anthropic streaming client
│   │   ├── validator.py         # Output validation
│   │   ├── safeguards.py        # Duration/context monitoring
│   │   └── models.py            # Pydantic models (AgentInput, AgentOutput)
│   ├── exceptions.py            # Custom exception hierarchy
│   ├── config.py                # Configuration management
│   └── main.py                  # Entry point (change stream listener)
│
├── tests/
│   ├── unit/
│   │   ├── test_prompt_builder.py
│   │   ├── test_validator.py
│   │   ├── test_safeguards.py
│   │   └── test_models.py
│   ├── integration/
│   │   ├── test_pipeline.py
│   │   ├── test_context_loader.py
│   │   └── test_llm_client.py
│   └── fixtures/
│       ├── sample_cv.txt
│       ├── sample_jd.txt
│       └── sample_transcript.json
│
├── .specify/                    # SpecKit Plus templates (already exists)
├── specs/                       # Feature specs (this directory)
├── history/                     # PHRs and ADRs
├── pyproject.toml               # Poetry dependencies
├── .env.example                 # Environment variables template
└── README.md
```

**Structure Decision**: Single Python service (Option 1) - no frontend, no separate backend. This is a headless async service that connects MongoDB → LLM → TTS.

## Architecture

### High-Level Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                      AGENT PIPELINE FLOW                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  [Candidate speaks] → STT → MongoDB transcripts INSERT          │
│                                    ↓                            │
│                         CHANGE STREAM TRIGGER                   │
│                                    ↓                            │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 1: LOAD CONTEXT (50-100ms)                       │   │
│  │    • Fetch interview document (1 query)                 │   │
│  │    • Parallel fetch: job + candidate (2 queries)        │   │
│  │    • Fetch company via job.company_id (1 query)         │   │
│  │    • Fetch last 6 messages (1 query)                    │   │
│  │    Total: 5 queries, parallelized to ~100ms             │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                    ↓                            │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 2: BUILD PROMPT (10-20ms)                        │   │
│  │    • Structure: CACHEABLE (3,050 tok) + DYNAMIC (435)   │   │
│  │    • Cacheable: CV + JD + Company + Persona             │   │
│  │    • Dynamic: Summary + Recent 6 + Latest message       │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                    ↓                            │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 3: LLM STREAMING (100-500ms)                     │   │
│  │    • Call Claude API with streaming                     │   │
│  │    • First token: 100-300ms                             │   │
│  │    • Start TTS immediately on first chunk               │   │
│  │    • Full response: 500ms                               │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                    ↓                            │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 4: VALIDATE OUTPUT (5-10ms)                      │   │
│  │    • Check length <500 chars                            │   │
│  │    • Detect JSON/metadata                               │   │
│  │    • Detect prompt leaks                                │   │
│  │    • Reject if invalid → use fallback                   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                    ↓                            │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STAGE 5: SAVE & SEND (50-100ms)                        │   │
│  │    • Save agent response to transcripts                 │   │
│  │    • Update summary if turn_count % 5 == 0              │   │
│  │    • Update phase if advancing                          │   │
│  │    • Send text to TTS service                           │   │
│  │    • Update safeguard metrics                           │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                    ↓                            │
│  [TTS generates audio] → [Candidate hears response]             │
│                                                                 │
│  TOTAL LATENCY: 215-730ms (AGENT ONLY)                          │
│  PERCEIVED LATENCY: 500-900ms (including STT/TTS)               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Data Flow - Prompt Caching Strategy

**Critical**: CV/JD/Company are stored ONCE in database, loaded via references, and CACHED in LLM prompt.

```
TURN 1:
┌─────────────────────────────────────────────────────────────┐
│ Load from DB (via ObjectId references)                     │
│   candidates.find_one({_id: interview.candidate_id})       │
│   → cv_text: "..." (1,700 tokens)                           │
│   jobs.find_one({_id: interview.job_id})                   │
│   → description: "..." (900 tokens)                         │
│   companies.find_one({_id: job.company_id})                │
│   → info: "..." (350 tokens)                                │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ Build Prompt (cacheable structure)                         │
│                                                             │
│  CACHEABLE SECTION (3,050 tokens) - marked with cache key  │
│  ┌───────────────────────────────────────────────────────┐ │
│  │ Base Persona: 100 tokens                              │ │
│  │ Candidate CV: 1,700 tokens                            │ │
│  │ Job Description: 900 tokens                           │ │
│  │ Company Info: 350 tokens                              │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                             │
│  DYNAMIC SECTION (435 tokens) - not cached                 │
│  ┌───────────────────────────────────────────────────────┐ │
│  │ Phase state: 30 tokens                                │ │
│  │ Conversation summary: 175 tokens                      │ │
│  │ Recent 6 messages: 150 tokens                         │ │
│  │ Latest candidate message: 80 tokens                   │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                             │
│ TOTAL: 3,485 tokens sent to LLM                             │
│ COST: 3,485 tokens @ $3/MTok = $0.0105                     │
└─────────────────────────────────────────────────────────────┘

TURN 2-N:
┌─────────────────────────────────────────────────────────────┐
│ Load from DB - SAME REFERENCES                             │
│   (CV/JD/Company haven't changed)                           │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ Build Prompt - CACHE HIT                                   │
│                                                             │
│  CACHEABLE SECTION (3,050 tokens) - CACHE HIT              │
│  ┌───────────────────────────────────────────────────────┐ │
│  │ Reference cache ID (not sent again!)                  │ │
│  │ Charged at $0.30/MTok (90% discount)                  │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                             │
│  DYNAMIC SECTION (435 tokens) - full price                 │
│  ┌───────────────────────────────────────────────────────┐ │
│  │ Updated phase, summary, messages                      │ │
│  │ Charged at $3/MTok                                    │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                             │
│ COST: 435 @ $3/MTok + 3,050 @ $0.30/MTok = $0.0022         │
│ SAVINGS: 79% per turn                                       │
└─────────────────────────────────────────────────────────────┘
```

### Database Schema (Normalized - Already Exists)

**Assumption**: MongoDB collections already exist with this schema.

```javascript
// companies collection
{
  _id: ObjectId,
  name: string,
  info: string,  // Stored ONCE, referenced by jobs
  created_at: timestamp,
  updated_at: timestamp
}

// jobs collection
{
  _id: ObjectId,
  title: string,
  description: string,  // Stored ONCE, referenced by interviews
  company_id: ObjectId, // Reference to companies
  required_skills: [string],
  experience_level: string,
  created_at: timestamp,
  updated_at: timestamp
}

// candidates collection
{
  _id: ObjectId,
  name: string,
  email: string (unique),
  cv_text: string,  // Stored ONCE, referenced by interviews
  phone: string,
  created_at: timestamp,
  updated_at: timestamp
}

// interviews collection
{
  _id: ObjectId,
  candidate_id: ObjectId,  // Reference to candidates
  job_id: ObjectId,        // Reference to jobs
  status: "scheduled" | "in_progress" | "completed" | "abandoned",
  phase: "INTRO" | "EXPERIENCE" | "TECHNICAL" | "BEHAVIORAL" | "CLOSING",
  started_at: timestamp,
  ended_at: timestamp,
  conversation_summary: string (max 500 chars),
  turn_count: number,

  // Safeguards
  limits: {
    max_duration_hit: bool,
    max_turns_hit: bool,
    context_overflow: bool,
    forced_end_reason: string | null
  },

  created_at: timestamp,
  updated_at: timestamp
}

// transcripts collection (change stream target)
{
  _id: ObjectId,
  interview_id: ObjectId,  // Reference to interviews
  speaker: "candidate" | "agent",
  text: string,
  timestamp: timestamp,
  audio_url: string (optional),
  confidence_score: number (optional, STT only)
}
```

**Indexes (assumed to exist)**:
- `transcripts`: `{interview_id: 1, timestamp: -1}`, `{speaker: 1}`
- `interviews`: `{candidate_id: 1}`, `{job_id: 1}`, `{status: 1}`
- `candidates`: `{email: 1}` (unique)
- `jobs`: `{company_id: 1}`

## Key Design Decisions

### Decision 1: Event-Driven Architecture (MongoDB Change Streams)

**Options Considered**:
1. **Polling** - Query transcripts table every N seconds for new messages
2. **Message Queue** - STT publishes to queue, agent consumes
3. **Change Streams** - MongoDB native event stream

**Decision**: Change Streams (Option 3)

**Rationale**:
- ✅ Real-time (no polling delay)
- ✅ Native MongoDB feature (no additional infrastructure)
- ✅ Guaranteed ordering and exactly-once delivery
- ✅ Resumable (handles crashes gracefully)
- ❌ Requires MongoDB 4.0+ (acceptable - we're on 6.0+)

**Trade-offs**:
- Tightly coupled to MongoDB (acceptable - it's our source of truth)
- Requires handling reconnections (addressed with Motor's built-in support)

---

### Decision 2: Prompt Caching Strategy (Structured Prompts)

**Options Considered**:
1. **No caching** - Send full context every turn
2. **Summary only** - Summarize CV/JD, send summary
3. **Prompt caching** - Structure prompt with cacheable prefix

**Decision**: Prompt Caching (Option 3)

**Rationale**:
- ✅ 62% cost reduction ($0.43 vs $1.14 per 30-min interview)
- ✅ No quality loss (full CV/JD available to model)
- ✅ Simple implementation (structure prompt correctly)
- ✅ 95% cache hit rate (CV/JD rarely change mid-interview)

**Trade-offs**:
- Requires structuring prompts with cacheable prefix (acceptable - straightforward)
- Cache expires after 5 minutes of inactivity (acceptable - interviews are continuous)

---

### Decision 3: Storage Optimization (References, Not Duplicates)

**Options Considered**:
1. **Denormalize** - Copy CV/JD/Company into each interview document
2. **Normalize** - Store once, reference by ObjectId

**Decision**: Normalize (Option 2) - Already implemented in schema

**Rationale**:
- ✅ No data duplication (candidate applies to multiple jobs → one CV)
- ✅ CV updates propagate to all interviews automatically
- ✅ Lower storage costs
- ❌ Requires joins (acceptable - <100ms with indexed queries)

**Trade-offs**:
- 4-5 queries per turn instead of 1 (mitigated with parallelization)
- Slightly more complex code (acceptable - cleaner data model)

---

### Decision 4: Streaming vs Batch LLM Calls

**Options Considered**:
1. **Batch** - Wait for full LLM response, then send to TTS
2. **Streaming** - Stream tokens, start TTS on first chunk

**Decision**: Streaming (Option 2)

**Rationale**:
- ✅ 400-700ms faster perceived latency (agent starts speaking sooner)
- ✅ Feels natural (humans don't wait for full thought before speaking)
- ✅ Anthropic SDK supports streaming natively
- ❌ More complex error handling (partial responses)

**Trade-offs**:
- Must handle mid-stream timeouts (addressed with partial response collection + retry)
- TTS must support streaming input (assumed to exist)

---

### Decision 5: Safeguards (Monitoring, Not Hard Limits by Default)

**Options Considered**:
1. **Hard limits** - Force-end all interviews at 90 min
2. **No limits** - Let interviews run indefinitely
3. **Configurable** - Monitor always, enforce limits optionally

**Decision**: Configurable (Option 3)

**Rationale**:
- ✅ Flexibility (some interviews may need 2+ hours)
- ✅ Cost visibility (always log metrics)
- ✅ Safety net (can enable hard limits in production if needed)
- ✅ Graceful handling (no abrupt cutoffs unless configured)

**Trade-offs**:
- Requires configuration management (acceptable - environment variables)
- Risk of runaway costs if not monitored (mitigated with alerting)

---

### Decision 6: Exception Handling Strategy (Circuit Breakers + Fallbacks)

**Options Considered**:
1. **Fail fast** - Return error to user immediately
2. **Retry forever** - Keep trying until success
3. **Circuit breaker + fallbacks** - Retry limited, then degrade gracefully

**Decision**: Circuit Breaker + Fallbacks (Option 3)

**Rationale**:
- ✅ Resilient (interview continues even if LLM is down)
- ✅ User experience preserved (fallback responses are generic but acceptable)
- ✅ Prevents cascade failures (circuit breaker stops retry storms)
- ✅ Automatic recovery (circuit closes after timeout)

**Trade-offs**:
- Fallback responses are lower quality (acceptable - rare case)
- Additional complexity (acceptable - circuitbreaker library handles it)

## Implementation Phases

### Phase 1: Setup (Foundational)

**Purpose**: Project initialization and basic structure

1. Initialize Python project with Poetry
2. Setup MongoDB connection with Motor
3. Configure environment variables (.env)
4. Setup logging infrastructure
5. Create Pydantic models (AgentInput, AgentOutput)

**Checkpoint**: MongoDB connection works, logging is active

---

### Phase 2: Core Pipeline (MVP - User Story 1)

**Purpose**: End-to-end agent response generation

1. Implement change stream listener (src/main.py)
2. Implement context loader (src/agent/context_loader.py)
   - Load interview via interview_id
   - Parallel load: candidate, job, company
   - Load last 6 messages
3. Implement prompt builder (src/agent/prompt_builder.py)
   - Structure with cacheable prefix
   - Build dynamic section
4. Implement LLM client (src/agent/llm_client.py)
   - Streaming API call
   - Handle partial responses
5. Implement validator (src/agent/validator.py)
   - Check length, JSON, prompt leaks
6. Implement pipeline orchestrator (src/agent/pipeline.py)
   - Coordinate all stages
   - Save response
   - Hand off to TTS

**Checkpoint**: Can process one candidate message end-to-end in <900ms

---

### Phase 3: Conversation Memory (User Story 2)

**Purpose**: Multi-turn conversation support

1. Implement summary generator
   - Call LLM to summarize last 10 messages
   - Enforce 500-char limit
2. Add summary update logic (every 5 turns)
3. Add recent messages loader (last 6 only)
4. Test multi-turn conversations

**Checkpoint**: 20-turn conversation maintains context without overflow

---

### Phase 4: Safeguards (User Story 4)

**Purpose**: Cost control and safety

1. Implement duration monitoring (src/agent/safeguards.py)
   - Track started_at
   - Log warnings at soft limit
   - Force end at hard limit (if configured)
2. Implement context window estimation
   - Approximate token count
   - Log warnings at 150K
   - Force end at 180K
3. Implement abandonment detection
   - Timeout after 3 min silence
4. Implement candidate message truncation (1000 chars)

**Checkpoint**: Runaway interviews are detected and handled gracefully

---

### Phase 5: Exception Handling (User Story 1 completion)

**Purpose**: Production resilience

1. Implement retry logic with exponential backoff
2. Implement circuit breaker for LLM service
3. Implement fallback response system
4. Add structured error logging

**Checkpoint**: System degrades gracefully under LLM outage

---

### Phase 6: Interview Phases (User Story 3)

**Purpose**: Structured interview flow

1. Add phase transition logic
   - Min/max turns per phase
   - LLM-driven advancement
2. Add phase-specific prompts
3. Test full interview flow (INTRO → CLOSING)

**Checkpoint**: Full interview completes with all phases

---

### Phase 7: Testing & Optimization

**Purpose**: Production readiness

1. Unit tests for all components
2. Integration tests for full pipeline
3. Load testing (100 concurrent interviews)
4. Latency profiling and optimization
5. Prompt caching validation (95% hit rate)

**Checkpoint**: All tests pass, latency <900ms P95, cache hit rate >95%

## Performance Targets

| Metric | Target | Maximum | Measurement |
|--------|--------|---------|-------------|
| Perceived latency | 500-900ms | 1200ms | P95 |
| Context loading | <100ms | <150ms | P99 |
| Prompt building | <20ms | <50ms | P99 |
| LLM first token | 100-300ms | 500ms | P95 |
| Full LLM response | <500ms | <800ms | P95 |
| Output validation | <10ms | <20ms | P99 |
| Save + TTS handoff | <100ms | <150ms | P99 |
| **Total agent pipeline** | **<730ms** | **<1200ms** | **P95** |
| Concurrent interviews | 100 | 500 | Load test |
| Cache hit rate | >95% | >90% | Per interview |
| Cost per 30-min interview | <$0.43 | <$0.50 | Average |
| Fallback rate | <5% | <10% | % of turns |

## Configuration

**Environment Variables**:

```bash
# MongoDB
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=interviews

# Anthropic
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-3-5-20241022

# TTS Service
TTS_SERVICE_URL=http://tts-service:8080/synthesize

# Safeguards (optional)
SOFT_DURATION_LIMIT_MINUTES=90
HARD_DURATION_LIMIT_MINUTES=120  # 0 = disabled
CONTEXT_WARNING_TOKENS=150000
CONTEXT_MAX_TOKENS=180000
SILENCE_TIMEOUT_SECONDS=180

# Performance
MAX_CONCURRENT_INTERVIEWS=100
LLM_TIMEOUT_SECONDS=5
LLM_MAX_RETRIES=3

# Circuit Breaker
CIRCUIT_BREAKER_FAILURE_THRESHOLD=5
CIRCUIT_BREAKER_RECOVERY_TIMEOUT=60
```

## Testing Strategy

### Unit Tests (Pure Functions)

- `test_prompt_builder.py` - Prompt structure, caching markers
- `test_validator.py` - Output validation rules
- `test_safeguards.py` - Duration/context calculations
- `test_models.py` - Pydantic model validation

### Integration Tests (With Mocks)

- `test_context_loader.py` - MongoDB queries (mock DB)
- `test_llm_client.py` - Streaming LLM calls (mock Anthropic)
- `test_pipeline.py` - Full pipeline (mock DB + LLM)

### End-to-End Tests (Real MongoDB, Mocked LLM)

- Full interview flow (20 turns)
- Phase transitions
- Summary updates
- Safeguard triggers

### Load Tests

- 100 concurrent interviews
- Latency distribution (P50, P95, P99)
- Cache hit rate validation
- Cost tracking

## Monitoring & Observability

**Metrics to Track**:

- Pipeline latency (per stage, P50/P95/P99)
- Cache hit rate (%)
- Token usage per turn
- Cost per interview
- Fallback rate (%)
- Validation failure rate (%)
- Circuit breaker state
- Concurrent interview count

**Logs to Capture**:

- Interview start/end
- Phase transitions
- Safeguard triggers (duration, context)
- LLM errors and retries
- Validation failures
- Exception stack traces (with interview_id context)

## Security Considerations

1. **Input Sanitization**: Detect prompt injection patterns in candidate messages
2. **Output Filtering**: Reject responses containing prompt leaks or metadata
3. **Role Locking**: Base persona enforces agent role (never allow reversal)
4. **Secrets Management**: API keys in environment variables, never logged
5. **Data Privacy**: CV/JD not logged in plaintext (redact in logs)

## Deployment

**Container**: Docker image with Python 3.11
**Orchestration**: Kubernetes (horizontal pod autoscaling based on concurrent interviews)
**Scaling**: Stateless service - scale horizontally as needed
**Dependencies**: MongoDB (external), TTS service (external)

## Open Questions

- [ ] TTS service API contract? (Assumed POST /synthesize with {text, interview_id})
- [ ] Hiring decision component integration? (Post-completion data consumption)
- [ ] Monitoring/alerting platform? (Prometheus? DataDog?)
- [ ] Production MongoDB cluster specs? (Replica set required for change streams)

## Success Metrics (from spec.md)

- ✅ Agent generates responses in <900ms (P95)
- ✅ Cache hit rate >95%
- ✅ Cost per 30-min interview <$0.50
- ✅ Context window usage <180K tokens
- ✅ Fallback rate <5%
- ✅ Validation failure rate <2%
- ✅ 100 concurrent interviews supported
- ✅ Graceful LLM outage handling
- ✅ 90%+ responses reference CV/JD
- ✅ No runaway interviews
