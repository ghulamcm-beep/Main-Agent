"""
Multi-model LLM provider abstraction.

Supports: Gemini Flash 2.5, OpenAI GPT-4, Anthropic Claude
"""
from abc import ABC, abstractmethod
from google import genai
from src.config import Config, logger
from src.exceptions import LLMException
from src.agent.retry import retry_with_backoff, llm_circuit_breaker


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""

    @abstractmethod
    async def generate(self, prompt: str) -> str:
        """Generate response from LLM"""
        pass


class GeminiProvider(LLMProvider):
    """Gemini Flash 2.5 implementation (new google-genai SDK)"""

    def __init__(self):
        self.client = genai.Client(api_key=Config.GEMINI_API_KEY)
        self.model = Config.GEMINI_MODEL
        logger.info(f"Initialized Gemini provider: {self.model}")

    @retry_with_backoff(max_retries=3, base_delay=1.0)
    async def generate(self, prompt: str) -> str:
        """Generate response using Gemini (with retry and circuit breaker)"""
        async def _generate():
            try:
                response = await self.client.aio.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config={
                        "temperature": 0.7,
                        "max_output_tokens": 150,
                        "top_p": 0.9
                    }
                )

                if not response.text:
                    raise LLMException("Gemini returned empty response")

                return response.text.strip()

            except Exception as e:
                logger.error(f"Gemini generation failed: {e}")
                raise LLMException(f"Gemini error: {e}")

        # Call through circuit breaker
        return await llm_circuit_breaker.call(_generate)


class OpenAIProvider(LLMProvider):
    """OpenAI GPT-4 implementation (for future)"""

    def __init__(self):
        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(api_key=Config.OPENAI_API_KEY)
        self.model = Config.OPENAI_MODEL
        logger.info(f"Initialized OpenAI provider: {self.model}")

    async def generate(self, prompt: str) -> str:
        """Generate response using OpenAI GPT-4"""
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=150,
                temperature=0.7
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            logger.error(f"OpenAI generation failed: {e}")
            raise LLMException(f"OpenAI error: {e}")


class AnthropicProvider(LLMProvider):
    """Anthropic Claude implementation (for future)"""

    def __init__(self):
        from anthropic import AsyncAnthropic

        self.client = AsyncAnthropic(api_key=Config.ANTHROPIC_API_KEY)
        self.model = Config.ANTHROPIC_MODEL
        logger.info(f"Initialized Anthropic provider: {self.model}")

    async def generate(self, prompt: str) -> str:
        """Generate response using Anthropic Claude"""
        try:
            response = await self.client.messages.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=150,
                temperature=0.7
            )

            return response.content[0].text.strip()

        except Exception as e:
            logger.error(f"Anthropic generation failed: {e}")
            raise LLMException(f"Anthropic error: {e}")


def get_llm_provider() -> LLMProvider:
    """Factory function to get configured LLM provider"""

    provider = Config.LLM_PROVIDER.lower()

    if provider == "gemini":
        return GeminiProvider()
    elif provider == "openai":
        return OpenAIProvider()
    elif provider == "anthropic":
        return AnthropicProvider()
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")
