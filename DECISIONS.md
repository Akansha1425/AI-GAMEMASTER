# Architecture decisions

These are the consequential choices made while building THE LOST BEACON. Each is
recorded with its context and trade-off, not rewritten as if it had been obvious.

## ADR-001 — No cloud model; mock mode is first-class

**Context:** The assessment requires an AI game master but no paid API keys. The
machine had Ollama installed but a local model still had to be pulled and verified.

**Decision:** Use an OpenAI-compatible client pointed at local Ollama by default,
and implement `MOCK_LLM=1` with a deterministic parser and narrator that share the
exact rule engine and executor.

**Consequence:** The game is fully playable and evaluable without a model. Mock
metrics are never presented as LLM metrics; real-model evaluation requires
`EVAL_USE_LLM=1` and a pulled model.

## ADR-002 — `world.yaml` is authoritative

**Context:** A text adventure can easily scatter room names, item IDs and prices
through code and UI, causing drift.

**Decision:** Put all world facts in `world.yaml`, validate the file on load, and
derive API presentation metadata from it via `GET /api/world`. `RULES.md` documents
the same facts for humans.

**Consequence:** Adding or changing a room requires editing one config file plus its
documentation. The UI contains no hardcoded item names or room descriptions.

## ADR-003 — Strict six-field public state view

**Context:** The client should receive the required `room`, `inventory`, `health`,
`coins`, `flags` and `status` fields, but the engine needs extra bookkeeping.

**Decision:** Keep full `GameState` in SQLite and project a `StateView` at the API
boundary. Client-supplied state is never accepted.

**Consequence:** The contract stays exact while conservation checks still have the
item placement, stock and spent-key ledgers they need.

## ADR-004 — Validate before narrate, persist last

**Context:** A model failure or malformed response must not leave a half-applied turn.

**Decision:** Parse → validate → execute → invariant-check → narrate → save.
`LLMUnavailable` from parsing or narration propagates before `repository.save()`.

**Consequence:** A failed model request leaves state byte-for-byte unchanged; API
returns 503. Valid rejected actions still return 200 with a reason.

## ADR-005 — Global invariants and rollback

**Context:** The first smoke run exposed a stock-quantity bug that duplicated an item.

**Decision:** Check conservation, uniqueness, bounds, portability, flag validity and
win/loss status after every successful transition and after every turn. The service
keeps a snapshot before each action and restores it on `InvariantError`.

**Consequence:** Internal bugs become observable, contained failures instead of
silent world corruption. The bug that motivated this design was caught immediately.

## ADR-006 — Keys are consumed into a terminal ledger

**Context:** Locked doors consume keys permanently, but item conservation requires
every item to exist exactly once.

**Decision:** Add `spent_keys` as a terminal location alongside `consumed_items`.
The invariant checker recognizes it and forbids overlap between the two ledgers.

**Consequence:** Keys leave inventory without vanishing from the world model, and
tests can assert exactly where every item is.

## ADR-007 — Multi-action turns stop at the first rejection

**Context:** Players naturally write "take X and go up and do Y".

**Decision:** Execute parsed actions in order against the evolving working state.
Stop at the first invalid action, keep earlier valid effects, and report only actions
that were actually attempted.

**Consequence:** Behaviour is predictable and explainable in the turn inspector; no
unattempted action is shown as if it ran.

## ADR-008 — UI contains presentation only

**Context:** Putting rules in React would create a second, untested rule engine.

**Decision:** React uses typed API calls and renders API state. Quick-command chips
are text examples, not rule calculations. All decisions come from the backend.

**Consequence:** The same tests cover browser and API behaviour; UI changes cannot
change the game outcome.

## ADR-009 — Session lookup instead of 404-on-startup

**Context:** The first UI version restored a session by calling `/api/load`, which
produced an expected 404 in the browser console for new players.

**Decision:** Add `GET /api/session?session_id=...` returning `{exists, state}`. The
UI checks it on startup and only creates a game when none exists.

**Consequence:** Clean console, clean logs, and refresh-safe local session restore.

## ADR-010 — Evaluation measures both model and rules separately

**Context:** A single "accuracy" number could hide either parser mistakes or rule
violations.

**Decision:** Report action accuracy for the 60-turn sample, state match over the
53 sample turns that declare `expected_state`, invariant violations for all 128
evaluated turns (60 sample + 68 custom), walkthrough completion, and p50/p90/
early/late latency. Rules are checked without model involvement.

**Consequence:** `eval_results.json` distinguishes AI-dependent results from
deterministic guarantees and includes per-turn evidence. Mock latency is labelled as
wall-clock pipeline time, never as real LLM latency.

## ADR-011 — Rollup WebAssembly override for this machine

**Context:** The installed Node runtime is 32-bit Windows (`ia32`), but Rollup 4's
native binary is x64-only, so `npm run build` failed with a missing optional module.

**Decision:** Override Rollup to `npm:@rollup/wasm-node@4.69.0` in `package.json`.

**Consequence:** The build works on this machine without changing application code.
Docker uses Linux Node and still works; the override is portable.

## ADR-012 — Ship the compiled UI in the ZIP

**Context:** A reviewer should be able to open the app without installing Node.

**Decision:** Build `frontend/dist` before packaging and include it, while excluding
`node_modules` and runtime databases/logs.

**Consequence:** `python -m uvicorn backend.app.main:app` serves the UI immediately
from the archive; the archive stays well under 25 MB.

## ADR-013 — Hidden discovery uses features, not a ninth action

**Context:** The Beacon Lens was listed as being in the Garden, but no command could
find it. Adding a `search` action would have broken the eight-action constraint.

**Decision:** Add non-portable `features` scenery metadata to `world.yaml`. A feature
may declare `discovers_item`, `discovery_flag` and messages. `search|rummage|sift
<target>` is parsed as the existing `look {target}`; the executor sets the flag and
reveals the hidden item exactly once.

**Consequence:** Hidden-object discovery is testable and world-driven. `take` checks
`World.item_visible()`, so an unrevealed lens is "not here". No API or action-count
change was needed.

## ADR-014 — Prices and quantities are separate world facts

**Context:** A trade audit showed that `NpcDef.stock` was being used as both a price
catalogue and a quantity ledger. With enough coins, a second purchase could pass
validation while conservation silently rolled it back.

**Decision:** Keep prices in `NpcDef.stock`, require explicit `stock_quantities` in
`world.yaml`, and validate `state.stock[item] > 0` before every buy. Sold-back portable
items enter `state.stock` as a conservation ledger but are not sale catalog items.

**Consequence:** "Not in stock" is now a precise, early rejection rather than an
opaque invariant rollback. Shop displays are generated from the same world facts, so
price, availability and buyback value cannot drift from the engine.

## ADR-015 — Targets are room-scoped and prerequisites are ordered

**Context:** `use <item> on <target>` had no schema field, and interaction prerequisites
were checked before the room requirement, producing misleading errors. `look <exit>`
also referenced an undefined variable.

**Decision:** Add optional `use.args.target`; validate feature/NPC/item targets against
the current room *before* inventory, flags or health requirements. Reject unknown
argument keys in parser payloads. Treat bargaining, discount requests and shop queries
as `talk`/`look` actions that expose Elin's fixed policy and slate.

**Consequence:** Wrong-room commands fail with "not here" and never mutate state.
Conversation can reveal prices but cannot change them. The turn inspector shows the
actual target that was validated and executed.

## ADR-016 — Adversarial tests compare the complete state

**Context:** Checking only `StateView` fields could miss corruption of internal
room placement, stock, doors or ledgers.

**Decision:** Regression tests snapshot `GameState.model_dump()` before malicious
player input and malformed LLM payloads, then assert equality afterward. Additional
direct-action tests attempt wrong-door key use, forced victory and out-of-room trade.

**Consequence:** The claim "the LLM cannot alter state, prices, stock, inventory,
doors, flags or victory" is backed by tests over the authoritative persisted state,
not only by the public contract.

## ADR-017 — Turns are serialized per session

**Context:** Two concurrent `POST /api/turn` calls for one session could read the
same pre-turn state and lose one transition.

**Decision:** `GameService.process_turn()` holds an `asyncio.Lock` keyed by session ID
around the full read → parse → execute → persist sequence. Different sessions remain
independent.

**Consequence:** Concurrent requests cannot create divergent branches or duplicate
turn effects. A regression test drives concurrent turns and checks the final state.

## ADR-018 — One complete Turn Inspector shape on every branch

**Context:** Accepted, clarification, rejection and already-ended turns previously
returned different `debug` objects, so the UI showed blank panels.

**Decision:** `_debug_base()` defines one complete additive shape: mode, model, turn,
input, raw parser response, parsed actions, action results, engine results, parser/
engine/narrator/model/total timing, parser error, clarification flag, narration and
ended flag. No credentials or internal reasoning are included.

**Consequence:** The React inspector always renders the same fields, with explicit
empty values instead of missing keys. Strict API clients may ignore `debug`.

## ADR-019 — UI history is session- and chronology-scoped

**Context:** Command history and local state could leak across New Game/Load, and a
failed New Game could leave the UI on a session that did not exist.

**Decision:** `CommandInput` keys its Up/Down history by session and `chronologyKey`;
`useGame` increments that key on New Game/Load, commits a new session ID only after
`api.newGame` succeeds, and re-reads authoritative state after rejected/failed turns.

**Consequence:** Restoring or restarting a story cannot replay another timeline's
commands or display stale optimistic state.

## ADR-020 — Verify a temporary archive before replacing the submission

**Context:** A failed packaging run must not destroy the only known-good ZIP.

**Decision:** `scripts/make_zip.py` builds `ai-master-submission.zip.tmp`, checks CRC,
size, required entries/directories and forbidden entries, then atomically replaces
`ai-master-submission.zip` only after all checks pass.

**Consequence:** The previous successful archive remains intact if packaging fails;
the final ZIP is verified before it becomes the deliverable.

## ADR-021 — Fix development-toolchain advisories before submission

**Context:** The final `npm install` reported three advisories in Vitest's transitive
`@vitest/mocker` and `tinypool` packages. They affect the test runner, not shipped
frontend code, but leaving known critical advisories in the lockfile weakens the
submission.

**Decision:** Upgrade Vitest to `^4.1.12`, refresh the lockfile with the exact
`npm install` Makefile command, and require `npm audit` to report zero advisories.

**Consequence:** Tests still pass (17/17 in 4 files), the production build is
unchanged, and the shipped dependency graph has no reported npm advisories.

## ADR-022 — One OpenAI-compatible request shape, no thinking leak, bounded tokens

**Context:** Real `qwen3:4b` on Ollama 0.40.19 returned HTTP 200 with empty
`message.content` while placing all reasoning in a non-standard `reasoning` field.
With a 25-second per-request timeout, the first parser call consumed the full
budget and `POST /api/turn` returned 503. `think: false` and `reasoning_effort:
none` were unreliable in earlier ad-hoc probes; the failing factor was the
combination of long prompts, hidden reasoning and small token caps.

**Decision:** Keep `http://localhost:11434/v1/chat/completions` and the separate
parser/narrator calls. Send `reasoning_effort: "none"` (the OpenAI-compatible
alias for disabling Qwen3 thinking), add `/no_think` to both system prompts, and
read only `message.content`. `strip_thinking()` removes `<think>...</think>`,
bare trailing `</think>` reasoning, unclosed thinking blocks and Markdown fences.
Internal `reasoning`/`reasoning_content` fields are ignored and never logged,
stored in `raw_parser_response`, shown in the Turn Inspector or returned to the
player. Parser output is capped at 256 tokens and narrator output at 160 tokens;
narration uses a strict JSON object with a `narration` string so the model cannot
spend the budget on prose preamble. Model failures remain controlled 503s before
persistence, and retries stay bounded by `LLM_RETRIES=1`.

**Consequence:** The final five real smoke turns completed in 5.6992–6.9600
seconds end-to-end on the local machine, with parser and narrator latencies
reported separately. Mock mode,
the deterministic rule boundary and the eight-action contract are unchanged. The
token caps are deliberately small; a different model or Ollama version that
cannot honour no-think mode may still fail within 25 seconds and must be reported
rather than hidden behind mock mode.
