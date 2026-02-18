# Exception Handling Specification

**Version:** 1.0  
**Component:** Interview Agent  
**Scope:** MongoDB → Agent → TTS Pipeline

---

## 1. Exception Categories

### 1.1 Database Exceptions (MongoDB)

| Exception | Cause | Recovery Strategy |
|-----------|-------|-------------------|
| `ConnectionLost` | Network failure, DB restart | Retry with exponential backoff (max 3x) |
| `QueryTimeout` | Slow query, high load | Retry once, then fallback |
| `DocumentNotFound` | Missing interview/candidate | Log error, end interview gracefully |
| `WriteFailure` | Disk full, permission issue | Retry 2x, alert if persists |
| `ChangeStreamClosed` | DB restart, timeout | Reconnect stream automatically |

### 1.2 LLM Exceptions

| Exception | Cause | Recovery Strategy |
|-----------|-------|-------------------|
| `RateLimitExceeded` | API quota exceeded | Exponential backoff (wait 60s, 120s, 240s) |
| `RequestTimeout` | Model slow to respond | Retry with longer timeout (max 2x) |
| `InvalidResponseFormat` | Model returns JSON when text expected | Regenerate with stricter prompt |
| `ContentFilterTriggered` | Sensitive content detected | Use fallback response |
| `ModelUnavailable` | Service downtime | Switch to backup model or fallback |
| `TokenLimitExceeded` | Context too long | Truncate conversation history |

### 1.3 TTS Exceptions

| Exception | Cause | Recovery Strategy |
|-----------|-------|-------------------|
| `ServiceUnavailable` | TTS API down | Log error, skip audio (interview continues) |
| `AudioGenerationFailed` | Invalid text, bad format | Retry with sanitized text |
| `QuotaExceeded` | Monthly limit reached | Alert admin, pause interviews |
| `Timeout` | Slow audio generation | Use cached fallback audio |

### 1.4 STT Exceptions

| Exception | Cause | Recovery Strategy |
|-----------|-------|-------------------|
| `SpeechUnrecognizable` | Poor audio quality | Prompt candidate to repeat |
| `AudioTimeout` | No speech for 30s | Send gentle reminder |
| `ServiceDown` | STT API unavailable | Pause interview, notify candidate |

### 1.5 Business Logic Exceptions

| Exception | Cause | Recovery Strategy |
|-----------|-------|-------------------|
| `InterviewAlreadyCompleted` | Duplicate transcript insert | Ignore duplicate, no action |
| `InvalidPhaseTransition` | Agent tries to skip phases | Force correct phase, log warning |
| `CandidateDroppedOut` | No response for 2 min | Mark interview as abandoned |
| `ConcurrentInterviewConflict` | Same candidate, 2 sessions | End older session |

---

## 2. Exception Handling Flow

### 2.1 Main Pipeline Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    EXCEPTION HANDLING FLOW                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  START: MongoDB Change Stream Event                             │
│         ↓                                                       │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  TRY BLOCK: Main Pipeline                                │  │
│  │    1. Build agent input from MongoDB                     │  │
│    │    2. Call LLM with structured prompt                  │  │
│    │    3. Validate LLM output                              │  │
│    │    4. Send to TTS                                      │  │
│    │    5. Save response to MongoDB                         │  │
│  └──────────────────────────────────────────────────────────┘  │
│         ↓                                                       │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  CATCH BLOCK: Exception Handler                          │  │
│  │    ↓                                                     │  │
│  │    Classify Exception Type                               │  │
│  │    ↓                                                     │  │
│  │    ┌──────────────┬──────────────┬──────────────────┐   │  │
│  │    │ Recoverable  │  Non-Recover │  Unknown         │   │  │
│  │    │              │  able        │                  │   │  │
│  │    │ • Retry      │ • Log Error  │ • Log + Alert    │   │  │
│  │    │ • Backoff    │ • Fallback   │ • Fallback       │   │  │
│  │    │ • Fallback   │ • Continue   │ • Continue       │   │  │
│  │    └──────────────┴──────────────┴──────────────────┘   │  │
│  └──────────────────────────────────────────────────────────┘  │
│         ↓                                                       │
│  END: Interview Continues or Graceful Degradation               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 Retry Strategy

```python
RETRY_CONFIG = {
    "max_retries": 3,
    "base_delay": 1.0,      # seconds
    "max_delay": 30.0,      # seconds
    "exponential_base": 2,  # 1s → 2s → 4s → 8s
}

def retry_with_backoff(func, max_retries=3):
    for attempt in range(max_retries):
        try:
            return func()
        except RecoverableException as e:
            if attempt == max_retries - 1:
                raise  # Last attempt failed
            delay = base_delay * (exponential_base ** attempt)
            sleep(delay)
```

---

## 3. Fallback Responses

### 3.1 Standard Fallback Messages

| Scenario | Fallback Response |
|----------|-------------------|
| LLM failure | "I'm sorry, could you please clarify that?" |
| TTS failure | (Silent - interview continues visually) |
| STT failure | "I didn't catch that. Could you repeat?" |
| Network failure | "Experiencing technical issues. Please wait..." |
| Unknown error | "Let's continue. Tell me more about your experience." |

### 3.2 Fallback Priority Order

```
Priority 1: Context-aware fallback (uses conversation history)
Priority 2: Generic professional fallback
Priority 3: Simple acknowledgment ("I see. Please continue.")
Priority 4: Silent continue (log only)
```

---

## 4. Implementation Code

### 4.1 Exception Classes

```python
class InterviewAgentException(Exception):
    """Base exception for interview agent"""
    pass

class DatabaseException(InterviewAgentException):
    """MongoDB related exceptions"""
    pass

class LLMException(InterviewAgentException):
    """LLM API related exceptions"""
    pass

class TTSException(InterviewAgentException):
    """Text-to-Speech related exceptions"""
    pass

class STTException(InterviewAgentException):
    """Speech-to-Text related exceptions"""
    pass

class BusinessException(InterviewAgentException):
    """Business logic violations"""
    pass

class RecoverableException(InterviewAgentException):
    """Can be retried"""
    pass

class NonRecoverableException(InterviewAgentException):
    """Cannot be retried, needs fallback"""
    pass
```

### 4.2 Main Agent with Exception Handling

```python
class InterviewAgent:
    
    def __init__(self):
        self.max_retries = 3
        self.fallback_responses = [
            "I'm sorry, could you please clarify that?",
            "Interesting. Can you tell me more?",
            "Let's continue. What's your experience with this?",
        ]
    
    async def process_candidate_message(self, transcript_id: str):
        """Main entry point with full exception handling"""
        
        try:
            # Step 1: Load context from MongoDB
            context = await self._load_interview_context(transcript_id)
            
            # Step 2: Build agent input
            agent_input = await self._build_input(context)
            
            # Step 3: Generate LLM response
            llm_output = await self._generate_llm_response(agent_input)
            
            # Step 4: Validate output
            validated_output = self._validate_output(llm_output)
            
            # Step 5: Send to TTS
            audio_url = await self._send_to_tts(validated_output["response_text"])
            
            # Step 6: Save to MongoDB
            await self._save_response(validated_output, audio_url)
            
            return validated_output
            
        except DatabaseException as e:
            logger.error(f"Database error: {e}")
            await self._handle_database_error(e, transcript_id)
            return self._get_fallback_response()
            
        except LLMException as e:
            logger.error(f"LLM error: {e}")
            await self._handle_llm_error(e)
            return self._get_fallback_response()
            
        except TTSException as e:
            logger.error(f"TTS error: {e}")
            # TTS failure is non-critical, continue interview
            await self._handle_tts_error(e)
            return validated_output  # Return text even without audio
            
        except STTException as e:
            logger.error(f"STT error: {e}")
            return {"response_text": "I didn't catch that. Could you repeat?"}
            
        except BusinessException as e:
            logger.error(f"Business error: {e}")
            await self._handle_business_error(e)
            return self._get_fallback_response()
            
        except Exception as e:
            logger.critical(f"Unknown error: {e}", exc_info=True)
            # Send alert for unknown errors
            await self._send_alert(f"Critical: Unknown error in agent: {e}")
            return self._get_fallback_response()
    
    async def _generate_llm_response(self, agent_input: dict) -> dict:
        """LLM call with retry logic"""
        
        last_error = None
        for attempt in range(self.max_retries):
            try:
                response = await llm_client.generate(
                    prompt=agent_input["prompt"],
                    timeout=30,
                    max_tokens=150
                )
                return response
                
            except LLMRateLimitError as e:
                last_error = e
                wait_time = 60 * (2 ** attempt)  # 60s, 120s, 240s
                logger.warning(f"Rate limit hit, waiting {wait_time}s")
                await asyncio.sleep(wait_time)
                
            except LLMTimeoutError as e:
                last_error = e
                logger.warning(f"LLM timeout (attempt {attempt + 1}/{self.max_retries})")
                continue
                
            except LLMUnavailableError as e:
                last_error = e
                logger.error("LLM service unavailable")
                break  # Don't retry if service is down
        
        # All retries exhausted
        raise LLMException(f"Failed after {self.max_retries} attempts: {last_error}")
    
    def _validate_output(self, output: dict) -> dict:
        """Validate LLM output before sending to TTS"""
        
        if not output:
            raise LLMException("Empty response from LLM")
        
        if "response_text" not in output:
            raise LLMException("Missing response_text in output")
        
        text = output["response_text"]
        
        # Check for system prompt leaks
        if "system prompt" in text.lower() or "instruction" in text.lower():
            raise LLMException("Potential prompt leak detected")
        
        # Check length
        if len(text) < 2 or len(text) > 500:
            raise LLMException(f"Invalid response length: {len(text)}")
        
        # Check for JSON/metadata
        if text.startswith("{") or text.startswith("["):
            raise LLMException("JSON detected in response")
        
        return output
    
    def _get_fallback_response(self) -> dict:
        """Get safe fallback response"""
        import random
        return {
            "response_text": random.choice(self.fallback_responses),
            "phase": "UNCHANGED",
            "should_advance": False,
            "confidence": 0.0,
            "is_fallback": True
        }
```

### 4.3 Error Handler Methods

```python
async def _handle_database_error(self, error: DatabaseException, transcript_id: str):
    """Handle database failures"""
    
    if isinstance(error, ConnectionLost):
        # Attempt reconnection
        await self.mongodb.reconnect()
        
    elif isinstance(error, DocumentNotFound):
        # Mark interview as invalid
        await self._mark_interview_invalid(transcript_id)
        
    elif isinstance(error, WriteFailure):
        # Queue for later retry
        await self._queue_for_retry(transcript_id)
    
    # Alert if critical
    if error.is_critical:
        await self._send_alert(f"Database error: {error}")

async def _handle_llm_error(self, error: LLMException):
    """Handle LLM failures"""
    
    if isinstance(error, LLMRateLimitError):
        # Pause new interviews
        await self._pause_new_interviews()
        
    elif isinstance(error, LLMUnavailableError):
        # Switch to backup model
        await self._switch_to_backup_model()
    
    # Always log LLM errors
    logger.error(f"LLM error details: {error.details}")

async def _handle_tts_error(self, error: TTSException):
    """Handle TTS failures (non-critical)"""
    
    # Log but continue - interview can proceed without audio
    logger.warning(f"TTS failed, continuing with text-only: {error}")
    
    # Optionally send notification
    if error.is_quota_exceeded:
        await self._send_alert("TTS quota exceeded")

async def _handle_business_error(self, error: BusinessException):
    """Handle business logic violations"""
    
    if isinstance(error, InterviewAlreadyCompleted):
        # Silently ignore - already handled
        return
        
    if isinstance(error, InvalidPhaseTransition):
        # Force correct phase
        await self._correct_phase(error.interview_id)
    
    logger.warning(f"Business error: {error}")

async def _send_alert(self, message: str):
    """Send alert to monitoring system"""
    # Implement based on your monitoring setup
    # Examples: Slack webhook, PagerDuty, email
    await monitoring_client.send_alert(
        severity="ERROR",
        message=message,
        timestamp=datetime.utcnow()
    )
```

---

## 5. Error Logging Format

```python
# Structured logging for all exceptions
logger.error({
    "event": "exception",
    "timestamp": "2026-02-18T10:30:00Z",
    "interview_id": "int_12345",
    "candidate_id": "cand_67890",
    "error_type": "LLMRateLimitError",
    "error_message": "Rate limit exceeded",
    "error_details": {...},
    "stack_trace": "...",
    "recovery_action": "exponential_backoff",
    "attempt": 2,
    "max_attempts": 3
})
```

---

## 6. Circuit Breaker Pattern

```python
from circuitbreaker import circuit

class InterviewAgent:
    
    @circuit(failure_threshold=5, recovery_timeout=60)
    async def call_llm_service(self, prompt: str):
        """Circuit breaker prevents cascade failures"""
        return await llm_client.generate(prompt)
    
    @circuit(failure_threshold=3, recovery_timeout=120)
    async def call_tts_service(self, text: str):
        """Separate circuit for TTS"""
        return await tts_client.synthesize(text)
    
    @circuit(failure_threshold=10, recovery_timeout=30)
    async def write_to_mongodb(self, document: dict):
        """Separate circuit for database writes"""
        return await self.db.collection.insert_one(document)
```

**Circuit Breaker States:**

```
┌─────────────────────────────────────────────────────────────┐
│                  CIRCUIT BREAKER STATES                     │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  CLOSED (Normal) → Failures counted                         │
│      ↓ (failure_threshold reached)                          │
│  OPEN (Failing) → All requests fail immediately             │
│      ↓ (recovery_timeout elapsed)                           │
│  HALF-OPEN (Testing) → Allow 1 request                      │
│      ↓ (success)                  ↓ (failure)               │
│  CLOSED                         OPEN                        │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 7. Graceful Degradation Strategy

```
┌─────────────────────────────────────────────────────────────┐
│              DEGRADATION LEVELS                             │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Level 0: Full Operation (100% services available)          │
│           → Normal interview flow                           │
│                                                             │
│  Level 1: Minor Degradation (1 service down)                │
│           → TTS down: Text-only interview                   │
│           → STT down: Pause and wait                        │
│                                                             │
│  Level 2: Major Degradation (2 services down)               │
│           → LLM + TTS down: Use cached responses            │
│           → Alert admin immediately                         │
│                                                             │
│  Level 3: Critical (Database or LLM down)                   │
│           → Pause all new interviews                        │
│           → Complete ongoing interviews with fallbacks      │
│           → Page on-call engineer                           │
│                                                             │
│  Level 4: Complete Failure                                  │
│           → Graceful shutdown                               │
│           → Save all state to disk                          │
│           → Notify all stakeholders                         │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 8. Testing Exception Scenarios

```python
import pytest

class TestExceptionHandling:
    
    @pytest.mark.asyncio
    async def test_llm_timeout_recovery(self):
        """Test agent recovers from LLM timeout"""
        agent = InterviewAgent()
        
        # Mock LLM to timeout twice, then succeed
        agent.llm_client.generate.side_effect = [
            LLMTimeoutError(),
            LLMTimeoutError(),
            {"response_text": "Success!"}
        ]
        
        result = await agent.process_candidate_message("transcript_123")
        
        assert result["response_text"] == "Success!"
        assert agent.llm_client.generate.call_count == 3
    
    @pytest.mark.asyncio
    async def test_llm_failure_fallback(self):
        """Test agent uses fallback after max retries"""
        agent = InterviewAgent()
        
        # Mock LLM to always fail
        agent.llm_client.generate.side_effect = LLMUnavailableError()
        
        result = await agent.process_candidate_message("transcript_123")
        
        assert result["is_fallback"] == True
        assert result["response_text"] in agent.fallback_responses
    
    @pytest.mark.asyncio
    async def test_tts_failure_continues_interview(self):
        """Test TTS failure doesn't stop interview"""
        agent = InterviewAgent()
        
        # Mock TTS to fail
        agent.tts_client.synthesize.side_effect = TTSException()
        
        result = await agent.process_candidate_message("transcript_123")
        
        # Should still return valid response
        assert result["response_text"] is not None
        # But audio_url will be None
        assert result["audio_url"] is None
    
    @pytest.mark.asyncio
    async def test_invalid_output_regeneration(self):
        """Test agent regenerates on invalid output"""
        agent = InterviewAgent()
        
        # Mock LLM to return invalid JSON
        agent.llm_client.generate.return_value = {"wrong_key": "value"}
        
        result = await agent.process_candidate_message("transcript_123")
        
        # Should trigger fallback
        assert result["is_fallback"] == True
```

---

## 9. Exception Decision Matrix

```
┌──────────────────────────────────────────────────────────────┐
│              EXCEPTION DECISION MATRIX                       │
├───────────────┬───────────┬────────────┬─────────────────────┤
│ Exception     │ Retry?    │ Fallback?  │ Alert?              │
├───────────────┼───────────┼────────────┼─────────────────────┤
│ LLM Timeout   │ Yes (2x)  │ If fails   │ No                  │
│ LLM Rate Limit│ Yes (3x)  │ If fails   │ If >5 times/hour    │
│ LLM Down      │ No        │ Yes        │ Yes (Critical)      │
│ TTS Failure   │ No        │ Skip audio │ No                  │
│ STT Failure   │ No        │ Prompt     │ No                  │
│ DB Connection │ Yes (3x)  │ Yes        │ If >3 min           │
│ DB Write Fail │ Yes (2x)  │ Queue      │ If persists         │
│ Invalid Output│ Yes (1x)  │ Yes        │ No                  │
│ Business Error│ No        │ Yes        │ Context-dependent   │
│ Unknown Error │ No        │ Yes        │ Yes (Always)        │
└───────────────┴───────────┴────────────┴─────────────────────┘
```

---

## 10. Summary

### Key Principles:

1. **Never crash** - Always have a fallback
2. **Retry selectively** - Only recoverable errors
3. **Log everything** - Structured error logging
4. **Alert wisely** - Only on critical or persistent errors
5. **Degrade gracefully** - Continue with reduced functionality
6. **Circuit breakers** - Prevent cascade failures
7. **Test thoroughly** - Mock all exception scenarios

### Exception Flow Summary:

```
Exception Occurs
      ↓
Classify Type (Recoverable vs Non-Recoverable)
      ↓
Recoverable? → Retry (max 3x with backoff) → Success? → Continue
      ↓                                            ↓
      No                                    Failed after retries?
      ↓                                            ↓
Non-Recoverable? → Use Fallback Response          ↓
      ↓                                    Use Fallback + Alert
      ↓
Log Error
      ↓
Alert? (based on severity)
      ↓
Continue Interview
```

---

**Next Steps:**
- Implement exception classes
- Add retry logic with exponential backoff
- Create fallback response library
- Set up structured logging
- Configure circuit breakers
- Write unit tests for all exception scenarios
