"""Reproducible evaluator for THE LOST BEACON.

Runs scripted sessions through the same GameService used by the API. By default
it uses MOCK_LLM=1 so results are deterministic and need no Ollama model. Set
EVAL_USE_LLM=1 to measure the configured local model instead.
"""

from __future__ import annotations

import asyncio
import json
import os
import platform
import sys
import tempfile
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai.narrator import MockNarrator, create_narrator  # noqa: E402
from app.ai.parser import MockParser, create_parser  # noqa: E402
from app.config import Settings  # noqa: E402
from app.core.game_service import GameService  # noqa: E402
from app.core.invariant_checker import check_invariants  # noqa: E402
from app.persistence.repository import GameRepository  # noqa: E402
from metrics import accuracy, count_violations, latency_metrics  # noqa: E402

EVAL_DIR = ROOT / "eval"
USE_LLM = os.getenv("EVAL_USE_LLM", "0") == "1"


def load_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip() and not line.startswith("#")]


def build_service(settings: Settings, world) -> tuple[GameService, GameRepository]:
    repository = GameRepository(settings.database_url)
    if USE_LLM:
        from app.ai.llm_client import LLMClient

        client = LLMClient(
            settings.llm_base_url, settings.llm_model, settings.llm_api_key,
            settings.llm_timeout, settings.llm_temperature, settings.llm_max_tokens,
        )
        parser = create_parser(settings, world, client)
        narrator = create_narrator(settings, client)
    else:
        parser = MockParser(settings)
        narrator = MockNarrator()
    return GameService(world, repository, parser, narrator, settings), repository


async def evaluate_session(
    service: GameService,
    repository: GameRepository,
    session: dict,
    suite: str,
) -> tuple[list[dict], list[float]]:
    session_id = session["id"]
    service.new_game(session_id)
    cases: list[dict] = []
    latencies: list[float] = []
    for turn_index, turn in enumerate(session["turns"], start=1):
        started = perf_counter()
        response = await service.process_turn(session_id, turn["input"])
        elapsed = perf_counter() - started
        state = repository.require(session_id)
        invariant_ok = True
        invariant_error = None
        try:
            check_invariants(state, service.world)
        except Exception as exc:  # noqa: BLE001 - evaluator records failures
            invariant_ok = False
            invariant_error = str(exc)

        parsed = (response.debug or {}).get("parsed_actions", [])
        action_results = (response.debug or {}).get("action_results", [])
        expected_actions = turn.get("expected_actions", [])
        expected_state = turn.get("expected_state", {})
        expected_clarification = bool(turn.get("needs_clarification", False))
        state_snapshot = state.model_dump()
        state_correct = all(
            state_snapshot.get(key) == value for key, value in expected_state.items()
        )
        cases.append(
            {
                "suite": suite,
                "session": session_id,
                "turn": turn_index,
                "input": turn["input"],
                "expected_actions": expected_actions,
                "parsed_actions": parsed,
                "attempted_actions": action_results,
                "action_correct": parsed == expected_actions
                and response.needs_clarification == expected_clarification,
                "expected_state": expected_state,
                "actual_state": {
                    key: state_snapshot.get(key) for key in expected_state
                },
                "state_correct": state_correct if expected_state else None,
                "invariant_ok": invariant_ok,
                "invariant_error": invariant_error,
                "latency_s": round(elapsed, 6),
            }
        )
        latencies.append(elapsed)
    return cases, latencies


async def run_walkthrough(service: GameService, repository: GameRepository) -> dict:
    lines = [
        line.strip()
        for line in (EVAL_DIR / "walkthrough.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    service.new_game("walkthrough")
    for command in lines:
        await service.process_turn("walkthrough", command)
        check_invariants(repository.require("walkthrough"), service.world)
    final = repository.require("walkthrough")
    return {
        "commands": len(lines),
        "won": final.status == "won" and service.world.win_satisfied(final.room, final.flags),
        "final_room": final.room,
        "final_status": final.status,
        "final_flags": final.flags,
        "final_health": final.health,
        "final_coins": final.coins,
    }


async def main() -> None:
    from app.core.world_loader import load_world

    settings = Settings(
        mock_llm=not USE_LLM,
        world_file=ROOT / "world.yaml",
        database_path=Path(tempfile.gettempdir()) / "ai_game_master_eval.db",
    )
    world = load_world(settings.world_file)
    # Each run starts from an empty evaluation database.
    (Path(tempfile.gettempdir()) / "ai_game_master_eval.db").unlink(missing_ok=True)
    service, repository = build_service(settings, world)

    sample_sessions = load_jsonl(EVAL_DIR / "sample_sessions.jsonl")
    custom_sessions = load_jsonl(EVAL_DIR / "custom_sessions.jsonl")

    sample_cases: list[dict] = []
    sample_latencies: list[float] = []
    for session in sample_sessions:
        cases, latencies = await evaluate_session(service, repository, session, "sample")
        sample_cases.extend(cases)
        sample_latencies.extend(latencies)

    custom_cases: list[dict] = []
    for session in custom_sessions:
        cases, _ = await evaluate_session(service, repository, session, "custom")
        custom_cases.extend(cases)

    walkthrough = await run_walkthrough(service, repository)
    all_cases = sample_cases + custom_cases

    results = {
        "model": settings.llm_model,
        "eval_mode": "llm" if USE_LLM else "mock",
        "hardware": f"{platform.platform()} | {os.getenv('PROCESSOR_IDENTIFIER', 'unknown CPU')}",
        "action_accuracy": accuracy(sample_cases, "action_correct"),
        "rule_violations": count_violations(all_cases),
        "state_match": accuracy(
            [case for case in sample_cases if case["state_correct"] is not None], "state_correct"
        ),
        "walkthrough_won": walkthrough["won"],
        "latency_s": latency_metrics(sample_latencies),
        "cases": all_cases,
        "deterministic": {
            "description": "Invariant checks after every evaluated turn; no model involvement in transitions.",
            "turns_checked": len(all_cases),
            "invariant_failures": count_violations(all_cases),
            "actions_validated": sum(len(case["attempted_actions"]) for case in all_cases),
            "walkthrough": walkthrough,
        },
        "parser": {
            "description": "Action accuracy and state match are measured from the 60-turn sample suite.",
            "mode": settings.mode,
            "sample_turns": len(sample_cases),
            "action_accuracy": accuracy(sample_cases, "action_correct"),
            "state_match": accuracy(
                [case for case in sample_cases if case["state_correct"] is not None], "state_correct"
            ),
        },
        "custom": {
            "sessions": len(custom_sessions),
            "turns": len(custom_cases),
            "invariant_failures": count_violations(custom_cases),
        },
        "notes": [
            "Latencies are wall-clock measurements of GameService.process_turn on this machine.",
            "MOCK_LLM mode uses the deterministic parser; no fabricated LLM accuracy is reported.",
            "Rule violations count invariant failures, not ordinary rejected player actions.",
        ],
    }
    output = ROOT / "eval_results.json"
    output.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Evaluated {len(sample_cases)} sample turns and {len(custom_cases)} custom turns")
    print(f"action_accuracy={results['action_accuracy']:.3f} state_match={results['state_match']:.3f}")
    print(f"rule_violations={results['rule_violations']} walkthrough_won={results['walkthrough_won']}")
    print(f"latency_s={results['latency_s']}")
    print(f"Wrote {output.relative_to(ROOT)}")


if __name__ == "__main__":
    asyncio.run(main())
