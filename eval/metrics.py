"""Pure metric helpers used by run_eval.py."""

from __future__ import annotations

from typing import Any, Iterable


def percentile(values: Iterable[float], fraction: float) -> float:
    """Linear-interpolated percentile over a copy of the samples."""
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return 0.0
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def latency_metrics(latencies: list[float]) -> dict[str, float]:
    """p50/p90 plus first-10 and last-10 averages for drift inspection."""
    first_ten = latencies[:10]
    last_ten = latencies[-10:]
    return {
        "p50": round(percentile(latencies, 0.50), 6),
        "p90": round(percentile(latencies, 0.90), 6),
        "early_avg": round(sum(first_ten) / len(first_ten), 6) if first_ten else 0.0,
        "late_avg": round(sum(last_ten) / len(last_ten), 6) if last_ten else 0.0,
    }


def accuracy(cases: list[dict[str, Any]], key: str) -> float:
    relevant = [case for case in cases if case.get(key) is not None]
    if not relevant:
        return 0.0
    return round(sum(1 for case in relevant if case[key]) / len(relevant), 6)


def count_violations(cases: list[dict[str, Any]]) -> int:
    """Invariant failures are hard rule violations; invalid actions are not."""
    return sum(1 for case in cases if case.get("invariant_ok") is False)
