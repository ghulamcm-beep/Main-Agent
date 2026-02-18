"""
Main entry point - MongoDB change stream listener.

Listens for new candidate messages and processes them through the agent pipeline.
"""
import asyncio
from src.config import Config, MongoDB, logger
from src.agent.pipeline import process_candidate_message


async def main():
    """
    Main function - listen to MongoDB change streams and process messages.
    """
    try:
        # Validate configuration
        Config.validate()

        # Connect to MongoDB
        await MongoDB.connect()
        db = MongoDB.get_db()

        logger.info("🤖 AI Interview Agent started!")
        logger.info(f"📡 Listening for candidate messages in {Config.MONGODB_DB}...")
        logger.info(f"🧠 Using LLM provider: {Config.LLM_PROVIDER}")

        # Watch change stream for new candidate messages
        pipeline = [
            {
                "$match": {
                    "operationType": "insert",
                    "fullDocument.speaker": "candidate"
                }
            }
        ]

        async with db.transcripts.watch(pipeline) as stream:
            async for change in stream:
                transcript = change["fullDocument"]
                transcript_id = str(transcript["_id"])

                logger.info(f"\n📨 New candidate message received")
                logger.info(f"   Transcript ID: {transcript_id}")
                logger.info(f"   Message: {transcript['text'][:50]}...")

                # Process in background (fire and forget)
                asyncio.create_task(
                    process_message_with_error_handling(db, transcript_id)
                )

    except KeyboardInterrupt:
        logger.info("\n👋 Shutting down gracefully...")

    except Exception as e:
        logger.error(f"❌ Fatal error: {e}", exc_info=True)

    finally:
        await MongoDB.disconnect()
        logger.info("🛑 Agent stopped")


async def process_message_with_error_handling(db, transcript_id: str):
    """
    Process one message with error handling.

    Args:
        db: MongoDB database instance
        transcript_id: Transcript ID to process
    """
    try:
        output = await process_candidate_message(db, transcript_id)
        logger.info(f"✅ Response generated: {output.response_text[:100]}...")

    except Exception as e:
        logger.error(f"❌ Failed to process transcript {transcript_id}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
