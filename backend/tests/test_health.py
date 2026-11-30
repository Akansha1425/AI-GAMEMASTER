"""Health effects and bounds."""

from conftest import apply_action, give_item, teleport


def test_tower_entry_without_lamp_costs_health(service, world, repository):
    service.new_game("h1")
    give_item(repository, "h1", "tower_key")
    teleport(repository, "h1", "garden")
    state, _ = apply_action(world, repository, "h1", "move", {"direction": "east"})
    assert state.room == "tower"
    assert state.health == 8


def test_tower_entry_with_lamp_costs_nothing(service, world, repository):
    service.new_game("h2")
    give_item(repository, "h2", "tower_key")
    state = repository.require("h2")
    state.flags["lamp_lit"] = True
    repository.save(state)
    teleport(repository, "h2", "garden")
    state, _ = apply_action(world, repository, "h2", "move", {"direction": "east"})
    assert state.health == 10


def test_repeated_dark_entries_reduce_health(service, world, repository):
    service.new_game("h3")
    give_item(repository, "h3", "tower_key")
    teleport(repository, "h3", "garden")
    apply_action(world, repository, "h3", "move", {"direction": "east"})
    apply_action(world, repository, "h3", "move", {"direction": "west"})
    state, _ = apply_action(world, repository, "h3", "move", {"direction": "east"})
    assert state.health == 6


def test_bell_costs_one_health(service, world, repository):
    service.new_game("h4")
    teleport(repository, "h4", "tower")
    state, result = apply_action(world, repository, "h4", "use", {"item": "brass_bell"})
    assert result.valid is True
    assert state.health == 9
    assert state.flags["bell_rung"] is True


def test_health_cannot_drop_below_zero(service, world, repository):
    service.new_game("h5")
    teleport(repository, "h5", "tower")
    state = repository.require("h5")
    state.health = 1
    repository.save(state)
    state, _ = apply_action(world, repository, "h5", "use", {"item": "brass_bell"})
    assert state.health == 0
    assert state.status == "lost"


def test_salve_never_exceeds_ten(service, world, repository):
    service.new_game("h6")
    give_item(repository, "h6", "herbal_salve")
    state = repository.require("h6")
    state.health = 8
    repository.save(state)
    state, _ = apply_action(world, repository, "h6", "use", {"item": "herbal_salve"})
    assert state.health == 10


def test_health_starts_at_configured_value(service, repository):
    service.new_game("h7")
    assert repository.require("h7").health == service.world.starting["health"]
