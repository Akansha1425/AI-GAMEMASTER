"""Sequential multi-action execution and rollback semantics."""

from conftest import run_turn


def test_two_valid_actions_run_in_order(service):
    service.new_game("a1")
    response = run_turn(service, "a1", "take the oil lamp and go up")
    assert [action.valid for action in response.actions] == [True, True]
    assert response.state.room == "kitchen"
    assert "oil_lamp" in response.state.inventory


def test_stops_at_first_invalid_action(service):
    service.new_game("a2")
    response = run_turn(service, "a2", "take the oil lamp and go north and take the matchbook")
    assert len(response.actions) == 2
    assert response.actions[0].valid is True
    assert response.actions[1].valid is False
    assert response.state.room == "cellar"
    assert "matchbook" not in response.state.inventory


def test_attempted_actions_only(service):
    service.new_game("a3")
    response = run_turn(service, "a3", "go up and go east and go east and go east")
    assert len(response.actions) == 4
    assert [action.valid for action in response.actions] == [True, True, True, False]
    assert response.state.room == "merchant_shop"


def test_second_action_uses_updated_state(service):
    service.new_game("a4")
    response = run_turn(service, "a4", "take the oil lamp and drop the oil lamp")
    assert all(action.valid for action in response.actions)
    assert response.state.inventory == []
    assert "oil_lamp" in repository_room_items(service, "a4", "cellar")


def repository_room_items(service, session_id, room):
    return service.repository.require(session_id).room_items[room]


def test_multi_action_with_invalid_second_does_not_apply_third(service):
    service.new_game("a5")
    response = run_turn(service, "a5", "take the oil lamp and take the oil lamp and go up")
    assert len(response.actions) == 2
    assert response.actions[1].valid is False
    assert response.state.room == "cellar"
    assert response.state.inventory == ["oil_lamp"]


def test_ambiguous_item_requests_clarification(service):
    service.new_game("a6")
    response = run_turn(service, "a6", "take the lamp")
    assert response.needs_clarification is True
    assert response.actions == []
    assert "oil lamp" in response.narration.lower()
    assert "storm lantern" in response.narration.lower()
