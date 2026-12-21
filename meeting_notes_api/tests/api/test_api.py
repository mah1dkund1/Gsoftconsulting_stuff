import pytest
from fastapi.testclient import TestClient

from app.errors import ProviderError, ProviderTimeout, RateLimited
from app.main import create_app
from tests.conftest import INVALID, VALID, FakeLLM, reply


def client_for(settings, *script):
    settings.backoff_base_seconds = 0
    return TestClient(create_app(settings, llm=FakeLLM(*script)))


def test_health(settings):
    with client_for(settings, reply(VALID)) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_extract_returns_tasks(settings):
    with client_for(settings, reply(VALID)) as client:
        response = client.post("/extract", json={"notes": "ahmar take the login bug by friday"})
    assert response.status_code == 200
    assert response.json() == {"tasks": [{"title": "Fix login bug", "assignee": "Ahmar", "due": "Friday"}]}


def test_invalid_then_valid(settings):
    with client_for(settings, reply(INVALID), reply(VALID)) as client:
        assert client.post("/extract", json={"notes": "n"}).status_code == 200


@pytest.mark.parametrize(
    ("item", "status", "code"),
    [
        (reply("garbage from the model"), 502, "invalid_model_output"),
        (ProviderTimeout(), 504, "provider_timeout"),
        (ProviderError("HTTP 401: secret-detail"), 502, "provider_error"),
        (RateLimited(), 503, "rate_limited"),
    ],
)
def test_failures_give_a_clean_error(settings, item, status, code):
    with client_for(settings, item) as client:
        response = client.post("/extract", json={"notes": "n"})
    assert response.status_code == status
    assert response.json()["error"] == code
    assert "garbage" not in response.text and "secret-detail" not in response.text


@pytest.mark.parametrize("body", [{}, {"notes": ""}, {"notes": "   "}, {"notes": "x" * 20_001}, {"notes": "n", "model": "x"}])
def test_bad_requests_never_reach_the_model(settings, body):
    llm = FakeLLM(reply(VALID))
    with TestClient(create_app(settings, llm=llm)) as client:
        assert client.post("/extract", json=body).status_code == 422
    assert llm.calls == []


def test_built_frontend_is_served_without_hiding_the_api(settings, tmp_path):
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    with TestClient(create_app(settings, llm=FakeLLM(reply(VALID)), frontend_dir=tmp_path)) as client:
        assert "page" in client.get("/").text
        assert client.get("/health").json() == {"status": "ok"}
        assert client.post("/extract", json={"notes": "n"}).status_code == 200


def test_api_works_without_a_built_frontend(settings, tmp_path):
    with TestClient(create_app(settings, llm=FakeLLM(reply(VALID)), frontend_dir=tmp_path)) as client:
        assert client.get("/").status_code == 404
        assert client.get("/health").status_code == 200
