import json

import httpx
import pymupdf
import pytest

from app.llm import LLMClient
from .test_ai import docx_bytes


def test_second_pdf_keeps_only_its_own_supported_evidence(client, application):
    settings = application.state.settings
    settings.openrouter_api_key = "test-only"
    settings.openrouter_model = "test/model"
    calls = []

    def respond(request):
        source = json.loads(json.loads(request.content)["messages"][1]["content"])["resume"]
        calls.append(source)
        skills = [{"skill_id": "java-types", "level": 1, "evidence": "Java"}]
        if "JavaScript" in source:
            skills.extend(
                [
                    {"skill_id": "net-tcp", "level": 2, "evidence": "TCP project"},
                    {"skill_id": "sql-joins", "level": 1, "evidence": "SQL joins"},
                    {"skill_id": "sql-joins", "level": 3, "evidence": "Cut latency by 95%"},
                    {"skill_id": "sql-joins", "level": 2, "evidence": "Built reports with SQL joins"},
                    {"skill_id": "net-http", "level": 1, "evidence": "REST APIs"},
                    {"skill_id": "unknown-topic", "level": 1, "evidence": "JavaScript"},
                ]
            )
        body = {"summary": "Project review.", "skills": skills, "suggestions": ["Describe the results."]}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(body)}}]})

    application.state.llm = LLMClient(settings, transport=httpx.MockTransport(respond))
    results = []
    for lines in (
        ["Java and a TCP project for a student placement portfolio."],
        ["JavaScript and REST APIs.", "Built reports with", "SQL joins for the weekly dashboard."],
    ):
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((50, 80), "\n".join(lines))
            upload = client.post("/api/v1/resumes", files={"file": ("student.pdf", pdf.tobytes())})
        assert upload.status_code == 201
        endpoint = f"/api/v1/resumes/{upload.json()['id']}/analyze"
        response = client.post(endpoint)
        assert response.status_code == 200, response.text
        results.append(response.json())
        assert client.post(endpoint).json() == response.json()

    first, second = (result["review"] for result in results)
    assert first["skills"][0]["skill_id"] == "java-types"
    assert first["omitted_skill_matches"] == 0
    assert len(calls) == 2
    assert second["omitted_skill_matches"] == 4
    assert [(s["skill_id"], s["level"], s["evidence"]) for s in second["skills"]] == [
        ("sql-joins", 2, "Built reports with\nSQL joins"),
        ("net-http", 1, "REST APIs"),
    ]
    saved = {row["id"]: row["review"] for row in client.get("/api/v1/resumes").json()}
    assert saved == {row["id"]: row["review"] for row in results}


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
