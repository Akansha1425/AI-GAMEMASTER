"""The LLM boundary can only propose text; it never owns authoritative state."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.ai.llm_client import ChatResult, LLMInvalidResponse
from app.ai.narrator import LLMNarrator
from app.ai.parser import MockParser
from app.core.game_service import GameService
from app.main import create_app
from conftest import run_turn


class NarratorClient:
    def __init__(self, result: ChatResult | None = None, error: Exception | None = None):
        self.result = result
        self.error = error
        self.calls = 0

    async def chat(self, messages, **kwargs):
        del messages, kwargs
        self.calls += 1
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


def _service(settings, world, repository, client):
    llm_settings = settings.model_copy(update={"mock_llm": False})
    narrator = LLMNarrator(client, llm_settings)
    return GameService(world, repository, MockParser(llm_settings), narrator, llm_settings)


def test_empty_llm_narration_falls_back_to_engine_messages_and_records_latency(
    settings, world, repository
):
    client = NarratorClient(ChatResult(text="", latency_s=0.125))
    service = _service(settings, world, repository, client)
    service.new_game("ai_empty")

    response = run_turn(service, "ai_empty", "look")

    assert response.narration == response.debug["engine_results"][0]["message"]
    assert response.debug["model_latency_s"] == 0.125
    assert client.calls == 1


def test_malformed_narrator_response_returns_503_without_state_change(
    settings, world, repository
):
    client = NarratorClient(error=LLMInvalidResponse("Model response did not contain message content"))
    service = _service(settings, world, repository, client)
    service.new_game("ai_malformed")
    before = repository.require("ai_malformed").model_dump()

    with TestClient(create_app(settings=settings.model_copy(update={"mock_llm": False}), service=service)) as api:
        response = api.post("/api/turn", json={"session_id": "ai_malformed", "input": "look"})

    assert response.status_code == 503
    assert "message content" in response.json()["detail"]
    assert repository.require("ai_malformed").model_dump() == before
