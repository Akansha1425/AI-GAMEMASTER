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
| Tests | 148 pytest tests covering engine, parser, API, persistence, security, regressions and invariants; 17 Vitest tests across 4 files |
| Evaluation | 60 sample turns, 68 custom turns, 24-command winning walkthrough, measured mock `eval_results.json` |
| Delivery | Git history, Makefile, Docker files, `.env.example`, browser evidence, demo script, and a reproducible ZIP script |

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
    "input": "take the oil lamp and go up",
    "raw_parser_response": null,
    "parsed_actions": [
      {"type": "take", "args": {"item": "oil_lamp"}},
      {"type": "move", "args": {"direction": "up"}}
    ],
    "action_results": [
      {"type": "take", "args": {"item": "oil_lamp"}, "valid": true, "reason": null},
      {"type": "move", "args": {"direction": "up"}, "valid": true, "reason": null}
    ],
    "engine_results": [
      {"kind": "take", "message": "You take the Oil Lamp.", "details": {}},
      {"kind": "move", "message": "You go up.", "details": {}}
    ],
    "parser_latency_s": 0.0012,
    "engine_latency_s": 0.0004,
    "narrator_latency_s": 0.0,
    "model_latency_s": 0.0,
    "total_latency_s": 0.0018,
    "parser_error": null,
    "needs_clarification": false,
    "narration": "You take the Oil Lamp. You go up.",
    "ended": false
  }
}
```

`debug` is additive; strict clients may ignore it. Every turn branch — accepted,
clarification, rejection and already-ended — returns this same complete shape.
It contains no API keys or secrets. The UI uses it for its turn inspector.
Additional endpoints: `GET /api/world`, `GET /api/session`, `POST /api/save`
and `POST /api/load`.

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
  tests/                    148 pytest cases
frontend/
  src/
    api.ts                  typed API client
    hooks/useGame.ts        all async state orchestration
    components/             header, status panel, chronicle, input, turn inspector
    types.ts                API types
  dist/                     compiled UI (built artifact, included in ZIP)
eval/
  sample_sessions.jsonl     5 sessions × 12 turns
  custom_sessions.jsonl     6 edge-case sessions × 68 turns
  walkthrough.txt           24-command winning route
  run_eval.py               evaluator
  metrics.py                accuracy, invariant and latency helpers
eval_results.json           measured results from the final run
evidence/                   browser screenshots from the laptop-resolution UI check
DEMO_SCRIPT.md              manual walkthrough and verification script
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

Actual command output from the final code in mock mode (Windows 11, Intel i7-1185G7):

```text
python -m pytest backend/tests -q
174 passed, 1 warning in 12.53s

cd frontend && npm test
Test Files  4 passed (4)
Tests       17 passed (17)
Duration    4.59s

python eval/run_eval.py
Evaluated 60 sample turns and 68 custom turns
action_accuracy=1.000 state_match=1.000
rule_violations=0 walkthrough_won=True
latency_s={'p50': 0.007212, 'p90': 0.008128, 'early_avg': 0.007518, 'late_avg': 0.006546}
```

| Metric | Result |
|---|---:|
| Sample action accuracy (60 turns) | **1.000** |
| Sample state match (53 turns with `expected_state`) | **1.000** |
| Rule violations (128 evaluated turns) | **0** |
| Custom edge-case turns | **68**, 0 invariant failures |
| Winning walkthrough | **won** |
| Mock latency p50 / p90 | **7.21 ms / 8.13 ms** |
| Mock latency early / late avg (first/last 10) | **7.52 ms / 6.55 ms** |

The exact Makefile prerequisite commands were also run directly (without `make`):
`python -m pip install -r requirements.txt`, `cd frontend && npm install`, and
`cd frontend && npm run build`. `npm audit` reports **0 vulnerabilities** after the
Vitest upgrade. Evaluation latency is the measured wall-clock time of
`GameService.process_turn` in `MOCK_LLM=1`; it is **mock pipeline latency, not real
LLM latency**. Full per-turn evidence is in `eval_results.json`. `eval/README.md`
explains the methodology and `EVAL_USE_LLM=1`.

### Real model smoke test

With `MOCK_LLM=0`, `qwen3:4b` pulled in Ollama 0.40.19 and the OpenAI-compatible
endpoint at `http://localhost:11434/v1`, five real turns all returned HTTP 200:
`look`, `I want to pick up the oil lamp`, `check my inventory`, `go up`, and the
impossible `unlock east with tower key`. Every response had `mode=llm`,
`model=qwen3:4b`, valid parser JSON and deterministic validated actions; the
impossible action was rejected without state change.

| Real Qwen3 metric (5 turns) | Min | Max | Mean |
|---|---:|---:|---:|
| Parser latency | 3.0191 s | 4.4215 s | 3.7705 s |
| Narrator latency | 2.3704 s | 2.9099 s | 2.5922 s |
| Total turn latency | 5.6992 s | 6.9600 s | 6.3732 s |

These are real-model latency measurements from this machine, not accuracy metrics.
The Turn Inspector showed the same mode/model and separate timings with no console
errors (`evidence/real-turn-inspector.png`). The client sends `/no_think` prompts
plus `reasoning_effort=none`, ignores Ollama's internal `reasoning` field, and
sanitizes thinking/fences before anything reaches the UI. This is a smoke test, not
a full LLM accuracy evaluation.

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
| `LLM_API_KEY` | `none` | Placeholder for the local endpoint; do not put real secrets in the repo |
| `MOCK_LLM` | `0` | `1` enables fully deterministic play without a model |
| `EVAL_USE_LLM` | unset | `1` makes evaluation use the configured local model instead of mock |
| `LLM_TIMEOUT` | `25` | Per-request timeout seconds |
| `LLM_TEMPERATURE` | `0.1` | Low variance for structured output |
| `PARSER_MAX_TOKENS` | `256` | Max tokens for the strict parser response |
| `NARRATOR_MAX_TOKENS` | `160` | Max tokens for the narrator's JSON response |
| `LLM_RETRIES` | `1` | Retry count for local model requests |
| `DATABASE_PATH` | `data/game.db` | SQLite file |
| `WORLD_FILE` | `world.yaml` | Authoritative world config |
| `MAX_PLAYER_INPUT_CHARS` | `500` | Request-body input limit |
| `MAX_ACTIONS_PER_TURN` | `8` | Hard cap on one turn |

---

## 9. Packaging

```bash
python scripts/make_zip.py
```

The script writes `ai-master-submission.zip.tmp` first, verifies its CRC, size,
required entries, required directories and forbidden entries, and only then replaces
`ai-master-submission.zip`. It includes the Git repository and built frontend,
excludes runtime databases/logs and `node_modules`, and fails above 25 MB.

---

## 10. Browser verification and demo

The built UI was checked in Chrome at a 912 × 670 CSS-pixel laptop viewport
(device pixel ratio 1.25). Verified flows: startup/session restore, New Game, Save,
Load including the expected "no save" error, Enter submission, loading indicator,
command history with Up/Down, suggestion chips, story chronology, invalid-input
error alert, clarification, rejected action with authoritative state, accepted multi-
action turn, Turn Inspector, win and loss screens, panel toggles, and no horizontal
document overflow. Screenshots and a network/console record are in `evidence/`
(`browser-check.md`, `turn-inspector.png`, `won.png`, `lost.png`).

The two console errors observed during this run were the intentionally triggered
`POST /api/load` 404 (no save yet) and `POST /api/turn` 400 (501-character input);
no unexpected console errors were seen. `DEMO_SCRIPT.md` gives the exact manual
commands and expected results. Real-model Turn Inspector evidence is in
`evidence/real-model-check.md` and `evidence/real-turn-inspector.png`.

---

## 11. Honest constraints

- No PeopleHum starter files were provided; the world and all tests/evals are original.
- Real Qwen3 verification was a five-command smoke test on this machine, not a
  full accuracy benchmark; results vary with Ollama version and hardware.
- AI mistakes found during development and their fixes are recorded in `AI_LOG.md`.
- No AI-generated usage hours or fabricated evaluation numbers are reported.
