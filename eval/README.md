# Evaluation framework

This directory contains a reproducible evaluation harness for **THE LOST BEACON**.
No game starter sessions were supplied with the assessment, so all sessions,
expected actions and the walkthrough below are original and were created for
this submission.

## Files

| File | Purpose |
|---|---|
| `sample_sessions.jsonl` | Five scripted sessions, 12 turns each (60 turns), used for headline metrics. |
| `custom_sessions.jsonl` | Six additional edge-case sessions (68 turns). |
| `walkthrough.txt` | Complete 24-command winning walkthrough, executed as real turns (includes rosebush discovery). |
| `run_eval.py` | Runs every session through `GameService`, records cases and writes `eval_results.json`. |
| `metrics.py` | Pure functions for accuracy, invariant-violation counting and latency percentiles. |

## Run

```bash
python eval/run_eval.py
```

Or with Make:

```bash
make eval
```

PowerShell equivalent from the project root:

```powershell
python eval/run_eval.py
```

By default the evaluator forces `MOCK_LLM=1`, so it needs no Ollama model and
produces the same parser decisions on every run. To evaluate the configured
local model instead:

```powershell
$env:EVAL_USE_LLM="1"; python eval/run_eval.py
```

That mode requires a model at `LLM_BASE_URL` with `LLM_MODEL` pulled. Results
are honest: if the model is unavailable the run fails instead of substituting
mock numbers.

## What is measured

- **Action accuracy** — exact match between expected and parsed action type +
  arguments, plus expected clarification state, over the 60 sample turns.
- **Rule violations** — global invariant failures after each evaluated turn.
  Ordinary rejected actions are *not* counted as violations; they are correct
  engine behaviour.
- **State match** — expected state fields compared with the persisted
  authoritative state after each of the 53 sample turns that declares
  `expected_state`. Custom cases record expected state for inspection but are not
  included in the headline sample metric.
- **Walkthrough completion** — the walkthrough is executed and must end in
  `won` with the configured win flag set.
- **Latency** — wall-clock `process_turn` time. `p50`/`p90` use linear
  interpolation; `early_avg` and `late_avg` compare the first and last 10 of the
  60 sample turns.

Deterministic rule-engine checks and LLM-dependent parsing are reported in
separate `deterministic`, `parser` and `custom` sections of `eval_results.json`.
The top-level fields follow the assessment schema exactly.

## Final mock run

```text
Evaluated 60 sample turns and 68 custom turns
action_accuracy=1.000 state_match=1.000
rule_violations=0 walkthrough_won=True
```

`latency_s.p50=0.007212`, `p90=0.008128`, `early_avg=0.007518`,
`late_avg=0.006546`. These are wall-clock `GameService.process_turn` measurements
in `MOCK_LLM` mode, not LLM inference latency. This evaluator does not publish
real-model accuracy; the separate five-turn Qwen3 smoke test is recorded in
`AI_LOG.md` and `README.md`.

## Case format

Each entry in `cases` includes the session, turn index, input, expected actions,
actual parser actions, attempted action results, expected/actual state fields,
invariant status and measured latency. Failures can therefore be inspected
turn by turn rather than inferred from an aggregate score.
