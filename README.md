# AI Game Master — THE LOST BEACON

A natural-language text adventure where a local AI interprets and narrates, but **never decides the rules**. The backend is authoritative: every proposed action is validated by deterministic Python code, applied to a typed state model, checked against global invariants, and persisted in SQLite.

> **AI suggests → Backend validates → Rule engine decides → State store persists → AI narrates**

---

## Overview

**THE LOST BEACON** is a complete, playable text adventure demonstrating a safe boundary between an LLM and game logic. Players type natural-language commands; a local Ollama model (or deterministic mock) proposes structured actions; the backend validates, executes, and narrates only from validated outcomes.

**Key features:**
- 8 connected rooms, 12 unique items, 2 key-locked doors, 1 shopkeeper
- Natural-language input with multi-action turn support
- Deterministic mock mode for CI and offline play
- Local Ollama mode (tested with `qwen3:4b`)
- React + TypeScript UI with turn inspector showing proposal → decision
- Full test coverage: 148 backend tests, 17 frontend tests
- Evaluation suite: 60 sample turns, 68 custom edge cases, 24-command winning walkthrough

---

## Architecture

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

**Safety guarantees:**
- The LLM never writes state, coins, health, flags, or inventory directly
- Parser output is schema-validated; unknown actions and extra state-changing fields are rejected before execution
- The executor works on a deep copy; a failed invariant rolls the action back
- State is saved only after parsing, validation, execution, and narration all succeed
- Finished games are immutable
- `MOCK_LLM=1` swaps only the parser and narrator; the same `RuleEngine` and `ActionExecutor` run in both modes

---

## Technology Stack

| Layer | Technology |
|-------|------------|
| Backend | FastAPI, Uvicorn, Pydantic, SQLAlchemy, SQLite, PyYAML, HTTPX |
| AI | Ollama OpenAI-compatible client, strict JSON parser, deterministic mock |
| Rules | `world.yaml` + `RULES.md` (authoritative configuration) |
| Frontend | React 19, Vite, TypeScript, Tailwind CSS, Lucide icons |
| Testing | pytest (148 tests), Vitest (17 tests) |
| Evaluation | Custom Python evaluator (`eval/`) |
| Packaging | Docker Compose, Makefile, reproducible ZIP script |

---

## Quick Start

### Option A — Deterministic Mock Mode (no model required)

```bash
python -m pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
set MOCK_LLM=1
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/>.

**PowerShell one-liner:**
```powershell
$env:MOCK_LLM="1"; python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

**With Make (Git Bash / WSL):**
```bash
make run-mock
```

### Option B — Local Ollama Model

```bash
ollama pull qwen3:4b
ollama serve
cp .env.example .env
# leave MOCK_LLM=0
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

`LLM_BASE_URL`, `LLM_MODEL`, timeouts, and retries are configurable in `.env`. No paid or cloud API is used or required.

### Docker

```bash
docker compose up --build
```

The backend image builds the Vite frontend and serves the compiled UI from `http://localhost:8000`. `MOCK_LLM` defaults to `1` inside Compose.

---

## API Contract

### `GET /api/health`
```json
{"ok": true}
```

### `POST /api/new`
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

### `POST /api/turn`
```json
{"session_id": "player-1", "input": "take the oil lamp and go up"}
```

Response includes narration, validated actions, authoritative state, and a complete `debug` object showing the full proposal → decision chain.

Additional endpoints: `GET /api/world`, `GET /api/session`, `POST /api/save`, `POST /api/load`.

---

## Tests & Evaluation

```bash
python -m pytest backend/tests -q
cd frontend && npm test && cd ..
python eval/run_eval.py
```

**Measured results (mock mode, Windows 11, Intel i7-1185G7):**

| Metric | Result |
|--------|--------|
| Backend tests | 174 passed, 1 warning in 12.53 s |
| Frontend tests | 4 files, 17 tests passed in 4.59 s |
| Sample action accuracy (60 turns) | **1.000** |
| Sample state match (53 turns with `expected_state`) | **1.000** |
| Rule violations (128 evaluated turns) | **0** |
| Custom edge-case turns | **68**, 0 invariant failures |
| Winning walkthrough | **won** |
| Mock latency p50 / p90 | **7.21 ms / 8.13 ms** |

**Real-model smoke test (qwen3:4b, 5 turns):**
- All turns returned HTTP 200 with `mode=llm`, `model=qwen3:4b`
- Parser latency: 3.02–4.42 s (mean 3.77 s)
- Narrator latency: 2.37–2.91 s (mean 2.59 s)
- Total turn latency: 5.70–6.96 s (mean 6.37 s)
- Impossible action (`unlock east with tower key`) correctly rejected without state change
- Turn Inspector showed separate parse/narrate/model timings, no console errors

*Mock latency is pipeline wall-clock time, not LLM latency. The real-model test is a smoke test, not a full accuracy benchmark.*

---

## Game Objective

**Start:** Cellar, health 10, coins 5, inventory capacity 5.  
**Win:** Reach the Lantern Room and use the Beacon Crystal with a clean lens and lit lamp.  
**Lose:** Health reaches 0.

Key mechanics:
- Two locked doors: Garden ↔ Tower (Brass Tower Key) and Library ↔ Lantern Room (Lantern Key); keys are consumed on first unlock
- Beacon Lens starts hidden in the Garden rosebush; `look at the rosebush` or `search the rosebush` reveals it
- Dark tower entry costs 2 health unless `lamp_lit`; brass bell costs 1 health
- Elin sells one tower key for 4 coins, buys items back at floor(price × 0.5)
- Complete winning route in `eval/walkthrough.txt`

---

## Documentation

| Document | Description |
|----------|-------------|
| [BRIEF.md](BRIEF.md) | Product brief: problem, solution, core features, world, safety principle |
| [DECISIONS.md](DECISIONS.md) | Architecture decisions log with context, trade-offs, and consequences |
| [AI_LOG.md](AI_LOG.md) | Honest AI development log: mistakes found, fixes, verification, real-model testing |

---

## Demo Video

A demo video is available in the repository: [`ai game master.mp4`](ai%20game%20master.mp4)

---

## ## Author

**Akansha Bibishan Zambare**

GitHub: [@Akansha1425](https://github.com/Akansha1425)