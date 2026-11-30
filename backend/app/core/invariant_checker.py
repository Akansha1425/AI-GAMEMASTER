"""Global invariants checked after every successful state transition."""

from __future__ import annotations

from typing import Any

from ..models.game_state import GameState
from .world_loader import World


class InvariantError(RuntimeError):
    """Raised when a transition would corrupt the game world."""


def _locations(state: GameState) -> list[str]:
    found: list[str] = []
    for room_id, item_ids in state.room_items.items():
        for item_id in item_ids:
            found.append(f"room:{room_id}:{item_id}")
    for item_id in state.inventory:
        found.append(f"inventory:{item_id}")
    for item_id, quantity in state.stock.items():
        if quantity > 0:
            found.append(f"stock:{item_id}")
        if quantity < 0:
            raise InvariantError(f"negative stock quantity for {item_id}")
    for item_id in state.consumed_items:
        found.append(f"consumed:{item_id}")
    for item_id in state.spent_keys:
        found.append(f"spent_key:{item_id}")
    return found


def check_invariants(state: GameState, world: World) -> None:
    """Raise InvariantError if any rule-of-the-world invariant is broken."""
    if state.room not in world.rooms:
        raise InvariantError(f"unknown current room: {state.room}")
    max_health = world.starting["max_health"]
    if not 0 <= state.health <= max_health:
        raise InvariantError(f"health out of bounds: {state.health}")
    if state.coins < 0:
        raise InvariantError(f"coins cannot be negative: {state.coins}")
    if len(state.inventory) > world.starting["inventory_capacity"]:
        raise InvariantError("inventory exceeds configured capacity")
    if len(set(state.inventory)) != len(state.inventory):
        raise InvariantError("duplicate item in inventory")
    if len(set(state.consumed_items)) != len(state.consumed_items):
        raise InvariantError("duplicate item in consumed ledger")
    if len(set(state.spent_keys)) != len(state.spent_keys):
        raise InvariantError("duplicate item in spent-key ledger")
    if len(set(state.unlocked_doors)) != len(state.unlocked_doors):
        raise InvariantError("duplicate unlocked door")
    for door_id in state.unlocked_doors:
        if door_id not in world.doors:
            raise InvariantError(f"unknown unlocked door: {door_id}")
    for flag_name in state.flags:
        if flag_name not in world.flags:
            raise InvariantError(f"unknown flag: {flag_name}")

    tracked_items = state.inventory + state.consumed_items + state.spent_keys + list(state.stock)
    for item_id in tracked_items:
        if item_id not in world.items:
            raise InvariantError(f"unknown item: {item_id}")
    for item_id in tracked_items:
        if not world.items[item_id].portable:
            raise InvariantError(f"non-portable item stored: {item_id}")
    for item_id in state.consumed_items:
        if not world.items[item_id].consumable:
            raise InvariantError(f"non-consumable item consumed: {item_id}")
    door_keys = {door.key_item for door in world.doors.values()}
    for item_id in state.spent_keys:
        if item_id not in door_keys or world.items[item_id].consumable:
            raise InvariantError(f"invalid spent key: {item_id}")
    overlap = set(state.consumed_items) & set(state.spent_keys)
    if overlap:
        raise InvariantError(f"items in two terminal ledgers: {sorted(overlap)}")
    for room_id, item_ids in state.room_items.items():
        if room_id not in world.rooms:
            raise InvariantError(f"unknown room in room_items: {room_id}")
        for item_id in item_ids:
            if item_id not in world.items:
                raise InvariantError(f"unknown item in room {room_id}: {item_id}")
        if len(set(item_ids)) != len(item_ids):
            raise InvariantError(f"duplicate item placement in room {room_id}")

    found = _locations(state)
    item_locations: dict[str, list[str]] = {}
    for location in found:
        item_id = location.rsplit(":", 1)[1]
        item_locations.setdefault(item_id, []).append(location)
    expected = set(world.items)
    actual = set(item_locations)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise InvariantError(f"item conservation failed; missing={missing}, extra={extra}")
    for item_id, locations in item_locations.items():
        if len(locations) != 1:
            raise InvariantError(f"item {item_id} exists in multiple locations: {locations}")

    won = world.win_satisfied(state.room, state.flags)
    lost = state.health <= world.loss["health_at_most"]
    if lost and state.status != "lost":
        raise InvariantError("health loss condition not reflected in status")
    if state.status == "lost" and not lost:
        raise InvariantError("status is lost but loss condition is false")
    if won and state.status != "won" and not lost:
        raise InvariantError("win condition satisfied but status is not won")
    if state.status == "won" and not won:
        raise InvariantError("status is won but win condition is false")
