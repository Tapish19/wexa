from __future__ import annotations

import math
import statistics
from collections.abc import Iterable

from .models import LatencyStats


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    if not 0 <= p <= 100:
        raise ValueError("percentile must be between 0 and 100")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * (p / 100.0)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return ordered[lower]
    weight = rank - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def latency_stats(latencies_ms: Iterable[float], errors: int = 0) -> LatencyStats:
    values = list(latencies_ms)
    total = len(values) + errors
    return LatencyStats(
        iterations=total,
        successes=len(values),
        errors=errors,
        p50_ms=_round(percentile(values, 50)),
        p95_ms=_round(percentile(values, 95)),
        mean_ms=_round(statistics.fmean(values)) if values else None,
        min_ms=_round(min(values)) if values else None,
        max_ms=_round(max(values)) if values else None,
        stddev_ms=_round(statistics.pstdev(values)) if len(values) > 1 else (0.0 if values else None),
    )


def _round(value: float | None) -> float | None:
    return round(value, 3) if value is not None else None
