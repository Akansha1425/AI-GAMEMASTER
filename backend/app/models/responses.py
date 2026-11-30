"""API response models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from .actions import ActionResult
from .game_state import StateView


class NewGameResponse(BaseModel):
    state: StateView


class TurnResponse(BaseModel):
    """Required fields first; `debug` is additive and ignored by strict clients."""

    narration: str
    actions: list[ActionResult]
    needs_clarification: bool
    state: StateView
    debug: dict[str, Any] | None = None


class OkResponse(BaseModel):
    ok: bool = True


class SaveResponse(BaseModel):
    ok: bool = True
    slot: str = Field(default="manual")
