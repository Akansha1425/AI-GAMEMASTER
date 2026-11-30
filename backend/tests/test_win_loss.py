"""Win, loss and ended-game protection."""

from conftest import apply_action, give_item, run_turn, teleport


def test_full_walkthrough_wins(service):
    service.new_game("w1")
    commands = [
        "take the oil lamp", "up", "take the matchbook", "use the oil lamp",
        "drop the matchbook", "east", "east", "buy tower key", "west", "north",
        "search the rosebush", "take the beacon lens", "unlock east with tower key", "east",
        "take the beacon crystal", "west", "south", "up", "take lantern key",
        "take lens cloth", "use lens cloth", "unlock up with lantern key", "up",
        "use beacon crystal",
    ]
    responses = [run_turn(service, "w1", command) for command in commands]
    final = responses[-1]
    assert final.state.status == "won"
    assert final.state.health == 10
    assert final.state.coins == 1
    assert final.state.flags["beacon_lit"] is True


def test_losing_by_bell(service, world, repository):
    service.new_game("w2")
    teleport(repository, "w2", "tower")
    state = repository.require("w2")
    state.health = 1
    repository.save(state)
    _, outcome = apply_action(world, repository, "w2", "use", {"item": "brass_bell"})
    assert repository.require("w2").status == "lost"
    assert "strength gives out" in outcome.message.lower()


def test_no_action_after_win(service, repository):
    service.new_game("w3")
    state = repository.require("w3")
    state.room = "lantern_room"
    state.flags["beacon_lit"] = True
    state.status = "won"
    repository.save(state)
    before = repository.require("w3")
    response = run_turn(service, "w3", "take the oil lamp")
    after = repository.require("w3")
    assert response.actions == []
    assert "already ended" in response.narration.lower()
    assert before.model_dump() == after.model_dump()


def test_no_action_after_loss(service, repository):
    service.new_game("w4")
    state = repository.require("w4")
    state.health = 0
    state.status = "lost"
    repository.save(state)
    response = run_turn(service, "w4", "go up")
    assert response.actions == []
    assert response.state.status == "lost"


def test_win_requires_both_room_and_flag(service, repository):
    service.new_game("w5")
    state = repository.require("w5")
    state.flags["beacon_lit"] = True
    repository.save(state)
    assert repository.require("w5").status == "playing"
    assert not service.world.win_satisfied(state.room, state.flags)
    state.room = "lantern_room"
    repository.save(state)
    assert service.world.win_satisfied("lantern_room", state.flags)


def test_lamp_flag_survives_dropping_lamp(service, world, repository):
    service.new_game("w6")
    give_item(repository, "w6", "oil_lamp")
    give_item(repository, "w6", "matchbook")
    apply_action(world, repository, "w6", "use", {"item": "oil_lamp"})
    state, _ = apply_action(world, repository, "w6", "drop", {"item": "oil_lamp"})
    assert state.flags["lamp_lit"] is True
    assert "oil_lamp" not in state.inventory
