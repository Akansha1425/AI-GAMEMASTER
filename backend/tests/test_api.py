"""HTTP API contract tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.ai.llm_client import LLMUnavailable
from app.main import create_app


@pytest.fixture
def client(settings, service) -> TestClient:
    with TestClient(create_app(settings=settings, service=service)) as test_client:
        yield test_client


def test_health_exact_contract(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_world_metadata_is_loaded_from_config(client):
    response = client.get("/api/world")
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "THE LOST BEACON"
    assert body["rooms"]["lantern_room"]["name"] == "Lantern Room"
    assert len(body["items"]) == 12


def test_session_lookup_for_missing_session_is_not_an_error(client):
    response = client.get("/api/session", params={"session_id": "brand-new"})
    assert response.status_code == 200
    assert response.json() == {"exists": False, "state": None}


def test_session_lookup_returns_current_state(client):
    client.post("/api/new", json={"session_id": "lookup1"})
    response = client.get("/api/session", params={"session_id": "lookup1"})
    assert response.status_code == 200
    assert response.json()["exists"] is True
    assert response.json()["state"]["room"] == "cellar"


def test_new_game_contract(client):
    response = client.post("/api/new", json={"session_id": "api1"})
    assert response.status_code == 200
    state = response.json()["state"]
    assert set(state) == {"room", "inventory", "health", "coins", "flags", "status"}
    assert state == {
        "room": "cellar", "inventory": [], "health": 10,
        "coins": 5, "flags": {}, "status": "playing",
    }


def test_turn_contract(client):
    client.post("/api/new", json={"session_id": "api2"})
    response = client.post("/api/turn", json={"session_id": "api2", "input": "take the oil lamp and go up"})
    assert response.status_code == 200
    body = response.json()
    assert set(["narration", "actions", "needs_clarification", "state"]).issubset(body)
    assert body["actions"][0]["valid"] is True
    assert body["state"]["room"] == "kitchen"
    assert body["state"]["inventory"] == ["oil_lamp"]
    assert body["debug"]["mode"] == "mock"


def test_invalid_action_returns_200_with_reason(client):
    client.post("/api/new", json={"session_id": "api3"})
    response = client.post("/api/turn", json={"session_id": "api3", "input": "go north"})
    assert response.status_code == 200
    body = response.json()
    assert body["actions"][0]["valid"] is False
    assert body["actions"][0]["reason"]


def test_malformed_json_returns_400(client):
    response = client.post("/api/turn", content="{not json", headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert "Traceback" not in response.text


def test_missing_fields_return_400(client):
    response = client.post("/api/turn", json={"session_id": "api4"})
    assert response.status_code == 400


def test_invalid_session_id_returns_400(client):
    response = client.post("/api/new", json={"session_id": "bad id!"})
    assert response.status_code == 400


def test_unknown_session_returns_404(client):
    response = client.post("/api/turn", json={"session_id": "missing", "input": "look"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Unknown session"


def test_model_unavailable_returns_503_without_state_change(client, service, repository):
    client.post("/api/new", json={"session_id": "api5"})
    before = repository.require("api5")

    async def unavailable(*args, **kwargs):
        raise LLMUnavailable("test model offline")

    service.parser.parse = unavailable
    response = client.post("/api/turn", json={"session_id": "api5", "input": "look"})
    assert response.status_code == 503
    assert repository.require("api5").model_dump() == before.model_dump()


def test_ended_game_returns_unchanged_state(client, service, repository):
    client.post("/api/new", json={"session_id": "api6"})
    state = repository.require("api6")
    state.status = "won"
    repository.save(state)
    response = client.post("/api/turn", json={"session_id": "api6", "input": "take the oil lamp"})
    assert response.status_code == 200
    assert response.json()["actions"] == []
    assert "already ended" in response.json()["narration"].lower()


def test_save_and_load_endpoints(client):
    client.post("/api/new", json={"session_id": "api7"})
    client.post("/api/turn", json={"session_id": "api7", "input": "take the oil lamp"})
    saved = client.post("/api/save", json={"session_id": "api7", "slot": "manual"}).json()
    assert saved["ok"] is True
    client.post("/api/turn", json={"session_id": "api7", "input": "drop the oil lamp"})
    loaded = client.post("/api/load", json={"session_id": "api7", "slot": "manual"})
    assert loaded.status_code == 200
    assert loaded.json()["state"]["inventory"] == ["oil_lamp"]


def test_load_unknown_slot_returns_404(client):
    client.post("/api/new", json={"session_id": "api8"})
    response = client.post("/api/load", json={"session_id": "api8", "slot": "nope"})
    assert response.status_code == 404


def test_root_serves_ui_or_fallback(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "THE LOST BEACON" in response.text
