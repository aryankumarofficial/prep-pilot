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
        payload = json.loads(request.content)
        assert "response_format" not in payload
        data = json.loads(payload["messages"][1]["content"])
        calls.append(data["resume"])
        refs = {item["skill_id"]: ref for ref, item in data["evidence_options"].items()}
        lines = [
            "## Summary",
            "Project review.",
            "## Suggested edits",
            "- Describe the results.",
            "## Ratings",
        ]
        if "JavaScript" in data["resume"]:
            assert "java-types" not in refs and "net-tcp" not in refs
            lines.extend(
                [
                    f"Rate: {refs['sql-joins']} 1",
                    "Rate: E999 3",
                    f"Rate: {refs['sql-joins']} 2",
                    f"Rate: {refs['net-http']} 1",
                    "Rate: E1 98",
                ]
            )
        else:
            lines.append(f"Rate: {refs['java-types']} 1")
        return httpx.Response(200, json={"choices": [{"message": {"content": "\n".join(lines)}}]})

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
    assert second["summary"] == "Project review." and second["suggestions"] == ["Describe the results."]
    assert first["skills"][0]["skill_id"] == "java-types"
    assert first["omitted_skill_matches"] == 0
    assert len(calls) == 2
    assert second["omitted_skill_matches"] == 2
    assert [(s["skill_id"], s["level"], s["evidence"]) for s in second["skills"]] == [
        ("sql-joins", 2, "Built reports with\nSQL joins for the weekly dashboard"),
        ("net-http", 1, "JavaScript and REST APIs"),
    ]
    saved = {row["id"]: row["review"] for row in client.get("/api/v1/resumes").json()}
    assert saved == {row["id"]: row["review"] for row in results}


@pytest.mark.parametrize("first_finish,expected_calls", [("length", 2), ("stop", 1)])
def test_plain_chat_answer_works_without_schema_or_ratings(client, application, first_finish, expected_calls):
    settings = application.state.settings
    settings.openrouter_model = "nvidia/nemotron-3-ultra-550b-a55b:free"
    settings.openrouter_api_key = "test-only"
    calls = []
    feedback = (
        "Your service description identifies the implementation. Explain how you tested the queries. " * 12
    )

    def handler(request):
        payload = json.loads(request.content)
        calls.append(payload)
        assert "response_format" not in payload and "JSON Schema" not in payload["messages"][0]["content"]
        assert payload["model"] == settings.openrouter_model
        assert payload["provider"] == {"data_collection": "deny", "zdr": True, "require_parameters": True}
        finish = first_finish if len(calls) == 1 else "stop"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": finish,
                        "message": {"content": feedback, "reasoning": "private model thinking"},
                    }
                ]
            },
        )

    application.state.llm = LLMClient(settings, transport=httpx.MockTransport(handler))
    resume = client.post("/api/v1/resumes", files={"file": ("student.docx", docx_bytes())}).json()
    result = client.post(f"/api/v1/resumes/{resume['id']}/analyze")
    assert result.status_code == 200, result.text
    assert result.json()["review"] == {
        "summary": feedback.strip(),
        "skills": [],
        "suggestions": [],
        "omitted_skill_matches": 0,
    }
    assert len(calls) == expected_calls
    if first_finish == "length":
        assert calls[-1]["max_tokens"] > calls[0]["max_tokens"]
        assert "plain text" in calls[-1]["messages"][0]["content"]
