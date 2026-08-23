from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from .adapters import build_adapter
from .config import (
    ensure_platform_config,
    load_benchmark_config,
    load_platforms,
    project_paths,
)
from .dataset import prepare_dataset
from .fairness import evaluate_resource_parity
from .report import generate_report
from .runner import BenchmarkRunner


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Wexa graph cloud benchmark harness")
    sub = p.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="Download and deterministically sample the SNAP dataset")
    prep.add_argument("--force", action="store_true")

    sub.add_parser("doctor", help="Validate config, credentials, connectivity and fairness metadata")

    run = sub.add_parser("run", help="Load and benchmark one or all platforms")
    run.add_argument("--platform", default="all")
    run.add_argument("--skip-load", action="store_true")

    sub.add_parser("report", help="Generate Markdown tables/charts and update README result section")

    all_cmd = sub.add_parser("all", help="Prepare dataset, benchmark, and generate report")
    all_cmd.add_argument("--platform", default="all")
    return p


def main() -> None:
    args = parser().parse_args()
    paths = project_paths()
    cfg = load_benchmark_config(paths)

    if args.command == "prepare":
        manifest = prepare_dataset(paths.data, cfg["dataset"], force=args.force)
        print(json.dumps(manifest.__dict__, indent=2))
        return

    if args.command == "report":
        report = generate_report(paths.results, paths.root / "README.md")
        print(f"Report written to {report}")
        return

    _ensure_local_platform_config(paths)
    platforms = load_platforms(paths)

    if args.command == "doctor":
        _doctor(platforms, cfg)
        return

    if args.command in ("run", "all"):
        if args.command == "all":
            prepare_dataset(paths.data, cfg["dataset"])
        keys = list(platforms) if args.platform == "all" else [args.platform]
        unknown = [key for key in keys if key not in platforms]
        if unknown:
            raise SystemExit(f"Unknown/disabled platform(s): {', '.join(unknown)}")
        runner = BenchmarkRunner(paths, cfg, platforms)
        failures: list[str] = []
        for key in keys:
            print(f"\n=== {platforms[key].display_name} ===")
            try:
                output = runner.run_platform(key, include_load=not getattr(args, "skip_load", False))
                print(f"result: {output}")
            except Exception as exc:
                failures.append(f"{key}: {exc}")
                print(f"FAILED: {key}: {exc}", file=sys.stderr)
        if failures:
            print("\nOne or more platform runs failed:", file=sys.stderr)
            for failure in failures:
                print(f"- {failure}", file=sys.stderr)
            raise SystemExit(1)
        report = generate_report(paths.results, paths.root / "README.md")
        print(f"\nReport written to {report}")
        return


def _ensure_local_platform_config(paths) -> None:
    try:
        ensure_platform_config(paths)
    except FileNotFoundError:
        example = paths.root / "config" / "platforms.example.yaml"
        shutil.copyfile(example, paths.platform_config)
        print(
            f"Created {paths.platform_config} from the example. Fill REPLACE_ME/null resource "
            "values with the exact instances you will benchmark, then rerun.",
            file=sys.stderr,
        )
        raise SystemExit(2)


def _doctor(platforms, cfg) -> None:
    fairness = evaluate_resource_parity(platforms, cfg.get("fairness", {}))
    print("Fairness metadata:")
    print(json.dumps(fairness, indent=2))
    print("\nConnectivity:")
    failed = False
    for key, platform in platforms.items():
        adapter = None
        try:
            adapter = build_adapter(platform)
            adapter.ping()
            print(f"[OK] {key}: {platform.display_name}")
        except Exception as exc:
            failed = True
            print(f"[FAIL] {key}: {type(exc).__name__}: {exc}")
        finally:
            if adapter is not None:
                adapter.close()
    if failed:
        raise SystemExit(1)
    if not fairness["valid"]:
        print(
            "\nWARNING: connectivity is fine, but this configuration does not currently pass "
            "the resource/region parity gate. Fix the metadata or document the limitation honestly."
        )
