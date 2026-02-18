# AI Interview Agent - Complete Testing Guide

## System Overview

**What's Implemented:**
- ✅ Real-time MongoDB change streams (event-driven)
- ✅ 5-stage pipeline (load → build → generate → validate → save)
- ✅ Multi-model LLM support (Gemini/OpenAI/Anthropic)
- ✅ Conversation summary updates (every 5 turns)
- ✅ Phase transitions (INTRO → EXPERIENCE → TECHNICAL → BEHAVIORAL → CLOSING)
- ✅ Final evaluation & hiring decision
- ✅ Fallback responses on LLM failure

**Data Storage:**
- **Transcripts** → `transcripts` collection (all messages)
- **Summary** → `interviews.conversation_summary` (updated every 5 turns)
- **Phase info** → `interviews.phase` and `interviews.phase_turn_count`
- **Evaluation** → `interviews.evaluation` (generated when interview completes)

---

## Setup (One-Time)

### 1. MongoDB Replica Set

**REQUIRED for change streams to work!**

```bash
# Edit mongod.cfg (C:\Program Files\MongoDB\Server\8.2\bin\mongod.cfg)
# Add these lines:
replication:
  replSetName: "rs0"

# Restart MongoDB
net stop MongoDB
net start MongoDB

# Initialize replica set (one-time)
mongosh
rs.initiate()
exit
```

### 2. Install Dependencies

```bash
cd D:\PF\Projects\Main-Agent
uv sync
```

### 3. Configure Environment

Edit `.env` and add your Gemini API key:
```bash
GEMINI_API_KEY=your-api-key-here
```

### 4. Initialize Database

```bash
uv run python setup_db.py
```

This creates:
- Collections: companies, jobs, candidates, interviews, transcripts
- Indexes for performance
- Sample data for testing

---

## Testing Scenarios

### Test 1: Single Message (Quick Test)

**Verify basic functionality**

**Terminal 1 - Start Agent:**
```bash
uv run python src/main.py
```

Wait for: `"Listening for candidate messages..."`

**Terminal 2 - Send Message:**
```bash
uv run python test_insert.py
```

**Expected Output:**
```
Terminal 1 (Agent):
  [NEW MESSAGE] Received
  [STAGE 1] Loading context...
  [STAGE 2] Building prompt...
  [STAGE 3] Calling LLM (gemini)
  [STAGE 4] Validating output
  [STAGE 5] Saving response...
  [DONE] Pipeline complete in 1500ms

Terminal 2 (Test):
  Test message inserted!
  Transcript ID: ...
```

**Verify in MongoDB:**
```bash
mongosh
use interviews
db.transcripts.find({speaker: "agent"}).pretty()
```

Should see agent response saved!

---

### Test 2: Full Interview Simulation

**Tests all phases + final evaluation**

**Terminal 1 - Start Agent:**
```bash
uv run python src/main.py
```

**Terminal 2 - Run Full Interview:**
```bash
uv run python test_full_interview.py
```

**What Happens:**
1. Sends 13 candidate messages simulating real interview
2. Agent processes each message through pipeline
3. Phases automatically transition:
   - INTRO (2 turns) → EXPERIENCE (3 turns) → TECHNICAL (4 turns) → BEHAVIORAL (3 turns) → CLOSING (2 turns)
4. Summary updates at turns 5, 10
5. Final evaluation generated when CLOSING completes

**Expected Output:**
```
FULL INTERVIEW SIMULATION
============================================================

[Message 1/13]
Candidate: Hello! I'm excited to interview...
Phase: INTRO | Turn: 1 | Status: in_progress

[Message 2/13]
Candidate: I have 7 years of Python...
Phase: INTRO | Turn: 2 | Status: in_progress

[Message 3/13]
Candidate: I worked at TechCorp...
Phase: EXPERIENCE | Turn: 3 | Status: in_progress

... (continues through all phases) ...

[Message 13/13]
Candidate: Thank you for your time!...
Phase: CLOSING | Turn: 13 | Status: completed

============================================================
INTERVIEW COMPLETED!
============================================================

HIRING DECISION
============================================================
Recommendation: HIRE
Confidence Score: 8/10

Strengths:
  + 7 years of relevant Python experience
  + Led team and scaled system to 10M requests/day
  + Strong technical skills (MongoDB, microservices, Docker)

Concerns:
  - Could explore more about testing practices
  - Limited discussion of cloud infrastructure
  - No mention of CI/CD experience

Reasoning:
  Candidate demonstrates strong technical expertise and leadership
  experience. Good cultural fit with problem-solving mindset.
  Recommended for hire with senior-level position.
```

**Verify in MongoDB:**
```javascript
use interviews

// Check interview status
db.interviews.findOne({status: "completed"})

// Check conversation summary
db.interviews.findOne(
  {status: "completed"},
  {conversation_summary: 1, phase: 1, turn_count: 1}
)

// Check final evaluation
db.interviews.findOne(
  {status: "completed"},
  {evaluation: 1}
)

// Check all messages
db.transcripts.find(
  {interview_id: ObjectId("...")},
  {speaker: 1, text: 1}
).sort({timestamp: 1})
```

---

### Test 3: Summary Updates

**Verify summary generation every 5 turns**

**Send 6 messages** using test_insert.py:

```bash
# Send 6 times
uv run python test_insert.py
uv run python test_insert.py
uv run python test_insert.py
uv run python test_insert.py
uv run python test_insert.py
uv run python test_insert.py
```

**Check summary after turn 5:**
```javascript
db.interviews.findOne({}, {conversation_summary: 1, turn_count: 1})
```

Should see summary populated after turn 5!

---

### Test 4: Phase Transitions

**Verify automatic phase advancement**

**Check phase rules:**
- INTRO: min 2, max 5 turns
- EXPERIENCE: min 3, max 8 turns
- TECHNICAL: min 4, max 10 turns
- BEHAVIORAL: min 3, max 8 turns
- CLOSING: min 2, max 5 turns

**Watch agent logs for:**
```
Phase transition: INTRO → EXPERIENCE
Phase transition: Min turns met for INTRO, advancing naturally
```

**Verify in MongoDB:**
```javascript
db.interviews.findOne({}, {phase: 1, phase_turn_count: 1, turn_count: 1})
```

---

## Troubleshooting

### Issue: "change streams not supported"

**Solution:** MongoDB needs replica set (see Setup step 1)

### Issue: Gemini 404 error

**Solution:** Check model name in `.env`
```bash
GEMINI_MODEL=models/gemini-2.0-flash
```

### Issue: Same fallback response every time

**Solution:** Gemini is failing - check API key and model name

### Issue: Agent not detecting messages

**Solution:** Ensure agent is running AND MongoDB replica set initialized

---

## What to Check After Testing

### 1. Transcripts Collection
```javascript
db.transcripts.find({}).count()  // Should have candidate + agent messages
db.transcripts.find({speaker: "agent"}).pretty()  // Agent responses
```

### 2. Interview Document
```javascript
db.interviews.findOne({}, {
  status: 1,
  phase: 1,
  turn_count: 1,
  conversation_summary: 1,
  evaluation: 1
})
```

### 3. Evaluation Quality

Check that evaluation includes:
- `recommendation`: "HIRE" / "MAYBE" / "NO_HIRE"
- `score`: 1-10
- `strengths`: Array of 3 items
- `concerns`: Array of 3 items
- `reasoning`: Explanation text

---

## Performance Expectations

- **Context Loading**: <100ms
- **Prompt Building**: <20ms
- **Gemini Response**: 500-2000ms
- **Validation**: <10ms
- **Save to DB**: <100ms
- **Total Pipeline**: 800-2500ms per message

---

## Next Steps After Testing

1. **Add more candidates** - Create more test data
2. **Test concurrent interviews** - Multiple interviews at once
3. **Customize phases** - Adjust min/max turns in `phases.py`
4. **Improve evaluation** - Enhance prompts in `evaluator.py`
5. **Add safeguards** - Duration limits, context monitoring

---

## Quick Reference

**Start Agent:**
```bash
uv run python src/main.py
```

**Single Test:**
```bash
uv run python test_insert.py
```

**Full Interview:**
```bash
uv run python test_full_interview.py
```

**Reset Database:**
```bash
uv run python setup_db.py
```

**Check MongoDB:**
```bash
mongosh
use interviews
db.interviews.find().pretty()
db.transcripts.find().pretty()
```
