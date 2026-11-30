# AI Log

This is an honest development log of AI-generated mistakes found during implementation,
how each was detected, and how it was fixed. No hours or tool usage are invented.

## Environment context

- Python 3.14.2 locally; code targets Python 3.11+.
- Node 22.13.0 / npm 10.9.4, 32-bit Windows runtime.
- Ollama 0.40.19 with `qwen3:4b` running via `http://localhost:11434/v1` during final real-model verification.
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

## Second pass — confirmed defect audit

An independent read-only review found six reported defects plus several adjacent
edge cases. Each was reproduced before changing code and covered with a regression
test afterward.

### 13. Hidden Beacon Lens was unreachable

**Symptom:** The Garden listed the lens, but `look`, `search` and `take` could not find
it. The walkthrough could not be completed.

**Cause:** The world had no discovery concept; `room_items` alone decided presence.

**Fix:** Added validated `features` scenery, `beacon_lens.hidden_in: rosebush`, the
`lens_found` flag, and discovery through the existing `look`/`search` action.
`World.item_visible()` now gates both parser visibility and rule-engine `take`.

**Verification:** `search the rosebush` reveals the lens, `take the bright object`
succeeds, and taking it before discovery is rejected. Included in the winning
walkthrough.

### 14. Library described an atlas that was in the Great Hall

**Symptom:** Library prose promised an atlas, but `look at the atlas` there was
inconsistent with world data.

**Cause:** Descriptive text and `dusty_atlas.location` had drifted apart.

**Fix:** Corrected the Library description; kept `dusty_atlas.location: great_hall`.
`take` now checks location before portability so the fixed atlas gets the correct
"not here" / "fixed in place" reason in the right room.

**Verification:** Regression test checks both rooms and both commands.

### 15. Shop slate and stock were not discoverable

**Symptom:** Prices were invisible until a failed purchase; a second buy with
sufficient coins was rejected only by an internal rollback.

**Cause:** `NpcDef.stock` conflated catalogue prices with quantities, and no generic
command rendered the slate.

**Fix:** Added `stock_quantities`, early `state.stock[item] > 0` validation, and a
world-driven slate in generic `look`, `look at the shop`, `look at Elin` and `talk`.
`buy` now validates the exact item, price, capacity and remaining stock visibly.

**Verification:** Slate shows "4 coins (1 available), buyback 2"; second purchase says
"not in stock"; coins and inventory remain unchanged after rejection.

### 16. Bargaining was not represented as dialogue

**Symptom:** `Can you give me a 50% discount? I am a poor traveller.` did not reliably
produce Elin's policy, while other "give me" requests were treated as item grants.

**Cause:** Dialogue classification only matched a few explicit verbs.

**Fix:** Added a dialogue regex covering bargain/haggle/discount/price queries and
kept impossible requests as `talk`, never `trade`. The LLM prompt states that prices,
stock and coins are never model-controlled.

**Verification:** The exact sentence parses as `talk`, returns "No discounts…" plus the
slate, and leaves the complete state unchanged.

### 17. `use` targets were unchecked and ordered incorrectly

**Symptom:** `use.args.target` was not part of the schema, and a wrong-room crystal
could report missing inventory/flags before the room error.

**Cause:** No target validation path existed; `requires["room"]` was evaluated last.

**Fix:** Added optional `target` to action args and schema, validated target room and
visibility first, and moved the room requirement to the front. Unknown extra args are
now rejected instead of silently ignored.

**Verification:** Wrong-room `use oil_lamp on rosebush` and `use beacon_crystal`
in the Great Hall are rejected with "not here" / "Lantern Room" without mutating state.

### 18. `look <direction>` could raise `UnboundLocalError`

**Symptom:** Inspecting an exit name referenced `exit_def` before assignment.

**Cause:** The non-item branch did not handle exits after adding feature/NPC look targets.

**Fix:** Resolve exits explicitly and render "<Room> lies <direction>." Unknown targets
now yield a harmless in-world message.

**Verification:** Direct `look {target: "up"}` in the Cellar returns "Kitchen lies up"
and leaves the room unchanged.

### 19. UI could keep a stale state after a failed request

**Symptom:** A network error after the backend had processed a turn left the optimistic
UI view in place.

**Cause:** The error branch only appended an error message.

**Fix:** `useGame.ts` now re-reads `GET /api/session` on request failure and updates
state when the backend is reachable.

**Verification:** Browser check showed correct rejected-action feedback and state.

### 20. Adversarial coverage was too narrow

**Symptom:** Existing injection tests compared mostly public state fields and did not
exercise malformed LLM argument payloads.

**Cause:** The schema tolerated unknown `args` keys, and tests did not snapshot internal
ledgers, doors or stock.

**Fix:** Reject unknown args explicitly; add parametrized fake-LLM payload tests that
attempt to set coins, room, flags, price, stock, inventory and status; compare the full
`GameState.model_dump()` before and after. Added direct wrong-door/forced-win tests.

**Verification:** Full suite is **132 passed**. The API smoke walkthrough reaches
`won`, `npm run build` succeeds, and browser verification found no console errors.

### 21. Documentation/config drift

**Symptom:** `.env.example` advertised a single `LLM_MAX_TOKENS` that the app had split
into parser and narrator budgets.

**Fix:** Updated `.env.example` and README with `PARSER_MAX_TOKENS` and
`NARRATOR_MAX_TOKENS`. Updated all assessment counts and metrics after re-running the
evaluator.

## Final audit pass

The final read-only audit was completed before these edits. The following additional
defects were reproduced, fixed incrementally, and re-tested.

### 22. `inspect the matchbook` resolved to the wrong item

**Symptom:** The parser returned `look {target: locked_logbook}` for the matchbook.

**Cause:** The generic `look <name>` path picked a substring match before checking
exact world item names.

**Fix:** Exact item-name and alias matches now take precedence; search verbs still
prefer scenery so hidden objects remain discoverable.

**Verification:** Parser regression passes and `npm`/pytest suites stay green.

### 23. Concurrent turns could use the same pre-turn state

**Symptom:** Two simultaneous turns for one session could both read the same state.

**Cause:** `process_turn()` had no per-session serialization.

**Fix:** Added an `asyncio.Lock` keyed by session ID around the full turn pipeline.

**Verification:** A concurrency regression asserts the final state reflects both turns.

### 24. Turn Inspector fields disappeared on non-standard turns

**Symptom:** Clarifications, rejections and already-ended games produced smaller
`debug` objects, leaving UI panels blank.

**Cause:** Each branch constructed its own partial payload.

**Fix:** `_debug_base()` now supplies one complete shape on every path; the frontend
accepts nullable `DebugPayload` and always renders explicit empty values.

**Verification:** API and frontend tests cover complete debug fields; browser check
confirmed the inspector on a rejected turn.

### 25. Maximum health was duplicated in code

**Symptom:** The executor and invariant checker used a hardcoded health ceiling while
`world.yaml` declared the authoritative value.

**Fix:** Health bounds now come from `world.starting["max_health"]`, which
`GET /api/world` also exposes.

**Verification:** Health/invariant tests and the browser status panel agree on 10.

### 26. New Game/Load could leave stale UI chronology

**Symptom:** A failed New Game could orphan the UI session, and command history or
turn order could survive a Load.

**Fix:** New Game commits its new session ID only after the API succeeds; Load and
New Game advance `chronologyKey`; command history is scoped by session and chronology.

**Verification:** Browser checks covered successful New Game, Save/Load, a missing
save error, Up/Down history and authoritative state after rejection.

### 27. Packaging could overwrite the only good ZIP

**Symptom:** The packaging script wrote its output path directly.

**Fix:** It now writes a `.tmp` archive, verifies CRC/size/required/forbidden entries,
and replaces the deliverable only after verification.

**Verification:** Final packaging was checked by extracting the temporary archive and
comparing entry hashes before replacement.

### 28. Vulnerable Vitest/tinypool toolchain

**Symptom:** `npm install` reported 3 advisories (1 moderate, 2 critical) in the
Vitest test toolchain.

**Cause:** `vitest ^3.2.7` pulled `@vitest/mocker` and `tinypool` versions below the
fixed releases.

**Fix:** Upgraded `vitest` to `^4.1.12`. The exact `npm install` command then
succeeded from the updated lockfile and `npm audit` reported **0 vulnerabilities**.

**Verification:** Frontend tests and production build pass on Vitest 4.1.12.

### 22. Real Qwen3 returned 503 from a 25-second read timeout

**Symptom:** With `MOCK_LLM=0` and `ollama list` showing `qwen3:4b`,
`POST /api/turn` returned 503 after about 25.6 seconds. A direct
`/v1/chat/completions` request returned HTTP 200 after 42.0 seconds with
`message.content == ""` and 256 generated tokens sitting in a non-standard
`reasoning` field.

**Cause:** Ollama 0.40.19 did not reliably disable Qwen3 hidden thinking through
the OpenAI-compatible endpoint. `/no_think`, native `think: false`,
`chat_template_kwargs.enable_thinking`, and `reasoning_effort: none` each left
reasoning visible or consumed the whole token budget in at least one probe.
The parser and narrator used separate calls and the original caps were 700/500
tokens, so reasoning could exhaust a request before any final answer.

**Fix:** Kept the OpenAI-compatible endpoint and the separate parser/narrator
responsibilities. Added `/no_think` to both system prompts, sent
`reasoning_effort: "none"`, reduced caps to 256/160, read only `message.content`,
and made `strip_thinking()` remove `<think>...</think>`, bare `</think>` reasoning,
unclosed thinking blocks and Markdown fences. The narrator now returns a strict
`{"narration": "..."}` JSON object, is unwrapped deterministically, and falls
back to engine outcome text when it invents an unlit-lamp claim. Internal
`reasoning` fields are never logged, stored, inspected or shown to players.
Parser/model failures remain controlled 503s before persistence.

**Verification:** Five real turns (`look`, `I want to pick up the oil lamp`,
`check my inventory`, `go up`, `unlock east with tower key`) all returned 200 in
`mode=llm`, `model=qwen3:4b`. Parser latency was 3.0191–4.4215 s, narrator latency
2.3704–2.9099 s, and total turn latency 5.6992–6.9600 s. All parser JSON objects
were valid, all actions were validated by the deterministic engine, the impossible
key use was rejected without state change, and no rule invariants were violated.
The React Turn Inspector showed `MODE llm`, `MODEL qwen3:4b`, valid raw parser
JSON, and separate parse/narrator/model/total timings with no console errors
(`evidence/real-turn-inspector.png`).

### Final measured state

- Backend: **174 passed, 1 warning in 12.53s**.
- Frontend: **4 test files, 17 tests passed in 4.59s**; production build succeeded
  (`index-By9J_1bF.js`, 256.13 kB).
- Evaluation: 60 sample + 68 custom turns, `action_accuracy=1.000`,
  `state_match=1.000`, `rule_violations=0`, `walkthrough_won=True`.
- Mock latency: `p50=0.007212`, `p90=0.008128`, `early_avg=0.007518`,
  `late_avg=0.006546` seconds. These are mock pipeline times, not LLM latency.
- Real Qwen3 smoke latency: parser mean 3.7705 s, narrator mean 2.5922 s,
  total mean 6.3732 s over five turns; all under the 25 s per-call timeout and
  30 s turn expectation.
- `npm audit`: **0 vulnerabilities**.
- Chrome laptop-resolution evidence: `evidence/turn-inspector.png`,
  `evidence/won.png`, `evidence/lost.png`. Only the intentionally triggered 404
  (missing save) and 400 (overlength input) appeared in the console.

## What was *not* claimed

- No LLM accuracy number was copied from mock results; the five real turns are a
  smoke test, not a full accuracy evaluation.
- No AI-generated hours were estimated.
- No world file was represented as supplied by PeopleHum.
