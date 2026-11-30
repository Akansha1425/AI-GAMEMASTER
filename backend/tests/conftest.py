"""Shared fixtures for deterministic engine, API and persistence tests."""

from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai.narrator import MockNarrator  # noqa: E402
from app.ai.parser import MockParser  # noqa: E402
from app.config import Settings  # noqa: E402
from app.core.action_executor import ActionExecutor  # noqa: E402
from app.core.game_service import GameService  # noqa: E402
from app.core.rule_engine import RuleEngine  # noqa: E402
from app.core.world_loader import load_world  # noqa: E402
from app.models.actions import Action  # noqa: E402
from app.persistence.repository import GameRepository  # noqa: E402


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        mock_llm=True,
        world_file=ROOT / "world.yaml",
        database_path=tmp_path / "game.db",
    )


@pytest.fixture
def world(settings: Settings):
    return load_world(settings.world_file)


@pytest.fixture
def repository(settings: Settings) -> GameRepository:
    return GameRepository(settings.database_url)


@pytest.fixture
def service(settings: Settings, world, repository: GameRepository) -> GameService:
    return GameService(world, repository, MockParser(settings), MockNarrator(), settings)


@pytest.fixture
def engine(world):
    return RuleEngine(world), ActionExecutor(world)


def run_turn(service: GameService, session_id: str, text: str):
    return asyncio.run(service.process_turn(session_id, text))


def teleport(repository: GameRepository, session_id: str, room: str):
    state = repository.require(session_id)
    state.room = room
    repository.save(state)
    return state


def give_item(repository: GameRepository, session_id: str, item_id: str):
    """Test helper that moves an item into inventory without duplicating it."""
    state = repository.require(session_id)
    for room_items in state.room_items.values():
        if item_id in room_items:
            room_items.remove(item_id)
    state.stock.pop(item_id, None)
    if item_id in state.consumed_items:
        state.consumed_items.remove(item_id)
    if item_id in state.spent_keys:
        state.spent_keys.remove(item_id)
    if item_id not in state.inventory:
        state.inventory.append(item_id)
    repository.save(state)
    return state


def set_flag(repository: GameRepository, session_id: str, flag: str, value=True):
    state = repository.require(session_id)
    state.flags[flag] = value
    repository.save(state)
    return state


@dataclass(frozen=True)
class AttemptResult:
    """Uniform test result for both rejected and executed actions."""

    valid: bool
    reason: str | None
    message: str = ""


def apply_action(
    world,
    repository: GameRepository,
    session_id: str,
    action_type: str,
    args: dict,
):
    """Apply one action directly through the deterministic engine."""
    state = repository.require(session_id)
    action = Action(type=action_type, args=args)  # type: ignore[arg-type]
    validation = RuleEngine(world).validate(action, state)
    if not validation.valid:
        return state, AttemptResult(False, validation.reason, validation.reason or "")
    new_state, outcome = ActionExecutor(world).execute(action, state)
    repository.save(new_state)
    return new_state, AttemptResult(True, None, outcome.message)
