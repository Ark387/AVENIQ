from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_ok() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "AVENIQ"
    assert body["database"] == "ok"
    assert body["llm_mode"] in {"mock", "groq", "gemini", "auto"}
