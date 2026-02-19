"""
Quick interview test - just 4 messages to stay within free tier.

Run this AFTER starting the agent with: uv run python src/main.py
"""
import asyncio
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient


CANDIDATE_MESSAGES = [
    "Hello! I'm excited to interview for this position.",
    "I have 7 years of Python development experience.",
    "I worked at TechCorp as a Senior Backend Engineer.",
    "I led a team and scaled our system to 10M requests/day.",
]


async def run_quick_test():
    """Quick test with just 4 messages (stays within Gemini free tier)"""

    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["interviews"]

    print("=" * 60)
    print("QUICK INTERVIEW TEST (4 messages)")
    print("=" * 60)

    # Get interview
    interview = await db.interviews.find_one({"status": "in_progress"})

    if not interview:
        print("\nNo in_progress interview found. Run setup_db.py first!")
        return

    interview_id = interview["_id"]
    print(f"\nInterview ID: {interview_id}")
    print(f"Sending {len(CANDIDATE_MESSAGES)} messages...")
    print("=" * 60)

    for i, message in enumerate(CANDIDATE_MESSAGES, 1):
        print(f"\n[Message {i}/{len(CANDIDATE_MESSAGES)}]")
        print(f"Candidate: {message[:60]}...")

        # Insert candidate message
        await db.transcripts.insert_one({
            "interview_id": interview_id,
            "speaker": "candidate",
            "text": message,
            "timestamp": datetime.now(timezone.utc)
        })

        # Wait for agent to process (adjust based on LLM speed)
        # Ollama: 0.5-1s, Gemini API: 3-5s
        await asyncio.sleep(2)

        # Check status
        interview = await db.interviews.find_one({"_id": interview_id})
        print(f"Phase: {interview['phase']} | Turn: {interview['turn_count']}")

    print(f"\n{'=' * 60}")
    print("Test complete!")
    print("=" * 60)

    client.close()


if __name__ == "__main__":
    print("\nMake sure the agent is running in another terminal:")
    print("  uv run python src/main.py\n")
    input("Press Enter to start...")

    asyncio.run(run_quick_test())