# Graph Database Cloud Benchmarking

Reproducible benchmark harness for the Wexa AI **CognoDB Assignment 1**.

The goal is not to manufacture a winner. The goal is to compare graph databases with the **same data, same logical workloads, same client, documented resources, warm-up, repeated measurements, percentiles, concurrency, and explicit caveats**.

## Platforms

The harness supports:

1. CognoDB Cloud
2. Neo4j AuraDB
3. Memgraph Cloud or a resource-capped deployment
4. FalkorDB Cloud or a resource-capped deployment
5. ArangoDB / ArangoGraph

The adapter layer keeps the logical workload identical while allowing native query-language differences where necessary. CognoDB, Neo4j, and Memgraph use Bolt/Cypher-style access; FalkorDB uses its official Python client and parameterized Cypher; ArangoDB uses the official Python driver and AQL.

## Dataset

Default source: [SNAP soc-Epinions1](https://snap.stanford.edu/data/soc-Epinions1.html).

The source dataset contains **75,879 nodes and 508,837 directed trust relationships**. To remain friendly to small/free tiers, this harness uses a deterministic random sample of **120,000 relationships** by default. The exact sampled node count, checksums, seed, and source URL are written to `data/manifest.json` when you run preparation.

No benchmark run should proceed if the generated CSV checksums differ from the manifest.

## Required workloads covered

| Assignment requirement | Harness implementation |
|---|---|
| Ingest throughput | nodes/s, relationships/s, node load time, relationship load time, total wall-clock |
| 1-hop traversal | p50/p95/mean/stddev/min/max after warm-up |
| 2-hop traversal | p50/p95/mean/stddev/min/max after warm-up |
| 3-hop traversal | p50/p95/mean/stddev/min/max after warm-up |
| Point lookup | indexed `User.id`, p50/p95 |
| Indexed/filtered lookup | indexed `User.bucket`, p50/p95 |
| Aggregation | group users by `bucket`, p50/p95 |
| Mixed read/write | 90% two-hop reads / 10% indexed property updates by default |
| Concurrency | 1 / 10 / 40 clients by default |
| Footprint | adapter-observable value where available; otherwise explicitly `not observable` |

Read workloads default to **25 warm-up iterations + 120 measured iterations**.

## Why the workload is fair

The same sampled graph is loaded everywhere. Each `User` has the same logical properties:

```text
User {
  id: integer,
  bucket: integer 0..99,
  cohort: string,
  benchmark_value: integer
}
```

Every sampled edge is:

```text
(User)-[:TRUSTS]->(User)
```

The mixed write workload changes only `benchmark_value`; it **does not alter graph topology**, so later traversal fan-out is not biased by earlier writes.

All random node choices use fixed seeds. Query text is parameterized. The benchmark measures client-observed wall-clock latency, including network overhead, because the assignment compares managed cloud systems as experienced by an application.

## Resource fairness gate

This is intentionally strict.

`config/platforms.yaml` records for every tested platform:

- exact tier
- exact region
- advertised vCPU
- advertised RAM
- advertised storage
- notes/caveats

The harness checks these values against configurable tolerances and records the outcome in every result JSON. Missing resource values cause the run to be marked **resource-parity invalid**.

That is deliberate: unknown resources must never silently become a “fair” comparison.

> Important: free tiers do not always publish or expose identical resource allocations. If exact parity is impossible, either choose closer entry/trial tiers or publish the mismatch prominently. Never hide it.

## Project structure

```text
.
├── benchmark.py                 # CLI entry point
├── config/
│   ├── benchmark.yaml           # workloads, iterations, sample size
│   └── platforms.example.yaml   # copy to platforms.yaml and fill exact specs
├── graphbench/
│   ├── adapters/                # CognoDB/Neo4j/Memgraph/FalkorDB/ArangoDB
│   ├── cli.py
│   ├── dataset.py
│   ├── fairness.py
│   ├── report.py
│   ├── runner.py
│   └── stats.py
├── data/                        # generated, ignored
├── results/                     # generated, ignored except .gitkeep
├── docs/
│   ├── METHODOLOGY.md
│   ├── RESOURCE_PARITY.md
│   └── ARTICLE_DRAFT.md
└── tests/
```

## Setup

### 1. Create a virtual environment

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

macOS/Linux:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e '.[dev]'
```

### 2. Configure platforms

```bash
cp config/platforms.example.yaml config/platforms.yaml
cp .env.example .env
```

On PowerShell:

```powershell
Copy-Item config/platforms.example.yaml config/platforms.yaml
Copy-Item .env.example .env
```

Fill `.env` with connection credentials. **Never commit `.env`.**

Then edit `config/platforms.yaml` with the exact tier/region/specs actually used.

### 3. Validate configuration before benchmarking

```bash
python benchmark.py doctor
```

This checks:

- platform config exists
- credentials are available
- all endpoints are reachable
- resource/region parity metadata is complete
- fairness tolerance status

Do not ignore a fairness warning in the final report.

### 4. Prepare the public dataset

```bash
python benchmark.py prepare
```

This downloads the original compressed SNAP dataset, validates its relationship count, samples exactly the configured number of relationships using a fixed seed, and writes:

```text
data/nodes.csv
data/relationships.csv
data/manifest.json
```

### 5. Run one platform first

```bash
python benchmark.py run --platform cognodb
```

Then run all configured platforms:

```bash
python benchmark.py run --platform all
```

Or do preparation + all benchmarks + report generation in one command:

```bash
python benchmark.py all --platform all
```

### 6. Generate result tables and charts

```bash
python benchmark.py report
```

The reporter:

- reads `results/latest/*.json`
- creates `results/latest/RESULTS.md`
- creates p95 traversal charts
- replaces the generated results section in this README

## Reproducibility checklist

Before the final published run:

- [ ] Use one benchmark client machine for every platform.
- [ ] Put that client in one documented cloud/provider/region.
- [ ] Place databases in the same or nearest equivalent region.
- [ ] Record all platform tier specs from current vendor console/docs.
- [ ] Run `doctor` and save its output.
- [ ] Prepare the dataset once; do not regenerate it between platforms.
- [ ] Keep `data/manifest.json` with the archived benchmark artifacts.
- [ ] Use the same batch sizes everywhere.
- [ ] Use identical warm-up and measured iteration counts everywhere.
- [ ] Do not benchmark while other workloads use the instances.
- [ ] Record throttling, auto-pause, failed queries, timeouts, and vendor limits.
- [ ] Run the full suite more than once if time allows and report run-to-run variance.

## Logical queries

### Point lookup

```cypher
MATCH (u:User {id: $id})
RETURN u.id
```

### Filtered/indexed lookup

```cypher
MATCH (u:User {bucket: $bucket})
RETURN u.id
LIMIT $limit
```

### Traversal

Example two-hop workload:

```cypher
MATCH (:User {id:$id})-[:TRUSTS*2..2]->(v:User)
RETURN count(v)
```

The harness uses fixed query templates for depths 1, 2, and 3. Only the start node is a runtime parameter.

### Aggregation

```cypher
MATCH (u:User)
RETURN u.bucket AS bucket, count(*) AS users
ORDER BY users DESC, bucket ASC
```

### Mixed write

```cypher
MATCH (u:User {id:$id})
SET u.benchmark_value=$value
RETURN u.id
```

ArangoDB uses the equivalent AQL operations against the same logical node and edge model.

## Result files

Every platform produces a machine-readable JSON file containing:

- harness version
- UTC timestamp
- exact dataset manifest
- client OS/Python/hostname
- platform tier/region/resources
- fairness evaluation
- ingest metrics
- latency distributions
- mixed throughput
- footprint observation
- caveats/failures

Raw result files should be committed for the final submission so reviewers can audit the published tables.

## Cold vs warm numbers

The required main tables are **warm** measurements. The loader/reset phase is separate. If you add cold-start measurements, publish them in a separate table and do not mix them with warm percentiles.

## Caveats to document honestly

Examples:

- an advertised free tier does not disclose vCPU
- a service auto-paused before a run
- one platform required a free trial instead of a permanent free tier
- region equivalence was approximate
- network RTT differed materially
- resource usage was not exposed through the client API
- one engine's query language required an equivalent AQL expression rather than Cypher
- an in-memory engine's persistence model differs from a disk-oriented engine

These are methodology facts, not embarrassments. Hiding them would make the benchmark weaker.

## Benchmark results

<!-- RESULTS:START -->
## Benchmark Results

Generated by the harness from `results/latest/*.json`.

### Data loading

| Platform | Nodes/s | Relationships/s | Total load (s) |
|---|---:|---:|---:|
| ArangoDB | 27292.64 | 17080.17 | 8.47 |
| CognoDB Cloud | 1238.04 | 2403.86 | 81.67 |
| FalkorDB | 19145.26 | 9592.44 | 14.56 |
| Memgraph | 17211.90 | 57913.17 | 4.36 |
| Neo4j Community | 3394.53 | 5828.02 | 32.17 |

### Read latency p50 / p95 (ms)

| Platform | point_lookup | filtered_lookup | traversal_1_hop | traversal_2_hop | traversal_3_hop | aggregation |
|---|---:|---:|---:|---:|---:|---:|
| ArangoDB | 44.25 / 48.06 | 45.19 / 48.70 | 44.52 / 48.25 | 47.27 / 48.57 | 46.59 / 49.46 | 55.63 / 61.03 |
| CognoDB Cloud | 332.81 / 658.87 | 398.68 / 750.28 | 328.30 / 489.13 | 274.68 / 781.05 | 292.44 / 618.92 | 393.92 / 1084.42 |
| FalkorDB | 0.87 / 1.45 | 1.87 / 2.76 | 1.07 / 1.59 | 1.00 / 1.36 | 1.25 / 2.52 | 10.64 / 47.13 |
| Memgraph | 0.64 / 1.09 | 2.95 / 3.80 | 0.79 / 1.37 | 0.81 / 1.24 | 0.84 / 2.20 | 8.60 / 43.88 |
| Neo4j Community | 4.51 / 85.17 | 5.98 / 81.28 | 3.43 / 55.41 | 3.42 / 64.74 | 3.50 / 68.63 | 10.15 / 88.05 |

### Mixed read/write throughput

| Platform | 1 clients QPS | 10 clients QPS | 40 clients QPS |
|---|---:|---:|---:|
| ArangoDB | 21.87 | 204.45 | 516.28 |
| CognoDB Cloud | 2.92 | 26.15 | 122.05 |
| FalkorDB | 835.91 | 1013.63 | 1079.50 |
| Memgraph | 635.79 | 707.05 | 768.85 |
| Neo4j Community | 203.04 | 168.66 | 325.54 |

### Resource / fairness notes

- Resource-parity valid: **True**
- Region-parity valid: **False**
- Caveat: Platforms are configured in different region labels: local-smoke-test, us-east4
- ArangoDB footprint: `{"observable": false, "notes": "record instance metrics from vendor console separately"}`
- ArangoDB caveat: Platforms are configured in different region labels: local-smoke-test, us-east4
- CognoDB Cloud footprint: `{"observable": false, "notes": "not observable through the benchmark client"}`
- FalkorDB footprint: `{"observable": false, "notes": "not observable through the benchmark client"}`
- FalkorDB caveat: Platforms are configured in different region labels: local-smoke-test, us-east4
- Memgraph footprint: `{"observable": false, "notes": "not observable through the benchmark client"}`
- Memgraph caveat: Platforms are configured in different region labels: local-smoke-test, us-east4
- Neo4j Community footprint: `{"observable": false, "notes": "not observable through the benchmark client"}`
- Neo4j Community caveat: Platforms are configured in different region labels: local-smoke-test, us-east4
<!-- RESULTS:END -->

## Analysis

Do not write the final “winner” analysis before collecting the data. Explain patterns that are supported by evidence, distinguish architecture hypotheses from verified causes, and avoid claiming causality from one benchmark.

Use `docs/ARTICLE_DRAFT.md` as the public-facing technical article structure after the real results exist.

## Security

- Secrets are read only from environment variables.
- `.env` and `.env.*` are ignored, except `.env.example`.
- No connection URI/password should appear in result JSON or README.
- Result metadata stores tier/region/specs, not credentials.

## Tests

```bash
pytest
ruff check .
```

Tests cover percentile calculation, error accounting, assignment floors, fairness validation, deterministic batching, and secret placeholders.

## Sources to verify immediately before publishing

Benchmark methodology depends on current vendor tiers. Re-check these immediately before the final run:

- CognoDB docs/pricing: https://cognodb.com/docs and https://cognodb.com/pricing
- Neo4j Aura docs/pricing: https://neo4j.com/docs/aura/ and https://neo4j.com/pricing/
- Memgraph pricing: https://memgraph.com/pricing
- FalkorDB cloud free tier: https://docs.falkordb.com/cloud/free-tier.html
- ArangoDB documentation: https://docs.arango.ai/
- SNAP Epinions source: https://snap.stanford.edu/data/soc-Epinions1.html

## Submission

Email the public GitHub repository URL to `hr@wexa.ai` with subject:

```text
CognoDB Assignment 1 – <Your Name>
```

The assignment does not ask for a hosted frontend. The repository, reproducible code, real benchmark results, methodology, analysis, and communication quality are the deliverables.
