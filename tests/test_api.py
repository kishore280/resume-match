import json

import pytest
from fakes import MODELS, QUOTE, FakeExtract, judgment, read
from fastapi.testclient import TestClient
from matcher.api import app, llm_config

EXTRACT = FakeExtract(judgment(["demonstrated", "demonstrated", "demonstrated"], [QUOTE], rating=4))


@pytest.fixture
def client():
    app.dependency_overrides[llm_config] = lambda: (EXTRACT, MODELS)
    yield TestClient(app)
    app.dependency_overrides.clear()


def events(response) -> list[dict]:
    return [json.loads(line.removeprefix("data: ")) for line in response.text.splitlines() if line.startswith("data: ")]


def test_score_streams_stages_then_the_report(client):
    r = client.post("/api/score", data={"jd": read("jd_ai_engineer.txt"), "resume_text": read("resume_strong_a.txt")})
    got = events(r)
    assert [e["type"] for e in got[:-1]] == ["step"] * (len(got) - 1)
    done = [e["step"]["name"] for e in got if e["type"] == "step" and e["step"]["state"] == "done"]
    assert done[0] == "read" and done[-1] == "score" and set(done) >= {"redact", "parse_jd", "parse_resume", "judge", "verify"}
    assert got[-1]["type"] == "report"
    assert got[-1]["report"]["decision"]["label"] == "shortlist"
    assert got[-1]["markdown"].startswith("# Resume match")


def test_uploaded_file_is_read(client):
    r = client.post(
        "/api/score",
        data={"jd": read("jd_ai_engineer.txt")},
        files={"resume_file": ("cv.txt", read("resume_strong_a.txt").encode(), "text/plain")},
    )
    assert events(r)[-1]["type"] == "report"


def test_unreadable_resume_is_reported_as_an_error_event(client):
    r = client.post("/api/score", data={"jd": read("jd_ai_engineer.txt"), "resume_text": "too short"})
    got = events(r)
    assert got[-1]["type"] == "error" and "Paste the resume text" in got[-1]["message"]
    assert got[-2]["step"]["name"] == "read" and got[-2]["step"]["state"] == "failed"


def test_empty_jd_is_reported_as_an_error_event(client):
    r = client.post("/api/score", data={"jd": "  ", "resume_text": read("resume_strong_a.txt")})
    assert events(r) == [{"type": "error", "message": "Add a job description first."}]


def test_health_reports_models(client):
    assert client.get("/api/health").json() == {"fast": "m-fast", "strong": "m-strong"}


def test_missing_configuration_is_a_503_with_the_reason():
    r = TestClient(app).get("/api/health")
    assert r.status_code == 503 and "LLM_MODEL" in r.json()["detail"]


def test_samples_are_served(client):
    got = client.get("/api/samples").json()
    assert {s["kind"] for s in got} == {"jd", "resume"} and len(got) == 5


def test_openapi_exposes_the_event_and_report_types(client):
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    assert {"Report", "StepEvent", "ReportEvent", "ErrorEvent", "Step"} <= schemas.keys()


def test_cors_allows_only_the_configured_origin(monkeypatch):
    import importlib

    import matcher.api as api

    monkeypatch.setenv("ALLOWED_ORIGINS", "https://demo.netlify.app")
    importlib.reload(api)
    try:
        client = TestClient(api.app)
        ok = client.options("/api/score", headers={"Origin": "https://demo.netlify.app", "Access-Control-Request-Method": "POST"})
        bad = client.options("/api/score", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
        assert ok.headers.get("access-control-allow-origin") == "https://demo.netlify.app"
        assert "access-control-allow-origin" not in bad.headers
    finally:
        monkeypatch.delenv("ALLOWED_ORIGINS")
        importlib.reload(api)
