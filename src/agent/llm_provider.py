"""
LLM provider abstraction layer for multi-model support.
Supports Gemini, OpenAI, and Anthropic with easy switching.
"""
from abc import ABC, abstractmethod
import google.generativeai as genai
from src.config import Config, logger
from src.exceptions import LLMException, LLMTimeoutError, LLMServiceUnavailableError


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""

    @abstractmethod
    async def generate(self, prompt: str) -> str:
        """Generate response from LLM"""
        pass

    @abstractmethod
    def estimate_tokens(self, text: str) -> int:
        """Estimate token count for text"""
        pass


class GeminiProvider(LLMProvider):
    """Gemini Flash 2.5 implementation"""

    def __init__(self):
        genai.configure(api_key=Config.GEMINI_API_KEY)
        self.model = genai.GenerativeModel(Config.GEMINI_MODEL)
        logger.info(f"Initialized Gemini provider: {Config.GEMINI_MODEL}")

    async def generate(self, prompt: str) -> str:
        """Generate response from Gemini"""
        try:
            response = await self.model.generate_content_async(
                prompt,
                generation_config=genai.GenerationConfig(
                    temperature=0.7,
                    max_output_tokens=150,
                    top_p=0.95,
                )
            )

            if not response.text:
                raise LLMServiceUnavailableError("Gemini returned empty response")

            return response.text.strip()

        except Exception as e:
            logger.error(f"Gemini generation error: {e}")
            if "timeout" in str(e).lower():
                raise LLMTimeoutError(f"Gemini request timed out: {e}")
            raise LLMException(f"Gemini error: {e}")

    def estimate_tokens(self, text: str) -> int:
        """Estimate token count (rough approximation)"""
        # Gemini uses similar tokenization to GPT models
        # Rough estimate: 1 token ≈ 4 characters
        return len(text) // 4


class OpenAIProvider(LLMProvider):
    """OpenAI GPT implementation (for future use)"""

    def __init__(self):
        try:
            from openai import AsyncOpenAI
            self.client = AsyncOpenAI(api_key=Config.OPENAI_API_KEY)
            self.model = Config.OPENAI_MODEL
            logger.info(f"Initialized OpenAI provider: {self.model}")
        except ImportError:
            raise ImportError("openai package not installed. Run: uv add openai")

    async def generate(self, prompt: str) -> str:
        """Generate response from OpenAI"""
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=150,
                temperature=0.7,
            )
            return response.choices[0].message.content.strip()

        except Exception as e:
            logger.error(f"OpenAI generation error: {e}")
            if "timeout" in str(e).lower():
                raise LLMTimeoutError(f"OpenAI request timed out: {e}")
            raise LLMException(f"OpenAI error: {e}")

    def estimate_tokens(self, text: str) -> int:
        """Estimate token count"""
        return len(text) // 4


class AnthropicProvider(LLMProvider):
    """Anthropic Claude implementation (for future use)"""

    def __init__(self):
        try:
            from anthropic import AsyncAnthropic
            self.client = AsyncAnthropic(api_key=Config.ANTHROPIC_API_KEY)
            self.model = Config.ANTHROPIC_MODEL
            logger.info(f"Initialized Anthropic provider: {self.model}")
        except ImportError:
            raise ImportError("anthropic package not installed. Run: uv add anthropic")

    async def generate(self, prompt: str) -> str:
        """Generate response from Anthropic"""
        try:
            response = await self.client.messages.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=150,
                temperature=0.7,
            )
            return response.content[0].text.strip()

        except Exception as e:
            logger.error(f"Anthropic generation error: {e}")
            if "timeout" in str(e).lower():
                raise LLMTimeoutError(f"Anthropic request timed out: {e}")
            raise LLMException(f"Anthropic error: {e}")

    def estimate_tokens(self, text: str) -> int:
        """Estimate token count"""
        return len(text) // 4


def get_llm_provider(provider: str | None = None) -> LLMProvider:
    """
    Factory function to get LLM provider based on configuration.

    Args:
        provider: LLM provider name ("gemini", "openai", "anthropic")
                 If None, uses Config.LLM_PROVIDER

    Returns:
        LLMProvider instance

    Raises:
        ValueError: If provider is unknown
    """
    provider = provider or Config.LLM_PROVIDER

    if provider == "gemini":
        return GeminiProvider()
    elif provider == "openai":
        return OpenAIProvider()
    elif provider == "anthropic":
        return AnthropicProvider()
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")