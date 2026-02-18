"""
Pipeline orchestrator - coordinates the 5-stage agent pipeline.

Stages:
1. Load context from MongoDB
2. Build prompt
3. Call LLM (Gemini)
4. Validate output
5. Save response and update state
"""
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

from src.agent.context_loader import load_interview_context
from src.agent.prompt_builder import build_prompt, estimate_prompt_tokens
from src.agent.llm_provider import get_llm_provider
from src.agent.validator import validate_output, get_fallback_response
from src.agent.models import AgentOutput
from src.config import Config, logger
from src.exceptions import (
    LLMException,
    OutputValidationError,
    InterviewCompletedError,
    SafeguardTriggeredError
)


async def process_candidate_message(
    db: AsyncIOMotorDatabase,
    transcript_id: str
) -> AgentOutput:
    """
    Main pipeline - process one candidate message and generate agent response.

    5-Stage Pipeline:
    1. LOAD CONTEXT (50-100ms) - Fetch interview data from MongoDB
    2. BUILD PROMPT (10-20ms) - Structure prompt for LLM
    3. CALL LLM (100-500ms) - Generate response from Gemini
    4. VALIDATE (5-10ms) - Check output quality and security
    5. SAVE & SEND (50-100ms) - Save to MongoDB, send to TTS

    Args:
        db: MongoDB database instance
        transcript_id: ID of the transcript that triggered this

    Returns:
        AgentOutput with response and metadata

    Raises:
        Various exceptions if pipeline fails
    """
    start_time = datetime.utcnow()

    try:
        # ===== STAGE 1: LOAD CONTEXT =====
        logger.info(f"[STAGE 1] Loading context for transcript {transcript_id}")
        context = await load_interview_context(db, transcript_id)

        # Check if interview is already completed
        if context.status == "completed":
            raise InterviewCompletedError(f"Interview {context.interview_id} already completed")

        # Estimate token usage
        estimated_tokens = estimate_prompt_tokens(context)
        logger.info(f"Estimated prompt tokens: {estimated_tokens}")

        # ===== STAGE 2: BUILD PROMPT =====
        logger.info(f"[STAGE 2] Building prompt for phase {context.phase}")
        prompt = build_prompt(context)

        # ===== STAGE 3: CALL LLM =====
        logger.info(f"[STAGE 3] Calling LLM ({Config.LLM_PROVIDER})")
        llm = get_llm_provider()

        try:
            response_text = await llm.generate(prompt)
            is_fallback = False

        except LLMException as e:
            logger.error(f"LLM generation failed: {e}")
            response_text = get_fallback_response(context.phase)
            is_fallback = True

        # ===== STAGE 4: VALIDATE OUTPUT =====
        logger.info(f"[STAGE 4] Validating output")
        validation = validate_output(response_text)

        if not validation.is_valid:
            logger.warning(f"Validation failed: {validation.errors}")
            response_text = get_fallback_response(context.phase)
            is_fallback = True

        # ===== STAGE 5: SAVE & SEND =====
        logger.info(f"[STAGE 5] Saving response and updating state")

        # Save agent response to transcripts
        await db.transcripts.insert_one({
            "interview_id": ObjectId(context.interview_id),
            "speaker": "agent",
            "text": response_text,
            "timestamp": datetime.utcnow(),
            "audio_url": None,  # TTS will populate this
            "metadata": {
                "phase": context.phase,
                "turn_count": context.turn_count + 1,
                "is_fallback": is_fallback,
                "llm_provider": Config.LLM_PROVIDER,
                "estimated_tokens": estimated_tokens
            }
        })

        # Update interview state (increment turn count)
        await db.interviews.update_one(
            {"_id": ObjectId(context.interview_id)},
            {
                "$inc": {"turn_count": 1},
                "$set": {"updated_at": datetime.utcnow()}
            }
        )

        # Build output
        output = AgentOutput(
            response_text=response_text,
            phase=context.phase,
            should_advance=False,  # TODO: Implement phase transition logic
            is_fallback=is_fallback
        )

        # Calculate total time
        total_time = (datetime.utcnow() - start_time).total_seconds() * 1000
        logger.info(f"✅ Pipeline complete in {total_time:.0f}ms - Response: {response_text[:50]}...")

        return output

    except Exception as e:
        logger.error(f"❌ Pipeline failed: {e}", exc_info=True)
        raise


async def send_to_tts(interview_id: str, response_text: str):
    """
    Send agent response to TTS service.

    NOTE: This is a placeholder. Implement when TTS service is ready.

    Args:
        interview_id: Interview ID
        response_text: Text to convert to speech
    """
    logger.info(f"🔊 Would send to TTS: {response_text[:50]}...")

    # TODO: Implement actual TTS integration with aiohttp
    # Example:
    # async with aiohttp.ClientSession() as session:
    #     async with session.post(
    #         Config.TTS_SERVICE_URL,
    #         json={
    #             "interview_id": interview_id,
    #             "text": response_text,
    #             "speaker": "agent"
    #         }
    #     ) as response:
    #         result = await response.json()
    #         return result.get("audio_url")

    pass
