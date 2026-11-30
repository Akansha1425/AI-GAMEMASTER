"""Persistent game state model."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

GameStatus = Literal["playing", "won", "lost"]


class GameState(BaseModel):
    """The complete authoritative state for one session.

    `room_items`, `stock` and `consumed_items` are internal bookkeeping used by
    the invariant checker; the public API returns only the six required fields.
    """

    model_config = ConfigDict(extra="forbid")

    session_id: str
    room: str
    inventory: list[str] = Field(default_factory=list)
    health: int
    coins: int
    flags: dict[str, Any] = Field(default_factory=dict)
    unlocked_doors: list[str] = Field(default_factory=list)
    stock: dict[str, int] = Field(default_factory=dict)
    room_items: dict[str, list[str]] = Field(default_factory=dict)
    consumed_items: list[str] = Field(default_factory=list)
    spent_keys: list[str] = Field(default_factory=list)
    status: GameStatus = "playing"
    turn_count: int = 0


class StateView(BaseModel):
    """Exact state shape required by the assessment API contract."""

    room: str
    inventory: list[str]
    health: int
    coins: int
    flags: dict[str, Any]
    status: GameStatus
