"""Narration generated only from validated engine outcomes."""

from __future__ import annotations

import re

from ..config import Settings
from ..core.action_executor import Outcome
from ..models.game_state import GameState
from .llm_client import LLMClient, LLMInvalidResponse, extract_json, strip_thinking
from .prompts import narrator_messages
from .schemas import sanitize_text

_UNLIT_LAMP_CLAIM_RE = re.compile(
    r"\b(?:lit|burning|burned|glowing|glow|flame|emitting light|"
    r"casts? (?:a )?(?:warm|steady|dim) light)\b",
    re.IGNORECASE,
)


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
        self.last_model_latency_s = 0.0
        result = await self.client.chat(
            messages,
            json_mode=True,
            max_tokens=self.settings.narrator_max_tokens,
            temperature=self.settings.llm_temperature,
        )
        self.last_model_latency_s = result.latency_s
        try:
            payload = extract_json(result.text)
            narration = payload.get("narration")
            if not isinstance(narration, str):
                return self._fallback(outcomes)
            text = strip_thinking(sanitize_text(narration, 500))
        except (LLMInvalidResponse, ValueError):
            return self._fallback(outcomes)
        if not text or self._contradicts_flags(text, state_after.flags):
            return self._fallback(outcomes)
        return text

    @staticmethod
    def _contradicts_flags(text: str, flags: dict[str, bool]) -> bool:
        """Reject narration that implies a fact the engine did not produce."""
        return not flags.get("lamp_lit", False) and bool(_UNLIT_LAMP_CLAIM_RE.search(text))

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
