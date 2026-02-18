# AI Interview Agent - Live Demo Script

## Demo Flow (5 minutes)

### **1. System Overview (30 seconds)**
"This is an AI-powered interview agent that conducts technical interviews autonomously using real-time event-driven architecture."

**Key Points:**
- Event-driven with MongoDB change streams
- Multi-model LLM support (Gemini/OpenAI/Claude)
- Production-grade safeguards and error handling

---

### **2. Architecture Walkthrough (1 minute)**

**Show diagram/explain:**
```
Candidate Message (Frontend)
    ↓
MongoDB Transcripts Collection
    ↓
Change Stream (Real-time Event)
    ↓
5-Stage Pipeline:
  1. Load Context (interview data, history, summary)
  2. Build Prompt (secure, phase-aware)
  3. Call LLM (with retry + circuit breaker)
  4. Validate Output (security checks)
  5. Save & Update (MongoDB + phase transitions)
    ↓
Agent Response (to Frontend/TTS)
```

**Highlight:**
- Asynchronous processing (100-500ms)
- No polling - true real-time
- Automatic memory management

---

### **3. Live Execution (2 minutes)**

**Terminal 1:**
```bash
uv run python src/main.py
```
*Shows: "AI Interview Agent started! Listening for candidate messages..."*

**Terminal 2:**
```bash
uv run python test_full_interview.py
```
*Shows: Real-time processing of 13 messages through all 5 phases*

**Point out in logs:**
- ✓ Phase transitions (INTRO → EXPERIENCE → TECHNICAL → BEHAVIORAL → CLOSING)
- ✓ Summary generation at turn 5 and 10
- ✓ Safeguard warnings (if any)
- ✓ Final evaluation generated

---

### **4. MongoDB Inspection (1 minute)**

**Show interview document:**
```javascript
db.interviews.findOne({}, {
  status: 1,
  phase: 1,
  turn_count: 1,
  conversation_summary: 1,
  evaluation: 1
})
```

**Highlight:**
```javascript
{
  status: "completed",
  phase: "CLOSING",
  turn_count: 13,
  conversation_summary: "Candidate has 7 years Python experience, led team at TechCorp...",
  evaluation: {
    recommendation: "HIRE",
    score: 8,
    strengths: [
      "7 years relevant Python/MongoDB experience",
      "Leadership: led 4-person team, scaled to 10M requests/day",
      "Strong technical skills and problem-solving mindset"
    ],
    concerns: [
      "Limited cloud infrastructure discussion",
      "No mention of CI/CD experience",
      "Could explore testing practices more"
    ],
    reasoning: "Candidate demonstrates strong technical expertise and proven leadership..."
  }
}
```

---

### **5. Key Features Recap (30 seconds)**

**Production-Ready Features:**
- ✅ Real-time event processing (MongoDB change streams)
- ✅ Conversation memory (summaries every 5 turns)
- ✅ Structured interview phases with auto-advancement
- ✅ Final hiring evaluation with recommendation
- ✅ Cost controls (duration, context, abandonment detection)
- ✅ Exception handling (retry logic + circuit breaker)
- ✅ Multi-model LLM support

**Scalability:**
- Handles concurrent interviews (each gets own change stream cursor)
- Context window management prevents runaway costs
- Circuit breaker protects against LLM outages

---

## Questions to Prepare For

**Q: Why MongoDB change streams?**
A: Real-time event-driven architecture. No polling. Sub-second latency. Native MongoDB feature.

**Q: How do you handle LLM failures?**
A: Three-layer defense: (1) Retry with exponential backoff, (2) Circuit breaker, (3) Fallback responses

**Q: How does memory work with long interviews?**
A: Sliding window: last 6 messages + 500-char summary updated every 5 turns. Prevents context overflow.

**Q: Can it scale to multiple candidates?**
A: Yes - each interview gets isolated change stream cursor. MongoDB handles concurrent streams efficiently.

**Q: What happens if interview runs too long?**
A: Soft limit at 90min (warning), hard limit at 120min (graceful close). Also monitors context tokens and silence.

**Q: How do you prevent prompt injection?**
A: Output validator checks for JSON attempts, common injection patterns, leaked prompts. Plus character limits.

---

## Demo Tips

1. **Have MongoDB running** before demo
2. **Show logs in real-time** - they're clean and informative
3. **MongoDB Compass open** to show data structure
4. **Have backup slides** in case live demo fails
5. **Time it** - full demo should be 5-7 minutes max

---

## Backup: Pre-recorded Demo

If live demo not possible:
1. Record screen showing Terminal 1 + Terminal 2 + MongoDB
2. Narrate over the recording
3. Show before/after states in MongoDB
4. Highlight key log messages

---

## Technical Depth (If Asked)

**Phase Management:**
- Each phase has min/max turn limits
- Auto-advances when max reached
- Can advance early if objectives met

**Prompt Engineering:**
- Phase-specific system prompts
- Recent context (6 messages)
- Conversation summary
- Job description + candidate CV

**Evaluation Logic:**
- LLM analyzes full transcript
- Structured output (no free-form)
- Scores strengths/concerns separately
- Final recommendation synthesized

**MongoDB Schema:**
- `interviews` collection: state, summary, evaluation
- `transcripts` collection: all messages with metadata
- `candidates` collection: CV, contact info
- `jobs` collection: requirements, company info






---------------------------------------------------------------------------------------------------------------------------
_____________________________________________________________________________________________________________________________ 

● Perfect! I've created two presentation guides for you:

  ---
  📋 Your Files Explained

  Documentation Files (.md)

  1. README.md (just updated)
    - Main entry point for GitHub/portfolio
    - Feature overview, quick start, architecture
    - Use this: For technical audience, hiring managers, GitHub visitors
  2. DEMO.md (just created)
    - Live demo script with timing
    - What to show, what to say
    - Common questions and answers
    - Use this: For live presentations, interviews, demos
  3. IMPLEMENTATION_COMPLETE.md
    - Complete technical reference
    - All features documented
    - Database schema, verification checklist
    - Use this: For deep technical reviews, code walkthroughs
  4. TESTING.md
    - Testing guide and troubleshooting
    - Setup instructions, test scenarios
    - Use this: For QA, debugging, onboarding

  Source Code (.py files)

  Core Agent (src/agent/):
  - pipeline.py - Main orchestrator (5-stage pipeline)
  - llm_provider.py - Multi-model LLM support
  - validator.py - Security and validation
  - context_loader.py - Load interview data
  - prompt_builder.py - Build prompts
  - summary_generator.py - Memory management
  - phases.py - Interview phase logic
  - evaluator.py - Final hiring decision
  - safeguards.py - Cost controls
  - retry.py - Exception handling

  Entry Point:
  - src/main.py - Change stream listener (starts the system)

  Configuration:
  - src/config.py - Settings and environment variables
  - src/exceptions.py - Custom error types
  - src/agent/models.py - Data models (Pydantic)

  Test Files

  Test Scripts (root level):
  - setup_db.py - Initialize MongoDB collections
  - test_insert.py - Quick single-message test
  - test_full_interview.py - Complete interview simulation (13 messages)

  Unit Tests (tests/unit/):
  - test_validator.py - 18 tests for output validation
  - test_prompt_builder.py - 7 tests for prompt building

  Integration Tests (tests/integration/):
  - test_pipeline.py - End-to-end pipeline testing
  - test_context_loader.py - Database integration testing

  ---
  🎤 How to Present This System

  Option 1: Quick Overview (2 minutes)

  "This is an AI interview agent with three key innovations:

  1. Real-time architecture - MongoDB change streams, no polling, sub-second response
  2. Production reliability - Retry logic, circuit breakers, safeguards, fallback responses
  3. Intelligent memory - Auto-summarizes every 5 turns, manages context window, structured phases"

  Then show: README.md features section

  ---
  Option 2: Live Demo (5 minutes)

  Follow DEMO.md script:

  1. Start the agent (uv run python src/main.py)
  2. Run full interview (uv run python test_full_interview.py)
  3. Show MongoDB - interview document with evaluation
  4. Highlight logs - phase transitions, summaries, safeguards

  Key talking points (from DEMO.md):
  - Event-driven, not polling
  - 5-stage pipeline
  - Final hiring decision with structured output

  ---
  Option 3: Technical Deep Dive (15 minutes)

  Use IMPLEMENTATION_COMPLETE.md as reference:

  1. Architecture walkthrough (5 min)
    - Show the 5-stage pipeline diagram
    - Explain change streams vs polling
    - Walk through one message flow
  2. Code walkthrough (5 min)
    - Open src/agent/pipeline.py
    - Show stages 1-5 in code
    - Highlight safeguards integration
  3. Database schema (3 min)
    - Show interviews collection structure
    - Explain evaluation object
    - Show sample transcript
  4. Testing demonstration (2 min)
    - Run test_full_interview.py
    - Show MongoDB results

  ---
  Option 4: Portfolio/Resume Presentation

  One-liner description:
  "AI interview agent with real-time event-driven architecture using MongoDB change streams, multi-model LLM support, production-grade      
  exception handling, and intelligent conversation memory"

  Key metrics to highlight:
  - ⚡ 100-500ms response time
  - 🔄 3-layer exception handling (retry + circuit breaker + fallback)
  - 🧠 Conversation memory with auto-summarization
  - 🎯 Final hiring evaluation (HIRE/MAYBE/NO_HIRE + confidence score)
  - 🛡️ 5 safeguard systems (duration, context, abandonment, turns, message length)
  - 📊 25 unit tests passing

  Technologies:
  - Python (async/await), Motor (async MongoDB), Pydantic (validation)
  - Google Gemini Flash 2.5 (+ OpenAI/Anthropic ready)
  - MongoDB change streams (event-driven)
  - Circuit breaker pattern, exponential backoff retry

  ---
  🎯 Recommended Presentation Flow

  For hiring managers/non-technical:
  → Use README.md features + live demo from DEMO.md

  For technical interviewers:
  → Live demo from DEMO.md + code walkthrough of pipeline.py + IMPLEMENTATION_COMPLETE.md reference

  For GitHub/portfolio visitors:
  → README.md (they'll read it themselves)

  For yourself (practice):
  → Follow DEMO.md script, time it, make sure MongoDB is running

  ---
  📦 Quick File Reference

  ┌────────────────────────────┬──────────────────────────┬─────────────────────────────┐
  │            File            │         Purpose          │         When to Use         │
  ├────────────────────────────┼──────────────────────────┼─────────────────────────────┤
  │ README.md                  │ GitHub landing page      │ Portfolio, first impression │
  ├────────────────────────────┼──────────────────────────┼─────────────────────────────┤
  │ DEMO.md                    │ Live presentation script │ Interviews, demos           │
  ├────────────────────────────┼──────────────────────────┼─────────────────────────────┤
  │ IMPLEMENTATION_COMPLETE.md │ Technical reference      │ Deep dives, code reviews    │
  ├────────────────────────────┼──────────────────────────┼─────────────────────────────┤
  │ TESTING.md                 │ Testing guide            │ Setup, troubleshooting      │
  ├────────────────────────────┼──────────────────────────┼─────────────────────────────┤
  │ src/agent/pipeline.py      │ Core implementation      │ Code walkthroughs           │
  ├────────────────────────────┼──────────────────────────┼─────────────────────────────┤
  │ test_full_interview.py     │ Demo script              │ Live demonstrations         │
  └────────────────────────────┴──────────────────────────┴─────────────────────────────┘

  ---
  ✨ Your Elevator Pitch

  "I built an autonomous AI interview agent that uses MongoDB change streams for real-time event processing. It manages conversation memory 
  through auto-generated summaries, transitions through structured interview phases, and generates final hiring recommendations. The system 
  has production-grade reliability with retry logic, circuit breakers, and safeguards to prevent runaway costs—all tested end-to-end with 25
   passing unit tests."

  That's it! You now have:
  - ✅ Complete README for GitHub
  - ✅ Live demo script (DEMO.md)
  - ✅ Understanding of all files
  - ✅ Multiple presentation options
  - ✅ Elevator pitch ready

  Pick your audience and follow the corresponding guide above. Good luck with your presentation! 🚀
