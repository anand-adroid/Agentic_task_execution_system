"""Integration tests for the FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


class TestAPI:
    def test_health_check(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["tools_registered"] == 4
        assert data["agent_ready"] is True

    def test_list_tools(self, client):
        resp = client.get("/api/tools")
        assert resp.status_code == 200
        tools = resp.json()
        assert len(tools) == 4
        names = {t["name"] for t in tools}
        assert "TextProcessorTool" in names
        assert "CalculatorTool" in names
        assert "WeatherMockTool" in names
        assert "UnitConverterTool" in names

    def test_create_task_success(self, client):
        resp = client.post("/api/tasks", json={"task": "Calculate 2 + 3"})
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert data["final_output"] == 5
        assert "CalculatorTool" in data["tools_used"]
        assert data["id"] is not None

    def test_create_task_with_trace(self, client):
        resp = client.post(
            "/api/tasks", json={"task": "Convert hello to uppercase"}
        )
        data = resp.json()
        assert len(data["steps"]) >= 3
        assert any(s["action"] == "Selected tool" for s in data["steps"])

    def test_get_task_by_id(self, client):
        create_resp = client.post(
            "/api/tasks", json={"task": "weather in Vancouver"}
        )
        task_id = create_resp.json()["id"]
        resp = client.get(f"/api/tasks/{task_id}")
        assert resp.status_code == 200
        assert resp.json()["task"] == "weather in Vancouver"

    def test_get_task_not_found(self, client):
        resp = client.get("/api/tasks/99999")
        assert resp.status_code == 404

    def test_list_tasks_history(self, client):
        client.post("/api/tasks", json={"task": "Calculate 1 + 1"})
        client.post("/api/tasks", json={"task": "Calculate 2 + 2"})
        resp = client.get("/api/tasks")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 2

    def test_empty_task_validation(self, client):
        resp = client.post("/api/tasks", json={"task": ""})
        assert resp.status_code == 422

    def test_missing_task_field(self, client):
        resp = client.post("/api/tasks", json={})
        assert resp.status_code == 422

    def test_delete_task(self, client):
        create_resp = client.post(
            "/api/tasks", json={"task": "Calculate 5 + 5"}
        )
        task_id = create_resp.json()["id"]
        del_resp = client.delete(f"/api/tasks/{task_id}")
        assert del_resp.status_code == 200
        get_resp = client.get(f"/api/tasks/{task_id}")
        assert get_resp.status_code == 404

    def test_delete_nonexistent_task(self, client):
        resp = client.delete("/api/tasks/99999")
        assert resp.status_code == 404

    # Negative / edge cases

    def test_unmatched_task_returns_failure(self, client):
        """Tasks that no tool can handle should return success=False with error."""
        resp = client.post(
            "/api/tasks", json={"task": "translate this to French"}
        )
        assert resp.status_code == 201  # Task is still created and stored
        data = resp.json()
        assert data["success"] is False
        assert data["error"] is not None
        assert "No tool found" in data["error"]

    def test_division_by_zero_returns_failure(self, client):
        resp = client.post("/api/tasks", json={"task": "calculate 10 / 0"})
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is False
        assert "zero" in data["error"].lower()

    def test_very_long_task(self, client):
        resp = client.post("/api/tasks", json={"task": "a" * 2001})
        assert resp.status_code == 422  # Exceeds max_length=2000

    def test_history_pagination(self, client):
        """Limit and offset should work correctly."""
        resp = client.get("/api/tasks?limit=2&offset=0")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) <= 2

    def test_multi_step_task(self, client):
        resp = client.post(
            "/api/tasks",
            json={"task": "calculate 3 + 5 then convert to uppercase"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert len(data["tools_used"]) == 2
        assert any(s["action"] == "Multi-step detected" for s in data["steps"])
