# Chrome verification evidence

This file records the final laptop-resolution browser check. It is a factual summary
of observed UI, network and console behaviour, not a video transcript.

## Environment

- URL: `http://127.0.0.1:8000/`
- Server: `MOCK_LLM=1 python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`
- Built frontend: `frontend/dist/assets/index-XCo6wg9J.js`,
  `frontend/dist/assets/index-CarfYQBo.css`
- Browser viewport: 912 × 670 CSS pixels; `devicePixelRatio=1.25`
- Document width: `clientWidth=897`, `scrollWidth=897` (no horizontal overflow)

## Observed network requests

```text
GET  /                                                     200
GET  /assets/index-XCo6wg9J.js                              200
GET  /assets/index-CarfYQBo.css                             200
GET  /api/world                                             200
GET  /api/session?session_id=...                            200
POST /api/new                                               200
POST /api/save                                              200
POST /api/turn                                              200
POST /api/load (fresh session, no save)                     404  [intentional]
POST /api/turn (501-character input)                        400  [intentional]
POST /api/load (after Save)                                 200
```

## Verified flows

- Startup restored the existing session and showed the Cellar, health 10, coins 5.
- New Game created a new session ID only after the API call succeeded.
- Enter and suggestion chips submitted turns; the loading message appeared and then
  cleared.
- Up/Down recalled `look at the oil lamp` from history and restored the typed draft
  on Down, scoped to the current session/timeline.
- `flibbertigibbet` produced a clarification with unchanged state.
- `unlock east with tower key` in the Cellar produced a rejected action and reason;
  the sidebar remained authoritative.
- A 501-character input produced
  `Invalid request: body.input: String should have at most 500 characters`.
- Save → move → Load restored the saved Cellar state with the oil lamp in inventory.
- Load on a new session produced the expected missing-save error.
- Turn Inspector showed mode, model, turn, parser input, raw parser response when
  present, parsed/validated/rejected actions, engine results, narration and timings.
- The 24-command walkthrough ended at Lantern Room, WON, health 10, coins 1, with
  `lamp lit`, `lens found`, `lens clean` and `beacon lit`.
- The loss route ended at Tower, LOST, health 0, coins 1, with `bell rung`.
- Header and panel toggles worked; document width showed no horizontal overflow.

## Console

The only error entries were the two intentionally triggered cases above:

```text
Failed to load resource: the server responded with a status of 404 (Not Found)
  http://127.0.0.1:8000/api/load

Failed to load resource: the server responded with a status of 400 (Bad Request)
  http://127.0.0.1:8000/api/turn
```

No unexpected runtime or JavaScript console errors were observed.

## Screenshots

- `turn-inspector.png` — rejected turn with inspector open.
- `won.png` — winning route final state.
- `lost.png` — loss route final state.
