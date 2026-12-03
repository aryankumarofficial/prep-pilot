"""Offline OpenRouter responses for the synthetic documents in integration tests."""

import json

import httpx

from app.llm import LLMClient


def install_provider(app):
    settings = app.state.settings
    settings.openrouter_api_key = "test-only"
    settings.openrouter_model = "test/model"
    requests = []

    def respond(request):
        payload = json.loads(request.content)
        name = (
            payload["response_format"]["json_schema"]["name"]
            if "response_format" in payload
            else "ResumeReview"
        )
        data = json.loads(payload["messages"][1]["content"])
        requests.append((name, data))
        resume = data.get("resume", "")
        if name == "ResumeReview":
            lines = [
                "The resume describes a student project.",
                "Edit: Describe your contribution to the project.",
            ]
            for ref, option in data["evidence_options"].items():
                level = 3 if "300 users" in option["evidence"] else 1
                lines.append(f"Rate: {ref} {level}")
            return httpx.Response(200, json={"choices": [{"message": {"content": "\n".join(lines)}}]})
        elif name == "SkillExtraction":
            terms = [("java-types", "Java"), ("sql-joins", "SQL joins"), ("net-http", "HTTP")]
            result = {
                field: [{"skill_id": key, "evidence": term} for key, term in terms if term in source]
                for field, source in [("required_skills", data["job_description"]), ("resume_skills", resume)]
            }
        else:
            return httpx.Response(503)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(result)}}]})

    app.state.llm = LLMClient(settings, transport=httpx.MockTransport(respond))
    return requests
