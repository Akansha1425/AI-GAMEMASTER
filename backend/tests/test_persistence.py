"""SQLite persistence, restart safety and session isolation."""

from conftest import run_turn


def _build_service(settings, world):
    from app.ai.narrator import MockNarrator
    from app.ai.parser import MockParser
    from app.core.game_service import GameService
    from app.persistence.repository import GameRepository

    repository = GameRepository(settings.database_url)
    return GameService(world, repository, MockParser(settings), MockNarrator(), settings), repository


def test_state_survives_service_restart(settings, world, service, repository):
    service.new_game("s1")
    run_turn(service, "s1", "take the oil lamp")
    run_turn(service, "s1", "go up")

    restarted, restarted_repo = _build_service(settings, world)
    state = restarted_repo.require("s1")
    assert state.room == "kitchen"
    assert state.inventory == ["oil_lamp"]
    assert restarted.get_state("s1").turn_count == 2


def test_session_isolation(settings, world, service, repository):
    service.new_game("s2")
    service.new_game("s3")
    run_turn(service, "s2", "take the oil lamp")
    run_turn(service, "s3", "go up")
    assert repository.require("s2").room == "cellar"
    assert repository.require("s3").room == "kitchen"
    assert repository.require("s2").inventory == ["oil_lamp"]
    assert repository.require("s3").inventory == []


def test_new_game_resets_session(settings, world, service, repository):
    service.new_game("s4")
    run_turn(service, "s4", "take the oil lamp")
    run_turn(service, "s4", "go up")
    service.new_game("s4")
    state = repository.require("s4")
    assert state.room == "cellar"
    assert state.inventory == []
    assert state.turn_count == 0


def test_manual_snapshot_survives_restart(settings, world, service, repository):
    service.new_game("s5")
    run_turn(service, "s5", "take the oil lamp")
    service.save_snapshot("s5", "checkpoint")
    run_turn(service, "s5", "drop the oil lamp")

    restarted, restarted_repo = _build_service(settings, world)
    restored = restarted.load_snapshot("s5", "checkpoint")
    assert restored.inventory == ["oil_lamp"]
    assert restarted_repo.require("s5").inventory == ["oil_lamp"]


def test_state_json_contains_internal_bookkeeping(settings, world, service, repository):
    service.new_game("s6")
    state = repository.require("s6")
    payload = state.model_dump_json()
    assert "room_items" in payload
    assert "spent_keys" in payload
    assert "turn_count" in payload
