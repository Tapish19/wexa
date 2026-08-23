from graphbench.stats import latency_stats, percentile


def test_percentiles_are_interpolated():
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert percentile(values, 50) == 3.0
    assert percentile(values, 95) == 4.8


def test_latency_stats_counts_errors():
    stats = latency_stats([1.0, 2.0, 3.0], errors=2)
    assert stats.iterations == 5
    assert stats.successes == 3
    assert stats.errors == 2
    assert stats.p50_ms == 2.0
