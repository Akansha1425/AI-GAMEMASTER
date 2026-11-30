"""Local Qwen3 integration boundary: prompts, sanitization, retries and failures."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.llm_client import (
    ChatResult,
    LLMClient,
    LLMInvalidResponse,
    LLMUnavailable,
    extract_json,
    strip_thinking,
)
from app.ai.narrator import LLMNarrator, MockNarrator, create_narrator
from app.ai.parser import LLMParser, MockParser, create_parser
from app.ai.prompts import NARRATOR_SYSTEM, PARSER_SYSTEM
from app.config import Settings
from app.core.action_executor import Outcome
from app.core.game_service import GameService
from app.main import create_app
from conftest import run_turn

ROOT = Path(__file__).resolve().parents[2]

LOOK_JSON = json.dumps(
    {
        "actions": [{"type": "look", "args": {}}],
        "needs_clarification": False,
        "clarification_question": None,
    }
)


class FakeClient:
    """Minimal parser client that returns scripted sanitized text."""

    def __init__(self, responses: list[str], error: Exception | None = None) -> None:
        self.responses = list(responses)
        self.error = error
        self.calls = 0

    async def chat(self, messages, **kwargs):
        del messages, kwargs
        self.calls += 1
        if self.error is not None:
            raise self.error
        return ChatResult(text=self.responses.pop(0), latency_s=0.01)


class FakeResponse:
    def __init__(self, body: dict[str, object], status_code: int = 200) -> None:
        self.body = body
        self.status_code = status_code

    def json(self) -> dict[str, object]:
        return self.body


class FakeAsyncClient:
    """Replaces httpx.AsyncClient so no Ollama instance is needed in tests."""

    def __init__(self, response: FakeResponse | None = None, error: Exception | None = None):
        self.response = response
        self.error = error
        self.calls: list[dict[str, object]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def post(self, url, headers, json):
        del headers
        self.calls.append({"url": url, "payload": json})
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return self.response


def _client(response: FakeResponse | None = None, error: Exception | None = None) -> LLMClient:
    return LLMClient(
        base_url="http://localhost:11434/v1",
        model="qwen3:4b",
        api_key="none",
        timeout=25,
        temperature=0.1,
        max_tokens=256,
    )


def test_prompts_include_no_think_and_preserve_security() -> None:
    assert PARSER_SYSTEM.startswith("/no_think")
    assert NARRATOR_SYSTEM.startswith("/no_think")
    assert "untrusted DATA" in PARSER_SYSTEM
    assert "catalogue" in PARSER_SYSTEM.lower()
    assert "Output only a JSON object" in PARSER_SYSTEM
    assert "canonical *_ids" in PARSER_SYSTEM
    assert "never deciding them" in NARRATOR_SYSTEM
    assert "No Markdown" in NARRATOR_SYSTEM
    assert '"narration"' in NARRATOR_SYSTEM


def test_environment_mapping_and_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARSER_MAX_TOKENS", "256")
    monkeypatch.setenv("NARRATOR_MAX_TOKENS", "160")
    monkeypatch.setenv("LLM_TIMEOUT", "25")
    monkeypatch.setenv("LLM_TEMPERATURE", "0.1")
    monkeypatch.setenv("LLM_RETRIES", "1")
    settings = Settings(_env_file=None)
    assert (settings.parser_max_tokens, settings.narrator_max_tokens) == (256, 160)
    assert settings.llm_timeout == 25.0
    assert settings.llm_temperature == 0.1
    assert settings.llm_retries == 1
    assert not settings.mock_llm

    defaults = Settings(_env_file=None)
    assert (defaults.parser_max_tokens, defaults.narrator_max_tokens) == (256, 160)
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "PARSER_MAX_TOKENS=256" in example
    assert "NARRATOR_MAX_TOKENS=160" in example


@pytest.mark.parametrize(
    ("raw", "expected", "must_not_contain"),
    [
        (f"<think>Reasoning about catalogue</think>{LOOK_JSON}", LOOK_JSON, "Reasoning"),
        (f"Reasoning about catalogue\n</think>\n{LOOK_JSON}", LOOK_JSON, "Reasoning"),
        (f"```json\n{LOOK_JSON}\n```", LOOK_JSON, "```"),
        (LOOK_JSON, LOOK_JSON, "<think>"),
        ("You take the Oil Lamp.", "You take the Oil Lamp.", "<think>"),
        ("", "", "<think>"),
        ("<think>Private reasoning without a close", "", "Private"),
    ],
)
def test_strip_thinking_handles_observed_and_edge_formats(
    raw: str, expected: str, must_not_contain: str
) -> None:
    cleaned = strip_thinking(raw)
    assert cleaned == expected
    assert must_not_contain not in cleaned


def test_json_extraction_survives_thinking_and_fences() -> None:
    expected = json.loads(LOOK_JSON)
    assert extract_json(f"<think>secret</think>{LOOK_JSON}") == expected
    assert extract_json(f"private reasoning</think>\n```json\n{LOOK_JSON}\n```") == expected


@pytest.mark.parametrize("raw", ["", "not json", "<think>thinking only</think>"])
def test_json_extraction_rejects_invalid_or_empty_responses(raw: str) -> None:
    with pytest.raises(LLMInvalidResponse):
        extract_json(raw)


def test_llm_client_uses_openai_endpoint_and_sanitizes_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeAsyncClient(
        FakeResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": f"<think>secret reasoning</think>{LOOK_JSON}",
                            "reasoning": "secret reasoning",
                            "reasoning_content": "secret reasoning",
                        }
                    }
                ]
            }
        )
    )
    monkeypatch.setattr("app.ai.llm_client.httpx.AsyncClient", lambda **kwargs: fake)
    result = asyncio.run(
        _client().chat([{"role": "user", "content": "look"}], json_mode=True, max_tokens=256)
    )
    assert result.text == LOOK_JSON
    assert "secret" not in result.text
    assert fake.calls[0]["url"] == "http://localhost:11434/v1/chat/completions"
    assert fake.calls[0]["payload"]["model"] == "qwen3:4b"
    assert fake.calls[0]["payload"]["max_tokens"] == 256
    assert fake.calls[0]["payload"]["reasoning_effort"] == "none"
    assert "think" not in fake.calls[0]["payload"]
    assert fake.calls[0]["payload"]["response_format"] == {"type": "json_object"}


def test_llm_client_timeout_becomes_controlled_error(monkeypatch: pytest.MonkeyPatch) -> None:
    request = httpx.Request("POST", "http://localhost:11434/v1/chat/completions")
    fake = FakeAsyncClient(error=httpx.ReadTimeout("timed out", request=request))
    monkeypatch.setattr("app.ai.llm_client.httpx.AsyncClient", lambda **kwargs: fake)
    with pytest.raises(LLMUnavailable, match="unavailable"):
        asyncio.run(_client().chat([{"role": "user", "content": "look"}]))


def test_parser_retries_are_bounded(world, settings) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False, "llm_retries": 2})
    client = FakeClient(["not json", "still not json", "no"])
    parser = LLMParser(client, llm_settings)
    with pytest.raises(LLMInvalidResponse):
        asyncio.run(parser.parse("look", None, world))
    assert client.calls == 3


def test_parser_rejects_empty_model_response(world, settings) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False, "llm_retries": 0})
    parser = LLMParser(FakeClient([""]), llm_settings)
    with pytest.raises(LLMInvalidResponse):
        asyncio.run(parser.parse("look", None, world))


def test_parser_never_stores_reasoning_in_raw_response(world, settings) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False, "llm_retries": 0})
    client = FakeClient([f"<think>private reasoning</think>{LOOK_JSON}"])
    parser = LLMParser(client, llm_settings)
    result = asyncio.run(parser.parse("look", None, world))
    assert result.actions[0].type == "look"
    assert result.raw_response == LOOK_JSON
    assert "private reasoning" not in (result.raw_response or "")


def test_narrator_falls_back_after_reasoning_only_response(settings, world, repository) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False})
    client = FakeClient(["<think>private reasoning</think>"])
    narrator = LLMNarrator(client, llm_settings)
    service = GameService(world, repository, MockParser(llm_settings), narrator, llm_settings)
    state = service.new_game("llm_narrator_fallback")
    response = run_turn(service, "llm_narrator_fallback", "look")
    assert response.narration == response.debug["engine_results"][0]["message"]
    assert response.debug["narrator_latency_s"] == 0.01
    assert state.room == "cellar"


def test_narrator_unwraps_json_and_keeps_facts_only(settings, world, repository) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False})
    client = FakeClient([json.dumps({"narration": "The cellar waits in dusty silence."})])
    narrator = LLMNarrator(client, llm_settings)
    service = GameService(world, repository, MockParser(llm_settings), narrator, llm_settings)
    service.new_game("llm_narrator_json")
    response = run_turn(service, "llm_narrator_json", "look")
    assert response.narration == "The cellar waits in dusty silence."
    assert response.debug["narrator_latency_s"] == 0.01
    assert client.calls == 1


def test_narrator_rejects_unlit_lamp_claim_and_uses_engine_fact(
    settings, world, repository
) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False})
    client = FakeClient([json.dumps({"narration": "The oil lamp casts a steady glow."})])
    narrator = LLMNarrator(client, llm_settings)
    service = GameService(world, repository, MockParser(llm_settings), narrator, llm_settings)
    service.new_game("narrator_flag_guard")
    response = run_turn(service, "narrator_flag_guard", "look")
    assert response.narration == response.debug["engine_results"][0]["message"]
    assert "glow" not in response.narration.lower()


def test_narrator_timeout_returns_503_without_state_change(settings, world, repository) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False})
    narrator = LLMNarrator(
        FakeClient([], error=LLMUnavailable("Local model is unavailable")), llm_settings
    )
    service = GameService(world, repository, MockParser(llm_settings), narrator, llm_settings)
    service.new_game("narrator_timeout")
    before = repository.require("narrator_timeout").model_dump()
    app = create_app(settings=llm_settings, service=service)
    with TestClient(app) as api:
        response = api.post(
            "/api/turn", json={"session_id": "narrator_timeout", "input": "look"}
        )
    assert response.status_code == 503
    assert repository.require("narrator_timeout").model_dump() == before


def test_llm_failure_returns_503_without_state_change(settings, world, repository) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False})
    parser = LLMParser(
        FakeClient([], error=LLMUnavailable("Local model is unavailable")), llm_settings
    )
    service = GameService(world, repository, parser, MockNarrator(), llm_settings)
    service.new_game("llm_failure")
    before = repository.require("llm_failure").model_dump()
    app = create_app(settings=llm_settings, service=service)
    with TestClient(app) as api:
        response = api.post("/api/turn", json={"session_id": "llm_failure", "input": "look"})
    assert response.status_code == 503
    assert "unavailable" in response.json()["detail"]
    assert repository.require("llm_failure").model_dump() == before


def test_mock_mode_works_without_any_llm_client(monkeypatch, settings, world) -> None:
    def forbidden_client(**kwargs):
        raise AssertionError("Mock mode must not construct an HTTP client")

    monkeypatch.setattr("app.ai.llm_client.httpx.AsyncClient", forbidden_client)
    parser = create_parser(settings, world)
    narrator = create_narrator(settings)
    assert isinstance(parser, MockParser)
    assert isinstance(narrator, MockNarrator)


def test_real_model_configuration_selects_llm_components(settings, world) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False, "llm_model": "qwen3:4b"})
    parser = create_parser(llm_settings, world)
    narrator = create_narrator(llm_settings)
    assert isinstance(parser, LLMParser)
    assert isinstance(narrator, LLMNarrator)
    assert parser.client.model == "qwen3:4b"
    assert narrator.client.model == "qwen3:4b"


def test_debug_reports_parser_narrator_and_total_latency(settings, world, repository) -> None:
    llm_settings = settings.model_copy(update={"mock_llm": False})
    narrator = LLMNarrator(
        FakeClient([json.dumps({"narration": "You look around."})]), llm_settings
    )
    service = GameService(world, repository, MockParser(llm_settings), narrator, llm_settings)
    service.new_game("latency_check")
    response = run_turn(service, "latency_check", "look")
    assert response.debug is not None
    assert response.debug["parser_latency_s"] >= 0.0
    assert response.debug["narrator_latency_s"] == 0.01
    assert response.debug["model_latency_s"] == 0.01
    assert response.debug["total_latency_s"] >= response.debug["parser_latency_s"]
