"""Narration generated only from validated engine outcomes."""

from __future__ import annotations

from ..config import Settings
from ..core.action_executor import Outcome
from ..models.game_state import GameState
from .llm_client import LLMClient
from .prompts import narrator_messages


class LLMNarrator:
    def __init__(self, client: LLMClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings
        self.last_model_latency_s = 0.0

    async def narrate(
        self,
        outcomes: list[Outcome],
        state_before: GameState,
        state_after: GameState,
    ) -> str:
        messages = narrator_messages(
            [outcome.message for outcome in outcomes],
            {
                "room": state_before.room,
                "health": state_before.health,
                "coins": state_before.coins,
                "status": state_before.status,
            },
            {
                "room": state_after.room,
                "inventory": state_after.inventory,
                "health": state_after.health,
                "coins": state_after.coins,
                "flags": state_after.flags,
                "status": state_after.status,
            },
        )
        result = await self.client.chat(
            messages,
            max_tokens=self.settings.narrator_max_tokens,
            temperature=self.settings.llm_temperature,
        )
        self.last_model_latency_s = result.latency_s
        if not result.text:
            return self._fallback(outcomes)
        return result.text

    @staticmethod
    def _fallback(outcomes: list[Outcome]) -> str:
        return " ".join(outcome.message for outcome in outcomes)


class MockNarrator:
    """Controlled narration for MOCK_LLM=1; uses only engine outcome messages."""

    last_model_latency_s = 0.0

    async def narrate(
        self,
        outcomes: list[Outcome],
        state_before: GameState,
        state_after: GameState,
    ) -> str:
        del state_before
        sentences: list[str] = []
        for outcome in outcomes:
            if outcome.message not in sentences:
                sentences.append(outcome.message)
        if not sentences:
            return "Nothing happens."
        return " ".join(sentences)


def create_narrator(settings: Settings, client: LLMClient | None = None):
    """Build the narrator selected by MOCK_LLM."""
    if settings.mock_llm:
        return MockNarrator()
    if client is None:
        client = LLMClient(
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            timeout=settings.llm_timeout,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
        )
    return LLMNarrator(client, settings)
