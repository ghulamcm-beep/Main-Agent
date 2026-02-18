"""
MongoDB database setup script.

Creates collections, indexes, and sample data for testing.
"""
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient


async def setup_database():
    """Setup MongoDB collections, indexes, and sample data"""

    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["interviews"]

    print("🔧 Setting up MongoDB database...")

    # Create collections
    collections = ["companies", "jobs", "candidates", "interviews", "transcripts"]
    for collection in collections:
        if collection not in await db.list_collection_names():
            await db.create_collection(collection)
            print(f"   ✅ Created collection: {collection}")
        else:
            print(f"   ⏭️  Collection already exists: {collection}")

    # Create indexes
    print("\n📑 Creating indexes...")

    # Transcripts indexes
    await db.transcripts.create_index([("interview_id", 1), ("timestamp", -1)])
    await db.transcripts.create_index("speaker")
    print("   ✅ Transcripts indexes created")

    # Interviews indexes
    await db.interviews.create_index("candidate_id")
    await db.interviews.create_index("job_id")
    await db.interviews.create_index("status")
    await db.interviews.create_index([("started_at", -1)])
    print("   ✅ Interviews indexes created")

    # Candidates indexes
    await db.candidates.create_index("email", unique=True)
    print("   ✅ Candidates indexes created")

    # Jobs indexes
    await db.jobs.create_index("company_id")
    await db.jobs.create_index([("title", "text")])
    print("   ✅ Jobs indexes created")

    # Insert sample data
    print("\n📦 Creating sample data...")

    # Sample company
    company_result = await db.companies.insert_one({
        "name": "TechCorp Inc.",
        "info": open("tests/fixtures/sample_company.txt", encoding="utf-8").read(),
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    })
    company_id = company_result.inserted_id
    print(f"   ✅ Company created: {company_id}")

    # Sample job
    job_result = await db.jobs.insert_one({
        "title": "Senior Backend Engineer",
        "description": open("tests/fixtures/sample_jd.txt", encoding="utf-8").read(),
        "company_id": company_id,
        "required_skills": ["Python", "MongoDB", "REST APIs", "Docker", "Redis"],
        "experience_level": "Senior",
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    })
    job_id = job_result.inserted_id
    print(f"   ✅ Job created: {job_id}")

    # Sample candidate
    candidate_result = await db.candidates.insert_one({
        "name": "John Doe",
        "email": "john.doe@example.com",
        "cv_text": open("tests/fixtures/sample_cv.txt", encoding="utf-8").read(),
        "phone": "+1-555-0123",
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    })
    candidate_id = candidate_result.inserted_id
    print(f"   ✅ Candidate created: {candidate_id}")

    # Sample interview
    interview_result = await db.interviews.insert_one({
        "candidate_id": candidate_id,
        "job_id": job_id,
        "status": "in_progress",
        "phase": "INTRO",
        "turn_count": 0,
        "phase_turn_count": 0,  # Turns in current phase
        "conversation_summary": "",
        "started_at": datetime.utcnow(),
        "ended_at": None,
        "limits": {
            "max_duration_hit": False,
            "context_overflow": False,
            "forced_end_reason": None
        },
        "evaluation": None,  # Will be populated when interview completes
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    })
    interview_id = interview_result.inserted_id
    print(f"   ✅ Interview created: {interview_id}")

    print("\n" + "="*60)
    print("✨ Database setup complete!")
    print("="*60)
    print(f"\n📝 Sample Interview ID: {interview_id}")
    print(f"📝 Use test_insert.py to send a candidate message")

    client.close()


if __name__ == "__main__":
    asyncio.run(setup_database())
