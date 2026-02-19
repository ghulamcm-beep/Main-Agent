# Performance Optimization Research
## Goal: <500ms Response Time with Gemini API

---

## Current Baseline
- **Current**: 2.8-4 seconds (2800-4000ms)
- **Target**: <500ms
- **Gap**: Need to reduce by 2300-3500ms (82-88% reduction!)

---

## Performance Breakdown (Current Pipeline)

```
Stage 1: Load Context      ~50-150ms   (MongoDB queries)
Stage 2: Build Prompt       ~10-30ms    (String operations)
Stage 3: Call LLM          ~1500-3000ms (BOTTLENECK!)
Stage 4: Validate           ~5-15ms     (Regex checks)
Stage 5: Save & Update      ~50-150ms   (MongoDB writes)
---------------------------------------------------
TOTAL:                     ~2815-3345ms
```

**Primary bottleneck: LLM API call (53-90% of total time)**

---

## Optimization Categories

### 🚀 **Category 1: LLM Configuration (Target: -1000ms)**

#### **1.1 Model Selection**
- ✅ Using `gemini-2.5-flash-lite` (good choice - fastest Gemini model)
- 📊 Compare: gemini-2.0-flash-lite vs gemini-1.5-flash-8b (if available)
- 📊 Benchmark different model versions

#### **1.2 Token Reduction**
**Current**: `max_output_tokens: 150`
- Reduce to 50-75 tokens (shorter responses = faster generation)
- Use `stop_sequences` to end generation early
- Set `candidate_count: 1` (no alternatives)
**Potential gain**: -200-500ms

#### **1.3 Temperature/Sampling**
**Current**: `temperature: 0.7, top_p: 0.9`
- Lower temperature = more deterministic = faster? (test: 0.3-0.5)
- Reduce top_p to 0.8 or lower
- Use `top_k` parameter (limits candidates)
**Potential gain**: -50-200ms (uncertain)

#### **1.4 Streaming Responses**
- Use `stream: true` in Gemini API
- Start sending response immediately (perceived speed)
- Process chunks as they arrive
**Potential gain**: -0ms (actual), -1000ms (perceived)

#### **1.5 Prompt Caching (Gemini Feature)**
- Check if Gemini supports prompt caching
- Cache static parts (CV, JD, company info, system prompt)
- Only send new parts (latest message)
**Potential gain**: -500-1000ms (huge!)

---

### 🌐 **Category 2: Network Optimizations (Target: -300ms)**

#### **2.1 HTTP Connection Reuse**
**Current**: Creating new connection each request
- Use persistent connections (keep-alive)
- Connection pooling
- HTTP/2 multiplexing
**Implementation**: Configure google-genai client
**Potential gain**: -100-200ms

#### **2.2 DNS Caching**
- Pre-resolve Gemini API domain
- Use local DNS cache
**Potential gain**: -10-50ms

#### **2.3 Geographic Proximity**
- Deploy closer to Gemini servers (Google Cloud us-central1?)
- Reduce network hops
**Potential gain**: -50-150ms (if currently far)

#### **2.4 Network Stack Tuning**
- Increase TCP window size
- Disable Nagle's algorithm
- Use faster DNS resolver
**Potential gain**: -20-50ms

---

### ⚡ **Category 3: Pipeline Architecture (Target: -500ms)**

#### **3.1 Parallel Stage Execution**
**Current**: Sequential stages
**Opportunity**: Run stages 1, 2, 4 in parallel with stage 3
```python
# Before LLM call, prepare everything
# After LLM response, validate + save in parallel
```
**Potential gain**: -100-200ms

#### **3.2 Pre-loading Context**
**Current**: Load context AFTER message arrives
**Optimization**:
- Keep interview context in memory
- Update only when changed
- Use Redis cache for hot data
**Potential gain**: -50-100ms

#### **3.3 Lazy Database Writes**
**Current**: Save response immediately
**Optimization**:
- Queue writes to background task
- Respond to user immediately
- Batch multiple updates
**Potential gain**: -50-100ms (response time)

#### **3.4 Skip Unnecessary Steps**
- Remove retry logic for first attempt (fail fast)
- Simplify validation (only critical checks)
- Skip circuit breaker check (add latency)
- Reduce logging verbosity
**Potential gain**: -30-80ms

---

### 📝 **Category 4: Prompt Engineering (Target: -400ms)**

#### **4.1 Prompt Size Reduction**
**Current**: ~2700 tokens (CV + JD + company + history + instructions)
**Optimization**:
- Summarize CV to 100 tokens
- Compress job description
- Use last 3 messages instead of 6
- Shorter system instructions
**Potential gain**: -300-600ms

#### **4.2 Context Compression**
- Use extractive summarization (not LLM-based)
- Remove redundant info
- Use abbreviations
**Potential gain**: -100-200ms

#### **4.3 Smart Context Selection**
- Only include relevant parts of CV for current phase
- Skip company info after INTRO phase
- Remove old conversation summary
**Potential gain**: -200-400ms

---

### 💾 **Category 5: Caching Strategies (Target: -1500ms)**

#### **5.1 Response Caching**
**Semantic similarity matching**:
- Cache responses for similar questions
- Use embedding similarity (cosine)
- Return cached response if >0.9 similarity
**Potential gain**: -2800ms (full cache hit)

#### **5.2 Prompt Template Caching**
- Pre-build prompt templates
- Only insert variables at runtime
**Potential gain**: -10-30ms

#### **5.3 Database Query Caching**
- Cache candidate CV (doesn't change)
- Cache job description
- Cache company info
- Use Redis/memcached
**Potential gain**: -50-100ms

#### **5.4 Conversation Summary Caching**
- Don't regenerate summary every 5 turns
- Use rolling summary update
**Potential gain**: -1000ms (on summary turns)

---

### 🔧 **Category 6: Code-Level Optimizations (Target: -100ms)**

#### **6.1 MongoDB Query Optimization**
- Use projection (only fetch needed fields)
- Create indexes on frequently queried fields
- Use aggregation pipeline
- Fetch in parallel
**Potential gain**: -30-80ms

#### **6.2 Pydantic Model Optimization**
- Use `model_validate` instead of `parse_obj`
- Disable validation in production
- Use TypedDict instead of Pydantic
**Potential gain**: -5-20ms

#### **6.3 Async Optimization**
- Remove unnecessary `await`s
- Use `asyncio.gather()` for parallel ops
- Pre-create event loop
**Potential gain**: -20-50ms

#### **6.4 String Operations**
- Use f-strings consistently
- Pre-compile regex patterns
- Use string builder for large prompts
**Potential gain**: -5-15ms

#### **6.5 Remove Exception Handling Overhead**
- Don't use try/catch in hot paths
- Reduce exception creation
**Potential gain**: -10-30ms

---

### 🏗️ **Category 7: Infrastructure (Target: -200ms)**

#### **7.1 Faster MongoDB**
- Use in-memory MongoDB
- Use MongoDB Atlas (managed, optimized)
- Increase connection pool size
**Potential gain**: -50-100ms

#### **7.2 Python Runtime**
- Use PyPy instead of CPython (JIT compilation)
- Use uvloop instead of asyncio
**Potential gain**: -50-150ms

#### **7.3 Deployment Location**
- Deploy to Google Cloud (same region as Gemini)
- Use cloud functions (pre-warmed)
**Potential gain**: -100-200ms

---

### 🎯 **Category 8: Response Strategy Changes (Target: -2000ms)**

#### **8.1 Pre-generated Responses**
**For common patterns**:
- "Tell me about yourself" → cached response
- "What are your strengths?" → cached response
- Phase-specific common questions
**Potential gain**: -2800ms (full bypass)

#### **8.2 Template-based Responses**
- Use templates with variable insertion
- Skip LLM for simple acknowledgments
- "That's interesting, tell me more" patterns
**Potential gain**: -2800ms (when applicable)

#### **8.3 Hybrid Approach**
- Use fast templates for simple responses
- Use LLM only for complex questions
- Heuristic to decide which path
**Potential gain**: -1000-2000ms (average)

---

## 🎓 **Realistic Optimization Path**

### **Phase 1: Low-Hanging Fruit (Easy, -700ms)**
1. ✅ Reduce max_output_tokens to 75 (-200ms)
2. ✅ Enable HTTP connection reuse (-150ms)
3. ✅ Pre-load context to memory/cache (-100ms)
4. ✅ Parallel validation + save (-100ms)
5. ✅ Optimize MongoDB queries (-80ms)
6. ✅ Reduce prompt size by 30% (-70ms)

**New time**: 2100-2600ms

### **Phase 2: Medium Effort (-600ms)**
1. ✅ Implement streaming responses (-500ms perceived)
2. ✅ Use prompt caching if available (-300ms)
3. ✅ Skip retry on first attempt (-100ms)
4. ✅ Compress conversation history (-200ms)

**New time**: 1400-1900ms

### **Phase 3: Advanced (-800ms)**
1. ✅ Response caching for similar questions (-500ms average)
2. ✅ Deploy to Google Cloud region (-150ms)
3. ✅ Template-based responses for common patterns (-150ms)

**New time**: 600-1100ms

### **Phase 4: Radical Changes (-600ms)**
1. ✅ Hybrid: Templates for simple, LLM for complex
2. ✅ Pre-generate common responses
3. ✅ Use Redis for hot data

**New time**: <500ms achievable for 60-70% of responses

---

## ⚠️ **Reality Check**

### **Hard Limits**
- Gemini API network latency: 50-150ms (unavoidable)
- Gemini generation time: 500-1500ms (model-dependent)
- MongoDB: 20-50ms (database physics)

**Absolute minimum with Gemini API**: ~600-800ms

### **To Hit <500ms Consistently**
You would need ONE of:
1. **Local LLM** (Ollama) - removes network entirely
2. **Response pre-generation** - bypass LLM 80% of time
3. **Aggressive caching** - only call LLM for novel questions

### **Recommendation**
**Target**: <800ms (realistic with API)
**Strategy**:
- Implement Phase 1 + 2 optimizations
- Use streaming for perceived speed
- Use response caching for common patterns
- Accept that <500ms requires local LLM

---

## 📊 **Benchmark Plan**

Test each optimization individually:
1. Baseline: Current performance
2. Apply optimization
3. Run 100 requests
4. Measure P50, P95, P99
5. Calculate improvement
6. Keep if >50ms gain and no breakage

---

## 🔍 **Next Steps**

**Immediate (Test Today)**:
1. Reduce max_output_tokens to 50
2. Enable connection pooling
3. Reduce prompt size
4. Benchmark results

**This Week**:
1. Implement streaming
2. Add response caching
3. Optimize MongoDB

**Long-term**:
1. Consider local LLM for <500ms guarantee
2. Hybrid approach (templates + LLM)

---

## 💡 **Final Verdict**

**<500ms with Gemini API**: Extremely difficult (maybe 30-40% of requests)
**<800ms with Gemini API**: Achievable (80-90% of requests)
**<500ms guaranteed**: Requires local LLM (Ollama)

**Recommended path**: Optimize for <800ms, use streaming for perceived speed, implement caching for common patterns.
