from __future__ import annotations

import json
import platform as py_platform
import random
import socket
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .adapters import build_adapter
from .dataset import (
    batches,
    choose_start_nodes,
    load_manifest,
    read_nodes,
    read_relationships,
    verify_dataset,
)
from .fairness import evaluate_resource_parity
from .models import BenchmarkResult, IngestStats, MixedStats, Paths, PlatformConfig
from .stats import latency_stats, percentile


class BenchmarkRunner:
    def __init__(
        self,
        paths: Paths,
        benchmark_cfg: dict,
        platforms: dict[str, PlatformConfig],
    ):
        self.paths = paths
        self.cfg = benchmark_cfg
        self.platforms = platforms
        self.manifest = load_manifest(paths.data)
        verify_dataset(paths.data, self.manifest)
        self.fairness = evaluate_resource_parity(platforms, benchmark_cfg.get("fairness", {}))
        self.nodes = read_nodes(paths.data)
        self.relationships = read_relationships(paths.data)
        read_cfg = benchmark_cfg["read_benchmark"]
        self.start_nodes = choose_start_nodes(
            paths.data,
            int(read_cfg["start_node_count"]),
            int(benchmark_cfg["dataset"]["seed"]),
        )

    def run_platform(self, platform_key: str, *, include_load: bool = True) -> Path:
        platform_cfg = self.platforms[platform_key]
        adapter = build_adapter(platform_cfg)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        result = BenchmarkResult(
            platform=platform_key,
            display_name=platform_cfg.display_name,
            timestamp_utc=timestamp,
            harness_version=__version__,
            dataset=asdict(self.manifest),
            environment=self._environment(platform_cfg),
            fairness=self.fairness,
            caveats=[],
        )
        try:
            adapter.ping()
            if include_load:
                result.ingest = asdict(self._load(adapter))
            else:
                expected = (self.manifest.sampled_nodes, self.manifest.sampled_relationships)
                actual = adapter.counts()
                if actual != expected:
                    raise RuntimeError(f"Existing graph counts {actual} do not match expected {expected}")

            result.reads = self._read_workloads(adapter)
            result.mixed = [asdict(item) for item in self._mixed_workloads(adapter)]
            result.footprint = adapter.footprint()
            if not self.fairness["valid"]:
                result.caveats.extend(self.fairness["warnings"])
        except Exception as exc:
            result.caveats.append(f"RUN FAILED: {type(exc).__name__}: {exc}")
            output = self._write_result(result, timestamp)
            raise
        finally:
            adapter.close()
        return self._write_result(result, timestamp)

    def _load(self, adapter) -> IngestStats:
        dataset_cfg = self.cfg["dataset"]
        adapter.reset()
        adapter.setup_schema()

        node_start = time.perf_counter()
        for batch in batches(self.nodes, int(dataset_cfg["node_batch_size"])):
            adapter.load_nodes(batch)
        node_seconds = time.perf_counter() - node_start

        rel_start = time.perf_counter()
        for batch in batches(self.relationships, int(dataset_cfg["relationship_batch_size"])):
            adapter.load_relationships(batch)
        relationship_seconds = time.perf_counter() - rel_start

        actual_nodes, actual_rels = adapter.counts()
        expected_nodes = self.manifest.sampled_nodes
        expected_rels = self.manifest.sampled_relationships
        if (actual_nodes, actual_rels) != (expected_nodes, expected_rels):
            raise RuntimeError(
                f"Load verification failed: got {actual_nodes} nodes/{actual_rels} rels; "
                f"expected {expected_nodes}/{expected_rels}"
            )

        total = node_seconds + relationship_seconds
        return IngestStats(
            node_count=actual_nodes,
            relationship_count=actual_rels,
            node_seconds=round(node_seconds, 3),
            relationship_seconds=round(relationship_seconds, 3),
            total_seconds=round(total, 3),
            nodes_per_second=round(actual_nodes / node_seconds, 2),
            relationships_per_second=round(actual_rels / relationship_seconds, 2),
        )

    def _read_workloads(self, adapter) -> dict:
        cfg = self.cfg["read_benchmark"]
        warmup = int(cfg["warmup_iterations"])
        measured = int(cfg["measured_iterations"])
        limit = int(cfg["filtered_result_limit"])
        depths = [int(v) for v in cfg["traversal_depths"]]
        rng = random.Random(int(self.cfg["dataset"]["seed"]))

        workloads = {
            "point_lookup": lambda i: adapter.point_lookup(self.start_nodes[i % len(self.start_nodes)]),
            "filtered_lookup": lambda i: adapter.filtered_lookup(
                self.start_nodes[i % len(self.start_nodes)] % 100,
                limit,
            ),
            "aggregation": lambda i: adapter.aggregation(),
        }
        for depth in depths:
            workloads[f"traversal_{depth}_hop"] = (
                lambda i, d=depth: adapter.traversal(self.start_nodes[i % len(self.start_nodes)], d)
            )

        output = {}
        for name, fn in workloads.items():
            order = list(range(max(warmup, measured)))
            rng.shuffle(order)
            for i in order[:warmup]:
                fn(i)
            latencies: list[float] = []
            errors = 0
            for i in order[:measured]:
                started = time.perf_counter_ns()
                try:
                    fn(i)
                except Exception:
                    errors += 1
                    continue
                elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000.0
                latencies.append(elapsed_ms)
            output[name] = asdict(latency_stats(latencies, errors))
        return output

    def _mixed_workloads(self, adapter) -> list[MixedStats]:
        cfg = self.cfg["mixed_benchmark"]
        duration = float(cfg["duration_seconds"])
        read_ratio = float(cfg["read_ratio"])
        seed = int(cfg["seed"])
        results = []
        for concurrency in [int(v) for v in cfg["concurrency"]]:
            started = time.perf_counter()
            deadline = started + duration
            lock = threading.Lock()
            aggregate = {
                "attempted": 0,
                "successful": 0,
                "reads": 0,
                "writes": 0,
                "errors": 0,
                "latencies": [],
            }

            def worker(worker_id: int) -> None:
                rng = random.Random(seed + worker_id * 100_003 + concurrency)
                while time.perf_counter() < deadline:
                    user_id = self.start_nodes[rng.randrange(len(self.start_nodes))]
                    is_read = rng.random() < read_ratio
                    op_start = time.perf_counter_ns()
                    ok = True
                    try:
                        if is_read:
                            adapter.mixed_read(user_id)
                        else:
                            adapter.mixed_write(user_id, rng.randrange(1_000_000_000))
                    except Exception:
                        ok = False
                    latency = (time.perf_counter_ns() - op_start) / 1_000_000.0
                    with lock:
                        aggregate["attempted"] += 1
                        aggregate["reads" if is_read else "writes"] += 1
                        if ok:
                            aggregate["successful"] += 1
                            aggregate["latencies"].append(latency)
                        else:
                            aggregate["errors"] += 1

            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                futures = [pool.submit(worker, i) for i in range(concurrency)]
                for future in futures:
                    future.result()
            elapsed = time.perf_counter() - started
            latencies = aggregate["latencies"]
            results.append(MixedStats(
                concurrency=concurrency,
                duration_seconds=round(elapsed, 3),
                read_ratio=read_ratio,
                attempted_ops=aggregate["attempted"],
                successful_ops=aggregate["successful"],
                read_ops=aggregate["reads"],
                write_ops=aggregate["writes"],
                errors=aggregate["errors"],
                qps=round(aggregate["attempted"] / elapsed, 2),
                success_qps=round(aggregate["successful"] / elapsed, 2),
                p50_ms=round(percentile(latencies, 50), 3) if latencies else None,
                p95_ms=round(percentile(latencies, 95), 3) if latencies else None,
            ))
        return results

    def _environment(self, cfg: PlatformConfig) -> dict:
        return {
            "client_hostname": socket.gethostname(),
            "client_python": sys.version.split()[0],
            "client_os": py_platform.platform(),
            "platform_tier": cfg.tier,
            "platform_region": cfg.region,
            "advertised_resources": asdict(cfg.advertised),
            "client_region_note": "Record the benchmark client VM/provider/region in README before submission.",
        }

    def _write_result(self, result: BenchmarkResult, timestamp: str) -> Path:
        out_dir = self.paths.results / timestamp
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{result.platform}.json"
        path.write_text(json.dumps(result.to_dict(), indent=2, default=str), encoding="utf-8")
        latest = self.paths.results / "latest"
        latest.mkdir(parents=True, exist_ok=True)
        (latest / f"{result.platform}.json").write_text(
            json.dumps(result.to_dict(), indent=2, default=str), encoding="utf-8"
        )
        return path
