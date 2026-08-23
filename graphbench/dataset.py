from __future__ import annotations

import csv
import gzip
import hashlib
import json
import random
import shutil
from pathlib import Path

import requests

from .models import DatasetManifest

SOURCE_NAME = "SNAP soc-Epinions1"
SOURCE_RELATIONSHIPS = 508_837


def prepare_dataset(data_dir: Path, cfg: dict, force: bool = False) -> DatasetManifest:
    data_dir.mkdir(parents=True, exist_ok=True)
    url = cfg["url"]
    sample_size = int(cfg["sample_relationships"])
    seed = int(cfg["seed"])
    archive = data_dir / "soc-Epinions1.txt.gz"
    nodes_csv = data_dir / "nodes.csv"
    rels_csv = data_dir / "relationships.csv"
    manifest_path = data_dir / "manifest.json"

    if manifest_path.exists() and nodes_csv.exists() and rels_csv.exists() and not force:
        return DatasetManifest(**json.loads(manifest_path.read_text(encoding="utf-8")))

    if sample_size < 100_000:
        raise ValueError("Assignment requires at least 100,000 relationships")
    if sample_size > SOURCE_RELATIONSHIPS:
        raise ValueError(f"sample_relationships cannot exceed {SOURCE_RELATIONSHIPS}")

    if not archive.exists() or force:
        _download(url, archive)

    all_edges: list[tuple[int, int]] = []
    with gzip.open(archive, "rt", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            src, dst = line.split()[:2]
            all_edges.append((int(src), int(dst)))

    if len(all_edges) != SOURCE_RELATIONSHIPS:
        raise RuntimeError(
            f"Expected {SOURCE_RELATIONSHIPS} source relationships, got {len(all_edges)}. "
            "Do not benchmark a silently changed dataset."
        )

    rng = random.Random(seed)
    sampled = rng.sample(all_edges, sample_size)
    sampled.sort()
    node_ids = sorted({value for edge in sampled for value in edge})

    with nodes_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "bucket", "cohort"])
        writer.writeheader()
        for node_id in node_ids:
            writer.writerow({
                "id": node_id,
                "bucket": node_id % 100,
                "cohort": f"c{node_id % 10}",
            })

    with rels_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["src", "dst"])
        writer.writeheader()
        for src, dst in sampled:
            writer.writerow({"src": src, "dst": dst})

    manifest = DatasetManifest(
        source_url=url,
        source_name=SOURCE_NAME,
        source_relationships=SOURCE_RELATIONSHIPS,
        sampled_relationships=len(sampled),
        sampled_nodes=len(node_ids),
        seed=seed,
        nodes_path=str(nodes_csv.relative_to(data_dir.parent)),
        relationships_path=str(rels_csv.relative_to(data_dir.parent)),
        sha256_nodes=_sha256(nodes_csv),
        sha256_relationships=_sha256(rels_csv),
    )
    manifest_path.write_text(json.dumps(manifest.__dict__, indent=2), encoding="utf-8")
    return manifest


def load_manifest(data_dir: Path) -> DatasetManifest:
    path = data_dir / "manifest.json"
    if not path.exists():
        raise FileNotFoundError("Dataset not prepared. Run: python benchmark.py prepare")
    return DatasetManifest(**json.loads(path.read_text(encoding="utf-8")))


def read_nodes(data_dir: Path) -> list[dict]:
    with (data_dir / "nodes.csv").open("r", newline="", encoding="utf-8") as handle:
        return [
            {"id": int(row["id"]), "bucket": int(row["bucket"]), "cohort": row["cohort"]}
            for row in csv.DictReader(handle)
        ]


def read_relationships(data_dir: Path) -> list[dict]:
    with (data_dir / "relationships.csv").open("r", newline="", encoding="utf-8") as handle:
        return [
            {"src": int(row["src"]), "dst": int(row["dst"])}
            for row in csv.DictReader(handle)
        ]


def choose_start_nodes(data_dir: Path, count: int, seed: int) -> list[int]:
    nodes = read_nodes(data_dir)
    ids = [row["id"] for row in nodes]
    if count > len(ids):
        raise ValueError("start_node_count exceeds sampled node count")
    return random.Random(seed).sample(ids, count)


def batches(rows: list[dict], size: int):
    if size <= 0:
        raise ValueError("batch size must be positive")
    for start in range(0, len(rows), size):
        yield rows[start : start + size]


def verify_dataset(data_dir: Path, manifest: DatasetManifest) -> None:
    nodes = data_dir / "nodes.csv"
    rels = data_dir / "relationships.csv"
    if _sha256(nodes) != manifest.sha256_nodes:
        raise RuntimeError("nodes.csv checksum differs from manifest")
    if _sha256(rels) != manifest.sha256_relationships:
        raise RuntimeError("relationships.csv checksum differs from manifest")


def _download(url: str, destination: Path) -> None:
    tmp = destination.with_suffix(destination.suffix + ".part")
    with requests.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()
        with tmp.open("wb") as handle:
            shutil.copyfileobj(response.raw, handle)
    tmp.replace(destination)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
