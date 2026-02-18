# Quick Start: AI Interview Agent

**For local development with uv + MongoDB + Gemini Flash 2.5**

---

## Prerequisites

✅ You already have:
- Python 3.13 installed
- `uv` package manager installed
- Virtual environment created (`.venv`)
- MongoDB installed locally

---

## 1. Install Dependencies

```bash
# Activate your virtual environment (if not already active)
.venv\Scripts\activate

# Add core dependencies
uv add langgraph langchain-google-genai motor pydantic python-dotenv

# Add dev dependencies
uv add --dev pytest pytest-asyncio ruff black
```

**What these do**:
- `langgraph` - Agent orchestration and state management
- `langchain-google-genai` - Gemini Flash 2.5 integration
- `motor` - Async MongoDB driver
- `pydantic` - Data validation
- `python-dotenv` - Load .env files

---

## 2. Setup Environment Variables

Create `.env` file in project root:

```bash
# MongoDB (local)
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=interviews

# Gemini API
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_MODEL=gemini-2.0-flash-exp

# TTS Service (if you have one running)
TTS_SERVICE_URL=http://localhost:8080/synthesize

# Safeguards (optional)
SOFT_DURATION_LIMIT_MINUTES=90
HARD_DURATION_LIMIT_MINUTES=0  # 0 = disabled
CONTEXT_WARNING_TOKENS=150000
CONTEXT_MAX_TOKENS=180000
```

**Get Gemini API Key**:
1. Go to https://makersuite.google.com/app/apikey
2. Create new API key
3. Copy and paste into `.env`

---

## 3. Setup MongoDB Collections

Start MongoDB (if not running):
```bash
# Windows
net start MongoDB

# Or if using MongoDB Compass, just open it
```

**Create collections** (run this Python script once):

```python
# setup_db.py
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient

async def setup_database():
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["interviews"]

    # Create collections
    await db.create_collection("companies")
    await db.create_collection("jobs")
    await db.create_collection("candidates")
    await db.create_collection("interviews")
    await db.create_collection("transcripts")

    # Create indexes
    await db.transcripts.create_index([("interview_id", 1), ("timestamp", -1)])
    await db.transcripts.create_index("speaker")
    await db.interviews.create_index("candidate_id")
    await db.interviews.create_index("job_id")
    await db.interviews.create_index("status")
    await db.candidates.create_index("email", unique=True)
    await db.jobs.create_index("company_id")

    print("✅ Database setup complete!")

    # Insert sample data for testing
    company_id = await db.companies.insert_one({
        "name": "TechCorp",
        "info": "A leading technology company specializing in AI and cloud solutions."
    })

    job_id = await db.jobs.insert_one({
        "title": "Senior Backend Engineer",
        "description": "We are looking for a Senior Backend Engineer with 5+ years of experience in Python, MongoDB, and microservices architecture.",
        "company_id": company_id.inserted_id,
        "required_skills": ["Python", "MongoDB", "REST APIs", "Docker"],
        "experience_level": "Senior"
    })

    candidate_id = await db.candidates.insert_one({
        "name": "John Doe",
        "email": "john.doe@example.com",
        "cv_text": "Senior Software Engineer with 6 years of experience in backend development. Proficient in Python, Django, MongoDB, PostgreSQL. Led team of 4 engineers. Experience with microservices, Docker, Kubernetes. Built systems handling 10M+ requests/day."
    })

    interview_id = await db.interviews.insert_one({
        "candidate_id": candidate_id.inserted_id,
        "job_id": job_id.inserted_id,
        "status": "in_progress",
        "phase": "INTRO",
        "turn_count": 0,
        "conversation_summary": "",
        "started_at": None,
        "ended_at": None,
        "limits": {
            "max_duration_hit": False,
            "context_overflow": False,
            "forced_end_reason": None
        }
    })

    print(f"✅ Sample data created!")
    print(f"   Interview ID: {interview_id.inserted_id}")

if __name__ == "__main__":
    asyncio.run(setup_database())
```

Run it:
```bash
python setup_db.py
```

---

## 4. Project Structure

Your project should look like this:

```
Main-Agent/
├── .venv/                      # Virtual environment
├── src/
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── graph.py            # LangGraph agent definition
│   │   ├── nodes.py            # Graph nodes (load_context, call_llm, etc.)
│   │   ├── state.py            # InterviewState schema
│   │   ├── llm_provider.py     # Multi-model abstraction
│   │   └── prompts.py          # Prompt templates
│   ├── config.py               # Configuration and env loading
│   └── main.py                 # Entry point (change stream listener)
│
├── tests/
│   ├── unit/
│   └── integration/
│
├── specs/                      # SpecKit Plus docs
│   └── ai-interview-agent/
│       ├── spec.md
│       ├── plan.md
│       ├── tasks.md
│       └── QUICKSTART.md       # This file
│
├── .env                        # Environment variables (create this)
├── .env.example                # Template
├── pyproject.toml              # uv dependencies
└── README.md
```

---

## 5. Basic Agent Code

**src/agent/state.py** - Define state schema:

```python
from typing import TypedDict, Literal
from datetime import datetime

class InterviewState(TypedDict):
    """LangGraph state for interview agent"""

    # Identifiers
    interview_id: str
    candidate_id: str
    job_id: str

    # Static context (cached)
    candidate_cv: str
    job_description: str
    company_info: str

    # Dynamic state
    phase: Literal["INTRO", "EXPERIENCE", "TECHNICAL", "BEHAVIORAL", "CLOSING"]
    turn_count: int
    conversation_summary: str
    recent_messages: list[dict]

    # Current turn
    latest_candidate_message: str
    agent_response: str | None

    # Safeguards
    started_at: datetime | None
    estimated_context_tokens: int

    # Control flow
    should_advance_phase: bool
    should_end_interview: bool
    forced_end_reason: str | None
```

**src/agent/llm_provider.py** - Multi-model support:

```python
from abc import ABC, abstractmethod
from langchain_google_genai import ChatGoogleGenerativeAI
import os

class LLMProvider(ABC):
    """Abstract base for LLM providers"""

    @abstractmethod
    async def generate(self, prompt: str) -> str:
        pass

class GeminiProvider(LLMProvider):
    """Gemini Flash 2.5 implementation"""

    def __init__(self):
        self.llm = ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp"),
            api_key=os.getenv("GEMINI_API_KEY"),
            temperature=0.7
        )

    async def generate(self, prompt: str) -> str:
        response = await self.llm.ainvoke(prompt)
        return response.content

# Factory
def get_llm_provider(provider: str = "gemini") -> LLMProvider:
    if provider == "gemini":
        return GeminiProvider()
    else:
        raise ValueError(f"Unknown provider: {provider}")
```

**src/agent/graph.py** - LangGraph agent:

```python
from langgraph.graph import StateGraph, END
from .state import InterviewState
from .nodes import (
    load_context_node,
    check_safeguards_node,
    build_prompt_node,
    call_llm_node,
    validate_output_node,
    save_response_node,
    update_summary_node,
    check_phase_transition_node,
    send_to_tts_node,
    force_end_interview_node
)

def create_interview_agent():
    """Create LangGraph agent for interview"""

    # Define graph
    workflow = StateGraph(InterviewState)

    # Add nodes
    workflow.add_node("load_context", load_context_node)
    workflow.add_node("check_safeguards", check_safeguards_node)
    workflow.add_node("build_prompt", build_prompt_node)
    workflow.add_node("call_llm", call_llm_node)
    workflow.add_node("validate_output", validate_output_node)
    workflow.add_node("save_response", save_response_node)
    workflow.add_node("update_summary", update_summary_node)
    workflow.add_node("check_phase_transition", check_phase_transition_node)
    workflow.add_node("send_to_tts", send_to_tts_node)
    workflow.add_node("force_end", force_end_interview_node)

    # Define edges
    workflow.set_entry_point("load_context")
    workflow.add_edge("load_context", "check_safeguards")

    # Conditional: safeguards OK?
    workflow.add_conditional_edges(
        "check_safeguards",
        lambda state: "continue" if not state["should_end_interview"] else "force_end",
        {
            "continue": "build_prompt",
            "force_end": "force_end"
        }
    )

    workflow.add_edge("build_prompt", "call_llm")
    workflow.add_edge("call_llm", "validate_output")
    workflow.add_edge("validate_output", "save_response")
    workflow.add_edge("save_response", "update_summary")
    workflow.add_edge("update_summary", "check_phase_transition")
    workflow.add_edge("check_phase_transition", "send_to_tts")
    workflow.add_edge("send_to_tts", END)
    workflow.add_edge("force_end", END)

    return workflow.compile()
```

**src/main.py** - Change stream listener:

```python
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from agent.graph import create_interview_agent
import os
from dotenv import load_dotenv

load_dotenv()

async def main():
    """Listen to MongoDB change streams and process candidate messages"""

    # Connect to MongoDB
    client = AsyncIOMotorClient(os.getenv("MONGODB_URI"))
    db = client[os.getenv("MONGODB_DB")]

    # Create agent
    agent = create_interview_agent()

    print("🤖 AI Interview Agent started!")
    print("📡 Listening for candidate messages...")

    # Watch change stream
    async with db.transcripts.watch(
        [{"$match": {"operationType": "insert", "fullDocument.speaker": "candidate"}}]
    ) as stream:
        async for change in stream:
            transcript = change["fullDocument"]
            print(f"\n📨 New candidate message: {transcript['text'][:50]}...")

            # Process in background
            asyncio.create_task(
                process_message(agent, db, transcript)
            )

async def process_message(agent, db, transcript):
    """Process one candidate message through the agent"""
    try:
        # Initialize state
        state = {
            "interview_id": str(transcript["interview_id"]),
            # ... other fields will be loaded by load_context_node
        }

        # Run agent
        result = await agent.ainvoke(state)

        print(f"✅ Agent responded: {result['agent_response'][:50]}...")

    except Exception as e:
        print(f"❌ Error processing message: {e}")

if __name__ == "__main__":
    asyncio.run(main())
```

---

## 6. Run the Agent

```bash
# Start agent
python src/main.py
```

You should see:
```
🤖 AI Interview Agent started!
📡 Listening for candidate messages...
```

---

## 7. Test It!

**Insert a test candidate message** (using MongoDB Compass or Python):

```python
# test_insert.py
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime

async def send_test_message():
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["interviews"]

    # Get interview ID (from setup_db.py output)
    interview = await db.interviews.find_one({"status": "in_progress"})

    if not interview:
        print("No active interview found!")
        return

    # Insert candidate message
    await db.transcripts.insert_one({
        "interview_id": interview["_id"],
        "speaker": "candidate",
        "text": "Hello! I'm excited to discuss this opportunity.",
        "timestamp": datetime.utcnow()
    })

    print(f"✅ Test message sent to interview {interview['_id']}")

if __name__ == "__main__":
    asyncio.run(send_test_message())
```

Run it:
```bash
python test_insert.py
```

You should see the agent process it and generate a response!

---

## 8. Next Steps

1. ✅ Verify agent responds to messages
2. ✅ Check MongoDB - see agent responses in transcripts collection
3. ✅ Test multiple turns - conversation should maintain context
4. ✅ Implement TTS handoff (if you have a TTS service)
5. ✅ Add more robust error handling
6. ✅ Implement tests (follow tasks.md)

---

## Environment Setup Summary

```bash
# What you have
✅ Python 3.13
✅ uv package manager
✅ Virtual environment (.venv)
✅ MongoDB installed locally

# What to install
uv add langgraph langchain-google-genai motor pydantic python-dotenv
uv add --dev pytest pytest-asyncio ruff black

# What to configure
- .env file with GEMINI_API_KEY
- MongoDB collections (run setup_db.py)

# What to run
python src/main.py  # Start agent
python test_insert.py  # Send test message
```

---

## Switching LLM Providers Later

To switch from Gemini to OpenAI or Anthropic:

**1. Add provider dependency**:
```bash
# For OpenAI
uv add langchain-openai

# For Anthropic
uv add langchain-anthropic
```

**2. Add provider class** in `src/agent/llm_provider.py`:
```python
class OpenAIProvider(LLMProvider):
    def __init__(self):
        from langchain_openai import ChatOpenAI
        self.llm = ChatOpenAI(
            model="gpt-4-turbo",
            api_key=os.getenv("OPENAI_API_KEY")
        )
    # ... same interface
```

**3. Update .env**:
```bash
LLM_PROVIDER=openai  # Change this
OPENAI_API_KEY=sk-...
```

That's it! The agent code stays the same.

---

## Troubleshooting

**MongoDB connection error**:
```
pymongo.errors.ServerSelectionTimeoutError
```
→ Make sure MongoDB is running: `net start MongoDB`

**Gemini API error**:
```
google.api_core.exceptions.PermissionDenied: 403 API key not valid
```
→ Check your GEMINI_API_KEY in .env

**Import errors**:
```
ModuleNotFoundError: No module named 'langgraph'
```
→ Make sure you ran `uv add langgraph` and activated `.venv`

---

**You're ready to build!** 🚀

Follow `tasks.md` for detailed implementation tasks.