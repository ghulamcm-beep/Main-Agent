"""
Unit tests for prompt builder.

Tests:
- Cacheable section structure (CV+JD+Company+Persona)
- Dynamic section (summary+messages+current)
- Token estimation accuracy
"""
import pytest
from datetime import datetime, UTC
from src.agent.prompt_builder import build_prompt, estimate_prompt_tokens, BASE_PERSONA
from src.agent.models import InterviewContext


@pytest.fixture
def sample_context():
    """Sample interview context for testing"""
    return InterviewContext(
        interview_id="507f1f77bcf86cd799439011",
        candidate_id="507f1f77bcf86cd799439012",
        job_id="507f1f77bcf86cd799439013",
        phase="TECHNICAL",
        turn_count=5,
        status="in_progress",
        started_at=datetime.now(UTC),
        candidate_cv="Experienced Python developer with 5 years of backend experience. " * 50,  # ~1,700 tokens
        job_description="Looking for a Senior Backend Engineer with Python and MongoDB expertise. " * 30,  # ~900 tokens
        company_info="TechCorp is a fast-growing startup in the AI space. " * 10,  # ~350 tokens
        conversation_summary="Candidate discussed their experience with microservices and MongoDB.",
        recent_messages=[
            {"speaker": "candidate", "text": "I have worked with MongoDB for 3 years."},
            {"speaker": "agent", "text": "What was your biggest challenge?"},
            {"speaker": "candidate", "text": "Scaling to 10M users was challenging."},
        ],
        latest_message="We used sharding and replica sets to handle the load."
    )


def test_build_prompt_structure(sample_context):
    """Test that prompt has correct structure with all sections"""
    prompt = build_prompt(sample_context)

    # Check that prompt contains base persona
    assert BASE_PERSONA in prompt

    # Check that CV, JD, Company are included (cacheable section)
    assert sample_context.candidate_cv in prompt
    assert sample_context.job_description in prompt
    assert sample_context.company_info in prompt

    # Check that dynamic context is included
    assert sample_context.phase in prompt
    assert sample_context.conversation_summary in prompt
    assert sample_context.latest_message in prompt

    # Check that recent messages are formatted correctly
    for msg in sample_context.recent_messages:
        assert msg["text"] in prompt


def test_build_prompt_phase_objective(sample_context):
    """Test that prompt includes phase-specific objective"""
    prompt = build_prompt(sample_context)

    # Should include phase and objective
    assert "TECHNICAL" in prompt
    assert "Assess technical skills" in prompt or "problem-solving" in prompt


def test_build_prompt_recent_messages_limit():
    """Test that only last 6 messages are included"""
    context = InterviewContext(
        interview_id="507f1f77bcf86cd799439011",
        candidate_id="507f1f77bcf86cd799439012",
        job_id="507f1f77bcf86cd799439013",
        phase="INTRO",
        turn_count=10,
        status="in_progress",
        started_at=datetime.now(UTC),
        candidate_cv="Test CV",
        job_description="Test JD",
        company_info="Test Company",
        conversation_summary="Test summary",
        recent_messages=[
            {"speaker": "candidate", "text": f"Message {i}"}
            for i in range(10)  # 10 messages
        ],
        latest_message="Latest message"
    )

    prompt = build_prompt(context)

    # Should only include last 6 messages
    assert "Message 4" in prompt  # Index 4 is in last 6 (4,5,6,7,8,9)
    assert "Message 0" not in prompt  # Index 0 is not in last 6


def test_build_prompt_empty_summary():
    """Test that prompt handles empty summary gracefully"""
    context = InterviewContext(
        interview_id="507f1f77bcf86cd799439011",
        candidate_id="507f1f77bcf86cd799439012",
        job_id="507f1f77bcf86cd799439013",
        phase="INTRO",
        turn_count=1,
        status="in_progress",
        started_at=datetime.now(UTC),
        candidate_cv="Test CV",
        job_description="Test JD",
        company_info="Test Company",
        conversation_summary="",  # Empty summary
        recent_messages=[],
        latest_message="Hello"
    )

    prompt = build_prompt(context)

    # Should have placeholder for empty summary
    assert "(No summary yet" in prompt or "interview just started" in prompt


def test_estimate_prompt_tokens_accuracy(sample_context):
    """Test that token estimation is reasonably accurate"""
    estimated = estimate_prompt_tokens(sample_context)

    # Expected: ~2000-2500 tokens for the test fixture
    # (In production with real CV/JD, would be ~3,485 tokens)
    # Allow reasonable margin
    assert 1500 < estimated < 3000, f"Expected ~2000 tokens for test fixture, got {estimated}"


def test_estimate_prompt_tokens_breakdown():
    """Test token estimation with known sizes"""
    # Create context with known character counts
    # Rule: ~4 chars = 1 token
    context = InterviewContext(
        interview_id="507f1f77bcf86cd799439011",
        candidate_id="507f1f77bcf86cd799439012",
        job_id="507f1f77bcf86cd799439013",
        phase="INTRO",
        turn_count=1,
        status="in_progress",
        started_at=datetime.now(UTC),
        candidate_cv="x" * 6800,  # 6,800 chars = ~1,700 tokens
        job_description="y" * 3600,  # 3,600 chars = ~900 tokens
        company_info="z" * 1400,  # 1,400 chars = ~350 tokens
        conversation_summary="s" * 700,  # 700 chars = ~175 tokens
        recent_messages=[
            {"speaker": "candidate", "text": "m" * 300}  # 300 chars = ~75 tokens
        ],
        latest_message="l" * 320  # 320 chars = ~80 tokens
    )

    estimated = estimate_prompt_tokens(context)

    # Expected: 1,700 + 900 + 350 + 175 + 75 + 80 + 100 (persona) + 100 (instructions) = ~3,480
    # Allow 15% margin
    assert 2900 < estimated < 4000


def test_build_prompt_no_recent_messages():
    """Test prompt building with no conversation history"""
    context = InterviewContext(
        interview_id="507f1f77bcf86cd799439011",
        candidate_id="507f1f77bcf86cd799439012",
        job_id="507f1f77bcf86cd799439013",
        phase="INTRO",
        turn_count=0,
        status="in_progress",
        started_at=datetime.now(UTC),
        candidate_cv="Test CV",
        job_description="Test JD",
        company_info="Test Company",
        conversation_summary="",
        recent_messages=[],  # No messages yet
        latest_message="Hello, I'm excited to interview!"
    )

    prompt = build_prompt(context)

    # Should indicate no previous conversation
    assert "(No previous conversation)" in prompt or "No summary yet" in prompt

    # Should still include latest message
    assert context.latest_message in prompt
