# Feature Specification: AI Interview Agent

**Feature Branch**: `ai-interview-agent`
**Created**: 2026-02-18
**Status**: Draft
**Input**: Real-time voice interview system - agent component only

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Real-time Interview Response Generation (Priority: P1)

**As an** interview system,
**I want** the agent to generate contextual responses within 500-900ms after a candidate speaks,
**So that** the conversation feels natural and human-like.

**Why this priority**: This is the core functionality - without fast, contextual responses, the system cannot conduct interviews. This is the MVP.

**Independent Test**: Can be fully tested by sending a candidate message to MongoDB and verifying agent response is saved within 900ms with appropriate content referencing candidate's CV and the job description.

**Acceptance Scenarios**:

1. **Given** a new candidate message is inserted into the `transcripts` collection,
   **When** the change stream triggers the agent,
   **Then** the agent loads interview context (CV, JD, company, summary, recent messages) in <100ms

2. **Given** interview context is loaded,
   **When** the agent builds the prompt,
   **Then** CV/JD/Company are in the cacheable section (3,050 tokens) and dynamic content is in non-cached section (435 tokens)

3. **Given** the prompt is built,
   **When** the agent calls the LLM streaming API,
   **Then** first token arrives within 100-300ms and full response is generated within 500ms

4. **Given** the LLM response is generated,
   **When** the agent validates the output,
   **Then** response is rejected if it contains JSON, metadata, prompt leaks, or exceeds 500 chars

5. **Given** the response is validated,
   **When** the agent saves to database and sends to TTS,
   **Then** total pipeline latency is <900ms from change stream trigger to TTS handoff

---

### User Story 2 - Conversation Memory Management (Priority: P2)

**As an** interview agent,
**I want** to maintain conversation context efficiently using summaries and recent messages,
**So that** I can reference past conversation without exceeding context limits or incurring excessive costs.

**Why this priority**: Essential for multi-turn conversations to feel coherent. Without this, agent would have no memory of previous discussion.

**Independent Test**: Can be tested by conducting a 20-turn interview and verifying the agent references topics from earlier turns while keeping context window under 4,000 tokens.

**Acceptance Scenarios**:

1. **Given** a conversation reaches 5 turns,
   **When** the 5th agent response is generated,
   **Then** the agent updates the conversation summary (max 500 chars) in the database

2. **Given** a conversation exceeds 6 messages,
   **When** building the next prompt,
   **Then** only the most recent 6 messages are included (3 candidate + 3 agent)

3. **Given** a conversation summary exists,
   **When** building the prompt,
   **Then** the summary is included in the dynamic section and provides context from earlier turns

4. **Given** a summary exceeds 500 characters,
   **When** the next summary update occurs,
   **Then** the summary is regenerated to stay within limit

---

### User Story 3 - Interview Phase Management (Priority: P3)

**As an** interview agent,
**I want** to progress through interview phases (INTRO → EXPERIENCE → TECHNICAL → BEHAVIORAL → CLOSING),
**So that** the interview covers all required topics in a structured flow.

**Why this priority**: Improves interview quality and consistency. Not critical for MVP (can start with single-phase interviews).

**Independent Test**: Can be tested by simulating a full interview and verifying phase transitions occur at appropriate times and questions match each phase's objectives.

**Acceptance Scenarios**:

1. **Given** an interview starts,
   **When** the first agent message is generated,
   **Then** the phase is set to "INTRO" and questions focus on building rapport

2. **Given** the interview is in a specific phase,
   **When** the minimum turn count for that phase is reached,
   **Then** the agent may advance to the next phase if the LLM indicates `should_advance: true`

3. **Given** a phase exceeds its maximum turn count,
   **When** the next turn occurs,
   **Then** the phase automatically advances regardless of LLM decision

4. **Given** the interview reaches "CLOSING" phase,
   **When** the phase completes,
   **Then** the interview status is set to "completed"

---

### User Story 4 - Safeguards and Cost Controls (Priority: P2)

**As a** system operator,
**I want** the agent to monitor and limit interview duration and context usage,
**So that** runaway interviews don't cause excessive costs or system issues.

**Why this priority**: Critical for production deployment to prevent cost overruns. Should be implemented before handling real users.

**Independent Test**: Can be tested by simulating a very long interview (90+ minutes or 400+ turns) and verifying the agent gracefully ends with appropriate messaging.

**Acceptance Scenarios**:

1. **Given** an interview duration exceeds 90 minutes,
   **When** the next agent turn occurs,
   **Then** the agent suggests wrapping up the interview

2. **Given** an interview duration exceeds 120 minutes (if hard limit configured),
   **When** the next agent turn occurs,
   **Then** the agent forces the interview to end with a graceful closing message

3. **Given** the estimated context window exceeds 150,000 tokens,
   **When** the next turn occurs,
   **Then** the agent logs a warning and begins monitoring more closely

4. **Given** the estimated context window exceeds 180,000 tokens,
   **When** the next turn occurs,
   **Then** the agent forces the interview to end to prevent overflow

5. **Given** no candidate message arrives for 3 minutes,
   **When** the timeout period expires,
   **Then** the interview status is set to "abandoned"

---

### User Story 5 - Prompt Caching Efficiency (Priority: P1)

**As a** system operator,
**I want** the agent to use prompt caching for static context (CV/JD/Company),
**So that** token costs are reduced by ~62% per interview.

**Why this priority**: Massive cost savings - without this, operating costs are 2.6x higher. Critical for production viability.

**Independent Test**: Can be tested by running a 30-minute interview and verifying only 42,565 full-price tokens and 271,450 cached tokens are consumed (vs 313,650 without caching).

**Acceptance Scenarios**:

1. **Given** the first turn of an interview,
   **When** the agent builds the prompt,
   **Then** CV/JD/Company/Persona are marked as cacheable (3,050 tokens total)

2. **Given** the second turn onwards,
   **When** the agent builds the prompt,
   **Then** CV/JD/Company/Persona are referenced from cache (charged at $0.30/MTok instead of $3/MTok)

3. **Given** a 30-minute interview completes,
   **When** calculating total cost,
   **Then** cost is ~$0.43 (vs $1.14 without caching)

4. **Given** the cache expires (>5 minutes since last call),
   **When** the next turn occurs,
   **Then** the cache is reestablished on the next call

---

### Edge Cases

- What happens when the LLM streaming times out mid-response?
  - Collect partial response, retry, concatenate if possible
  - If retry fails, use fallback response

- How does the system handle duplicate change stream events?
  - Idempotency check using transcript_id
  - Skip processing if already processed

- What happens if the conversation summary generation fails?
  - Log error, keep existing summary
  - Don't block the main response pipeline

- How does the system handle very verbose candidates (1000+ word responses)?
  - Truncate candidate messages to 1000 characters
  - Prevent context window overflow

- What if the CV is empty or the JD is missing?
  - CV required - reject interview if missing
  - JD required - reject interview if missing
  - Log error and set interview status to "failed"

## Requirements *(mandatory)*

### Functional Requirements

#### Core Agent Functionality

- **FR-001**: Agent MUST listen to MongoDB change stream on `transcripts` collection
- **FR-002**: Agent MUST trigger only on `insert` operations where `speaker="candidate"`
- **FR-003**: Agent MUST load interview context in <100ms using indexed queries and projections
- **FR-004**: Agent MUST fetch CV from `candidates` collection via `candidate_id` reference (not duplicate storage)
- **FR-005**: Agent MUST fetch JD from `jobs` collection via `job_id` reference (not duplicate storage)
- **FR-006**: Agent MUST fetch company info from `companies` collection via `company_id` reference (not duplicate storage)
- **FR-007**: Agent MUST structure prompts with cacheable section (CV+JD+Company+Persona = 3,050 tokens)
- **FR-008**: Agent MUST use LLM streaming API to achieve <500ms time-to-first-token
- **FR-009**: Agent MUST validate LLM output for JSON, metadata, prompt leaks, and length >500 chars
- **FR-010**: Agent MUST save validated response to `transcripts` collection with `speaker="agent"`
- **FR-011**: Agent MUST send response text to TTS service (handoff only, not implement TTS)

#### Conversation Memory

- **FR-012**: Agent MUST update conversation summary every 5 turns
- **FR-013**: Agent MUST limit conversation summary to 500 characters (regenerate if exceeded)
- **FR-014**: Agent MUST include only the most recent 6 messages in prompt (3 candidate + 3 agent)
- **FR-015**: Agent MUST maintain conversation context across turns using summary + recent messages

#### Interview Phases

- **FR-016**: Agent MUST support 5 phases: INTRO, EXPERIENCE, TECHNICAL, BEHAVIORAL, CLOSING
- **FR-017**: Agent MUST enforce minimum turns per phase before allowing advancement
- **FR-018**: Agent MUST force phase advancement after maximum turns per phase
- **FR-019**: Agent MUST set interview status to "completed" when CLOSING phase ends

#### Safeguards

- **FR-020**: Agent MUST monitor interview duration and log when soft limit (90 min) is exceeded
- **FR-021**: Agent MUST force interview end when hard limit (120 min) is exceeded (if configured)
- **FR-022**: Agent MUST estimate context window usage on each turn
- **FR-023**: Agent MUST log warning when context exceeds 150K tokens
- **FR-024**: Agent MUST force interview end when context exceeds 180K tokens
- **FR-025**: Agent MUST set interview status to "abandoned" after 3 minutes of candidate silence
- **FR-026**: Agent MUST truncate candidate messages to 1000 characters

#### Exception Handling

- **FR-027**: Agent MUST retry LLM calls up to 3 times with exponential backoff on transient errors
- **FR-028**: Agent MUST use fallback responses when LLM calls fail after retries
- **FR-029**: Agent MUST implement circuit breaker for LLM service (5 failures → open for 60s)
- **FR-030**: Agent MUST log all exceptions with full context (interview_id, turn_count, phase)
- **FR-031**: Agent MUST continue interview with fallback if TTS handoff fails (non-critical)

#### Security

- **FR-032**: Agent MUST sanitize candidate input to detect prompt injection attempts
- **FR-033**: Agent MUST reject LLM outputs containing potential prompt leaks ("system prompt", "instructions", etc.)
- **FR-034**: Agent MUST enforce role locking in base persona (never allow role reversal)
- **FR-035**: Agent MUST treat all candidate input as untrusted

### Key Entities

- **Interview**: Represents a single interview session. Contains references to candidate, job, current phase, conversation summary, turn count, and safeguard limits.

- **Transcript**: Represents a single message (turn) in the conversation. Contains speaker (candidate/agent), text, timestamp, and optional audio_url.

- **Candidate**: Represents a job applicant. Contains CV text (stored once), name, email. Referenced by multiple interviews.

- **Job**: Represents a job opening. Contains description, required skills, company reference. Referenced by multiple interviews.

- **Company**: Represents the hiring company. Contains company info, culture, benefits. Referenced by multiple jobs.

- **AgentInput**: Structure passed to the agent pipeline containing all context needed to generate a response.

- **AgentOutput**: Structure returned by the agent containing response text, phase updates, and metadata.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Agent generates contextual responses within 900ms perceived latency (500-900ms target) for 95th percentile
- **SC-002**: Agent achieves >95% prompt cache hit rate (reducing costs by ~62%)
- **SC-003**: Agent costs per 30-minute interview are <$0.50 (target $0.43 with caching)
- **SC-004**: Agent maintains context window usage below 180,000 tokens for interviews up to 90 minutes
- **SC-005**: Agent fallback response rate is <5% (95% successful LLM generations)
- **SC-006**: Agent validation failure rate is <2% (98% of LLM outputs pass validation)
- **SC-007**: Agent successfully handles 100 concurrent interviews without performance degradation
- **SC-008**: Agent gracefully handles and recovers from LLM service outages using circuit breakers and fallbacks
- **SC-009**: Agent references candidate CV and job description in >90% of generated questions
- **SC-010**: Agent prevents runaway interviews (no interview exceeds configured limits without graceful termination)

## Non-Functional Requirements

### Performance

- **NFR-001**: End-to-end latency <900ms (perceived) for 95th percentile
- **NFR-002**: End-to-end latency <1200ms (perceived) for 99th percentile
- **NFR-003**: Database query time <100ms for 99th percentile
- **NFR-004**: LLM time-to-first-token <500ms for 95th percentile
- **NFR-005**: Support 100 concurrent interviews (target), 500 maximum

### Reliability

- **NFR-006**: System availability 99.9%
- **NFR-007**: Graceful degradation (fallback responses) when LLM unavailable
- **NFR-008**: No data loss on MongoDB connection failures (change stream resumption)
- **NFR-009**: Idempotent processing (duplicate change events don't cause duplicate responses)

### Cost Efficiency

- **NFR-010**: Prompt caching must be used for all static context
- **NFR-011**: Token costs per 30-min interview <$0.50
- **NFR-012**: Cache hit rate >95%

### Security

- **NFR-013**: All candidate input treated as untrusted
- **NFR-014**: Prompt injection attempts detected and logged
- **NFR-015**: LLM outputs filtered for prompt leaks
- **NFR-016**: No sensitive data (CV, JD) logged in plaintext

## Out of Scope

- STT (Speech-to-Text) implementation - assumed to exist and write to `transcripts` collection
- TTS (Text-to-Speech) implementation - agent only hands off response text
- Frontend/UI - agent is backend service only
- MongoDB setup and schema migrations - assumed to exist
- CRUD operations for jobs, candidates, companies - assumed to exist
- User authentication - assumed handled upstream
- Interview scheduling - assumed handled upstream
- Hiring decision logic - separate component (uses interview data post-completion)

## Notes

- **Latency is critical**: This is a real-time voice system. Response timing must match human conversational patterns (500-900ms) or it will feel broken.
- **Caching is mandatory**: 62% cost reduction is not optional - production deployment requires this.
- **Safeguards are mandatory**: Must prevent runaway interviews and costs before production.
- **Agent scope is narrow**: Only the response generation pipeline. STT/TTS are separate services.
- **Storage is optimized**: CV/JD/Company stored once, referenced by ObjectIds. Never duplicate.
- **Turn counts cannot be predicted**: Depends on conversation flow. Safeguards must monitor, not assume.