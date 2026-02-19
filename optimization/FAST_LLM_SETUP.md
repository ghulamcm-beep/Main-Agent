# Fast LLM Setup (<500ms Response Time)

## Problem
Gemini API = 2-4 seconds (too slow for natural conversation)

## Solution: Local LLM with Ollama

### 1. Install Ollama
```bash
# Download from: https://ollama.ai/download
# Windows: ollama-windows-amd64.exe
```

### 2. Pull Fast Model
```bash
# Llama 3.2 (3B) - Very fast, good quality
ollama pull llama3.2:3b

# Alternative: Phi-3 Mini (3.8B) - Even faster
ollama pull phi3:mini
```

### 3. Update .env
```bash
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
```

### 4. Add Ollama Provider

Create `src/agent/llm_provider.py` addition:

```python
class OllamaProvider(LLMProvider):
    """Local Ollama LLM - FAST (<500ms)"""

    def __init__(self):
        import httpx
        self.client = httpx.AsyncClient()
        self.base_url = Config.OLLAMA_BASE_URL
        self.model = Config.OLLAMA_MODEL
        logger.info(f"Initialized Ollama provider: {self.model}")

    async def generate(self, prompt: str) -> str:
        """Generate response using local Ollama"""
        try:
            response = await self.client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.7,
                        "num_predict": 150
                    }
                },
                timeout=5.0  # 5 second timeout
            )

            result = response.json()
            return result["response"].strip()

        except Exception as e:
            logger.error(f"Ollama generation failed: {e}")
            raise LLMException(f"Ollama error: {e}")
```

### 5. Update Factory
```python
def get_llm_provider() -> LLMProvider:
    provider = Config.LLM_PROVIDER.lower()

    if provider == "ollama":
        return OllamaProvider()
    elif provider == "gemini":
        return GeminiProvider()
    # ... rest
```

### 6. Performance Expectations

**With Ollama (llama3.2:3b):**
- Model load time: <1s (first request only)
- Generation: 200-400ms
- **Total: 300-500ms ✅**

**Hardware requirements:**
- RAM: 8GB minimum (16GB recommended)
- CPU: Modern multi-core (GPU optional but faster)

### 7. Test
```bash
# Start Ollama service
ollama serve

# Terminal 1
uv run python src/main.py

# Terminal 2 - NO DELAYS NEEDED!
uv run python test_quick.py
```

### 8. Comparison

| Provider | Speed | Cost | Quality |
|----------|-------|------|---------|
| **Ollama (local)** | 300-500ms | FREE | Good |
| Gemini API | 2-4s | $$ | Excellent |
| OpenAI API | 1-3s | $$$ | Excellent |

**For human-like conversation: USE OLLAMA**