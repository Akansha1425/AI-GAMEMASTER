"""Orchestrates parser → validator → executor → narrator → persistence."""

from __future__ import annotations

from time import perf_counter

from ..ai.llm_client import LLMInvalidResponse, LLMUnavailable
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
        self.repository.save(state)
        return state

    async def process_turn(self, session_id: str, player_input: str) -> TurnResponse:
        before = self.repository.require(session_id)

        if before.status != "playing":
            return TurnResponse(
                narration=f"This story has already ended ({before.status}). Start a new game to play again.",
                actions=[],
                needs_clarification=False,
                state=to_state_view(before),
                debug={"mode": self.settings.mode, "turn": before.turn_count, "ended": True},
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

        debug: dict[str, object] = {
            "mode": self.settings.mode,
            "model": self.settings.llm_model if not self.settings.mock_llm else "mock-parser",
            "turn": before.turn_count + 1,
            "raw_parser_response": parsed.raw_response,
            "parsed_actions": [action.model_dump() for action in parsed.actions],
            "parser_latency_s": round(parser_latency, 4),
            "engine_latency_s": 0.0,
            "parser_error": parse_error,
        }

        if parsed.needs_clarification or not parsed.actions:
            question = parsed.clarification_question or "Could you rephrase that command?"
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
        narration = await self.narrator.narrate(outcomes, before, working)
        # Persist only after narration succeeds; model failures leave state untouched.
        self.repository.save(working)

        debug["engine_latency_s"] = round(engine_latency, 4)
        debug["action_results"] = [result.model_dump() for result in action_results]
        debug["mode"] = self.settings.mode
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
