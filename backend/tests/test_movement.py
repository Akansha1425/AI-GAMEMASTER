"""Movement, locked doors and key consumption."""

from conftest import apply_action, give_item, run_turn, teleport


def test_valid_movement(service, world, repository):
    service.new_game("m1")
    state, _ = apply_action(world, repository, "m1", "move", {"direction": "up"})
    assert state.room == "kitchen"


def test_invalid_movement_is_rejected_without_mutation(service, world, repository):
    service.new_game("m2")
    before = repository.require("m2")
    state, result = apply_action(world, repository, "m2", "move", {"direction": "north"})
    assert result.valid is False
    assert "no 'north' exit" in result.reason
    assert state.room == before.room


def test_locked_door_without_key_is_rejected(service, world, repository):
    service.new_game("m3")
    teleport(repository, "m3", "garden")
    state, result = apply_action(world, repository, "m3", "move", {"direction": "east"})
    assert result.valid is False
    assert "locked" in result.reason.lower()
    assert state.room == "garden"


def test_correct_key_unlocks_permanently_and_is_consumed(service, world, repository):
    service.new_game("m4")
    give_item(repository, "m4", "tower_key")
    teleport(repository, "m4", "garden")
    state, result = apply_action(
        world, repository, "m4", "use", {"item": "tower_key", "direction": "east"}
    )
    assert result.valid is True
    assert "door_tower" in state.unlocked_doors
    assert "tower_key" in state.spent_keys
    assert "tower_key" not in state.inventory

    state, _ = apply_action(world, repository, "m4", "move", {"direction": "east"})
    assert state.room == "tower"
    state, _ = apply_action(world, repository, "m4", "move", {"direction": "west"})
    assert state.room == "garden"
    state, _ = apply_action(world, repository, "m4", "move", {"direction": "east"})
    assert state.room == "tower"


def test_wrong_key_never_opens_door(service, world, repository):
    service.new_game("m5")
    give_item(repository, "m5", "lantern_key")
    teleport(repository, "m5", "garden")
    state, result = apply_action(
        world, repository, "m5", "use", {"item": "lantern_key", "direction": "east"}
    )
    assert result.valid is False
    assert state.room == "garden"
    assert state.unlocked_doors == []


def test_unlock_via_move_also_consumes_key(service, world, repository):
    service.new_game("m6")
    give_item(repository, "m6", "tower_key")
    teleport(repository, "m6", "garden")
    state, result = apply_action(world, repository, "m6", "move", {"direction": "east"})
    assert result.valid is True
    assert state.room == "tower"
    assert "door_tower" in state.unlocked_doors
    assert "tower_key" in state.spent_keys


def test_lantern_door_requires_its_own_key(service, world, repository):
    service.new_game("m7")
    give_item(repository, "m7", "tower_key")
    teleport(repository, "m7", "library")
    state, result = apply_action(world, repository, "m7", "move", {"direction": "up"})
    assert result.valid is False
    assert state.room == "library"


def test_movement_through_mock_parser(service):
    service.new_game("m8")
    response = run_turn(service, "m8", "go upstairs")
    assert response.actions[0].valid is True
    assert response.state.room == "kitchen"
