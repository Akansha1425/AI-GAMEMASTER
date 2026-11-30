"""Global invariant checks and transactional rollback."""

import pytest

from app.core.invariant_checker import InvariantError, check_invariants
from app.models.actions import Action
from app.core.action_executor import ActionExecutor
from conftest import apply_action, give_item, run_turn


def test_valid_initial_state_passes(service, world, repository):
    service.new_game("v1")
    check_invariants(repository.require("v1"), world)


def test_duplicate_item_is_detected(service, world, repository):
    service.new_game("v2")
    state = repository.require("v2")
    state.inventory.append("oil_lamp")
    with pytest.raises(InvariantError, match="multiple locations"):
        check_invariants(state, world)


def test_item_disappearing_is_detected(service, world, repository):
    service.new_game("v3")
    state = repository.require("v3")
    state.room_items["cellar"].remove("oil_lamp")
    with pytest.raises(InvariantError, match="item conservation failed"):
        check_invariants(state, world)


def test_negative_coins_are_detected(service, world, repository):
    service.new_game("v4")
    state = repository.require("v4")
    state.coins = -1
    with pytest.raises(InvariantError, match="negative"):
        check_invariants(state, world)


def test_health_bounds_are_detected(service, world, repository):
    service.new_game("v5")
    state = repository.require("v5")
    state.health = 11
    with pytest.raises(InvariantError, match="health out of bounds"):
        check_invariants(state, world)


def test_capacity_violation_is_detected(service, world, repository):
    service.new_game("v6")
    state = repository.require("v6")
    state.inventory = ["oil_lamp", "storm_lantern", "rusted_hinge", "matchbook", "herbal_salve", "beacon_lens"]
    for room_items in state.room_items.values():
        for item_id in list(room_items):
            if item_id in state.inventory:
                room_items.remove(item_id)
    with pytest.raises(InvariantError, match="capacity"):
        check_invariants(state, world)


def test_non_portable_in_inventory_is_detected(service, world, repository):
    service.new_game("v7")
    state = repository.require("v7")
    state.inventory.append("dusty_atlas")
    state.room_items["great_hall"].remove("dusty_atlas")
    with pytest.raises(InvariantError, match="non-portable"):
        check_invariants(state, world)


def test_invariant_failure_rolls_back_transition(service, world, repository, monkeypatch):
    service.new_game("v8")
    before = repository.require("v8")

    def broken_check(_state, _world):
        raise InvariantError("forced failure")

    monkeypatch.setattr("app.core.action_executor.check_invariants", broken_check)
    from app.core.rule_engine import RuleEngine

    action = Action(type="take", args={"item": "oil_lamp"})
    assert RuleEngine(world).validate(action, before).valid is True
    with pytest.raises(InvariantError):
        ActionExecutor(world).execute(action, before)
    assert repository.require("v8").inventory == before.inventory


def test_invariant_checked_after_every_valid_action(engine, service, world, repository):
    service.new_game("v9")
    for action_type, args in [
        ("take", {"item": "oil_lamp"}),
        ("move", {"direction": "up"}),
        ("take", {"item": "matchbook"}),
    ]:
        state, result = apply_action(world, repository, "v9", action_type, args)
        assert result.valid is True
        check_invariants(state, world)


def test_spent_key_is_valid_terminal_location(service, world, repository):
    service.new_game("v10")
    give_item(repository, "v10", "tower_key")
    from conftest import teleport

    teleport(repository, "v10", "garden")
    state, _ = apply_action(world, repository, "v10", "use", {"item": "tower_key", "direction": "east"})
    check_invariants(state, world)
    assert state.spent_keys == ["tower_key"]
