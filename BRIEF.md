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
- Optional turn inspector showing parser latency, engine latency, raw proposal and
  whether each action was accepted or rejected.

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
- Git history with staged milestones.
- Docker and Make setup.
- Documentation: `README.md`, `BRIEF.md`, `DECISIONS.md`, `AI_LOG.md`, `eval/README.md`, `RULES.md`.
- Final ZIP produced by `scripts/make_zip.py`.

## Verification summary

- 132 pytest tests pass, including regression and full-state adversarial tests.
- 60 sample turns: action accuracy 1.000, state match 1.000.
- 0 invariant violations across 83 evaluated turns.
- 24-command winning walkthrough reaches `won` (includes rosebush discovery).
- API smoke run reaches `won` in mock mode; production Vite build succeeds.
- Browser-verified UI: startup, rejected-action feedback, successful turn, state update
  and turn inspector; no console errors.
