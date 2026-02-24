"""
Optimized main entry point - MongoDB change stream listener.

Performance optimizations:
- Structured logging with structlog
- In-memory caching for interview context (cachetools)
- Optimized prompt structure (1200-1500 tokens, down from 2700)
- New google-genai SDK with tenacity retry

Note: uvloop skipped (Windows not supported)

Listens for new candidate messages and processes them through the agent pipeline.
"""
import sys
import os
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import asyncio
import structlog
import logging

# Configure structlog for production-grade logging
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)

from src.config import Config, MongoDB, logger
from src.agent.pipeline import process_candidate_message

logger_struct = structlog.get_logger()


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

        logger.info("AI Interview Agent started!")
        logger.info(f"Listening for candidate messages in {Config.MONGODB_DB}...")
        logger.info(f"Using LLM provider: {Config.LLM_PROVIDER}")

        # Watch change stream for new candidate messages
        pipeline = [
            {
                "$match": {
                    "operationType": "insert",
                    "fullDocument.speaker": "candidate"
                }
            }
        ]

        # Deduplication: track recently-processed transcript IDs.
        # Bounded to 500 entries to avoid unbounded memory growth.
        processed_ids: set[str] = set()
        MAX_PROCESSED_IDS = 500

        async with db.transcripts.watch(pipeline) as stream:
            async for change in stream:
                transcript = change["fullDocument"]
                transcript_id = str(transcript["_id"])

                # Skip if we already scheduled processing for this transcript
                if transcript_id in processed_ids:
                    logger.info(f"[SKIP] Duplicate change event for transcript {transcript_id}")
                    continue

                processed_ids.add(transcript_id)
                # Evict oldest entries once cap is reached (keep set bounded)
                if len(processed_ids) > MAX_PROCESSED_IDS:
                    processed_ids.pop()

                logger.info(f"\n[NEW MESSAGE] Received")
                logger.info(f"   Transcript ID: {transcript_id}")
                logger.info(f"   Message: {transcript['text'][:50]}...")

                # Process in background (fire and forget)
                asyncio.create_task(
                    process_message_with_error_handling(db, transcript_id)
                )

    except KeyboardInterrupt:
        logger.info("\nShutting down gracefully...")

    except Exception as e:
        logger.error(f"[FATAL] {e}", exc_info=True)

    finally:
        await MongoDB.disconnect()
        logger.info("Agent stopped")


async def process_message_with_error_handling(db, transcript_id: str):
    """
    Process one message with error handling.

    Args:
        db: MongoDB database instance
        transcript_id: Transcript ID to process
    """
    try:
        output = await process_candidate_message(db, transcript_id)
        logger.info(f"[SUCCESS] Response generated: {output.response_text[:100]}...")

    except Exception as e:
        logger.error(f"[ERROR] Failed to process transcript {transcript_id}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
