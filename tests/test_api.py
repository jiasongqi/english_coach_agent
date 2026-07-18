"""API integration tests — health, scenes, auth, and user isolation."""

import os
import sys

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Ensure test env before importing app
os.environ.setdefault("SKIP_API_KEY_CHECK", "true")
os.environ.setdefault("JWT_SECRET", "test-secret-key")
os.environ.setdefault("AUTH_REQUIRED", "false")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

from api.server import app  # noqa: E402


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def auth_headers(client):
    resp = client.post("/api/auth/token", json={"userId": "test_user"})
    assert resp.status_code == 200
    token = resp.json()["accessToken"]
    return {"Authorization": f"Bearer {token}"}


class TestHealth:
    def test_liveness(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "version" in data

    def test_readiness(self, client):
        resp = client.get("/api/health/ready")
        assert resp.status_code == 200
        data = resp.json()
        assert "checks" in data


class TestAuth:
    def test_issue_token(self, client):
        resp = client.post("/api/auth/token", json={"userId": "alice"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["tokenType"] == "bearer"
        assert body["userId"] == "alice"
        assert "accessToken" in body

    def test_invalid_user_id(self, client):
        resp = client.post("/api/auth/token", json={"userId": "../evil"})
        assert resp.status_code == 400


class TestScenes:
    def test_list_scenes(self, client):
        resp = client.get("/api/scenes")
        assert resp.status_code == 200
        scenes = resp.json()
        assert isinstance(scenes, list)
        assert len(scenes) > 0

    def test_get_scene_detail(self, client):
        resp = client.get("/api/scenes/restaurant_l1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["sceneId"] == "restaurant_l1"

    def test_invalid_scene_id_rejected(self, client):
        resp = client.get("/api/scenes/../../../etc/passwd")
        assert resp.status_code in (400, 404, 422)

    def test_path_traversal_blocked(self, client):
        resp = client.get("/api/scenes/..%2F..%2Fetc%2Fpasswd")
        assert resp.status_code in (400, 404, 422)


class TestUserIsolation:
    def test_authenticated_xp_endpoint(self, client, auth_headers):
        resp = client.get("/api/xp", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "totalXp" in data
        assert "level" in data

    def test_progress_endpoint(self, client, auth_headers):
        resp = client.get("/api/progress", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "overallMastery" in data


class TestMetrics:
    def test_prometheus_endpoint(self, client):
        resp = client.get("/metrics")
        assert resp.status_code == 200
        assert "http_requests_total" in resp.text
