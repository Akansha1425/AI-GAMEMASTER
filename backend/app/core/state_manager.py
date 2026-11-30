"""State construction and projection helpers."""

from __future__ import annotations

from ..models.game_state import GameState, StateView
from .world_loader import World


def create_initial_state(session_id: str, world: World) -> GameState:
    """Build a fresh state entirely from world.yaml values."""
    return GameState(
        session_id=session_id,
        room=world.starting["room"],
        inventory=[],
        health=world.starting["health"],
        coins=world.starting["coins"],
        flags={},
        unlocked_doors=[],
        stock=world.initial_stock(),
        room_items=world.initial_room_items(),
        consumed_items=[],
        spent_keys=[],
        status="playing",
        turn_count=0,
    )


def clone_state(state: GameState) -> GameState:
    return state.model_copy(deep=True)


def to_state_view(state: GameState) -> StateView:
    return StateView(
        room=state.room,
        inventory=list(state.inventory),
        health=state.health,
        coins=state.coins,
        flags=dict(state.flags),
        status=state.status,
    )
