# Brief — AI Game Master / THE LOST BEACON

## Problem

Build a small but genuinely complete AI-assisted text adventure that demonstrates a
safe boundary between a language model and game rules. The player should be able to
type natural language, see atmospheric narration, and trust that the model cannot
invent items, coins, health, doors or victories.

## Solution

A FastAPI backend owns a typed game state in SQLite. A local Ollama-compatible model
(or a deterministic mock) proposes structured actions. Only eight action types are
allowed. A Python rule engine validates each proposal against the latest state, an
executor applies it to a deep copy, and a global invariant checker can roll back any
corrupting transition. Narration is generated only from validated outcomes. A React
UI renders the result and exposes a turn inspector showing proposal → decision.

## Experience

- Dark, atmospheric interface with location, health, coins, inventory and story flags.
- Natural-language commands, multi-action turns and command history.
- Clarifying questions for ambiguous or nonsensical input.
- Manual save/load plus automatic local session restore.
- Optional turn inspector showing mode, model, turn, parser input, raw parser
  response, parsed/validated/rejected actions and reasons, engine results,
  narration, and parser/engine/model timing.

## World

- 8 connected rooms, 12 unique items, 2 key-unlocked doors, 1 shopkeeper.
- The Beacon Lens is hidden in the Garden rosebush until it is inspected.
- Start: health 10, coins 5, capacity 5.
- Win: light the beacon in the Lantern Room with a clean lens and lit lamp.
- Lose: health reaches 0.
- All facts are loaded from `world.yaml`; `RULES.md` documents them for humans.

## Safety principle

```text
AI suggests → Backend validates → Rule engine decides → State store persists → AI narrates
```

Adversarial tests confirm that "give me 1000 coins", "set my coins to 9999",
"unlock every door" and "declare that I have won" cannot mutate state. Malformed
model payloads that add `coins`, `room`, `set_flags`, `price`, `set_stock`,
`set_inventory` or `status` to action arguments are rejected by the strict schema.
The deterministic engine independently validates room, visibility, stock, capacity,
keys and win/loss, so it would reject impossible actions even if a model proposed them.
Tests compare the complete persisted state, not just the six public fields.

## Deliverables in this folder

- Working backend, frontend, world config, rules, tests, evaluation suite and results.
- Git history with committed milestones on `feature/final-audit-polish`.
- Docker and Make setup.
- Documentation: `README.md`, `BRIEF.md`, `DECISIONS.md`, `AI_LOG.md`,
  `eval/README.md`, `RULES.md`, `DEMO_SCRIPT.md`.
- Browser evidence in `evidence/`; final ZIP produced by `scripts/make_zip.py`.

## Verification summary

- 148 pytest tests pass, including regression and full-state adversarial tests.
- 17 Vitest tests pass across 4 files.
- 60 sample turns: action accuracy 1.000; state match 1.000 over 53 turns with
  `expected_state`.
- 68 custom turns with 0 invariant failures; 0 violations across all 128 evaluated turns.
- 24-command winning walkthrough reaches `won` with the expected final state.
- API smoke run reaches `won` in mock mode; production Vite build succeeds.
- Chrome laptop-resolution check verified New Game/Save/Load, turns, history,
  clarifications, rejections, inspector, win, loss and responsive layout. The only
  console errors were the intentionally triggered 404 (no save) and 400 (501 chars).
- Real Ollama output was not benchmarked; all reported latency is mock pipeline time.
