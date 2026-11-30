"""Item usage, interactions and conservation."""

from app.core.invariant_checker import check_invariants
from conftest import apply_action, give_item, run_turn, set_flag, teleport


def test_oil_lamp_requires_matchbook(service, world, repository):
    service.new_game("t1")
    give_item(repository, "t1", "oil_lamp")
    state, result = apply_action(world, repository, "t1", "use", {"item": "oil_lamp"})
    assert result.valid is False
    assert "matchbook" in result.reason.lower()
    assert "lamp_lit" not in state.flags


def test_oil_lamp_sets_flag_with_matchbook(service, world, repository):
    service.new_game("t2")
    give_item(repository, "t2", "oil_lamp")
    give_item(repository, "t2", "matchbook")
    state, result = apply_action(world, repository, "t2", "use", {"item": "oil_lamp"})
    assert result.valid is True
    assert state.flags["lamp_lit"] is True


def test_lens_cloth_requires_lens(service, world, repository):
    service.new_game("t3")
    give_item(repository, "t3", "lens_cloth")
    _, result = apply_action(world, repository, "t3", "use", {"item": "lens_cloth"})
    assert result.valid is False
    assert "beacon lens" in result.reason.lower()


def test_lens_cloth_sets_flag(service, world, repository):
    service.new_game("t4")
    give_item(repository, "t4", "lens_cloth")
    give_item(repository, "t4", "beacon_lens")
    state, result = apply_action(world, repository, "t4", "use", {"item": "lens_cloth"})
    assert result.valid is True
    assert state.flags["lens_clean"] is True


def test_herbal_salve_is_consumed_and_capped(service, world, repository):
    service.new_game("t5")
    give_item(repository, "t5", "herbal_salve")
    state = repository.require("t5")
    state.health = 9
    repository.save(state)
    state, result = apply_action(world, repository, "t5", "use", {"item": "herbal_salve"})
    assert result.valid is True
    assert state.health == 10
    assert "herbal_salve" in state.consumed_items
    assert "herbal_salve" not in state.inventory


def test_salve_rejected_at_full_health(service, world, repository):
    service.new_game("t6")
    give_item(repository, "t6", "herbal_salve")
    state, result = apply_action(world, repository, "t6", "use", {"item": "herbal_salve"})
    assert result.valid is False
    assert "full strength" in result.reason.lower()
    assert "herbal_salve" in state.inventory


def test_non_portable_can_be_used_in_place(service, world, repository):
    service.new_game("t7")
    teleport(repository, "t7", "great_hall")
    state, result = apply_action(world, repository, "t7", "use", {"item": "dusty_atlas"})
    assert result.valid is True
    assert state.flags["atlas_read"] is True


def test_non_portable_use_requires_presence(service, world, repository):
    service.new_game("t8")
    _, result = apply_action(world, repository, "t8", "use", {"item": "dusty_atlas"})
    assert result.valid is False
    assert "not here" in result.reason.lower()


def test_item_conservation_across_full_walkthrough(service, world, repository):
    service.new_game("t9")
    commands = [
        "take the oil lamp", "up", "take the matchbook", "use the oil lamp",
        "drop the matchbook", "east", "east", "buy tower key", "west", "north",
        "search the rosebush", "take the beacon lens", "unlock east with tower key", "east",
        "take the beacon crystal", "west", "south", "up", "take lantern key",
        "take lens cloth", "use lens cloth", "unlock up with lantern key", "up",
        "use beacon crystal",
    ]
    for command in commands:
        run_turn(service, "t9", command)
        check_invariants(repository.require("t9"), world)
    final = repository.require("t9")
    assert final.status == "won"
    assert len(final.consumed_items) == 0
    assert set(final.spent_keys) == {"tower_key", "lantern_key"}


def test_used_crystal_requires_clean_lens_and_lighting(service, world, repository):
    service.new_game("t10")
    give_item(repository, "t10", "beacon_crystal")
    give_item(repository, "t10", "beacon_lens")
    teleport(repository, "t10", "lantern_room")
    state, result = apply_action(world, repository, "t10", "use", {"item": "beacon_crystal"})
    assert result.valid is False
    assert "lens_clean" in result.reason
    assert state.flags.get("beacon_lit") is not True
    set_flag(repository, "t10", "lens_clean")
    set_flag(repository, "t10", "lamp_lit")
    state, result = apply_action(world, repository, "t10", "use", {"item": "beacon_crystal"})
    assert result.valid is True
    assert state.status == "won"


def test_look_reports_item_description_without_mutation(service, repository):
    service.new_game("t11")
    response = run_turn(service, "t11", "look at the oil lamp")
    assert response.actions[0].valid is True
    assert "wick" in response.narration.lower()
    assert repository.require("t11").inventory == []
