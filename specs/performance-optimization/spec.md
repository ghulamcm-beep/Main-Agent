# Performance Optimization Specification

## Overview

Optimize the AI interview agent to achieve **<500ms response time** (target: 240-320ms average) while maintaining **high personalization quality** for moderately personalized interviews.

**Current State**: 2800-4000ms average response time
**Target State**: 240-320ms average response time (90% improvement)
**Non-Goal**: Extreme compression that loses candidate context

---

## Problem Statement

The current AI interview agent has a 2.8-4 second response latency, making conversations feel robotic and unnatural. This is caused by:

1. **Large prompts** (2700 tokens) sent to LLM every message
2. **Repeated MongoDB reads** (50-100ms per message) for CV/JD/company data
3. **Old Gemini SDK** (google-generativeai) with slower async performance
4. **Standard asyncio event loop** (slower than alternatives)
5. **Standard JSON parsing** (slower than optimized alternatives)
6. **Blocking database writes** during conversation

For natural, human-like conversation, industry standards require <500ms response time:
- OpenAI Realtime API: ~300ms
- Gemini Live API: 200-400ms
- Human conversation: 200-300ms turn-taking

---

## Success Criteria

### Primary Goals

1. ✅ **Latency**: Achieve <500ms response time (target: 240-320ms average)
2. ✅ **Personalization**: Maintain high-quality personalized interviews (full CV context)
3. ✅ **Reliability**: Production-ready with retry logic, logging, monitoring
4. ✅ **Simplicity**: No complex infrastructure (no Redis, no extra services)
5. ✅ **Future-proof**: Docker-ready, configurable streaming

### Measurable Outcomes

| Metric | Current | Target | Measurement |
|--------|---------|--------|-------------|
| Average response time | 2800-4000ms | 240-320ms | Per-message latency tracking |
| P95 response time | 4000ms+ | <500ms | 95th percentile latency |
| Prompt size | 2700 tokens | 1200-1500 tokens | Token counting |
| Context load time | 50-100ms | 0ms (cached) | Cache hit/miss tracking |
| Personalization quality | High (full CV) | High (full CV) | Manual review |
| Infrastructure complexity | Medium | Low | Service count |

### Non-Goals

- ❌ Extreme compression (e.g., CV to 50 tokens) - loses personalization
- ❌ Redis caching - adds infrastructure complexity
- ❌ WebSocket/Gemini Live API migration - future consideration
- ❌ Complete rewrite - incremental optimization of existing system

---

## User Stories

### As a Candidate
- I want natural, flowing conversation with <500ms response time
- I want the interviewer to remember specific details from my CV (company names, projects, years)
- I want personalized questions about my experience, not generic questions

### As a Recruiter
- I want accurate, detailed evaluations based on full candidate context
- I want reliable system that handles failures gracefully
- I want cost-effective solution (optimized token usage)

### As a DevOps Engineer
- I want simple architecture without extra infrastructure (no Redis)
- I want production-ready logging and monitoring
- I want Docker-ready deployment for future scaling

---

## Functional Requirements

### FR1: In-Memory Context Caching
- System SHALL load CV, JD, and company info ONCE at interview start
- System SHALL cache context in memory using `cachetools.TTLCache`
- Cache SHALL have 2-hour TTL with automatic cleanup
- Cache SHALL support up to 1000 concurrent interviews (configurable)

### FR2: MongoDB Change Streams Integration
- System SHALL subscribe to `transcripts` collection for new candidate messages
- System SHALL filter for `operationType: insert` and `speaker: candidate`
- System SHALL trigger agent processing immediately on new messages
- System SHALL NOT poll database (real-time push model)

### FR3: Optimized Prompt Structure
- System SHALL keep full candidate CV (800 tokens) for personalization
- System SHALL optimize job description to key requirements (300 tokens)
- System SHALL use brief company summary (50 tokens)
- System SHALL include last 3 conversation messages (not 6)
- Total prompt size SHALL be 1200-1500 tokens (down from 2700)

### FR4: Modern Tech Stack
- System SHALL use `google-genai>=1.0.0` SDK (not old `google-generativeai`)
- System SHALL use `uvloop>=0.20.0` for event loop (20-40% faster)
- System SHALL use `orjson>=3.10.0` for JSON parsing (5-10x faster)
- System SHALL use `tenacity>=9.0.0` for retry logic
- System SHALL use `structlog>=24.4.0` for structured logging

### FR5: Async Database Operations
- System SHALL write agent responses asynchronously (non-blocking)
- System SHALL update interview state asynchronously
- System SHALL NOT block conversation for database writes

### FR6: Performance Monitoring
- System SHALL track response time per message
- System SHALL log cache hit/miss rates
- System SHALL track token usage and costs
- System SHALL expose performance metrics for monitoring

---

## Non-Functional Requirements

### NFR1: Performance
- Average response time: 240-320ms (measured over 100 messages)
- P95 response time: <500ms (95th percentile)
- P99 response time: <600ms (99th percentile)
- Cache hit rate: >99% (after initial load)

### NFR2: Reliability
- System uptime: 99.9% (excluding planned maintenance)
- Retry logic: 3 retries with exponential backoff for LLM failures
- Circuit breaker: Open after 5 consecutive failures, 60s timeout
- Graceful degradation: Fallback responses if LLM unavailable

### NFR3: Scalability
- Support 1000 concurrent interviews (limited by cache size)
- Horizontal scaling ready (stateless agent design)
- MongoDB Change Streams handle distributed agents

### NFR4: Maintainability
- Clear separation of concerns (caching, LLM, database layers)
- Structured logging with context (interview_id, turn_count, phase)
- Configurable parameters (cache size, TTL, retry logic)
- Unit tests for critical paths (>80% coverage)

### NFR5: Cost Efficiency
- Reduce token usage by 45% (2700 → 1200-1500 tokens)
- Estimated cost reduction: 40-50% per interview
- No additional infrastructure costs (no Redis)

---

## Technical Constraints

### Must Use
- Existing MongoDB database schema (no breaking changes)
- Existing interview phases (INTRO → EXPERIENCE → TECHNICAL → BEHAVIORAL → CLOSING)
- Existing safeguards (duration, turn limits, abandonment detection)
- Python 3.11+ (existing runtime)

### Must NOT
- Break existing MongoDB Change Stream integration
- Lose conversation history or evaluation data
- Require manual database migration
- Introduce breaking API changes

### Dependencies
- MongoDB 4.4+ (for Change Streams support)
- Gemini API access (API key required)
- Internet connectivity for LLM calls

---

## Architecture Principles

### 1. Load Once, Cache Forever (Per Interview)
```
Interview Start → Load CV/JD/Company (70-140ms, ONCE)
                → Cache in memory (cachetools)
                → 0ms reads during conversation
```

### 2. Subscribe, Don't Poll
```
MongoDB Change Streams → Real-time push of new messages
                        → Instant trigger, no polling overhead
```

### 3. Optimize Structure, Not Content
```
Keep full CV (personalization) ✓
Optimize verbose JD (key requirements only) ✓
Brief company summary ✓
Total: 1200 tokens vs 2700 ← Smart optimization
```

### 4. Async Everything
```
LLM call (sync, must wait) ← Only blocking operation
DB writes (async, fire-and-forget) ✓
State updates (async) ✓
Logging (async) ✓
```

---

## Data Requirements

### Input Data
1. **Candidate CV** (from `candidates` collection)
   - Full text (800 tokens)
   - Skills, years of experience, companies, projects

2. **Job Description** (from `jobs` collection)
   - Optimized requirements summary (300 tokens)
   - Full description stored but not sent to LLM

3. **Company Info** (from `companies` collection)
   - Brief summary (50 tokens)
   - Full description stored but not sent to LLM

4. **Conversation Messages** (from `transcripts` collection)
   - Real-time stream via Change Streams
   - Last 3 messages included in prompt

### Output Data
1. **Agent Responses** (to `transcripts` collection)
   - Text response
   - Metadata (response_time_ms, tokens_used, model)

2. **Interview State** (to `interviews` collection)
   - Turn count, phase, current summary
   - Performance metrics

3. **Final Evaluation** (to `interviews` collection)
   - Recommendation, scores, strengths, concerns
   - Generated at interview end

---

## Security & Privacy

### Data Protection
- API keys stored in environment variables (`.env`)
- No PII logged to structured logs
- Candidate data cached only during active interview (2-hour TTL)

### Access Control
- MongoDB connection authenticated
- Gemini API key scoped to project
- No public endpoints (internal agent only)

---

## Testing Requirements

### Performance Testing
- Benchmark response time over 100 messages (target: <320ms average)
- Stress test with 100 concurrent interviews
- Cache hit rate validation (target: >99%)

### Functional Testing
- Verify full CV context maintained in responses
- Test MongoDB Change Stream triggers
- Validate retry logic and circuit breaker
- Test async database operations

### Integration Testing
- End-to-end interview flow (start → conversation → evaluation)
- Multiple concurrent interviews
- Graceful handling of LLM failures

---

## Acceptance Criteria

### Phase 1: Tech Stack Upgrade ✅
- [ ] `google-genai>=1.0.0` installed and working
- [ ] `uvloop>=0.20.0` integrated
- [ ] `orjson>=3.10.0` replacing `json` module
- [ ] `cachetools>=5.5.0` for in-memory cache
- [ ] `tenacity>=9.0.0` for retry logic
- [ ] All tests passing with new stack

### Phase 2: Caching & Optimization ✅
- [ ] In-memory cache implemented with `cachetools`
- [ ] Context loaded once at interview start
- [ ] Cache hit rate >99% during conversation
- [ ] Prompt size reduced to 1200-1500 tokens
- [ ] MongoDB reads during conversation = 0ms

### Phase 3: Integration & Testing ✅
- [ ] MongoDB Change Streams working with cache
- [ ] Async database writes implemented
- [ ] Performance metrics tracked and logged
- [ ] End-to-end test: <500ms average response time
- [ ] Production-ready error handling and logging

---

## Out of Scope (Future Considerations)

### Phase 4 (Future)
- Gemini Live WebSocket API migration (for <200ms latency)
- Local LLM fallback (Ollama integration)
- Adaptive compression (detect question complexity)
- Real-time streaming to TTS
- Docker containerization and cloud deployment

---

## References

- [FINAL_APPROACH_COMPARISON.md](../../FINAL_APPROACH_COMPARISON.md) - Performance comparison
- [OPTIMIZED_DATABASE_DESIGN.md](../../OPTIMIZED_DATABASE_DESIGN.md) - Database schema
- [PERFORMANCE_OPTIMIZATION_RESEARCH.md](../../PERFORMANCE_OPTIMIZATION_RESEARCH.md) - Research
- [SYSTEM_EXPLAINED.md](../../SYSTEM_EXPLAINED.md) - Current system analysis

---

## Approval

**Sponsor**: User
**Status**: ✅ Approved for implementation
**Target Delivery**: 1-2 days
**Expected Impact**: 90% latency reduction (2800ms → 280ms)
