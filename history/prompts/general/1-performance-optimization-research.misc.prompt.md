---
id: 1
title: Performance Optimization Research and Comparison
stage: misc
date: 2026-02-19
surface: agent
model: claude-sonnet-4-5-20250929
feature: none
branch: ai-interview-agent
user: user
command: none
labels: ["performance", "optimization", "research", "llm-latency", "comparison"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - PERFORMANCE_OPTIMIZATION_RESEARCH.md
  - SYSTEM_EXPLAINED.md
  - APPROACH_COMPARISON.md
tests:
  - none
---

## Prompt

User requested comprehensive research on achieving <500ms response time for the AI interview agent system, which was currently running at 2.8-4s:

1. "find out ways to make it <500ms i mean brainstorm each and evrything we can do without breaking dont implement just research"

2. User shared experience from another project with "qwen" and requested similar comprehensive system analysis: "i want to know how have we implemented our system and whats making it slow... i need everything"

3. "read optimization/chatgpt.md"

4. "ok also compare your proposed approach with chatgpts"

**Context**: System uses MongoDB change streams, 5-stage async pipeline (Load → Build → Generate → Validate → Save), multiple LLM providers (Gemini Flash 2.5, GPT-4, Claude), conversation memory with summaries every 5 turns, interview phases (INTRO → EXPERIENCE → TECHNICAL → BEHAVIORAL → CLOSING), and comprehensive safeguards.

**Key constraint**: Must achieve <500ms for natural human-like conversation (currently 2.8-4s). Main bottleneck identified as LLM API call (1.5-3s, 53-90% of total time) and large prompt size (2700 tokens).

## Response snapshot

Created three comprehensive research documents:

**1. PERFORMANCE_OPTIMIZATION_RESEARCH.md** (50+ optimization strategies)
- 8 categories: LLM Configuration, Network Optimizations, Pipeline Architecture, Prompt Engineering, Caching Strategies, Code-Level, Infrastructure, Response Strategy
- 4-phase realistic optimization path
- Reality check: <500ms with Gemini REST API extremely difficult; 600-800ms more realistic
- Recommended Gemini Live WebSocket API or local LLM for guaranteed <500ms

**2. SYSTEM_EXPLAINED.md** (complete system analysis, qwen-style format)
- Detailed 5-stage pipeline breakdown with actual latency measurements
- Complete prompt structure example (2700 tokens shown verbatim)
- What LLM receives vs returns with JSON examples
- Industry standards comparison table
- Root cause analysis: Large prompts (2700 tokens), no caching, REST API latency

**3. APPROACH_COMPARISON.md** (Claude vs ChatGPT strategy comparison)
- Side-by-side comparison of 15 aspects in detailed tables
- **ChatGPT's approach**: In-memory caching, compress CV (800→50 tokens), compress JD (600→30 tokens), total prompt 500-800 tokens, dual model strategy (Flash for conversation, Pro for evaluation), load static data once at interview start
  - Expected: 300-500ms
  - Wins: Speed, Simplicity, Cost (8/12 categories)

- **Claude's approach**: Multi-tier caching (Redis + MongoDB), keep full CV/JD, streaming with sentence boundaries, progressive summaries every 5 turns, multiple fallbacks
  - Expected: 400-800ms
  - Wins: Reliability, Production-readiness, Voice UX (4/12 categories)

- **Best Hybrid Approach**: Combine ChatGPT's in-memory caching + compression + Claude's streaming + fallbacks
  - Expected: 300-400ms average, <500ms guarantee
  - General questions (80% of cases): 305ms with compressed 500-token prompts
  - Specific questions (20% of cases): 610ms with full 1500-token CV/JD
  - Weighted average: 380ms

**Implementation Priority** (3 phases):
- Phase 1: ChatGPT's Core (in-memory caching, compress CV to 50 tokens, compress JD to 30 tokens, reduce to 500 token prompts) - Expected: 2800ms → 800ms
- Phase 2: Model Optimization (gemini-1.5-flash for conversation, gemini-1.5-pro for evaluation) - Expected: 800ms → 500ms
- Phase 3: Claude's Enhancements (streaming, fallbacks, progressive summaries) - Expected: 500ms perceived, 400-600ms actual

## Outcome

- ✅ Impact: Identified root causes of 2.8-4s latency and provided clear path to <500ms with hybrid approach
- 🧪 Tests: No implementation or tests yet (research only per user request)
- 📁 Files: Created 3 comprehensive analysis documents totaling ~1500 lines of detailed research
- 🔁 Next prompts: Awaiting user decision on implementation approach (Hybrid recommended)
- 🧠 Reflection: Research phase complete. Clear consensus: ChatGPT's compression strategy (2700→500 tokens) is the highest-impact optimization. Combined with streaming and fallbacks, hybrid approach should achieve target.

## Evaluation notes (flywheel)

- Failure modes observed: None (research phase)
- Graders run and results (PASS/FAIL): N/A (no implementation)
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): Phase 1 implementation - compress CV/JD and implement in-memory caching (expected 2x-3x speedup)
