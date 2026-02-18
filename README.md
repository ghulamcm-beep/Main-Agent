# AI Interview Agent 🤖

Real-time AI interview agent using **LangGraph** and **Gemini Flash 2.5** that generates contextual responses within 500-900ms.

---

## What This Agent Does

**Listens** to MongoDB for new candidate messages (from STT service)
↓
**Loads** interview context (CV, JD, company info) from MongoDB via references
↓
**Generates** contextual interview questions using Gemini Flash 2.5
↓
**Saves** agent responses to MongoDB
↓
**Hands off** to TTS service for audio generation

**Key Features**:
- ✅ **LangGraph agent** - State machine for conversation flow
- ✅ **Multi-model support** - Easy switch between Gemini/OpenAI/Anthropic
- ✅ **Context caching** - Efficient token usage
- ✅ **Phase management** - Structured interview flow (INTRO → EXPERIENCE → TECHNICAL → BEHAVIORAL → CLOSING)
- ✅ **Safeguards** - Prevents runaway duration and costs
- ✅ **Local development** - Works with local MongoDB

---

## Quick Start

### 1. Setup (You Already Did This!)

```bash
✅ Python 3.13 installed
✅ uv package manager installed
✅ Virtual environment created (.venv)
✅ MongoDB installed locally

# Install dependencies
.venv\Scripts\activate
uv sync  # Installs from pyproject.toml
```

### 2. Configure

```bash
# Copy environment template
copy .env.example .env

# Edit .env and add your Gemini API key
# Get key from: https://makersuite.google.com/app/apikey
```

### 3. Next Steps

See **specs/ai-interview-agent/QUICKSTART.md** for:
- Database setup
- Sample data creation
- Running the agent
- Testing with sample messages

---

## Project Structure

```
Main-Agent/
├── src/                     # Source code (to be created)
│   ├── agent/
│   │   ├── graph.py         # LangGraph agent
│   │   ├── nodes.py         # Graph nodes
│   │   ├── state.py         # State schema
│   │   ├── llm_provider.py  # Multi-model support
│   │   └── prompts.py       # Prompt templates
│   ├── config.py
│   └── main.py              # Entry point
│
├── specs/ai-interview-agent/  # Documentation
│   ├── spec.md              # Requirements (WHAT to build)
│   ├── plan.md              # Architecture (HOW to build)
│   ├── tasks.md             # Implementation tasks (66 tasks)
│   ├── QUICKSTART.md        # Setup guide ← START HERE
│   └── implementation.md    # Code examples
│
├── .env.example             # Environment variables template
├── pyproject.toml           # Dependencies (uv)
└── README.md                # This file
```

---

## Tech Stack

| Component | Technology | Why |
|-----------|------------|-----|
| **Agent Framework** | LangGraph | State management, graph-based flow |
| **LLM** | Gemini Flash 2.5 | Fast, cost-effective, 1M context |
| **Database** | MongoDB (local) | Change streams, flexible schema |
| **Language** | Python 3.13 | Async support, modern features |
| **Package Manager** | uv | Fast, modern Python package manager |

**Multi-model ready**: Easy to switch to OpenAI or Anthropic later!

---

## What This Agent Does (In Detail)

### Input
- **Candidate message** inserted into MongoDB `transcripts` collection (from STT service)

### Processing
1. **Loads context** from MongoDB (CV, JD, company info) - stored ONCE, loaded via references
2. **Checks safeguards** (duration, context window)
3. **Builds prompt** with cached static context (CV/JD/Company)
4. **Calls Gemini** with streaming API
5. **Validates output** (length, format, no prompt leaks)
6. **Saves response** to MongoDB
7. **Updates conversation summary** (every 5 turns)
8. **Checks phase transition** (INTRO → EXPERIENCE → etc.)
9. **Hands off to TTS** (HTTP POST with response text)

### Output
- **Agent response** saved to MongoDB `transcripts` collection
- **Interview state** updated (phase, turn_count, summary)
- **TTS request** sent with response text
- **Total latency**: 500-900ms (perceived)

---

## System Outputs

### 1. Agent Response (MongoDB transcripts)

```javascript
{
  speaker: "agent",
  text: "That's impressive! Tell me more about scaling MongoDB to 10M users.",
  interview_id: ObjectId("..."),
  phase: "TECHNICAL",
  turn_count: 12,
  llm_provider: "gemini",
  generation_time_ms: 450
}
```

### 2. Interview State (MongoDB interviews)

```javascript
{
  status: "in_progress",
  phase: "TECHNICAL",       // Updated on phase transitions
  turn_count: 12,           // Incremented each turn
  conversation_summary: "Candidate has 5 years backend experience...",  // Every 5 turns
  metrics: {
    total_tokens: 48500,
    avg_latency_ms: 650
  }
}
```

### 3. Console Logs

```
🤖 AI Interview Agent started!
📡 Listening for candidate messages...

📨 New candidate message: Hello! I'm excited...
✅ Agent responded in 680ms: Nice to meet you! Tell me about your background...
```

---

## Configuration (.env)

```bash
# MongoDB (Local)
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=interviews

# LLM Provider (Easy to switch!)
LLM_PROVIDER=gemini  # "gemini" | "openai" | "anthropic"
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-2.0-flash-exp

# Safeguards
SOFT_DURATION_LIMIT_MINUTES=90
HARD_DURATION_LIMIT_MINUTES=0  # 0 = disabled
```

---

## Development Workflow

### 1. Read Docs (Start Here!)

```
specs/ai-interview-agent/QUICKSTART.md  ← Setup guide
specs/ai-interview-agent/spec.md        ← Requirements
specs/ai-interview-agent/plan.md        ← Architecture
specs/ai-interview-agent/tasks.md       ← 66 implementation tasks
```

### 2. Implement (Follow Tasks)

```bash
# Phase 1: Setup (T001-T007)
# Phase 2: Foundation (T008-T011)
# Phase 3: MVP - Response Generation (T012-T023)
# Phase 4: MVP - Context Caching (T024-T027)
# ... continue through Phase 10
```

### 3. Test

```bash
# Run tests
pytest

# Test specific module
pytest tests/unit/test_prompt_builder.py -v
```

---

## Switching LLM Providers

### Currently: Gemini Flash 2.5 (Free tier!)

Want to switch to OpenAI or Anthropic later?

**1. Install dependency**:
```bash
uv add langchain-openai   # For OpenAI
# or
uv add langchain-anthropic  # For Anthropic
```

**2. Update .env**:
```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

**3. Add provider class** (see implementation.md)

That's it! Agent code stays the same.

---

## Performance Targets

| Metric | Target |
|--------|--------|
| **Latency (P95)** | <900ms |
| **Cost per 30-min interview** | <$0.10 (Gemini free tier) |
| **Context window** | <180K tokens |
| **Concurrent interviews** | 10-50 (local dev) |

---

## What's NOT Included (Out of Scope)

- ❌ STT (Speech-to-Text) - Separate service
- ❌ TTS (Text-to-Speech) - Separate service
- ❌ Frontend/UI - Backend service only
- ❌ Interview scheduling - Handled upstream
- ❌ Hiring decisions - Post-interview analysis

**This agent**: MongoDB → Gemini → MongoDB/TTS

---

## Troubleshooting

**MongoDB connection error**:
```
pymongo.errors.ServerSelectionTimeoutError
```
→ Start MongoDB: `net start MongoDB`

**Gemini API error**:
```
google.api_core.exceptions.PermissionDenied
```
→ Check GEMINI_API_KEY in .env

**Import errors**:
```
ModuleNotFoundError: No module named 'langgraph'
```
→ Run `uv sync` and activate `.venv`

---

## Documentation

- **QUICKSTART.md** - Setup guide and first run ← **START HERE**
- **spec.md** - Requirements, user stories, success criteria
- **plan.md** - Architecture, design decisions, LangGraph structure
- **tasks.md** - 66 implementation tasks organized by phase
- **implementation.md** - Code examples and best practices

---

## Next Steps

1. ✅ Read **specs/ai-interview-agent/QUICKSTART.md**
2. ✅ Setup MongoDB collections
3. ✅ Get Gemini API key
4. ✅ Follow tasks.md to implement
5. ✅ Test with sample data
6. ✅ Integrate with your STT/TTS services

**Ready to build!** 🚀
