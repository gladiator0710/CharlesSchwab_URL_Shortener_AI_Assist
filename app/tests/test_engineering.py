import json
from unittest.mock import MagicMock, patch

import pytest

from app.ai_client import AIConfigurationError, GeminiAIClient, get_ai_client
from app.main import app

VALID_ANALYSIS = {
    "normalized_requirement": "Build a URL shortener with analytics and rate limiting.",
    "assumptions": ["The existing API contract remains stable."],
    "tasks": [{"title": "Inspect routes", "description": "Confirm existing API behavior."}],
    "task_dependencies": ["Inspect routes before updating tests."],
    "acceptance_criteria": ["Existing shortener endpoints still pass their tests."],
    "risks_tradeoffs": ["In-memory rate limits are process-local."],
    "validation_suggestions": ["Run the full pytest suite."],
}
class FakeAIClient:
    def __init__(self, result): self.result, self.requirements = result, []
    def analyze_requirement(self, requirement): self.requirements.append(requirement); return self.result

def test_engineering_analysis_records_traceability(client):
    fake = FakeAIClient(VALID_ANALYSIS); app.dependency_overrides[get_ai_client] = lambda: fake
    try:
        response = client.post("/engineering/analyze", json={"requirement": "Build a URL shortener with analytics and rate limiting"})
        assert response.status_code == 201; data = response.json(); assert data["status"] == "GENERATED"
        assert fake.requirements == ["Build a URL shortener with analytics and rate limiting"]
        trace = client.get(f"/engineering/runs/{data['run_id']}")
        assert trace.status_code == 200; assert trace.json()["original_requirement"] == fake.requirements[0]
        assert trace.json()["generated_result"]["acceptance_criteria"]
    finally: app.dependency_overrides.pop(get_ai_client, None)

def test_invalid_ai_output_is_rejected(client):
    app.dependency_overrides[get_ai_client] = lambda: FakeAIClient({"normalized_requirement": "too incomplete"})
    try:
        response = client.post("/engineering/analyze", json={"requirement": "Build a URL shortener with analytics and rate limiting"})
        assert response.status_code == 422; assert "quality gate" in response.json()["detail"]
    finally: app.dependency_overrides.pop(get_ai_client, None)

def test_engineer_can_mark_generated_analysis_as_reviewed(client):
    app.dependency_overrides[get_ai_client] = lambda: FakeAIClient(VALID_ANALYSIS)
    try:
        created = client.post("/engineering/analyze", json={"requirement": "Build a URL shortener with analytics and rate limiting"}).json()
        reviewed = client.post(f"/engineering/runs/{created['run_id']}/review", json={"status": "REVIEWED"})
        assert reviewed.status_code == 200; assert reviewed.json()["status"] == "REVIEWED"
    finally: app.dependency_overrides.pop(get_ai_client, None)

def test_gemini_client_parses_mocked_structured_response():
    response = MagicMock()
    response.read.return_value = json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(VALID_ANALYSIS)}]}}]}).encode()
    context_manager = MagicMock()
    context_manager.__enter__.return_value = response
    with patch("app.ai_client.urllib.request.urlopen", return_value=context_manager):
        result = GeminiAIClient(api_key="test-key", model="gemini-test").analyze_requirement("Analyze this requirement")
    assert result == VALID_ANALYSIS

def test_gemini_client_requires_api_key():
    with pytest.raises(AIConfigurationError, match="GEMINI_API_KEY"):
        GeminiAIClient(api_key="").analyze_requirement("Analyze this requirement")
