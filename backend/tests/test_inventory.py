"""Inventory capacity, portability and item movement."""

from conftest import apply_action, give_item, run_turn, teleport


def test_capacity_enforced(service, world, repository):
    service.new_game("i1")
    give_item(repository, "i1", "oil_lamp")
    give_item(repository, "i1", "matchbook")
    give_item(repository, "i1", "herbal_salve")
    give_item(repository, "i1", "tower_key")
    apply_action(world, repository, "i1", "take", {"item": "rusted_hinge"})
    state, result = apply_action(world, repository, "i1", "take", {"item": "storm_lantern"})
    assert result.valid is False
    assert "full" in result.reason.lower()
    assert len(state.inventory) == 5


def test_non_portable_cannot_be_taken(service, world, repository):
    service.new_game("i2")
    teleport(repository, "i2", "great_hall")
    state, result = apply_action(world, repository, "i2", "take", {"item": "dusty_atlas"})
    assert result.valid is False
    assert "fixed in place" in result.reason
    assert "dusty_atlas" not in state.inventory


def test_taken_item_leaves_room(service, world, repository):
    service.new_game("i3")
    state, result = apply_action(world, repository, "i3", "take", {"item": "oil_lamp"})
    assert result.valid is True
    assert "oil_lamp" not in state.room_items["cellar"]
    assert "oil_lamp" in state.inventory


def test_duplicate_take_rejected(service, world, repository):
    service.new_game("i4")
    apply_action(world, repository, "i4", "take", {"item": "oil_lamp"})
    _, result = apply_action(world, repository, "i4", "take", {"item": "oil_lamp"})
    assert result.valid is False
    assert "already" in result.reason.lower()


def test_drop_returns_item_to_current_room(service, world, repository):
    service.new_game("i5")
    apply_action(world, repository, "i5", "take", {"item": "oil_lamp"})
    teleport(repository, "i5", "kitchen")
    state, result = apply_action(world, repository, "i5", "drop", {"item": "oil_lamp"})
    assert result.valid is True
    assert "oil_lamp" in state.room_items["kitchen"]
    assert "oil_lamp" not in state.inventory


def test_drop_unowned_item_rejected(service, world, repository):
    service.new_game("i6")
    _, result = apply_action(world, repository, "i6", "drop", {"item": "oil_lamp"})
    assert result.valid is False
    assert "do not have" in result.reason.lower()


def test_inventory_action_is_read_only(service, repository):
    service.new_game("i7")
    before = repository.require("i7")
    response = run_turn(service, "i7", "inventory")
    after = repository.require("i7")
    assert response.actions[0].valid is True
    assert before.inventory == after.inventory
    assert "slots used" in response.narration


def test_take_item_not_in_room_rejected(service, world, repository):
    service.new_game("i8")
    teleport(repository, "i8", "kitchen")
    _, result = apply_action(world, repository, "i8", "take", {"item": "oil_lamp"})
    assert result.valid is False
    assert "not here" in result.reason.lower()
