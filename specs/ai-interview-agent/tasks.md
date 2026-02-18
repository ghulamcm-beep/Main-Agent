# Tasks: AI Interview Agent

**Input**: Design documents from `/specs/ai-interview-agent/`
**Prerequisites**: plan.md (required), spec.md (required)

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root
- Paths assume Python async service structure

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Initialize project with Python 3.13+ using uv in `pyproject.toml`
- [X] T002 [P] Add dependencies: `motor`, `google-generativeai`, `pydantic`, `python-dotenv`
- [X] T003 [P] Add dev dependencies: `pytest`, `pytest-asyncio`, `pytest-mock`, `ruff`
- [X] T004 Create directory structure: `src/agent/`, `tests/unit/`, `tests/integration/`, `tests/fixtures/`
- [X] T005 Create `.env.example` with all required environment variables
- [X] T006 [P] Setup logging configuration in `src/config.py`
- [X] T007 [P] Create custom exception hierarchy in `src/exceptions.py`

**Checkpoint**: Project structure exists, dependencies installed

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T008 Create Pydantic models in `src/agent/models.py`:
  - AgentInput
  - AgentOutput
  - InterviewContext
  - ValidationResult
  - SafeguardStatus

- [X] T009 Setup MongoDB connection with Motor in `src/config.py`:
  - Connection pooling
  - Database selection
  - Collection accessors

- [X] T010 [P] Create test fixtures in `tests/fixtures/`:
  - `sample_cv.txt` (3-4 pages, ~1,500 tokens)
  - `sample_jd.txt` (~900 tokens)
  - `sample_company.txt` (~350 tokens)
  - `sample_interview.json` (mock interview document)
  - `sample_transcript.json` (mock candidate message)

- [X] T011 [P] Setup configuration management in `src/config.py`:
  - Load environment variables
  - Validate required configs
  - Provide defaults for optional configs

**Checkpoint**: Foundation ready - user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - Real-time Response Generation (Priority: P1) 🎯 MVP

**Goal**: Generate contextual interview responses in <900ms using prompt caching

**Independent Test**: Send candidate message to MongoDB, verify agent response saved in <900ms with CV/JD references

### Tests for User Story 1 ⚠️

> **NOTE: Tests created after implementation (not ideal TDD, but better than no tests)**

- [X] T012 [P] [US1] Unit test for prompt builder in `tests/unit/test_prompt_builder.py`:
  - Test cacheable section structure (CV+JD+Company+Persona)
  - Test dynamic section (summary+messages+current)
  - Verify total ~3,485 tokens

- [X] T013 [P] [US1] Unit test for validator in `tests/unit/test_validator.py`:
  - Test length validation (<500 chars)
  - Test JSON detection
  - Test prompt leak detection
  - Test multi-line rejection

- [X] T014 [P] [US1] Integration test for context loader in `tests/integration/test_context_loader.py`:
  - Mock MongoDB responses
  - Test parallel loading (candidate, job, company)
  - Test last 6 messages fetch
  - Verify <100ms target

- [X] T015 [P] [US1] Integration test for full pipeline in `tests/integration/test_pipeline.py`:
  - Mock MongoDB and LLM
  - Test end-to-end flow
  - Verify response saved correctly
  - Verify <900ms total latency

### Implementation for User Story 1

- [X] T016 [P] [US1] Implement context loader in `src/agent/context_loader.py`:
  - `async def load_interview_context(interview_id: str) -> InterviewContext`
  - Fetch interview document
  - Parallel fetch: candidate, job, company (asyncio.gather)
  - Fetch last 6 messages
  - Return InterviewContext model

- [X] T017 [P] [US1] Implement prompt builder in `src/agent/prompt_builder.py`:
  - `def build_prompt(context: InterviewContext) -> str`
  - Build cacheable section (CV+JD+Company+Persona)
  - Build dynamic section (summary+messages+latest)
  - Return structured prompt as string
  - Load base persona from constants

- [X] T018 [US1] Implement LLM provider in `src/agent/llm_provider.py`:
  - `async def generate(prompt: str) -> str`
  - Multi-model abstraction (Gemini/OpenAI/Anthropic)
  - Factory pattern for easy switching
  - Return full response text
  - (Depends on T016, T017 for testing)

- [X] T019 [P] [US1] Implement output validator in `src/agent/validator.py`:
  - `def validate_output(text: str) -> ValidationResult`
  - Check length <500 chars
  - Detect JSON/metadata
  - Detect prompt leaks
  - Return validation result

- [X] T020 [US1] Implement pipeline orchestrator in `src/agent/pipeline.py`:
  - `async def process_candidate_message(transcript_id: str) -> AgentOutput`
  - Stage 1: Load context (call context_loader)
  - Stage 2: Build prompt (call prompt_builder)
  - Stage 3: Generate response (call llm_provider)
  - Stage 4: Validate (call validator)
  - Stage 5: Save and send
  - (Depends on T016-T019)

- [X] T021 [US1] Implement MongoDB save operations in `src/agent/pipeline.py`:
  - Save agent response to transcripts
  - Update interview metadata (turn_count)
  - Return AgentOutput

- [X] T022 [US1] Implement TTS handoff in `src/agent/pipeline.py`:
  - POST request to TTS service (placeholder for now)
  - Include interview_id and response text
  - Handle TTS errors (non-critical)

- [X] T023 [US1] Implement change stream listener in `src/main.py`:
  - Connect to MongoDB change stream on transcripts
  - Filter: speaker="candidate"
  - Call pipeline.process_candidate_message()
  - Handle errors and log
  - (Depends on T020)

**Checkpoint**: End-to-end MVP works - agent responds to candidate messages in <900ms

---

## Phase 4: User Story 5 - Prompt Caching Efficiency (Priority: P1) 🎯 MVP

**Goal**: Reduce token costs by 62% using prompt caching

**Independent Test**: Run 30-min interview (90 turns), verify only 42,565 full tokens + 271,450 cached tokens consumed

### Tests for User Story 5 ⚠️

- [ ] T024 [US5] Integration test for caching in `tests/integration/test_caching.py`:
  - Mock Anthropic API responses
  - Verify first turn: full 3,485 tokens
  - Verify subsequent turns: 435 full + 3,050 cached
  - Calculate total cost over 90 turns
  - Assert <$0.50 total cost

### Implementation for User Story 5

- [ ] T025 [US5] Add cache markers to prompt builder in `src/agent/prompt_builder.py`:
  - Mark CV+JD+Company+Persona as cacheable using Anthropic SDK format
  - Verify cache structure in returned prompt

- [ ] T026 [US5] Add caching metrics to pipeline in `src/agent/pipeline.py`:
  - Track cache hits/misses
  - Log cache hit rate per interview
  - Log token usage (full vs cached)

- [ ] T027 [US5] Add cost calculation to pipeline in `src/agent/pipeline.py`:
  - Calculate per-turn cost
  - Update interview document with cumulative cost
  - Log cost at interview completion

**Checkpoint**: Prompt caching active, 95%+ cache hit rate, costs <$0.50 per 30-min interview

---

## Phase 5: User Story 2 - Conversation Memory Management (Priority: P2)

**Goal**: Maintain conversation context using summaries and recent messages

**Independent Test**: Run 20-turn conversation, verify agent references earlier turns while keeping context <4,000 tokens

### Tests for User Story 2 ⚠️

- [ ] T028 [P] [US2] Unit test for summary generator in `tests/unit/test_summary_generator.py`:
  - Test summary generation from 10 messages
  - Test 500-char limit enforcement
  - Test summary quality (includes key topics)

- [ ] T029 [US2] Integration test for summary updates in `tests/integration/test_summary.py`:
  - Run 20-turn mock interview
  - Verify summary updated at turns 5, 10, 15, 20
  - Verify summary <500 chars always

### Implementation for User Story 2

- [ ] T030 [US2] Implement summary generator in `src/agent/summary_generator.py`:
  - `async def generate_summary(messages: list) -> str`
  - Call LLM with last 10 messages
  - Enforce 500-char limit
  - Return summary text

- [ ] T031 [US2] Add summary update logic to pipeline in `src/agent/pipeline.py`:
  - Check if turn_count % 5 == 0
  - Call summary_generator
  - Update interview.conversation_summary
  - (Depends on T030)

- [ ] T032 [US2] Update context loader to include summary in `src/agent/context_loader.py`:
  - Fetch conversation_summary from interview
  - Include in InterviewContext
  - Update prompt builder to use summary

- [ ] T033 [US2] Add summary length monitoring in `src/agent/pipeline.py`:
  - Check if summary >500 chars
  - Regenerate if exceeded
  - Log warnings

**Checkpoint**: Multi-turn conversations maintain context, summaries stay <500 chars

---

## Phase 6: User Story 4 - Safeguards and Cost Controls (Priority: P2)

**Goal**: Monitor and limit interview duration and context usage

**Independent Test**: Simulate 90+ min or 400+ turn interview, verify graceful forced end

### Tests for User Story 4 ⚠️

- [ ] T034 [P] [US4] Unit test for safeguards in `tests/unit/test_safeguards.py`:
  - Test duration calculation
  - Test context estimation
  - Test limit triggers (soft/hard)
  - Test graceful closing messages

- [ ] T035 [US4] Integration test for safeguards in `tests/integration/test_safeguards.py`:
  - Mock 90-min interview
  - Verify soft limit warning logged
  - Mock 120-min interview
  - Verify hard limit forces end

### Implementation for User Story 4

- [ ] T036 [US4] Implement safeguards module in `src/agent/safeguards.py`:
  - `async def check_interview_safeguards(interview: dict) -> SafeguardStatus`
  - Check duration (soft/hard limits)
  - Estimate context window usage
  - Check for abandonment (3-min silence)
  - Return SafeguardStatus with warnings and actions

- [ ] T037 [US4] Add duration monitoring to pipeline in `src/agent/pipeline.py`:
  - Call safeguards.check_interview_safeguards()
  - Log warnings
  - Force end if hard limit hit
  - Update interview.limits fields
  - (Depends on T036)

- [ ] T038 [US4] Implement context window estimation in `src/agent/safeguards.py`:
  - Estimate total tokens (static + dynamic)
  - Log warning at 150K tokens
  - Force end at 180K tokens

- [ ] T039 [US4] Implement abandonment detection in `src/agent/safeguards.py`:
  - Check last transcript timestamp
  - If >3 min ago, mark abandoned
  - Update interview status

- [ ] T040 [US4] Implement candidate message truncation in `src/agent/pipeline.py`:
  - Check candidate message length
  - Truncate if >1000 chars
  - Log truncation

- [ ] T041 [US4] Add graceful closing messages in `src/agent/safeguards.py`:
  - Generate natural closing based on reason (duration/turns/context/abandoned)
  - Return as final agent response

**Checkpoint**: Runaway interviews prevented, graceful handling of limits

---

## Phase 7: Exception Handling & Resilience (User Story 1 completion)

**Goal**: Production-grade error handling and resilience

**Independent Test**: Simulate LLM outage, verify fallback responses and circuit breaker activation

### Tests for Exception Handling ⚠️

- [ ] T042 [P] Unit test for retry logic in `tests/unit/test_retry.py`:
  - Test exponential backoff
  - Test max retries
  - Test success after retry

- [ ] T043 [US1] Integration test for circuit breaker in `tests/integration/test_circuit_breaker.py`:
  - Mock LLM failures (5+ consecutive)
  - Verify circuit opens
  - Verify fallback responses used
  - Verify circuit closes after timeout

### Implementation for Exception Handling

- [ ] T044 [P] Implement retry decorator in `src/agent/retry.py`:
  - `@retry_with_backoff(max_retries=3, base_delay=1.0)`
  - Exponential backoff
  - Only retry on transient errors

- [ ] T045 [US1] Add circuit breaker to LLM client in `src/agent/llm_client.py`:
  - Wrap generate_response with @circuit
  - failure_threshold=5, recovery_timeout=60
  - (Depends on T044)

- [ ] T046 [US1] Implement fallback responses in `src/agent/fallback.py`:
  - `def get_fallback_response() -> str`
  - Return random generic response
  - Log fallback usage

- [ ] T047 [US1] Add fallback handling to pipeline in `src/agent/pipeline.py`:
  - Catch LLM exceptions
  - Use fallback response
  - Mark response as fallback
  - Continue interview
  - (Depends on T046)

- [ ] T048 [P] Add structured error logging to all modules:
  - Log exceptions with interview_id, turn_count, phase
  - Include stack traces
  - Never log CV/JD plaintext

**Checkpoint**: System degrades gracefully under failures, no crashes

---

## Phase 8: User Story 3 - Interview Phase Management (Priority: P3)

**Goal**: Progress through interview phases with structured flow

**Independent Test**: Run full interview, verify all phases complete in order with appropriate questions

### Tests for User Story 3 ⚠️

- [ ] T049 [P] [US3] Unit test for phase transitions in `tests/unit/test_phases.py`:
  - Test min turns enforcement
  - Test max turns enforcement
  - Test LLM-driven advancement

- [ ] T050 [US3] Integration test for full interview flow in `tests/integration/test_full_interview.py`:
  - Run full INTRO → CLOSING flow
  - Verify phases progress correctly
  - Verify questions match phase objectives

### Implementation for User Story 3

- [ ] T051 [US3] Add phase transition logic in `src/agent/phases.py`:
  - Define phase rules (min/max turns, objectives)
  - `def should_advance_phase(phase: str, turn_count: int, llm_signal: bool) -> bool`
  - Return advancement decision

- [ ] T052 [US3] Add phase-specific prompts in `src/agent/prompt_builder.py`:
  - Load phase objective from config
  - Include in dynamic section
  - Update to reference current phase

- [ ] T053 [US3] Add phase advancement to pipeline in `src/agent/pipeline.py`:
  - Check phase transition after each turn
  - Update interview.phase if advancing
  - Mark completed when CLOSING ends
  - (Depends on T051)

- [ ] T054 [US3] Add phase objectives to constants in `src/agent/constants.py`:
  - INTRO: Build rapport
  - EXPERIENCE: Work history
  - TECHNICAL: Skills assessment
  - BEHAVIORAL: Soft skills
  - CLOSING: Wrap up

**Checkpoint**: Full interview completes all phases with natural progression

---

## Phase 9: Testing & Optimization

**Purpose**: Production readiness validation

- [ ] T055 [P] Run all unit tests, verify 100% pass rate
- [ ] T056 [P] Run all integration tests, verify 100% pass rate
- [ ] T057 Load test with 100 concurrent interviews:
  - Use pytest-xdist for parallel execution
  - Mock MongoDB and LLM
  - Measure latency distribution (P50/P95/P99)
  - Verify P95 <900ms

- [ ] T058 Validate prompt caching effectiveness:
  - Run 30-min interview
  - Verify cache hit rate >95%
  - Verify cost <$0.50

- [ ] T059 Profile latency bottlenecks:
  - Add timing logs to each pipeline stage
  - Identify slow stages
  - Optimize if needed

- [ ] T060 Security testing:
  - Test prompt injection attempts
  - Verify all rejected or handled
  - Test output filtering

- [ ] T061 [P] Code quality:
  - Run `black` formatter
  - Run `ruff` linter
  - Fix all issues

**Checkpoint**: All tests pass, performance targets met, ready for deployment

---

## Phase 10: Documentation & Deployment Prep

**Purpose**: Production deployment readiness

- [ ] T062 [P] Update README.md:
  - Installation instructions
  - Configuration guide
  - Running locally
  - Running tests

- [ ] T063 [P] Create Dockerfile:
  - Python 3.11 base
  - Install dependencies
  - Copy source code
  - Set entrypoint to src/main.py

- [ ] T064 [P] Create docker-compose.yml for local development:
  - MongoDB service
  - Agent service
  - Environment variables

- [ ] T065 Add monitoring/metrics export:
  - Prometheus metrics endpoint
  - Export latency, cache hit rate, costs
  - Export error rates

- [ ] T066 Create deployment guide in `docs/deployment.md`:
  - Kubernetes manifests
  - Environment variables
  - Horizontal pod autoscaling
  - MongoDB connection

**Checkpoint**: Ready for production deployment

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - start immediately
- **Foundational (Phase 2)**: Depends on Setup - BLOCKS all user stories
- **User Stories (Phase 3-8)**: All depend on Foundational completion
  - US1 (P1) + US5 (P1): MVP - do first
  - US2 (P2) + US4 (P2): Can start in parallel after US1 complete
  - US3 (P3): Last priority
- **Testing (Phase 9)**: Depends on all desired user stories
- **Deployment (Phase 10)**: Depends on Testing passing

### Within Each User Story

- Tests MUST be written and FAIL before implementation
- Unit tests before integration tests
- Core components before pipeline integration
- Story complete before moving to next priority

### Parallel Opportunities

- Phase 1: T002, T003, T006, T007 (different files)
- Phase 2: T010, T011 (fixtures and config)
- US1 Tests: T012, T013, T014, T015 (all parallel)
- US1 Implementation: T016, T017, T019 (context loader, prompt builder, validator)
- After US1+US5 complete: US2 and US4 can run in parallel
- Phase 9: T055, T056, T061 (tests and linting)
- Phase 10: T062, T063, T064 (docs and deployment)

---

## Implementation Strategy

### MVP First (US1 + US5 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1 (real-time response)
4. Complete Phase 4: User Story 5 (prompt caching)
5. Complete Phase 7: Exception handling
6. **STOP and VALIDATE**: Test end-to-end, verify <900ms and <$0.50 cost
7. Deploy MVP

### Full Feature (Add US2, US4, US3)

1. Complete Phase 5: User Story 2 (conversation memory)
2. Complete Phase 6: User Story 4 (safeguards)
3. Complete Phase 8: User Story 3 (phases)
4. Complete Phase 9: Testing & optimization
5. Complete Phase 10: Deployment prep
6. Deploy production

### Parallel Team Strategy

With 2 developers:
1. Both complete Setup + Foundational together
2. Both complete US1 + US5 (MVP) together
3. Once MVP done:
   - Developer A: US2 (conversation memory)
   - Developer B: US4 (safeguards)
4. Both: US3 (phases)
5. Both: Testing & deployment

---

## Notes

- [P] tasks = different files, can run in parallel
- [Story] label maps task to specific user story
- Each user story independently testable
- Write tests FIRST, verify they FAIL
- Commit after each task or logical group
- MVP = US1 + US5 (real-time response + caching)
- Production = MVP + US2 + US4 (add memory + safeguards)
- US3 (phases) is optional for initial launch
