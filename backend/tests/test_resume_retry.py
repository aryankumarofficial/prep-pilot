import json

import httpx
import pytest

from app.llm import LLMClient
from .test_ai import docx_bytes


@pytest.mark.parametrize("failure", ["truncated", "invalid_summary"])
def test_second_resume_recovers_after_format_fallback(client, application, failure):
    settings = application.state.settings
    settings.openrouter_model = "test/chat-only"
    settings.openrouter_api_key = "test-only"
    calls = []

    def handler(request):
        payload = json.loads(request.content)
        calls.append(payload)
        if "response_format" in payload:
            return httpx.Response(404)
        source = json.loads(payload["messages"][1]["content"])["resume"]
        summary = "First project" if "First project" in source else "Second project"
        review = {"summary": summary, "skills": [], "suggestions": []}
        reason = "stop"
        if summary == "Second project" and len(calls) == 4:
            if failure == "truncated":
                reason = "length"
            else:
                review["summary"] = "x" * 901
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": reason,
                        "message": {"content": json.dumps(review) if reason == "stop" else '{"summary":'},
                    }
                ]
            },
        )

    application.state.llm = LLMClient(settings, transport=httpx.MockTransport(handler))
    for title in ("First project", "Second project"):
        data = docx_bytes(f"{title}: implemented a Java service with tests for SQL queries.")
        resume = client.post("/api/v1/resumes", files={"file": ("student.docx", data)}).json()
        result = client.post(f"/api/v1/resumes/{resume['id']}/analyze")
        assert result.status_code == 200 and result.json()["review"]["summary"] == title
    assert len(calls) == 5
    assert calls[-1]["max_tokens"] > calls[-2]["max_tokens"]
    assert calls[-1]["provider"] == calls[-2]["provider"]
    hint = "output limit" if failure == "truncated" else "'summary'"
    assert hint in calls[-1]["messages"][0]["content"]
    assert {r["review"]["summary"] for r in client.get("/api/v1/resumes").json()} == {
        "First project",
        "Second project",
    }
