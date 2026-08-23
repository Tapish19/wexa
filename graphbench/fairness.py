from __future__ import annotations

from dataclasses import asdict

from .models import PlatformConfig


def evaluate_resource_parity(
    platforms: dict[str, PlatformConfig],
    fairness_cfg: dict,
) -> dict:
    enabled = list(platforms.values())
    missing: list[str] = []
    for platform in enabled:
        spec = platform.advertised
        if spec.vcpu is None or spec.memory_mb is None or spec.storage_gb is None:
            missing.append(platform.key)

    warnings: list[str] = []
    comparisons: list[dict] = []
    if missing:
        warnings.append(
            "Resource parity cannot be verified because advertised specs are missing for: "
            + ", ".join(sorted(missing))
        )

    if enabled:
        baseline = enabled[0]
        for other in enabled[1:]:
            comparisons.append(_compare(baseline, other, fairness_cfg))

    regions = {p.region for p in enabled if p.region and p.region != "REPLACE_ME"}
    region_ok = len(regions) <= 1 if fairness_cfg.get("require_same_region_family", True) else True
    if not region_ok:
        warnings.append("Platforms are configured in different region labels: " + ", ".join(sorted(regions)))

    resource_ok = not missing and all(item["within_tolerance"] for item in comparisons)
    valid = resource_ok and region_ok
    if not resource_ok and not missing:
        warnings.append("At least one platform is outside the configured resource-parity tolerance.")

    return {
        "valid": valid,
        "resource_parity_valid": resource_ok,
        "region_parity_valid": region_ok,
        "warnings": warnings,
        "platform_specs": {
            p.key: {
                "tier": p.tier,
                "region": p.region,
                **asdict(p.advertised),
            }
            for p in enabled
        },
        "comparisons": comparisons,
    }


def _compare(base: PlatformConfig, other: PlatformConfig, cfg: dict) -> dict:
    pairs = {
        "vcpu": (base.advertised.vcpu, other.advertised.vcpu, cfg.get("cpu_tolerance_percent", 10)),
        "memory_mb": (
            base.advertised.memory_mb,
            other.advertised.memory_mb,
            cfg.get("memory_tolerance_percent", 10),
        ),
        "storage_gb": (
            base.advertised.storage_gb,
            other.advertised.storage_gb,
            cfg.get("storage_tolerance_percent", 20),
        ),
    }
    deltas: dict[str, float | None] = {}
    ok = True
    for name, (left, right, tolerance) in pairs.items():
        if left is None or right is None:
            deltas[name] = None
            ok = False
            continue
        denominator = max(abs(left), 1e-9)
        delta = abs(right - left) / denominator * 100.0
        deltas[name] = round(delta, 2)
        ok = ok and delta <= float(tolerance)
    return {
        "baseline": base.key,
        "platform": other.key,
        "percent_deltas": deltas,
        "within_tolerance": ok,
    }
