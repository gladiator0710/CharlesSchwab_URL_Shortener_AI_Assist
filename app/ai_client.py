"""Small, provider-agnostic boundary for AI-assisted engineering analysis."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Protocol

from app.config import settings

ENGINEERING_PROMPT = """You are assisting an engineer, not replacing one.
Analyze the supplied requirement for a software change. Do not autonomously make
production changes. Identify ambiguity instead of inventing requirements. Produce
actionable engineering tasks. The engineer remains responsible for reviewing and
approving your output.

Return JSON only, with exactly these fields: normalized_requirement (string),
assumptions (array of strings), tasks (array of objects with title and description),
task_dependencies (array of strings), acceptance_criteria (array of strings),
risks_tradeoffs (array of strings), and validation_suggestions (array of strings).

Requirement:
"""

class AIClient(Protocol):
    """Application-facing contract. Tests provide a fake implementation."""
    def analyze_requirement(self, requirement: str) -> dict[str, Any]: ...

class AIConfigurationError(RuntimeError): pass
class AIProviderError(RuntimeError): pass

class GeminiAIClient:
    """Small adapter for Gemini's generateContent REST API."""
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_MODEL

    def analyze_requirement(self, requirement: str) -> dict[str, Any]:
        if not self.api_key:
            raise AIConfigurationError("Gemini is not configured. Set GEMINI_API_KEY, or inject a client in tests.")
        payload = {
            "contents": [{"role": "user", "parts": [{"text": ENGINEERING_PROMPT + requirement}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        request = urllib.request.Request(api_url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                body = json.loads(response.read().decode("utf-8"))
            content = body["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(content)
        except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError) as exc:
            raise AIProviderError(f"Gemini returned an unusable response: {exc}") from exc

def get_ai_client() -> AIClient:
    """Dependency boundary; tests override this with a deterministic fake."""
    return GeminiAIClient()
