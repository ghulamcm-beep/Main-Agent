"""List available Gemini models"""
import os
from google import genai

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", "AIzaSyCkNPQTHnj4r1SbO4x_ZrIeQrq7s9MrIdU"))

print("Available Gemini models:")
for model in client.models.list():
    print(f"  - {model.name}")
