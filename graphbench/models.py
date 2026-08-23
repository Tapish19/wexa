from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ResourceSpec:
    vcpu: float | None
    memory_mb: float | None
    storage_gb: float | None
    notes: str = ""


@dataclass(frozen=True)
class PlatformConfig:
    key: str
    display_name: str
    adapter: str
    raw: dict[str, Any]
    region: str
    tier: str
    advertised: ResourceSpec


@dataclass(frozen=True)
class DatasetManifest:
    source_url: str
    source_name: str
    source_relationships: int
    sampled_relationships: int
    sampled_nodes: int
    seed: int
    nodes_path: str
    relationships_path: str
    sha256_nodes: str
    sha256_relationships: str


@dataclass
class LatencyStats:
    iterations: int
    successes: int
    errors: int
    p50_ms: float | None
    p95_ms: float | None
    mean_ms: float | None
    min_ms: float | None
    max_ms: float | None
    stddev_ms: float | None


@dataclass
class IngestStats:
    node_count: int
    relationship_count: int
    node_seconds: float
    relationship_seconds: float
    total_seconds: float
    nodes_per_second: float
    relationships_per_second: float


@dataclass
class MixedStats:
    concurrency: int
    duration_seconds: float
    read_ratio: float
    attempted_ops: int
    successful_ops: int
    read_ops: int
    write_ops: int
    errors: int
    qps: float
    success_qps: float
    p50_ms: float | None
    p95_ms: float | None


@dataclass
class BenchmarkResult:
    platform: str
    display_name: str
    timestamp_utc: str
    harness_version: str
    dataset: dict[str, Any]
    environment: dict[str, Any]
    fairness: dict[str, Any]
    ingest: dict[str, Any] | None = None
    reads: dict[str, Any] = field(default_factory=dict)
    mixed: list[dict[str, Any]] = field(default_factory=list)
    footprint: dict[str, Any] = field(default_factory=dict)
    caveats: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Paths:
    root: Path
    data: Path
    results: Path
    benchmark_config: Path
    platform_config: Path
