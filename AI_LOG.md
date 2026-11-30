# AI Log

This is an honest development log of AI-generated mistakes found during implementation,
how each was detected, and how it was fixed. No hours or tool usage are invented.

## Environment context

- Python 3.14.2 locally; code targets Python 3.11+.
- Node 22.13.0 / npm 10.9.4, 32-bit Windows runtime.
- Ollama installed, but `ollama list` was empty at verification time.
- No PeopleHum starter kit was supplied; `world.yaml`, `RULES.md`, tests, eval
  sessions and frontend were authored during this task.

## Mistakes found and fixed

### 1. Missing SQLAlchemy `create_engine` import

**Symptom:** The first smoke script failed with
`NameError: name 'create_engine' is not defined` when constructing the repository.

**Cause:** `backend/app/persistence/repository.py` called `create_engine` but the
import line only brought in `select`.

**Fix:** Changed the import to `from sqlalchemy import create_engine, select`.

**Verification:** Smoke script advanced to gameplay; later persistence tests pass.

### 2. Frozen dataclass mutated after creation

**Symptom:** `dataclasses.FrozenInstanceError: cannot assign to field 'message'` when
the loss condition appended narration to an outcome.

**Cause:** `Outcome` was declared with `frozen=True` even though `_finish()` adjusts
its message for win/loss.

**Fix:** Removed `frozen=True` and kept `Outcome` a normal mutable dataclass.

**Verification:** Win/loss tests and the full walkthrough pass.

### 3. Stock price confused with stock quantity

**Symptom:** Buying the tower key rolled back with
`item tower_key exists in multiple locations: ['inventory:tower_key', 'stock:tower_key']`.

**Cause:** `World.initial_stock()` returned NPC price values (`4`) as quantities, so
buying decremented 4 → 3 while the item still counted as stock.

**Fix:** `initial_stock()` now returns one unit per listed item; `stock_price()` and
`listed_price()` read prices directly from `NpcDef.stock`.

**Verification:** The buying smoke step succeeded; invariant tests and the full
walkthrough pass. This bug directly motivated keeping the global invariant checker.

### 4. Wrong directions in the smoke walkthrough

**Symptom:** After taking the crystal in the tower, `south` had no exit and later
commands failed as downstream effects.

**Cause:** The authored map connects Tower ↔ Garden with `west`, not `south`.

**Fix:** Corrected the temporary smoke script and the permanent `eval/walkthrough.txt`
to use `west`, then `south`, then `up`.

**Verification:** The walkthrough now ends with `status=won`.

### 5. Inventory capacity test used an impossible starting set

**Symptom:** A test expected a rejection but placed five portable items into a
session via a helper that competes with initial room placement.

**Cause:** The test setup did not respect the actual initial world layout.

**Fix:** Built the full inventory from items that can coexist, taking the rusted
hinge normally and then attempting to take the storm lantern at capacity.

**Verification:** Capacity test passes; the engine itself was correct.

### 6. Test helper mixed two different result types

**Symptom:** Tests inspecting rejected actions hit `AttributeError` because the
helper returned Pydantic `ValidationResult` for rejections and `Outcome` for successes.

**Cause:** The two objects have different field names (`reason` vs `message`).

**Fix:** Added a small immutable `AttemptResult` in `conftest.py` so both paths
expose `valid`, `reason` and `message`.

**Verification:** All movement, inventory, item and trade tests pass.

### 7. Missing input accepted as a turn error

**Symptom:** A request without `input` reached session lookup and returned 404
instead of the expected 400 validation error.

**Cause:** `TurnRequest.input` had `default=""`.

**Fix:** Made `input` required with `Field(max_length=500)`.

**Verification:** API tests assert 400 for missing fields.

### 8. Look target lost the subject in "inspect the matchbook"

**Symptom:** Evaluation action accuracy was 0.983: `inspect the matchbook` parsed as
`look {}` instead of `look {target: matchbook}`.

**Cause:** The mock parser's target regex expected a preposition such as "at".

**Fix:** The regex now matches `look|examine|inspect|describe|check` directly with
an optional article, while preserving the existing "look at" form.

**Verification:** Evaluator rerun produced action accuracy 1.000.

### 9. Ambiguous unavailable items were dropped

**Symptom:** A known item not currently visible could disappear from parsing, giving
a vague clarification instead of a precise engine rejection.

**Cause:** Alias resolution only considered the currently visible pool.

**Fix:** Resolve known world-wide aliases first, then prefer visible candidates when
several match. The rule engine still decides the final reason.

**Verification:** Ambiguity and item-not-here tests pass.

### 10. TypeScript scanned unrelated ambient type packages

**Symptom:** `npm run build` failed with dozens of `TS2688: Cannot find type
definition file for 'body-parser' / 'express' / 'node' …`.

**Cause:** The parent workspace contains stale `@types` packages that TypeScript
included implicitly.

**Fix:** Added `"types": ["vite/client"]` to `frontend/tsconfig.json`.

**Verification:** `tsc -b` passes and Vite builds.

### 11. Rollup native binding unavailable on 32-bit Node

**Symptom:** `npm run build` failed with
`Cannot find module @rollup/rollup-win32-x64-msvc`.

**Cause:** The runtime reports `win32/ia32`; Rollup 4's native binary only ships for
x64, and npm skipped the optional dependency.

**Fix:** Added an npm override replacing Rollup with the official WebAssembly build
`@rollup/wasm-node@4.69.0`, then reinstalled from a clean lockfile.

**Verification:** Production build succeeds and emits ~252 KB JS / ~17 KB CSS.

### 12. Expected startup 404 polluted the browser console

**Symptom:** New players saw `POST /api/load 404` in the console because the UI
probed a save slot that did not exist yet.

**Cause:** The restore flow reused an endpoint whose failure is legitimately an error.

**Fix:** Added `GET /api/session?session_id=...` returning `{exists, state}`, and
changed the UI to use it on startup.

**Verification:** Browser reload shows zero console errors and correct API requests.

## What was *not* claimed

- No real Qwen output was benchmarked because no Ollama model was available locally.
- No LLM accuracy number was copied from mock results.
- No AI-generated hours were estimated.
- No world file was represented as supplied by PeopleHum.
