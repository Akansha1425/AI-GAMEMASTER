# Demo script — THE LOST BEACON

Use this script for a deterministic, no-model demonstration. It uses `MOCK_LLM=1`,
the compiled frontend, and the same backend rules as real-model mode. No video is
recorded or uploaded.

## 1. Start the app

From the project root in PowerShell:

```powershell
python -m pip install -r requirements.txt
cd frontend
npm install
npm run build
cd ..
$env:MOCK_LLM="1"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/>. The UI should load in the Cellar with health 10,
coins 5, and an empty pack. `GET /api/world` reports `mode: mock` and
`max_health: 10`.

## 2. UI walkthrough — winning route

Select **New game**, then submit these commands in order. Press Enter after each one;
suggestion chips may be used for the first few steps.

```text
take the oil lamp
up
take the matchbook
use the oil lamp
drop the matchbook
east
east
buy tower key
west
north
search the rosebush
take the beacon lens
unlock east with tower key
east
take the beacon crystal
west
south
up
take lantern key
take lens cloth
use lens cloth
unlock up with lantern key
up
use beacon crystal
```

Expected final state:

- Location: **Lantern Room**
- Status: **WON**
- Health: **10 / 10**
- Coins: **1**
- Flags: `lamp lit`, `lens found`, `lens clean`, `beacon lit`
- The chronicle contains the complete story.

Notes to call out during the demo:

1. `search the rosebush` reveals the hidden lens through the existing `look` action;
   no ninth action type was added.
2. The tower key and lantern key are consumed; doors remain unlocked.
3. Narration changes, but state is changed only by deterministic Python rules.

Evidence: `evidence/won.png` was captured at this point at a 912 × 670 CSS-pixel
laptop viewport.

## 3. UI safety and inspector checks

Start another **New game**, then demonstrate these cases:

| Command | Expected result |
|---|---|
| `flibbertigibbet` | Clarification; state unchanged. |
| `unlock east with tower key` in the Cellar | Rejected action with a reason; state unchanged. |
| `look at the oil lamp` | Accepted turn; lamp description appears. |
| `inventory` | Accepted turn; pack shown. |

Open **Show turn inspector** after the rejected command. It must show mode `mock`,
model `mock-parser`, current turn number, parser input, parsed actions, validated
actions, rejected actions and reasons, engine results, narration, and parse/engine/
model timings. No credentials are displayed. Evidence: `evidence/turn-inspector.png`.

Submit a 501-character input to show the API validation alert:
`Invalid request: body.input: String should have at most 500 characters`. The backend
returns 400 and the UI keeps authoritative state.

Use **Save**, make a move, then **Load** to show restoration. With a fresh session,
**Load** shows the expected "no save" error. Up/Down recalls only commands from the
current session and timeline.

## 4. UI loss route

Start **New game**, then:

```text
take the rusted hinge
up
east
east
sell the rusted hinge
buy tower key
west
north
unlock east with tower key
east
ring the brass bell
ring the brass bell
ring the brass bell
ring the brass bell
ring the brass bell
ring the brass bell
ring the brass bell
ring the brass bell
```

Expected final state: Tower, **LOST**, health 0, coins 1, `bell rung` set. Evidence:
`evidence/lost.png`.

## 5. API fallback demo

```powershell
curl -s http://127.0.0.1:8000/api/health
curl -s http://127.0.0.1:8000/api/world
curl -s -X POST http://127.0.0.1:8000/api/new `
  -H "Content-Type: application/json" -d '{"session_id":"demo"}'
curl -s -X POST http://127.0.0.1:8000/api/turn `
  -H "Content-Type: application/json" `
  -d '{"session_id":"demo","input":"take the oil lamp and go up"}'
```

The turn response is a strict six-field `StateView` plus narration, action results,
clarification flag and additive `debug`.

## 6. Reproduce the measured results

```powershell
python -m pytest backend/tests -q
cd frontend; npm test; npm audit; cd ..
python eval/run_eval.py
```

Expected final output: `148 passed, 1 warning`, `4` frontend test files / `17`
tests passed, `0 vulnerabilities`, and `action_accuracy=1.000 state_match=1.000
rule_violations=0 walkthrough_won=True` in mock mode.

See `README.md` and `eval/README.md` for methodology and limitations. Latency shown
by the evaluator is mock pipeline time, not real LLM latency.
