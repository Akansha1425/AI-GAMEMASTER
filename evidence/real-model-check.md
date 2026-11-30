# Real Qwen3 smoke check

Date: 2026-11-30. Environment: Ollama 0.40.19, `qwen3:4b`, OpenAI-compatible
endpoint `http://localhost:11434/v1/chat/completions`, backend started with
`MOCK_LLM=0`. This is a five-command smoke test, not a full accuracy evaluation.

## Commands and results

| Command | HTTP | Mode / model | Parser JSON valid | Engine outcome |
|---|---:|---|---|---|
| `look` | 200 | `llm` / `qwen3:4b` | yes | accepted `look` |
| `I want to pick up the oil lamp` | 200 | `llm` / `qwen3:4b` | yes, `take oil_lamp` | accepted; inventory gained Oil Lamp |
| `check my inventory` | 200 | `llm` / `qwen3:4b` | yes | accepted; one item carried |
| `go up` | 200 | `llm` / `qwen3:4b` | yes | accepted; moved to kitchen |
| `unlock east with tower key` | 200 | `llm` / `qwen3:4b` | yes | rejected: no Brass Tower Key |

No state mutation followed the rejected action; all state changes matched the
deterministic engine results. No rule invariants were violated.

## Latencies (seconds)

| Command | Parser | Narrator | Model total | Turn total |
|---|---:|---:|---:|---:|
| `look` | 3.5247 | 2.9099 | 6.4343 | 6.4457 |
| `I want to pick up the oil lamp` | 4.1097 | 2.4831 | 6.5926 | 6.6034 |
| `check my inventory` | 3.0191 | 2.6697 | 5.6886 | 5.6992 |
| `go up` | 3.7775 | 2.3704 | 6.1477 | 6.1577 |
| `unlock east with tower key` | 4.4215 | 2.5281 | 6.9494 | 6.9600 |
| **Mean** | **3.7705** | **2.5922** | **6.3625** | **6.3732** |

All calls stayed below the configured 25-second per-request timeout and the
30-second turn expectation.

## Turn Inspector

Checked in Chrome against the Vite dev server at laptop resolution with a real
`look` turn. The inspector showed:

```text
MODE llm
MODEL qwen3:4b
TURN 1
1 proposed / 1 validated / 0 rejected
parse 3.7020s
engine 0.0001s
narrator 3.9620s
model 7.6638s
total 7.6746s
RAW PARSER RESPONSE {"actions":[{"type":"look"}],"needs_clarification":false,"clarification_question":null}
```

No browser console errors were observed. Screenshot: `real-turn-inspector.png`.
Internal Qwen3 reasoning fields were not present in any UI, log or API response.
