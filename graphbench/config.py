from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from .models import Paths, PlatformConfig, ResourceSpec


def project_paths(root: Path | None = None) -> Paths:
    root = (root or Path(__file__).resolve().parents[1]).resolve()
    return Paths(
        root=root,
        data=root / "data",
        results=root / "results",
        benchmark_config=root / "config" / "benchmark.yaml",
        platform_config=root / "config" / "platforms.yaml",
    )


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_benchmark_config(paths: Paths) -> dict[str, Any]:
    return load_yaml(paths.benchmark_config)


def ensure_platform_config(paths: Paths) -> Path:
    if paths.platform_config.exists():
        return paths.platform_config
    example = paths.root / "config" / "platforms.example.yaml"
    raise FileNotFoundError(
        f"Missing {paths.platform_config}. Copy {example.name} to platforms.yaml and fill "
        "the exact tier/region/resource specs before benchmarking."
    )


def load_platforms(paths: Paths) -> dict[str, PlatformConfig]:
    load_dotenv(paths.root / ".env")
    load_dotenv(paths.root / ".env.local", override=True)
    raw = load_yaml(ensure_platform_config(paths)).get("platforms", {})
    configs: dict[str, PlatformConfig] = {}
    for key, cfg in raw.items():
        if not cfg.get("enabled", True):
            continue
        adv = cfg.get("advertised", {})
        configs[key] = PlatformConfig(
            key=key,
            display_name=cfg.get("display_name", key),
            adapter=cfg["adapter"],
            raw=cfg,
            region=str(cfg.get("region", "UNKNOWN")),
            tier=str(cfg.get("tier", "UNKNOWN")),
            advertised=ResourceSpec(
                vcpu=_num_or_none(adv.get("vcpu")),
                memory_mb=_num_or_none(adv.get("memory_mb")),
                storage_gb=_num_or_none(adv.get("storage_gb")),
                notes=str(adv.get("notes", "")),
            ),
        )
    return configs


def env_value(name: str | None, *, required: bool = True, default: str | None = None) -> str | None:
    if not name:
        return default
    value = os.getenv(name, default)
    if required and (value is None or value == ""):
        raise RuntimeError(f"Required environment variable {name} is not set")
    return value


def _num_or_none(value: Any) -> float | None:
    if value in (None, "", "null"):
        return None
    return float(value)
