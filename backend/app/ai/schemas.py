"""Validation and sanitisation for untrusted model and player text."""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from ..core.world_loader import World
from ..models.actions import Action, ParseResult

_ALLOWED_ARGS: dict[str, set[str]] = {
    "move": {"direction"},
    "take": {"item"},
    "drop": {"item"},
    "use": {"item", "direction", "target"},
    "talk": {"npc", "text"},
    "trade": {"side", "item"},
    "look": {"target"},
    "inventory": set(),
}
_REQUIRED_ARGS: dict[str, set[str]] = {
    "move": {"direction"},
    "take": {"item"},
    "drop": {"item"},
    "use": {"item"},
    "talk": set(),
    "trade": {"side", "item"},
    "look": set(),
    "inventory": set(),
}


def sanitize_text(value: str, max_chars: int = 500) -> str:
    """Remove control characters and bound untrusted input length."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value or "")
    return cleaned.strip()[:max_chars]


def validate_action_shape(action: Action) -> None:
    """Check the schema shape only; existence/rules belong to RuleEngine."""
    allowed = _ALLOWED_ARGS[action.type]
    required = _REQUIRED_ARGS[action.type]
    missing = required - set(action.args)
    if missing:
        raise ValueError(f"action '{action.type}' is missing args: {sorted(missing)}")
    unknown = set(action.args) - allowed
    if unknown:
        raise ValueError(f"action '{action.type}' has unknown args: {sorted(unknown)}")
    for key, value in action.args.items():
        if value is not None and not isinstance(value, str):
            raise ValueError(f"arg '{key}' must be a string or null")
        if isinstance(value, str) and len(value) > 200:
            raise ValueError(f"arg '{key}' is too long")
    if action.type == "trade" and action.args.get("side") not in {"buy", "sell"}:
        raise ValueError("trade.side must be 'buy' or 'sell'")


def validate_parse_payload(payload: Any, max_actions: int = 8) -> ParseResult:
    """Turn arbitrary model JSON into a trusted ParseResult or raise ValueError."""
    if not isinstance(payload, dict):
        raise ValueError("parser response must be a JSON object")
    try:
        result = ParseResult.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(f"parser schema validation failed: {exc}") from exc
    if len(result.actions) > max_actions:
        result.actions = result.actions[:max_actions]
    for action in result.actions:
        validate_action_shape(action)
    if result.needs_clarification and not result.clarification_question:
        raise ValueError("clarification requires a question")
    return result


def world_catalog(world: World) -> dict[str, Any]:
    """Compact identifier catalogue embedded in the parser prompt."""
    return {
        "actions": sorted(_ALLOWED_ARGS),
        "item_ids": sorted(world.items),
        "item_names": {item_id: item.name for item_id, item in world.items.items()},
        "item_aliases": {
            item_id: list(item.aliases) for item_id, item in world.items.items()
        },
        "item_descriptions": {
            item_id: item.description for item_id, item in world.items.items()
        },
        "room_ids": sorted(world.rooms),
        "exit_directions": {
            room_id: sorted(room.exits) for room_id, room in world.rooms.items()
        },
        "npc_ids": sorted(world.npcs),
        "npc_names": {npc_id: npc.name for npc_id, npc in world.npcs.items()},
        "npc_aliases": {
            npc_id: list(npc.aliases) for npc_id, npc in world.npcs.items()
        },
        "door_names": {door_id: door.name for door_id, door in world.doors.items()},
        "feature_ids": sorted(world.features),
        "feature_aliases": {
            feature_id: list(feature.aliases)
            for feature_id, feature in world.features.items()
        },
        "flag_ids": sorted(world.flags),
    }
