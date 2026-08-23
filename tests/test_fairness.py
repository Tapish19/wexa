from graphbench.fairness import evaluate_resource_parity
from graphbench.models import PlatformConfig, ResourceSpec


def platform(key: str, cpu=0.5, memory=256, storage=1, region="eu"):
    return PlatformConfig(
        key=key,
        display_name=key,
        adapter="bolt",
        raw={},
        region=region,
        tier="test",
        advertised=ResourceSpec(cpu, memory, storage),
    )


def test_fairness_passes_equal_specs():
    result = evaluate_resource_parity(
        {"a": platform("a"), "b": platform("b")},
        {"cpu_tolerance_percent": 10, "memory_tolerance_percent": 10, "storage_tolerance_percent": 10},
    )
    assert result["valid"] is True


def test_fairness_fails_missing_specs():
    missing = platform("b", memory=None)
    result = evaluate_resource_parity({"a": platform("a"), "b": missing}, {})
    assert result["resource_parity_valid"] is False
    assert result["warnings"]
