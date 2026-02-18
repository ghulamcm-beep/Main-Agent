"""
Full interview simulation - tests all phases and final evaluation.

Run this AFTER starting the agent with: uv run python src/main.py
"""
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient


CANDIDATE_MESSAGES = [
    # INTRO phase (2-5 turns)
    "Hello! I'm excited to interview for this position.",
    "I have 7 years of Python development experience and I'm passionate about backend systems.",

    # EXPERIENCE phase (3-8 turns)
    "I worked at TechCorp for 5 years as a Senior Backend Engineer.",
    "I led a team of 4 engineers and we scaled our system to handle 10M requests per day.",
    "My biggest achievement was redesigning our MongoDB architecture for better performance.",

    # TECHNICAL phase (4-10 turns)
    "I'm very comfortable with Python, MongoDB, Redis, and Docker.",
    "I've worked extensively with microservices architecture and REST APIs.",
    "I handled database optimization by implementing proper indexing and query optimization.",
    "For system design, I focus on scalability, reliability, and maintainability.",

    # BEHAVIORAL phase (3-8 turns)
    "I handled a conflict by having an open discussion with my team member to understand their perspective.",
    "Under pressure, I prioritize tasks and communicate proactively with stakeholders.",
    "I'm motivated by solving complex technical challenges and mentoring junior developers.",

    # CLOSING phase (2-5 turns)
    "What are the main technical challenges your team is facing?",
    "Thank you for your time! I'm very interested in this opportunity.",
]


async def run_full_interview():
    """Simulate a complete interview from INTRO to CLOSING"""

    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["interviews"]

    print("=" * 60)
    print("FULL INTERVIEW SIMULATION")
    print("=" * 60)

    # Get interview
    interview = await db.interviews.find_one({"status": "in_progress"})

    if not interview:
        print("\nNo in_progress interview found. Run setup_db.py first!")
        return

    interview_id = interview["_id"]
    print(f"\nInterview ID: {interview_id}")
    print(f"Initial Phase: {interview['phase']}")
    print(f"\nSending {len(CANDIDATE_MESSAGES)} candidate messages...")
    print("=" * 60)

    for i, message in enumerate(CANDIDATE_MESSAGES, 1):
        print(f"\n[Message {i}/{len(CANDIDATE_MESSAGES)}]")
        print(f"Candidate: {message[:60]}...")

        # Insert candidate message
        await db.transcripts.insert_one({
            "interview_id": interview_id,
            "speaker": "candidate",
            "text": message,
            "timestamp": datetime.utcnow()
        })

        # Wait for agent to process (change stream + pipeline)
        # Gemini free tier: 5 requests/minute = 12 seconds between requests
        await asyncio.sleep(13)

        # Check interview status
        interview = await db.interviews.find_one({"_id": interview_id})
        print(f"Phase: {interview['phase']} | Turn: {interview['turn_count']} | Status: {interview['status']}")

        if interview["status"] == "completed":
            print("\n" + "=" * 60)
            print("INTERVIEW COMPLETED!")
            print("=" * 60)
            break

    # Fetch final state
    interview = await db.interviews.find_one({"_id": interview_id})

    print(f"\n{'=' * 60}")
    print("FINAL INTERVIEW STATE")
    print("=" * 60)
    print(f"Status: {interview['status']}")
    print(f"Final Phase: {interview['phase']}")
    print(f"Total Turns: {interview['turn_count']}")

    if interview.get("conversation_summary"):
        print(f"\nSummary: {interview['conversation_summary']}")

    if interview.get("evaluation"):
        eval_data = interview["evaluation"]
        print(f"\n{'=' * 60}")
        print("HIRING DECISION")
        print("=" * 60)
        print(f"Recommendation: {eval_data['recommendation']}")
        print(f"Confidence Score: {eval_data['score']}/10")

        print(f"\nStrengths:")
        for strength in eval_data.get('strengths', []):
            print(f"  + {strength}")

        print(f"\nConcerns:")
        for concern in eval_data.get('concerns', []):
            print(f"  - {concern}")

        print(f"\nReasoning:")
        print(f"  {eval_data.get('reasoning', 'N/A')}")

    # Show conversation transcript
    print(f"\n{'=' * 60}")
    print("CONVERSATION TRANSCRIPT (Last 10 messages)")
    print("=" * 60)

    # Get last 10 messages in chronological order (oldest to newest)
    messages = await db.transcripts.find(
        {"interview_id": interview_id}
    ).sort("timestamp", 1).limit(10).to_list(length=10)

    for msg in messages:
        speaker = msg["speaker"].upper()
        text = msg["text"][:100]
        print(f"{speaker}: {text}...")

    print(f"\n{'=' * 60}")
    print("Test complete! Check MongoDB for full details.")
    print("=" * 60)

    client.close()


if __name__ == "__main__":
    print("\nMake sure the agent is running in another terminal:")
    print("  uv run python src/main.py\n")
    input("Press Enter to start the full interview simulation...")

    asyncio.run(run_full_interview())
