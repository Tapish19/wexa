from pathlib import Path


def test_no_secret_values_committed():
    root = Path(__file__).resolve().parents[1]
    env_example = (root / ".env.example").read_text(encoding="utf-8")
    assert "COGNODB_PASSWORD=\n" in env_example
    assert "NEO4J_PASSWORD=\n" in env_example


def test_benchmark_config_meets_assignment_iteration_floor():
    import yaml

    root = Path(__file__).resolve().parents[1]
    cfg = yaml.safe_load((root / "config" / "benchmark.yaml").read_text(encoding="utf-8"))
    assert cfg["read_benchmark"]["measured_iterations"] >= 100
    assert max(cfg["mixed_benchmark"]["concurrency"]) >= 40
    assert cfg["dataset"]["sample_relationships"] >= 100_000
