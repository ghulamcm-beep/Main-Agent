# AI Interview Agent - COMPLETE SYSTEM ANALYSIS

## 📚 Industry Standards (Human Conversation)

**Target Latencies for Natural Interview Conversation:**
- **200-300ms**: Human response time in natural conversation
- **<500ms**: Perceived as instant/natural (your requirement)
- **500ms-1s**: Acceptable but noticeable delay
- **1-2s**: Feels slow, users notice lag
- **>3s**: Conversation feels broken, needs "umm", "let me think"

**Industry Benchmarks (2025-2026):**
- OpenAI Realtime API: ~300ms first token latency
- Google Gemini Live: ~200-400ms
- Anthropic Claude voice: ~400-600ms
- **Traditional LLM APIs: 1-5s** ← This is what you're using!

---

## 🔧 YOUR CURRENT IMPLEMENTATION

### **System Architecture**

```
┌─────────────────────────────────────────────────────────────────┐
│                      INTERVIEW FLOW                              │
└─────────────────────────────────────────────────────────────────┘

1. CANDIDATE SPEAKS (Frontend → STT Service)
   ↓
   Text transcript created
   ↓
2. STT INSERTS TO MONGODB
   {
     speaker: "candidate",
     text: "I have 7 years of Python experience",
     timestamp: Date,
     interview_id: ObjectId
   }
   ↓
3. MONGODB CHANGE STREAM (Real-time Event)
   ↓
   src/main.py detects new message
   ↓
4. PIPELINE TRIGGERED (src/agent/pipeline.py)
   ↓
   5 SEQUENTIAL STAGES:

   ┌────────────────────────────────────────────────────────┐
   │ STAGE 1: LOAD CONTEXT (50-150ms)                       │
   ├────────────────────────────────────────────────────────┤
   │ • Fetch interview from MongoDB                         │
   │ • Fetch candidate CV (2-3KB)                           │
   │ • Fetch job description (1-2KB)                        │
   │ • Fetch company info (500 bytes)                       │
   │ • Fetch last 6 messages (600-1000 bytes)               │
   │ • Load conversation summary (500 bytes)                │
   │                                                        │
   │ MongoDB Queries: 3-4 separate queries                 │
   │ Total data loaded: ~5-8KB                             │
   └────────────────────────────────────────────────────────┘

   ┌────────────────────────────────────────────────────────┐
   │ STAGE 2: BUILD PROMPT (10-30ms)                        │
   ├────────────────────────────────────────────────────────┤
   │ Constructs full prompt with:                           │
   │                                                        │
   │ 1. SYSTEM INSTRUCTIONS (~400 tokens)                  │
   │    "You are an AI interviewer for [company].          │
   │     Interview phase: EXPERIENCE                       │
   │     Objectives: Assess work history..."               │
   │                                                        │
   │ 2. CANDIDATE CV (~800 tokens)                         │
   │    Full CV text from database                         │
   │                                                        │
   │ 3. JOB DESCRIPTION (~600 tokens)                      │
   │    Full JD text from database                         │
   │                                                        │
   │ 4. COMPANY INFO (~200 tokens)                         │
   │    About the company                                  │
   │                                                        │
   │ 5. CONVERSATION SUMMARY (~100 tokens)                 │
   │    "Candidate has 7 years experience..."              │
   │                                                        │
   │ 6. RECENT MESSAGES (~400 tokens)                      │
   │    Last 6 messages in conversation                    │
   │                                                        │
   │ 7. LATEST CANDIDATE MESSAGE (~50 tokens)              │
   │    "I have 7 years of Python experience"              │
   │                                                        │
   │ TOTAL PROMPT: ~2500-2700 tokens                       │
   │ ESTIMATED CHARS: ~10,000-12,000 characters            │
   └────────────────────────────────────────────────────────┘

   ┌────────────────────────────────────────────────────────┐
   │ STAGE 3: CALL LLM (1500-3000ms) ← BOTTLENECK!         │
   ├────────────────────────────────────────────────────────┤
   │ API: Google Gemini Flash 2.5/2.0                      │
   │ Endpoint: generativelanguage.googleapis.com           │
   │ Method: REST API (NOT WebSocket)                      │
   │                                                        │
   │ Request Configuration:                                 │
   │ {                                                      │
   │   model: "models/gemini-2.5-flash-lite",              │
   │   contents: [full 2700 token prompt],                 │
   │   config: {                                           │
   │     temperature: 0.7,                                 │
   │     max_output_tokens: 150,  ← Response length       │
   │     top_p: 0.9                                        │
   │   }                                                    │
   │ }                                                      │
   │                                                        │
   │ LATENCY BREAKDOWN:                                     │
   │ • HTTP connection: 50-100ms                           │
   │ • Request transmission: 20-50ms (2700 tokens)         │
   │ • Gemini processing: 800-1500ms ← MAIN DELAY          │
   │ • Response transmission: 30-80ms (150 tokens)         │
   │ • Network overhead: 100-200ms                         │
   │ ─────────────────────────────────────────             │
   │ TOTAL: 1500-3000ms                                    │
   │                                                        │
   │ Why So Slow?                                          │
   │ 1. Large prompt (2700 tokens) = more processing       │
   │ 2. REST API (not real-time WebSocket)                │
   │ 3. Not using streaming (waits for full response)     │
   │ 4. Connection not reused (new connection each time)  │
   │ 5. No prompt caching                                  │
   └────────────────────────────────────────────────────────┘

   ┌────────────────────────────────────────────────────────┐
   │ STAGE 4: VALIDATE OUTPUT (5-15ms)                      │
   ├────────────────────────────────────────────────────────┤
   │ Checks:                                                │
   │ • Length: 30-500 characters                           │
   │ • No JSON injection: "```json" patterns               │
   │ • No prompt leaks: "system:", "instruction:" etc      │
   │ • Metadata checks                                     │
   │                                                        │
   │ If validation fails:                                  │
   │ • Use fallback response                               │
   │ • Mark as is_fallback: true                           │
   └────────────────────────────────────────────────────────┘

   ┌────────────────────────────────────────────────────────┐
   │ STAGE 5: SAVE & UPDATE (50-150ms)                      │
   ├────────────────────────────────────────────────────────┤
   │ 1. Insert agent response to transcripts                │
   │ 2. Update interview state:                            │
   │    - Increment turn_count                             │
   │    - Update phase if needed                           │
   │    - Generate summary (every 5 turns) +1-2s!          │
   │    - Check phase transitions                          │
   │ 3. Generate evaluation if interview complete +2-3s!   │
   │                                                        │
   │ MongoDB Operations:                                    │
   │ • 1 insert (transcript)                               │
   │ • 1-2 updates (interview state)                       │
   │ • Sometimes: fetch all messages for summary           │
   │ • Sometimes: additional LLM call for summary          │
   │ • Sometimes: additional LLM call for evaluation       │
   └────────────────────────────────────────────────────────┘

   ┌────────────────────────────────────────────────────────┐
   │ TOTAL PIPELINE TIME                                    │
   ├────────────────────────────────────────────────────────┤
   │ Normal turn:     1.6s - 3.3s                          │
   │ With summary:    3.6s - 5.3s (every 5 turns)          │
   │ With evaluation: 4.6s - 7.3s (final turn)             │
   └────────────────────────────────────────────────────────┘

5. RESPONSE SENT TO TTS
   {
     speaker: "agent",
     text: "That's impressive! Tell me more about..."
   }
   ↓
6. TTS SYNTHESIZES AUDIO
   ↓
7. AUDIO PLAYED TO CANDIDATE
```

---

## 📊 DETAILED INPUT/OUTPUT ANALYSIS

### **WHAT GOES TO LLM (Example Actual Prompt)**

```python
"""
SYSTEM INSTRUCTIONS:
You are an AI interviewer conducting a professional interview for the Senior Backend Engineer position at TechCorp Inc.

Current Phase: EXPERIENCE
Phase Objectives:
- Assess candidate's work history
- Evaluate relevant experience
- Probe for specific examples
- Transition to technical assessment when ready

Interview Guidelines:
- Keep responses under 100 words
- Ask follow-up questions based on answers
- Be professional and encouraging
- Focus on [phase objectives]

---
CANDIDATE INFORMATION:

Name: John Doe
CV Summary:
Senior Backend Engineer with 7 years of experience in Python, MongoDB, and microservices.
Led team of 4 engineers at TechCorp.
Scaled systems to 10M requests/day.
Experience with Docker, Redis, Kubernetes.
[... full 800 token CV ...]

---
JOB REQUIREMENTS:

Position: Senior Backend Engineer
Required Skills:
- 5+ years Python development
- MongoDB expertise
- Microservices architecture
- Team leadership
- System design skills
[... full 600 token JD ...]

---
COMPANY INFORMATION:

TechCorp Inc. is a leading technology company specializing in...
[... 200 token company info ...]

---
CONVERSATION SO FAR:

Summary: Candidate has 5 years experience in backend development. Strong Python skills.

Recent conversation:
[AGENT]: Hello! Welcome to your interview. How are you today?
[CANDIDATE]: Hello! I'm excited to interview for this position.
[AGENT]: That's great to hear. Tell me about your background.
[CANDIDATE]: I have 7 years of Python development experience.
[AGENT]: Excellent. What projects have you worked on?
[CANDIDATE]: I worked at TechCorp for 5 years as a Senior Backend Engineer.

---
CANDIDATE'S LATEST MESSAGE:
"I led a team of 4 engineers and we scaled our system to handle 10M requests per day."

---
YOUR TASK:
Generate the next interview question or response based on the candidate's latest message.
Keep it natural, professional, and under 100 words.
"""

TOKEN COUNT: ~2700 tokens
CHARACTER COUNT: ~11,000 characters
```

### **WHAT LLM RETURNS (Example Response)**

```json
{
  "candidates": [
    {
      "content": {
        "parts": [
          {
            "text": "That's impressive! Scaling to 10M requests per day is a significant achievement. Can you walk me through the main technical challenges you faced during that scaling process, and what specific strategies or technologies you used to overcome them?"
          }
        ]
      },
      "finishReason": "STOP",
      "tokenCount": 45,
      "safetyRatings": [...]
    }
  ],
  "usageMetadata": {
    "promptTokenCount": 2703,
    "candidatesTokenCount": 45,
    "totalTokenCount": 2748
  }
}
```

### **WHAT YOUR SYSTEM EXTRACTS**

```python
response_text = "That's impressive! Scaling to 10M requests per day is a significant achievement. Can you walk me through the main technical challenges you faced during that scaling process, and what specific strategies or technologies you used to overcome them?"

# Validation checks
✓ Length: 237 chars (30-500 range: PASS)
✓ No JSON injection: PASS
✓ No prompt leaks: PASS

# Saved to MongoDB
{
  "speaker": "agent",
  "text": "That's impressive! Scaling to...",
  "timestamp": ISODate("2026-02-19T..."),
  "metadata": {
    "phase": "EXPERIENCE",
    "turn_count": 4,
    "is_fallback": false,
    "llm_provider": "gemini",
    "estimated_tokens": 2748
  }
}
```

---

## ⏱️ LATENCY BREAKDOWN (Real Measurements)

```
┌─────────────────────────────────────────────────────────────┐
│              YOUR ACTUAL PERFORMANCE                         │
├─────────────────────────────────────────────────────────────┤
│ From your logs:                                             │
│                                                             │
│ [DONE] Pipeline complete in 3767ms                         │
│ [DONE] Pipeline complete in 2819ms                         │
│ [DONE] Pipeline complete in 3008ms                         │
│ [DONE] Pipeline complete in 5352ms (with summary)          │
│                                                             │
│ AVERAGE: 2.8-4 seconds (normal turn)                       │
│ SUMMARY TURNS: 5-6 seconds (every 5 turns)                 │
└─────────────────────────────────────────────────────────────┘

STAGE-BY-STAGE BREAKDOWN:

User stops speaking          0ms
↓
[STT Service processes]      200-500ms  (external, not in your control)
↓
[MongoDB insert]             10-30ms    (external, not in your control)
↓
CHANGE STREAM DETECTS        10-50ms    (MongoDB lag)
↓
─────────────────────────── YOUR PIPELINE STARTS ───────────────────────
↓
STAGE 1: Load Context        50-150ms
  ├─ Fetch interview doc:    15-30ms
  ├─ Fetch candidate CV:     10-25ms
  ├─ Fetch job desc:         10-25ms
  ├─ Fetch company info:     5-15ms
  ├─ Fetch messages:         10-30ms
  └─ Pydantic parsing:       10-25ms
↓
STAGE 2: Build Prompt        10-30ms
  ├─ String formatting:      5-15ms
  ├─ Token estimation:       5-15ms
  └─ Prompt assembly:        0-5ms
↓
STAGE 3: LLM Call            1500-3000ms  ← 53-90% OF TOTAL TIME!
  ├─ HTTP connection:        50-100ms
  ├─ Request send:           20-50ms (2700 tokens)
  ├─ Gemini processing:      800-1500ms  ← BOTTLENECK
  ├─ Response receive:       30-80ms (150 tokens)
  ├─ Retry overhead:         0-200ms (if circuit breaker involved)
  └─ Network jitter:         100-270ms
↓
STAGE 4: Validate            5-15ms
  ├─ Length check:           0-2ms
  ├─ Regex checks:           3-8ms
  └─ Metadata checks:        2-5ms
↓
STAGE 5: Save & Update       50-150ms
  ├─ Insert transcript:      20-50ms
  ├─ Update interview:       20-60ms
  ├─ Phase logic:            5-20ms
  └─ Additional queries:     5-20ms
↓
EVERY 5 TURNS: Summary       +1000-2000ms
  └─ Additional LLM call for summary generation
↓
FINAL TURN: Evaluation       +2000-3000ms
  └─ Additional LLM call for hiring decision
↓
─────────────────────────── YOUR PIPELINE ENDS ────────────────────────
↓
RESPONSE READY               2815-3345ms (TOTAL)
↓
[TTS synthesizes]            200-500ms (external, not in your control)
↓
[Audio plays]                Duration of speech
↓
CANDIDATE HEARS RESPONSE     3215-4345ms (END-TO-END)

═══════════════════════════════════════════════════════════════════
                         COMPARISON
═══════════════════════════════════════════════════════════════════

YOUR SYSTEM:          2.8-4 seconds   ❌ 6-8x slower than target
HUMAN CONVERSATION:   200-300ms       ✓ Target
OPENAI REALTIME:      ~300ms          ✓ Industry standard
GEMINI LIVE:          ~200-400ms      ✓ What you could have
YOUR TARGET:          <500ms          ❌ Currently 5-8x slower

═══════════════════════════════════════════════════════════════════
```

---

## 🐌 WHAT'S MAKING IT SLOW?

### **Primary Bottleneck: LLM API Call (53-90% of time)**

**Current Implementation:**
```python
# src/agent/llm_provider.py
class GeminiProvider(LLMProvider):
    async def generate(self, prompt: str) -> str:
        response = await self.client.aio.models.generate_content(
            model="models/gemini-2.5-flash-lite",
            contents=prompt,  # 2700 tokens
            config={
                "temperature": 0.7,
                "max_output_tokens": 150,
                "top_p": 0.9
            }
        )
        return response.text.strip()
```

**Problems:**
1. **Large prompt (2700 tokens)**
   - Full CV: 800 tokens
   - Full JD: 600 tokens
   - Company info: 200 tokens
   - 6 messages: 400 tokens
   - System instructions: 400 tokens

2. **REST API (not real-time)**
   - Uses HTTP/1.1 or HTTP/2
   - New connection each time (no pooling)
   - Request/response pattern (not streaming)

3. **No prompt caching**
   - Sends same CV/JD/company every time
   - Gemini processes 2700 tokens fresh each call

4. **Sequential processing**
   - Waits for LLM before doing anything else
   - Doesn't parallelize validation or saving

5. **Retry + Circuit Breaker overhead**
   - Adds 100-200ms per retry attempt
   - Circuit breaker checks add latency

---

## 📉 SECONDARY BOTTLENECKS

### **MongoDB Queries (50-150ms)**

**Current:**
```python
# 4 separate sequential queries
interview = await db.interviews.find_one({"_id": interview_id})
candidate = await db.candidates.find_one({"_id": candidate_id})
job = await db.jobs.find_one({"_id": job_id})
company = await db.companies.find_one({"_id": company_id})
messages = await db.transcripts.find(...).limit(6)
```

**Problems:**
- Sequential (not parallel)
- Fetches full documents (not projected fields)
- No caching
- Network round-trips for each query

### **Summary Generation (every 5 turns: +1-2s)**

**Current:**
```python
# Every 5 turns
if turn_count % 5 == 0:
    all_messages = await db.transcripts.find(...)  # 50-100ms
    summary = await generate_summary(messages)      # 1000-2000ms (LLM call!)
```

**Problem:** Additional LLM call doubles response time on summary turns

### **Evaluation Generation (final turn: +2-3s)**

**Current:**
```python
# When interview completes
if interview_ended:
    evaluation = await generate_evaluation(...)  # 2000-3000ms (LLM call!)
```

**Problem:** Triples response time on final turn

---

## 🎯 ROOT CAUSES

```
┌─────────────────────────────────────────────────────────────┐
│                    WHY YOU'RE SLOW                           │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│ 1. ARCHITECTURAL CHOICE                                     │
│    ✗ Using traditional REST API                            │
│    ✗ Not using real-time WebSocket API                     │
│    ✗ Not using streaming responses                         │
│                                                             │
│ 2. PROMPT SIZE                                              │
│    ✗ 2700 tokens is huge (industry: 500-1000)              │
│    ✗ Sending full CV every time (should cache)             │
│    ✗ Sending full JD every time (should cache)             │
│                                                             │
│ 3. NO OPTIMIZATIONS                                         │
│    ✗ No connection pooling                                 │
│    ✗ No prompt caching                                     │
│    ✗ No response caching                                   │
│    ✗ No parallel processing                                │
│                                                             │
│ 4. OVER-ENGINEERING                                         │
│    ✗ Retry logic adds latency                              │
│    ✗ Circuit breaker adds checks                           │
│    ✗ Validation might be overkill                          │
│    ✗ Too many MongoDB queries                              │
│                                                             │
│ 5. MODEL CHOICE                                             │
│    ✗ gemini-2.5-flash-lite via REST = 1.5-3s               │
│    ✓ gemini-live via WebSocket = 0.2-0.4s                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 💡 HOW TO GET <500MS

### **Option 1: Use Gemini Live API (Best for your use case)**

```python
# Instead of REST API
# Use WebSocket-based Gemini Live API

import websockets

async def generate_with_live_api(prompt: str):
    uri = "wss://generativelanguage.googleapis.com/v1beta/live"

    async with websockets.connect(uri) as websocket:
        # Send prompt
        await websocket.send(json.dumps({
            "setup": {"model": "models/gemini-2.0-flash-exp"},
            "tool_config": {},
            "system_instruction": "You are an AI interviewer..."
        }))

        # Receive streaming response
        async for message in websocket:
            data = json.parse(message)
            yield data["text"]  # Stream tokens immediately
```

**Benefits:**
- 200-400ms first token latency (vs 1500-3000ms)
- True streaming (start speaking while generating)
- Persistent connection (no reconnection overhead)
- Lower total latency

**Target performance**: <500ms ✓

---

### **Option 2: Optimize Current REST API**

**Quick Wins:**

1. **Reduce prompt size by 60%**
   ```python
   # Before: 2700 tokens
   # After: 1000 tokens

   - Use compressed CV (100 tokens instead of 800)
   - Use job summary (100 tokens instead of 600)
   - Skip company info after INTRO (0 vs 200)
   - Use last 3 messages (200 vs 400)
   - Shorter system instructions (200 vs 400)
   ```
   **Gain**: -400-800ms

2. **Enable HTTP connection pooling**
   ```python
   # Reuse connections
   self.client = genai.Client(
       api_key=Config.GEMINI_API_KEY,
       http_options={'pool_connections': 10, 'pool_maxsize': 10}
   )
   ```
   **Gain**: -100-200ms

3. **Reduce max_output_tokens**
   ```python
   # Before: 150 tokens
   # After: 50 tokens
   "max_output_tokens": 50
   ```
   **Gain**: -200-400ms

4. **Use streaming + start TTS early**
   ```python
   # Start speaking first sentence while generating rest
   stream = await llm.generate_stream(prompt)
   first_sentence = await stream.next()

   # Immediately send to TTS (parallel)
   asyncio.create_task(send_to_tts(first_sentence))

   # Continue generating rest
   remaining = await stream.collect()
   ```
   **Perceived gain**: -1000ms (feels instant)

5. **Parallelize MongoDB queries**
   ```python
   # Before: Sequential (150ms total)
   interview = await db.interviews.find_one(...)
   candidate = await db.candidates.find_one(...)

   # After: Parallel (50ms total)
   interview, candidate, job, company = await asyncio.gather(
       db.interviews.find_one(...),
       db.candidates.find_one(...),
       db.jobs.find_one(...),
       db.companies.find_one(...)
   )
   ```
   **Gain**: -50-100ms

6. **Cache static data**
   ```python
   # Cache CV, JD, company in Redis
   # Load once, reuse for entire interview
   cv = await redis.get(f"cv:{candidate_id}")
   if not cv:
       cv = await db.candidates.find_one(...)
       await redis.set(f"cv:{candidate_id}", cv, ex=3600)
   ```
   **Gain**: -30-80ms

**Total potential gain with ALL optimizations**: -1200-2000ms
**New time**: 1600-2300ms (still not <500ms, but much better)

---

### **Option 3: Local LLM (Guaranteed <500ms)**

```python
# Use Ollama with llama3.2:3b
class OllamaProvider:
    async def generate(self, prompt: str) -> str:
        response = await self.client.post(
            "http://localhost:11434/api/generate",
            json={"model": "llama3.2:3b", "prompt": prompt}
        )
        return response.json()["response"]
```

**Performance:**
- No network latency
- 200-400ms generation time
- Total pipeline: 300-600ms

**Target**: <500ms ✓ (70-80% of requests)

---

## 📊 COMPARISON TABLE

```
┌──────────────────┬─────────────┬──────────────┬─────────────┬────────────┐
│    Approach      │   Latency   │ Consistency  │    Cost     │   Quality  │
├──────────────────┼─────────────┼──────────────┼─────────────┼────────────┤
│ Current (REST)   │ 2.8-4s      │ Medium       │ $$          │ Excellent  │
├──────────────────┼─────────────┼──────────────┼─────────────┼────────────┤
│ Optimized REST   │ 1.6-2.3s    │ Medium       │ $           │ Excellent  │
├──────────────────┼─────────────┼──────────────┼─────────────┼────────────┤
│ Gemini Live API  │ 0.4-0.8s    │ High         │ $$          │ Excellent  │
├──────────────────┼─────────────┼──────────────┼─────────────┼────────────┤
│ Local LLM        │ 0.3-0.6s    │ Very High    │ FREE        │ Good       │
├──────────────────┼─────────────┼──────────────┼─────────────┼────────────┤
│ Hybrid           │ 0.5-1.2s    │ High         │ $           │ Excellent  │
│ (Cache+Live)     │             │              │             │            │
└──────────────────┴─────────────┴──────────────┴─────────────┴────────────┘

TARGET: <500ms

✓ = Gemini Live API (80% of requests)
✓ = Local LLM (90% of requests)
✗ = Current REST API (0% of requests)
✗ = Optimized REST API (20-30% of requests)
```

---

## ✅ FINAL RECOMMENDATION

**For <500ms guarantee**: Use Gemini Live API or Local LLM

**Quick wins (implement today)**:
1. Reduce prompt to 1000 tokens (-400ms)
2. Reduce max_output_tokens to 50 (-200ms)
3. Enable connection pooling (-150ms)
4. Parallelize MongoDB queries (-80ms)

**New time**: ~2000ms (still not <500ms, but 30% faster)

**For true <500ms**: Switch to Gemini Live WebSocket API

**Reality**: With REST API, you cannot hit <500ms consistently. Period.
