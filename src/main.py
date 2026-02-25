"""
AI Interview Agent — MongoDB change stream listener.

Production features:
- MongoDB connect with exponential-backoff retry
- Change stream resume token (survives restarts without replaying old events)
- Graceful shutdown: waits for in-flight messages before exiting
- Structured JSON logging via structlog
"""
import sys
import signal
import asyncio
import structlog
import logging
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Configure structlog for production-grade JSON logging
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

# -------------------------------------------------------
# In-flight task registry — used by graceful shutdown
# -------------------------------------------------------
_pending_tasks: set[asyncio.Task] = set()


# -------------------------------------------------------
# Resume token helpers
# -------------------------------------------------------

async def _load_resume_token(db) -> dict | None:
    """Return the persisted change stream resume token, or None on first run."""
    state = await db.agent_state.find_one({"_id": "resume_token"})
    return state["token"] if state else None


async def _save_resume_token(db, token: dict) -> None:
    """Persist the latest resume token so the agent can resume after restart."""
    await db.agent_state.update_one(
        {"_id": "resume_token"},
        {"$set": {"token": token}},
        upsert=True
    )


# -------------------------------------------------------
# MongoDB connect with retry
# -------------------------------------------------------

async def _connect_with_retry(max_attempts: int = 10) -> None:
    """
    Try to connect to MongoDB with exponential backoff.
    Useful when the agent starts before MongoDB is fully ready.
    """
    for attempt in range(1, max_attempts + 1):
        try:
            await MongoDB.connect()
            return
        except Exception as exc:
            if attempt == max_attempts:
                raise
            wait = min(2 ** attempt, 30)   # cap at 30s
            logger.warning(
                f"MongoDB not ready (attempt {attempt}/{max_attempts}), "
                f"retrying in {wait}s — {exc}"
            )
            await asyncio.sleep(wait)


# -------------------------------------------------------
# Change stream loop (extracted so retry logic is clean)
# -------------------------------------------------------

async def _watch(db, pipeline: list, resume_token: dict | None,
                 shutdown_event: asyncio.Event) -> None:
    """Open a change stream and process events until shutdown is requested."""
    watch_kwargs = {"resume_after": resume_token} if resume_token else {}

    async with db.transcripts.watch(pipeline, **watch_kwargs) as stream:
        async for change in stream:
            if shutdown_event.is_set():
                break

            transcript = change["fullDocument"]
            transcript_id = str(transcript["_id"])

            # Persist token BEFORE processing — at-most-once delivery.
            # On restart the agent skips this message; it won't duplicate responses.
            await _save_resume_token(db, change["_id"])

            logger.info(f"\n[NEW MESSAGE] Received")
            logger.info(f"   Transcript ID: {transcript_id}")
            logger.info(f"   Message: {transcript['text'][:50]}...")

            task = asyncio.create_task(
                _process_with_error_handling(db, transcript_id)
            )
            _pending_tasks.add(task)
            task.add_done_callback(_pending_tasks.discard)


# -------------------------------------------------------
# Main
# -------------------------------------------------------

async def main() -> None:
    shutdown_event = asyncio.Event()

    # Register SIGTERM / SIGINT for graceful shutdown.
    # Works in Docker (Linux); falls back on Windows.
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, shutdown_event.set)
        except (NotImplementedError, OSError):
            signal.signal(sig, lambda _s, _f: shutdown_event.set())

    try:
        Config.validate()
        await _connect_with_retry()
        db = MongoDB.get_db()

        logger.info("AI Interview Agent started!")
        logger.info(f"Listening for candidate messages in {Config.MONGODB_DB}...")
        logger.info(f"Using LLM provider: {Config.LLM_PROVIDER}")

        pipeline = [
            {"$match": {
                "operationType": "insert",
                "fullDocument.speaker": "candidate"
            }}
        ]

        resume_token = await _load_resume_token(db)
        if resume_token:
            logger.info("Resuming change stream from saved token")

        try:
            await _watch(db, pipeline, resume_token, shutdown_event)
        except Exception as exc:
            # If the saved token is too old (oplog rotated), clear it and restart
            if resume_token and (
                "InvalidResumeToken" in type(exc).__name__
                or "ChangeStreamHistoryLost" in type(exc).__name__
                or "resume" in str(exc).lower()
            ):
                logger.warning(
                    f"Resume token expired — clearing and restarting from current position: {exc}"
                )
                await db.agent_state.delete_one({"_id": "resume_token"})
                await _watch(db, pipeline, None, shutdown_event)
            else:
                raise

    except KeyboardInterrupt:
        logger.info("Shutdown requested (KeyboardInterrupt)")

    except Exception as exc:
        logger.error(f"[FATAL] {exc}", exc_info=True)

    finally:
        if _pending_tasks:
            logger.info(f"Waiting for {len(_pending_tasks)} in-flight message(s) to finish (max 30s)...")
            await asyncio.wait(_pending_tasks, timeout=30)
        await MongoDB.disconnect()
        logger.info("Agent stopped")


# -------------------------------------------------------
# Per-message error handler
# -------------------------------------------------------

async def _process_with_error_handling(db, transcript_id: str) -> None:
    try:
        output = await process_candidate_message(db, transcript_id)
        logger.info(f"[SUCCESS] {output.response_text[:100]}...")
    except Exception as exc:
        logger.error(f"[ERROR] Failed to process {transcript_id}: {exc}")


if __name__ == "__main__":
    asyncio.run(main())
