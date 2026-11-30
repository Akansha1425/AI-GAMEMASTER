"""Orchestrates parser → validator → executor → narrator → persistence."""

from __future__ import annotations

import asyncio
import json
from time import perf_counter
from typing import Any

from ..ai.llm_client import LLMInvalidResponse, LLMUnavailable
from ..ai.schemas import sanitize_text
from ..config import Settings
from ..logging.game_logger import get_logger
from ..models.actions import ActionResult, ParseResult
from ..models.responses import TurnResponse
from ..persistence.repository import GameRepository, SessionNotFound
from .action_executor import ActionExecutor, Outcome
from .invariant_checker import InvariantError, check_invariants
from .rule_engine import RuleEngine
from .state_manager import clone_state, create_initial_state, to_state_view
from .world_loader import World

logger = get_logger(__name__)


def _bounded_details(details: dict[str, Any]) -> dict[str, str]:
    """Serialise engine facts for the inspector without dumping large payloads."""
    result: dict[str, str] = {}
    for key, value in list(details.items())[:8]:
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        result[key] = str(text)[:300]
    return result


class SnapshotNotFound(LookupError):
    """Raised when a requested manual save slot does not exist."""


class GameService:
    def __init__(
        self,
        world: World,
        repository: GameRepository,
        parser,
        narrator,
        settings: Settings,
    ) -> None:
        self.world = world
        self.repository = repository
        self.parser = parser
        self.narrator = narrator
        self.settings = settings
        self.rules = RuleEngine(world)
        self.executor = ActionExecutor(world)
        self._turn_locks: dict[str, asyncio.Lock] = {}

    def new_game(self, session_id: str):
        state = create_initial_state(session_id, self.world)
        check_invariants(state, self.world)
        self.repository.save(state)
        return state

    def get_state(self, session_id: str):
        return self.repository.require(session_id)

    def save_snapshot(self, session_id: str, slot: str):
        state = self.repository.require(session_id)
        self.repository.save_snapshot(session_id, slot, state)
        return state

    def load_snapshot(self, session_id: str, slot: str):
        state = self.repository.load_snapshot(session_id, slot)
        if state is None:
            raise SnapshotNotFound(f"No save in slot '{slot}' for session '{session_id}'")
        check_invariants(state, self.world)
        self.repository.save(state)
        return state

    def _debug_base(self, turn: int, player_input: str, ended: bool = False) -> dict[str, Any]:
        """One complete, additive debug shape for every turn response."""
        return {
            "mode": self.settings.mode,
            "model": self.settings.llm_model if not self.settings.mock_llm else "mock-parser",
            "turn": turn,
            "input": sanitize_text(player_input, self.settings.max_player_input_chars),
            "raw_parser_response": None,
            "parsed_actions": [],
            "action_results": [],
            "engine_results": [],
            "parser_latency_s": 0.0,
            "engine_latency_s": 0.0,
            "narrator_latency_s": 0.0,
            "model_latency_s": 0.0,
            "total_latency_s": 0.0,
            "parser_error": None,
            "needs_clarification": False,
            "narration": "",
            "ended": ended,
        }

    async def process_turn(self, session_id: str, player_input: str) -> TurnResponse:
        started = perf_counter()
        lock = self._turn_locks.setdefault(session_id, asyncio.Lock())
        async with lock:
            response = await self._process_turn(session_id, player_input)
        if response.debug is not None:
            response.debug["total_latency_s"] = round(perf_counter() - started, 4)
        return response

    async def _process_turn(self, session_id: str, player_input: str) -> TurnResponse:
        before = self.repository.require(session_id)

        if before.status != "playing":
            narration = (
                f"This story has already ended ({before.status}). "
                "Start a new game to play again."
            )
            ended_debug = self._debug_base(before.turn_count, player_input, ended=True)
            ended_debug["narration"] = narration
            return TurnResponse(
                narration=narration,
                actions=[],
                needs_clarification=False,
                state=to_state_view(before),
                debug=ended_debug,
            )

        parse_started = perf_counter()
        parse_error: str | None = None
        try:
            parsed = await self.parser.parse(player_input, before, self.world)
        except LLMInvalidResponse as exc:
            parse_error = str(exc)
            parsed = ParseResult(
                actions=[],
                needs_clarification=True,
                clarification_question="I couldn't understand that command. Could you rephrase it?",
            )
        except LLMUnavailable:
            # Model failure never reaches the executor or persistence.
            raise
        parser_latency = perf_counter() - parse_started
        parsed.parser_latency_s = round(parser_latency, 4)

        debug = self._debug_base(before.turn_count + 1, player_input)
        debug.update(
            {
                "raw_parser_response": parsed.raw_response,
                "parsed_actions": [action.model_dump() for action in parsed.actions],
                "parser_latency_s": round(parser_latency, 4),
                "parser_error": parse_error,
                "model_latency_s": parsed.model_latency_s,
            }
        )

        if parsed.needs_clarification or not parsed.actions:
            question = parsed.clarification_question or "Could you rephrase that command?"
            debug["needs_clarification"] = True
            debug["narration"] = question
            return TurnResponse(
                narration=question,
                actions=[],
                needs_clarification=True,
                state=to_state_view(before),
                debug=debug,
            )

        working = clone_state(before)
        working.turn_count += 1
        action_results: list[ActionResult] = []
        outcomes: list[Outcome] = []

        engine_started = perf_counter()
        for action in parsed.actions[: self.settings.max_actions_per_turn]:
            validation = self.rules.validate(action, working)
            if not validation.valid:
                reason = validation.reason or "That action is not allowed."
                action_results.append(
                    ActionResult(
                        type=action.type, args=dict(action.args), valid=False, reason=reason
                    )
                )
                outcomes.append(Outcome(kind="rejected", message=reason))
                break
            snapshot = clone_state(working)
            try:
                working, outcome = self.executor.execute(action, working)
            except InvariantError as exc:
                logger.error("Invariant failure rolled back action: %s", exc)
                working = snapshot
                reason = "That action was rolled back by an internal safety check."
                action_results.append(
                    ActionResult(type=action.type, args=dict(action.args), valid=False, reason=reason)
                )
                outcomes.append(Outcome(kind="rejected", message=reason))
                break
            action_results.append(
                ActionResult(type=action.type, args=dict(action.args), valid=True, reason=None)
            )
            outcomes.append(outcome)
        engine_latency = perf_counter() - engine_started

        check_invariants(working, self.world)
        if hasattr(self.narrator, "last_model_latency_s"):
            self.narrator.last_model_latency_s = 0.0
        narration = await self.narrator.narrate(outcomes, before, working)
        # Persist only after narration succeeds; model failures leave state untouched.
        self.repository.save(working)

        narrator_latency = float(getattr(self.narrator, "last_model_latency_s", 0.0))
        debug["engine_latency_s"] = round(engine_latency, 4)
        debug["narrator_latency_s"] = round(narrator_latency, 4)
        debug["action_results"] = [result.model_dump() for result in action_results]
        debug["engine_results"] = [
            {
                "kind": outcome.kind,
                "message": outcome.message,
                "details": _bounded_details(outcome.details),
            }
            for outcome in outcomes
        ]
        debug["model_latency_s"] = round(parsed.model_latency_s + narrator_latency, 4)
        debug["narration"] = narration
        return TurnResponse(
            narration=narration,
            actions=action_results,
            needs_clarification=False,
            state=to_state_view(working),
            debug=debug,
        )


def build_service(settings: Settings) -> GameService:
    """Compose the application service from environment configuration."""
    from ..ai.narrator import create_narrator
    from ..ai.parser import create_parser
    from .world_loader import load_world

    world = load_world(settings.world_file)
    repository = GameRepository(settings.database_url)
    parser = create_parser(settings, world)
    narrator = create_narrator(settings)
    logger.info(
        "World '%s' loaded with %d rooms, %d items; mode=%s model=%s",
        world.title,
        len(world.rooms),
        len(world.items),
        settings.mode,
        settings.llm_model,
    )
    return GameService(world, repository, parser, narrator, settings)
