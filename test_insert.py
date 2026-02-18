"""
Quick test script to insert a candidate message and trigger the agent.

Run this AFTER starting the agent with: uv run python src/main.py
"""
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId


async def insert_test_message():
    """Insert a test candidate message to trigger the agent"""

    # Connect to MongoDB
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["interviews"]

    # Get the sample interview ID from setup_db
    interview = await db.interviews.find_one({"status": "in_progress"})

    if not interview:
        print("❌ No in_progress interview found. Run setup_db.py first!")
        return

    interview_id = interview["_id"]
    print(f"✅ Found interview: {interview_id}")

    # Insert a candidate message
    test_message = {
        "interview_id": interview_id,
        "speaker": "candidate",
        "text": "I have 7 years of experience with Python, MongoDB, and microservices. I led a team that scaled our system to handle 10 million requests per day.",
        "timestamp": datetime.utcnow(),
        "audio_url": None
    }

    result = await db.transcripts.insert_one(test_message)

    print(f"\n📨 Test message inserted!")
    print(f"   Transcript ID: {result.inserted_id}")
    print(f"   Message: {test_message['text'][:80]}...")
    print(f"\n⏳ Wait 2-3 seconds and check the agent terminal for response...")

    client.close()


if __name__ == "__main__":
    asyncio.run(insert_test_message())
