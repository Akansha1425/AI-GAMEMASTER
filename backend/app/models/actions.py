"""Structured action schemas shared by parser, validator and executor."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ActionType = Literal[
    "move", "take", "drop", "use", "talk", "trade", "look", "inventory"
]


class Action(BaseModel):
    """One proposed game action. Unknown fields are ignored, not trusted."""

    model_config = ConfigDict(extra="ignore")

    type: ActionType
    args: dict[str, Any] = Field(default_factory=dict)


class ParseResult(BaseModel):
    """Validated output of the AI parser."""

    model_config = ConfigDict(extra="ignore")

    actions: list[Action] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_question: str | None = None
    raw_response: str | None = None
    parser_latency_s: float = 0.0
    model_latency_s: float = 0.0


class ActionResult(BaseModel):
    """Deterministic outcome reported to the API and debug panel."""

    type: ActionType
    args: dict[str, Any]
    valid: bool
    reason: str | None = None
