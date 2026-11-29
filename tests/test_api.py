"""HTTP tests for the average calculator."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_and_health():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["name"] == "aura."
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"


def test_scale():
    r = client.get("/v1/scale")
    assert r.status_code == 200
    assert r.json()["pass_mark"] == 10


def test_average_ok():
    r = client.post("/v1/average", json={
        "modules": [
            {"name": "CI/CD", "grade": 16, "credits": 5},
            {"name": "Databases", "grade": 12, "credits": 5},
        ]
    })
    assert r.status_code == 200
    body = r.json()
    assert body["average"] == 14.0
    assert body["passed"] is True
    assert body["mention"] == "bien"


def test_average_validation():
    r = client.post("/v1/average", json={"modules": [{"name": "X", "grade": 21, "credits": 5}]})
    assert r.status_code == 422


def test_metrics():
    client.get("/health")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "aura_up 1" in r.text
    assert "aura_http_requests_total" in r.text
