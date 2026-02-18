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
from src.agent.summary_generator import generate_summary, should_update_summary
from src.agent.phases import should_advance_phase, get_next_phase, should_end_interview
from src.agent.evaluator import generate_evaluation
from src.agent.safeguards import check_interview_safeguards, truncate_candidate_message, get_graceful_closing_message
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

        # Truncate excessively long candidate messages
        context.latest_message, was_truncated = truncate_candidate_message(context.latest_message)

        # Estimate token usage
        estimated_tokens = estimate_prompt_tokens(context)
        logger.info(f"Estimated prompt tokens: {estimated_tokens}")

        # Check safeguards
        interview = await db.interviews.find_one({"_id": ObjectId(context.interview_id)})
        safeguard_status = await check_interview_safeguards(interview, estimated_tokens, db)

        # Log warnings
        for warning in safeguard_status.warnings:
            logger.warning(f"[SAFEGUARD] {warning}")

        # Handle forced end
        if not safeguard_status.should_continue:
            logger.warning(f"[SAFEGUARD] Forcing interview end: {safeguard_status.forced_end_reason}")

            # Generate graceful closing message
            response_text = get_graceful_closing_message(safeguard_status.forced_end_reason)

            # Save closing message
            await db.transcripts.insert_one({
                "interview_id": ObjectId(context.interview_id),
                "speaker": "agent",
                "text": response_text,
                "timestamp": datetime.utcnow(),
                "metadata": {"forced_end": True, "reason": safeguard_status.forced_end_reason}
            })

            # Mark interview as completed or abandoned
            new_status = "abandoned" if "abandon" in safeguard_status.actions else "completed"
            await db.interviews.update_one(
                {"_id": ObjectId(context.interview_id)},
                {
                    "$set": {
                        "status": new_status,
                        "ended_at": datetime.utcnow(),
                        "limits.forced_end_reason": safeguard_status.forced_end_reason
                    }
                }
            )

            return AgentOutput(
                response_text=response_text,
                phase=context.phase,
                should_advance=False,
                is_fallback=True
            )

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

        new_turn_count = context.turn_count + 1

        # Save agent response to transcripts
        await db.transcripts.insert_one({
            "interview_id": ObjectId(context.interview_id),
            "speaker": "agent",
            "text": response_text,
            "timestamp": datetime.utcnow(),
            "audio_url": None,  # TTS will populate this
            "metadata": {
                "phase": context.phase,
                "turn_count": new_turn_count,
                "is_fallback": is_fallback,
                "llm_provider": Config.LLM_PROVIDER,
                "estimated_tokens": estimated_tokens
            }
        })

        # Update summary every 5 turns
        new_summary = context.conversation_summary
        if should_update_summary(new_turn_count):
            logger.info(f"Updating conversation summary (turn {new_turn_count})")
            all_messages = await db.transcripts.find(
                {"interview_id": ObjectId(context.interview_id)}
            ).sort("timestamp", 1).to_list(length=None)

            new_summary = await generate_summary(all_messages, context.conversation_summary)

        # Check phase transitions
        interview = await db.interviews.find_one({"_id": ObjectId(context.interview_id)})
        phase_turn_count = interview.get("phase_turn_count", 0) + 1

        should_advance, advance_reason = should_advance_phase(
            context.phase,
            phase_turn_count,
            new_turn_count
        )

        new_phase = context.phase
        if should_advance:
            next_phase = get_next_phase(context.phase)
            if next_phase:
                new_phase = next_phase
                phase_turn_count = 0  # Reset for new phase
                logger.info(f"Phase transition: {context.phase} -> {new_phase}")

        # Check if interview should end
        interview_ended = should_end_interview(new_phase, phase_turn_count)
        new_status = "completed" if interview_ended else "in_progress"

        # Update interview state
        update_doc = {
            "$inc": {"turn_count": 1},
            "$set": {
                "updated_at": datetime.utcnow(),
                "conversation_summary": new_summary,
                "phase": new_phase,
                "phase_turn_count": phase_turn_count,
                "status": new_status
            }
        }

        if interview_ended:
            update_doc["$set"]["ended_at"] = datetime.utcnow()

        await db.interviews.update_one(
            {"_id": ObjectId(context.interview_id)},
            update_doc
        )

        # Generate final evaluation if interview completed
        if interview_ended:
            logger.info(f"Interview completed - generating evaluation")
            all_messages = await db.transcripts.find(
                {"interview_id": ObjectId(context.interview_id)}
            ).sort("timestamp", 1).to_list(length=None)

            evaluation = await generate_evaluation(
                context.candidate_cv,
                context.job_description,
                context.company_info,
                new_summary,
                all_messages
            )

            # Store evaluation in interview document
            await db.interviews.update_one(
                {"_id": ObjectId(context.interview_id)},
                {"$set": {"evaluation": evaluation}}
            )

            logger.info(f"Evaluation complete: {evaluation['recommendation']} (score: {evaluation['score']})")

        # Build output
        output = AgentOutput(
            response_text=response_text,
            phase=new_phase,
            should_advance=should_advance,
            is_fallback=is_fallback
        )

        # Calculate total time
        total_time = (datetime.utcnow() - start_time).total_seconds() * 1000
        logger.info(f"[DONE] Pipeline complete in {total_time:.0f}ms - Response: {response_text[:50]}...")

        return output

    except Exception as e:
        logger.error(f"[FAILED] Pipeline failed: {e}", exc_info=True)
        raise


async def send_to_tts(interview_id: str, response_text: str):
    """
    Send agent response to TTS service.

    NOTE: This is a placeholder. Implement when TTS service is ready.

    Args:
        interview_id: Interview ID
        response_text: Text to convert to speech
    """
    logger.info(f"[TTS] Would send to TTS: {response_text[:50]}...")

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
