# AI Game Master — **THE LOST BEACON**

A complete natural-language text adventure where a local AI interprets and narrates,
but **never** decides the rules. The backend is authoritative: every proposed action
is validated by ordinary Python, applied to a typed state model, checked against
global invariants, and persisted in SQLite.

> **AI suggests. Backend validates. Rule engine decides. State store persists. AI narrates.**

---

## 1. What is included

| Area | Included |
|---|---|
| Backend | FastAPI, Uvicorn, Pydantic, SQLAlchemy, SQLite, PyYAML, HTTPX, structured logging |
| AI | Ollama OpenAI-compatible client, strict JSON parser, narrator, deterministic `MOCK_LLM=1` path |
| Rules | `world.yaml` + `RULES.md`; 8 rooms, 12 items, 2 locked doors, 1 shopkeeper, 8 action types |
| Frontend | React 19 + Vite + TypeScript + Tailwind + Lucide, built and served by FastAPI |
| Tests | 132 pytest tests covering engine, parser, API, persistence, security, regressions and invariants; 7 Vitest tests for command-history navigation |
| Evaluation | 60 sample turns, 23 custom turns, 24-command winning walkthrough, real `eval_results.json` |
| Delivery | Git history, Makefile, Docker files, `.env.example`, and a reproducible ZIP script |

No game starter kit was supplied with the assessment. `world.yaml`, `RULES.md`, all
evaluation sessions and the UI were created for this submission. This is stated
explicitly rather than implying otherwise.

---

## 2. Quick start

### Option A — deterministic mock mode (no model required)

```bash
python -m pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
set MOCK_LLM=1
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/>.

PowerShell one-liner:

```powershell
$env:MOCK_LLM="1"; python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

With Make (Git Bash / WSL):

```bash
make run-mock
```

### Option B — local Ollama model

```bash
ollama pull qwen3:4b
ollama serve
cp .env.example .env
# leave MOCK_LLM=0
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

`LLM_BASE_URL`, `LLM_MODEL`, timeouts and retries are configurable in `.env`.
No paid or cloud API is used or required.

### Docker

```bash
docker compose up --build
```

The backend image builds the Vite frontend and serves the compiled UI from
`http://localhost:8000`. `MOCK_LLM` defaults to `1` inside Compose.

---

## 3. API contract

### `GET /api/health`

```json
{"ok": true}
```

### `POST /api/new`

Request:

```json
{"session_id": "player-1"}
```

Response:

```json
{
  "state": {
    "room": "cellar",
    "inventory": [],
    "health": 10,
    "coins": 5,
    "flags": {},
    "status": "playing"
  }
}
```

The state object contains exactly those six required fields. Internal bookkeeping
(room item placement, stock quantities, consumed/spent item ledgers, unlocked doors
and turn count) stays in SQLite and is never trusted from the client.

### `POST /api/turn`

Request:

```json
{"session_id": "player-1", "input": "take the oil lamp and go up"}
```

Response:

```json
{
  "narration": "You take the Oil Lamp. You go up.",
  "actions": [
    {"type": "take", "args": {"item": "oil_lamp"}, "valid": true, "reason": null},
    {"type": "move", "args": {"direction": "up"}, "valid": true, "reason": null}
  ],
  "needs_clarification": false,
  "state": {
    "room": "kitchen",
    "inventory": ["oil_lamp"],
    "health": 10,
    "coins": 5,
    "flags": {},
    "status": "playing"
  },
  "debug": {
    "mode": "mock",
    "model": "mock-parser",
    "turn": 1,
    "parsed_actions": [],
    "action_results": [],
    "parser_latency_s": 0.0012,
    "engine_latency_s": 0.0004
  }
}
```

`debug` is additive; strict clients may ignore it. The UI uses it for its turn
inspector. Additional endpoints: `GET /api/world`, `GET /api/session`,
`POST /api/save` and `POST /api/load`.

### Example with `curl`

```bash
curl -s http://127.0.0.1:8000/api/health
curl -s -X POST http://127.0.0.1:8000/api/new \
  -H "Content-Type: application/json" -d '{"session_id":"demo"}'
curl -s -X POST http://127.0.0.1:8000/api/turn \
  -H "Content-Type: application/json" \
  -d '{"session_id":"demo","input":"take the oil lamp and go up"}'
```

---

## 4. Architecture

```text
Player text (untrusted)
        │
        ▼
 LLMParser / MockParser ──► ParseResult (8 action types only)
        │
        ▼
 RuleEngine.validate() ────► accept or reject with a reason
        │
        ▼
 ActionExecutor.execute() ► typed state mutation + Outcome
        │
        ▼
 check_invariants() ───────► rollback on any violation
        │
        ▼
 LLMNarrator / MockNarrator (sees validated outcomes only)
        │
        ▼
 SQLite commit ────────────► authoritative StateView returned to UI
```

Important properties:

- The LLM never writes state, coins, health, flags or inventory directly.
- Parser output is schema-validated; unknown actions and extra state-changing fields
  (`coins`, `room`, `set_flags`, `price`, `set_stock`, `status`, …) are rejected before execution.
- The executor works on a deep copy; a failed invariant rolls the action back.
- State is saved only after parsing, validation, execution and narration all succeed.
- Finished games are immutable.
- `MOCK_LLM=1` swaps only the parser and narrator. The same `RuleEngine` and
  `ActionExecutor` run in both modes.

### World facts

All world facts live in `world.yaml` and are validated on load: room count, item
count, reciprocal locked doors, declared flags, portability, prices, stock
quantities, scenery features, hidden-item consistency and starting values.
`RULES.md` is the human-readable companion. The Python engine contains no
hardcoded room names, item placements or prices.

### Security boundary

The mock parser rejects direct injection phrases such as “ignore previous
instructions”, “set my coins”, “unlock every door” and “teleport north”. The LLM
parser is constrained by a strict JSON schema and the same eight action types;
unknown keys in `args` are rejected rather than ignored. Regardless of parser
behaviour, the deterministic engine rejects out-of-world items, hidden objects,
wrong-room targets, impossible movement, unaffordable trades, empty stock and
state-changing prompt injection. Tests compare the complete persisted state before
and after malicious input, including malformed model payloads that try to set
coins, flags, stock, inventory, doors or victory.

---

## 5. Project layout

```text
world.yaml                 authoritative game configuration
RULES.md                   human-readable rules
backend/
  app/
    api/                    health, game, sessions, world metadata endpoints
    ai/                     LLM client, prompts, parser, narrator, schemas
    core/                   world loader, rules, executor, invariants, service, state
    logging/                structured JSON-lines game log
    models/                 Action, GameState, StateView, API responses
    persistence/            SQLAlchemy engine, repository, session/snapshot tables
    config.py               environment settings
    main.py                 FastAPI app factory and static UI mount
  tests/                    132 pytest cases
frontend/
  src/
    api.ts                  typed API client
    hooks/useGame.ts        all async state orchestration
    components/             header, status panel, chronicle, input, turn inspector
    types.ts                API types
  dist/                     compiled UI (built artifact, included in ZIP)
eval/
  sample_sessions.jsonl     5 sessions × 12 turns
  custom_sessions.jsonl     6 edge-case sessions × 23 turns
  walkthrough.txt           24-command winning route
  run_eval.py               evaluator
  metrics.py                accuracy, invariant and latency helpers
eval_results.json           measured results from the final run
scripts/make_zip.py         reproducible packaging script
```

The React layer contains **no game logic**: it renders API state, sends text, and
displays API diagnostics.

---

## 6. Tests and evaluation

```bash
python -m pytest backend/tests -q
cd frontend && npm test && cd ..
python eval/run_eval.py
```

Measured on the final code in mock mode (Windows 11, Intel i7-1185G7):

| Metric | Result |
|---|---:|
| pytest | **132 passed** |
| Vitest | **7 passed** |
| Sample action accuracy (60 turns) | **1.000** |
| Sample state match | **1.000** |
| Rule violations (83 evaluated turns) | **0** |
| Winning walkthrough | **won** |
| Latency p50 / p90 | **8.64 ms / 10.28 ms** |
| Latency early / late avg (first/last 10) | **10.67 ms / 7.57 ms** |

Latency is the measured wall-clock time of `GameService.process_turn`; it is not an
estimate. Full per-turn evidence is in `eval_results.json`. `eval/README.md`
explains the methodology and how to run with `EVAL_USE_LLM=1` against a pulled local
model. At verification time Ollama had no models installed, so LLM-mode metrics are
**not** claimed.

---

## 7. Gameplay reference

- Start: Cellar, health 10, coins 5, inventory capacity 5.
- Win: reach the Lantern Room and use the Beacon Crystal with a clean lens and lit lamp.
- Lose: health reaches 0.
- Two locked doors: Garden ↔ Tower (Brass Tower Key) and Library ↔ Lantern Room
  (Lantern Key). Both keys are consumed; doors stay open.
- The Beacon Lens starts hidden in the Garden rosebush. `look at the rosebush` or
  `search the rosebush` reveals it; it cannot be taken before discovery.
- Dark tower entry costs 2 health unless `lamp_lit`; the brass bell costs 1 health.
- Elin sells one tower key for 4 coins and buys items back at floor(price × 0.5).
  `look`, `look at the shop` and `talk to Elin` show the live price/availability slate.
  Haggling is dialogue; prices and stock never change from conversation.

A complete winning route is in `eval/walkthrough.txt`.

---

## 8. Configuration

Copy `.env.example` to `.env`. Key settings:

| Variable | Default | Purpose |
|---|---|---|
| `LLM_BASE_URL` | `http://localhost:11434/v1` | Ollama-compatible endpoint |
| `LLM_MODEL` | `qwen3:4b` | Local model name |
| `MOCK_LLM` | `0` | `1` enables fully deterministic play without a model |
| `LLM_TIMEOUT` | `25` | Per-request timeout seconds |
| `LLM_TEMPERATURE` | `0.1` | Low variance for structured output |
| `PARSER_MAX_TOKENS` | `700` | Max tokens for the strict parser response |
| `NARRATOR_MAX_TOKENS` | `500` | Max tokens for narration |
| `DATABASE_PATH` | `data/game.db` | SQLite file |
| `WORLD_FILE` | `world.yaml` | Authoritative world config |
| `MAX_ACTIONS_PER_TURN` | `8` | Hard cap on one turn |

---

## 9. Packaging

```bash
python scripts/make_zip.py
```

The script writes `ai-master-submission.zip` in the project root, includes the Git
repository and built frontend, excludes runtime databases/logs and `node_modules`,
and fails if the archive would exceed 25 MB.

---

## 10. Honest constraints

- No PeopleHum starter files were provided; the world and all tests/evals are original.
- The local machine had Ollama installed but no pulled models, so real-model output
  was not benchmarked. Mock mode is complete and fully playable.
- AI mistakes found during development and their fixes are recorded in `AI_LOG.md`.
- No AI-generated usage hours or fabricated evaluation numbers are reported.
