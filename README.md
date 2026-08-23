# Graph Database Cloud Benchmarking

Reproducible benchmark harness for the **Wexa AI — CognoDB Assignment 1: Graph Database Cloud Benchmarking**.

The purpose of this project is not to manufacture a winner. It is to compare CognoDB with multiple graph database engines using the **same dataset, same logical workloads, same benchmark harness, documented resource limits, warm-up, repeated measurements, percentiles, concurrency tests, and explicit methodology caveats**.

The benchmark currently covers:

1. CognoDB Cloud
2. Neo4j Community
3. Memgraph
4. FalkorDB
5. ArangoDB

---

## Benchmark status

All five database adapters successfully completed the benchmark suite.

However, the current run has an important limitation:

> **Important methodology limitation:** CognoDB was benchmarked remotely in `us-east4`, while Neo4j, Memgraph, FalkorDB, and ArangoDB were executed in resource-capped Docker containers on the benchmark client machine.
>
> CPU and memory parity was enforced for the local containers, but **region/network parity was not achieved**.
>
> Therefore, the latency and QPS numbers below must **not** be interpreted as direct engine-to-engine performance ratios.

The benchmark harness correctly reports:

```text
Resource-parity valid: True
Region-parity valid: False
```

A stricter follow-up experiment would place all database servers in the same cloud region and run the workload from one independent benchmark-client host.

---

# Platforms tested

| Platform        | Deployment used       |                      CPU |         RAM | Region / location       |
| --------------- | --------------------- | -----------------------: | ----------: | ----------------------- |
| CognoDB Cloud   | Managed `c0` instance | Burstable up to 0.5 vCPU |      512 MB | `us-east4`              |
| Neo4j Community | Docker                |             0.5 vCPU cap | 512 MiB cap | Local benchmark machine |
| Memgraph        | Docker                |             0.5 vCPU cap | 512 MiB cap | Local benchmark machine |
| FalkorDB        | Docker                |             0.5 vCPU cap | 512 MiB cap | Local benchmark machine |
| ArangoDB        | Docker                |             0.5 vCPU cap | 512 MiB cap | Local benchmark machine |

For the Docker platforms, the resource caps were enforced using:

```text
--cpus="0.5"
--memory="512m"
--memory-swap="512m"
```

Example verification:

```text
CPU=500000000
RAM=536870912
```

which corresponds to:

```text
0.5 vCPU
512 MiB RAM
```

### Storage caveat

CognoDB's tested `c0` instance exposed a **1 GiB storage limit**.

The Docker containers were **not hard quota-limited to exactly 1 GiB of disk storage**.

The benchmark dataset remained comfortably below the CognoDB storage ceiling, but this is still reported as a methodology limitation rather than claiming exact disk parity.

---

# Dataset

The benchmark uses the public **SNAP soc-Epinions1** social trust graph.

Source:

```text
https://snap.stanford.edu/data/soc-Epinions1.html
```

Original source graph:

| Metric                       |   Value |
| ---------------------------- | ------: |
| Nodes                        |  75,879 |
| Directed trust relationships | 508,837 |

To remain practical for small/free database tiers, the harness generates a deterministic sample.

### Exact benchmark dataset

| Metric                |        Value |
| --------------------- | -----------: |
| Sampled nodes         |   **39,313** |
| Sampled relationships |  **120,000** |
| Sampling seed         | **20260822** |
| Relationship type     |     `TRUSTS` |

Generated files:

```text
data/nodes.csv
data/relationships.csv
data/manifest.json
```

Prepared dataset checksums:

```text
nodes.csv:
2a3533fce5950002298f0e6011cc9b2c8f09747071e66516e48d91d10b23e446

relationships.csv:
f95863f01f86bb672430c6dfb4de1c2302a285a344a102270b30cdfb21664724
```

The same generated files are used for every platform.

No benchmark run should proceed against a regenerated or different dataset without updating the manifest and documenting the change.

---

# Logical data model

Each graph contains `User` nodes.

```text
User {
    id: integer,
    bucket: integer 0..99,
    cohort: string,
    benchmark_value: integer
}
```

Relationships use a single logical type:

```text
(User)-[:TRUSTS]->(User)
```

The topology is identical across every platform.

The mixed write workload updates only:

```text
benchmark_value
```

It does **not** create or remove relationships, so later traversal workloads are not biased by topology changes caused by earlier writes.

---

# Required benchmark workloads

| Assignment requirement  | Harness implementation          |
| ----------------------- | ------------------------------- |
| Node ingestion          | Nodes/second                    |
| Relationship ingestion  | Relationships/second            |
| Total loading           | Wall-clock seconds              |
| Point lookup            | p50 / p95 latency               |
| Indexed/filtered lookup | p50 / p95 latency               |
| 1-hop traversal         | p50 / p95                       |
| 2-hop traversal         | p50 / p95                       |
| 3-hop traversal         | p50 / p95                       |
| Aggregation             | p50 / p95                       |
| Mixed reads/writes      | Sustained QPS                   |
| Concurrency             | 1 / 10 / 40 clients             |
| Resource footprint      | Reported where observable       |
| Error accounting        | Recorded by harness             |
| Warm-up                 | Performed before measured reads |

Read workloads use:

```text
25 warm-up iterations
120 measured iterations
```

The assignment asks for at least 100 measured read iterations after warm-up; this benchmark uses 120.

---

# Query methodology

All runtime values are passed as parameters.

No benchmark workload constructs Cypher using string-concatenated user/runtime values.

## Point lookup

```cypher
MATCH (u:User {id: $id})
RETURN u.id
```

The `id` property is indexed where supported.

---

## Indexed / filtered lookup

```cypher
MATCH (u:User {bucket: $bucket})
RETURN u.id
LIMIT $limit
```

The `bucket` property is indexed where supported.

---

## 1-hop traversal

```cypher
MATCH (:User {id:$id})-[:TRUSTS*1..1]->(v:User)
RETURN count(v)
```

---

## 2-hop traversal

```cypher
MATCH (:User {id:$id})-[:TRUSTS*2..2]->(v:User)
RETURN count(v)
```

---

## 3-hop traversal

```cypher
MATCH (:User {id:$id})-[:TRUSTS*3..3]->(v:User)
RETURN count(v)
```

Only the start-node identifier changes between measured queries.

Random node selection uses deterministic seeds.

---

## Aggregation

```cypher
MATCH (u:User)
RETURN u.bucket AS bucket, count(*) AS users
ORDER BY users DESC, bucket ASC
```

---

## Mixed write

```cypher
MATCH (u:User {id:$id})
SET u.benchmark_value=$value
RETURN u.id
```

The default mixed workload is approximately:

```text
90% reads
10% writes
```

The read operation uses graph traversal while the write operation changes an indexed node property.

---

# Cross-database query equivalence

CognoDB, Neo4j, and Memgraph use Cypher/Bolt-style access.

FalkorDB uses its Python graph client and parameterized Cypher-compatible queries.

ArangoDB uses equivalent **AQL** operations against the same logical node and edge model.

Query syntax therefore differs where required by the database, but the **logical operation being measured remains equivalent**.

---

# Benchmark environment

The benchmark client used for these recorded runs was the same Windows development machine for every platform.

The Python benchmark environment used Python 3.11.

The following remained unchanged between platform runs:

* benchmark source code
* benchmark client
* dataset
* dataset checksums
* random seeds
* node selection logic
* workload definitions
* warm-up count
* measured iteration count
* concurrency levels
* read/write ratio

The local Docker engines were executed **one at a time** so that they did not compete with another benchmark database for the same container-host resources.

---

# Fairness methodology

Benchmark fairness is treated as a first-class result rather than assumed.

`config/platforms.yaml` records:

* platform
* tier
* region
* vCPU
* memory
* storage metadata
* relevant caveats

The harness checks those values and writes a fairness assessment into the result files.

Missing or different resource metadata does not silently become a fair result.

---

## Resource parity

For this run:

```text
Resource-parity valid: True
```

The CognoDB baseline and local Docker competitors were configured around:

```text
0.5 vCPU
512 MB / MiB RAM
```

The CPU and memory controls for the Docker platforms were enforced through Docker runtime limits.

### Important storage qualification

The resource checker contains `storage_gb` metadata, but the Docker containers were **not actually restricted using a 1 GiB filesystem quota**.

Therefore:

* CPU parity: enforced
* RAM parity: enforced
* storage dataset size: below 1 GiB
* hard Docker disk quota parity: **not enforced**

This limitation must be considered when interpreting the resource-parity result.

---

# Region parity

For the current run:

```text
Region-parity valid: False
```

CognoDB:

```text
us-east4
```

Competitors:

```text
local-smoke-test
```

The report correctly records:

```text
Platforms are configured in different region labels:
local-smoke-test, us-east4
```

This difference has a major effect on client-observed latency.

CognoDB requests include network round-trip time between the benchmark client and a remote managed service.

The Docker competitors communicate through the local machine.

Therefore numbers such as:

```text
0.64 ms local lookup
vs.
332 ms remote lookup
```

cannot be interpreted as a pure database-engine performance ratio.

---

# Project structure

```text
.
├── .github/
│   └── workflows/                # CI
│
├── benchmark.py                  # Main CLI
│
├── config/
│   ├── benchmark.yaml            # Workload configuration
│   ├── platforms.example.yaml    # Safe platform template
│   └── platforms.yaml            # Benchmark metadata; no secrets
│
├── data/
│   ├── nodes.csv
│   ├── relationships.csv
│   └── manifest.json
│
├── docs/
│   ├── METHODOLOGY.md
│   ├── RESOURCE_PARITY.md
│   └── ARTICLE_DRAFT.md
│
├── graphbench/
│   ├── adapters/
│   │   ├── bolt.py
│   │   ├── falkordb.py
│   │   └── arangodb.py
│   ├── cli.py
│   ├── config.py
│   ├── dataset.py
│   ├── fairness.py
│   ├── report.py
│   ├── runner.py
│   └── stats.py
│
├── results/
│   ├── latest/
│   │   ├── RESULTS.md
│   │   └── generated charts
│   └── <timestamp>/
│       └── raw platform JSON
│
├── scripts/
│
├── tests/
│
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Makefile
├── pyproject.toml
├── requirements.txt
└── README.md
```

The final repository includes the raw result artifacts so reviewers can audit the generated tables.

---

# Installation

## Windows PowerShell

Create a clean Python 3.11 environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Upgrade pip:

```powershell
python -m pip install --upgrade pip setuptools wheel
```

Install the project:

```powershell
python -m pip install -e ".[dev]"
```

Verify:

```powershell
python --version
```

Expected:

```text
Python 3.11.x
```

---

## macOS / Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip setuptools wheel
pip install -e '.[dev]'
```

---

# Environment configuration

Create the local environment file:

### PowerShell

```powershell
Copy-Item .env.example .env
```

### Linux/macOS

```bash
cp .env.example .env
```

Never commit `.env`.

Example structure:

```env
# CognoDB
COGNODB_URI=
COGNODB_USER=cognodb
COGNODB_PASSWORD=

# Neo4j
NEO4J_URI=
NEO4J_USER=
NEO4J_PASSWORD=

# Memgraph
MEMGRAPH_URI=
MEMGRAPH_USER=
MEMGRAPH_PASSWORD=

# FalkorDB
FALKORDB_HOST=
FALKORDB_PORT=6379
FALKORDB_USER=
FALKORDB_PASSWORD=
FALKORDB_SSL=false

# ArangoDB
ARANGODB_URL=
ARANGODB_DATABASE=graphbench
ARANGODB_USER=
ARANGODB_PASSWORD=
```

All credentials are read through environment variables.

No database password or private connection URI belongs in source control.

---

# Platform configuration

Copy:

```powershell
Copy-Item config/platforms.example.yaml config/platforms.yaml
```

Edit:

```text
config/platforms.yaml
```

with the actual metadata used during the run.

Example:

```yaml
platforms:
  cognodb:
    enabled: true
    adapter: bolt
    dialect: cognodb
    display_name: CognoDB Cloud
    uri_env: COGNODB_URI
    user_env: COGNODB_USER
    password_env: COGNODB_PASSWORD
    database: null
    region: us-east4
    tier: c0
    advertised:
      vcpu: 0.5
      memory_mb: 512
      storage_gb: 1
```

Secrets remain in `.env`; only environment-variable names are stored in YAML.

---

# Validate configuration

Run:

```bash
python benchmark.py doctor
```

`doctor` checks:

* configuration syntax
* credentials
* endpoint connectivity
* enabled platforms
* CPU/RAM/storage metadata
* resource parity
* region parity
* fairness warnings

Example from the current benchmark:

```text
Connectivity:
[OK] cognodb: CognoDB Cloud
[OK] arangodb: ArangoDB
```

and:

```text
resource_parity_valid: true
region_parity_valid: false
```

A fairness warning should never simply be removed to make the report appear green.

---

# Prepare the dataset

Run:

```bash
python benchmark.py prepare
```

The preparation step:

1. downloads SNAP `soc-Epinions1`
2. validates the original relationship count
3. deterministically selects 120,000 relationships
4. derives the associated nodes
5. writes CSV files
6. records checksums and the random seed

Example output:

```json
{
  "source_name": "SNAP soc-Epinions1",
  "source_relationships": 508837,
  "sampled_relationships": 120000,
  "sampled_nodes": 39313,
  "seed": 20260822
}
```

The dataset should be prepared once and then reused for every database.

---

# Run benchmarks

## Single platform

CognoDB:

```bash
python benchmark.py run --platform cognodb
```

Neo4j:

```bash
python benchmark.py run --platform neo4j
```

Memgraph:

```bash
python benchmark.py run --platform memgraph
```

FalkorDB:

```bash
python benchmark.py run --platform falkordb
```

ArangoDB:

```bash
python benchmark.py run --platform arangodb
```

---

## All enabled platforms

```bash
python benchmark.py run --platform all
```

or:

```bash
python benchmark.py all --platform all
```

---

# Generate the report

Run:

```bash
python benchmark.py report
```

The reporter reads:

```text
results/latest/*.json
```

and generates:

```text
results/latest/RESULTS.md
```

along with benchmark charts.

Raw JSON files remain the source of truth.

---

# Benchmark results

These are the recorded results from the current benchmark run.

Again:

> **CognoDB was remote while the competing Docker databases were local. Region parity is false. These results should be treated as application-observed measurements under the documented environment, not as pure engine performance rankings.**

---

## Data loading

| Platform        |   Nodes/s | Relationships/s | Total load (s) |
| --------------- | --------: | --------------: | -------------: |
| ArangoDB        | 27,292.64 |       17,080.17 |           8.47 |
| CognoDB Cloud   |  1,238.04 |        2,403.86 |          81.67 |
| FalkorDB        | 19,145.26 |        9,592.44 |          14.56 |
| Memgraph        | 17,211.90 |       57,913.17 |           4.36 |
| Neo4j Community |  3,394.53 |        5,828.02 |          32.17 |

---

# Read latency — p50 / p95

All values are milliseconds.

| Platform        |    Point lookup | Filtered lookup |           1-hop |           2-hop |           3-hop |      Aggregation |
| --------------- | --------------: | --------------: | --------------: | --------------: | --------------: | ---------------: |
| ArangoDB        |   44.25 / 48.06 |   45.19 / 48.70 |   44.52 / 48.25 |   47.27 / 48.57 |   46.59 / 49.46 |    55.63 / 61.03 |
| CognoDB Cloud   | 332.81 / 658.87 | 398.68 / 750.28 | 328.30 / 489.13 | 274.68 / 781.05 | 292.44 / 618.92 | 393.92 / 1084.42 |
| FalkorDB        |     0.87 / 1.45 |     1.87 / 2.76 |     1.07 / 1.59 |     1.00 / 1.36 |     1.25 / 2.52 |    10.64 / 47.13 |
| Memgraph        |     0.64 / 1.09 |     2.95 / 3.80 |     0.79 / 1.37 |     0.81 / 1.24 |     0.84 / 2.20 |     8.60 / 43.88 |
| Neo4j Community |    4.51 / 85.17 |    5.98 / 81.28 |    3.43 / 55.41 |    3.42 / 64.74 |    3.50 / 68.63 |    10.15 / 88.05 |

---

# Mixed read/write throughput

| Platform        | 1 client QPS | 10 clients QPS | 40 clients QPS |
| --------------- | -----------: | -------------: | -------------: |
| ArangoDB        |        21.87 |         204.45 |         516.28 |
| CognoDB Cloud   |         2.92 |          26.15 |         122.05 |
| FalkorDB        |       835.91 |       1,013.63 |       1,079.50 |
| Memgraph        |       635.79 |         707.05 |         768.85 |
| Neo4j Community |       203.04 |         168.66 |         325.54 |

---

# Resource / fairness result

```text
Resource-parity valid: True
Region-parity valid: False
```

Primary caveat:

```text
Platforms are configured in different region labels:
local-smoke-test, us-east4
```

Observed resource footprint through benchmark clients:

| Platform        | Footprint observability                      |
| --------------- | -------------------------------------------- |
| CognoDB         | Not observable through benchmark client      |
| Neo4j Community | Not observable through benchmark client      |
| Memgraph        | Not observable through benchmark client      |
| FalkorDB        | Not observable through benchmark client      |
| ArangoDB        | Record instance/container metrics separately |

Where direct database-client APIs do not expose underlying host memory/CPU usage, the result is reported as **not observable** rather than estimated.

---

# Analysis

All five database adapters successfully loaded the same deterministic SNAP Epinions sample and completed the required lookup, traversal, aggregation, and mixed read/write workloads.

The most important conclusion from the current experiment is **not which database produced the smallest latency number**. The strongest finding is that deployment locality materially affects a client-observed database benchmark.

CognoDB was accessed as a managed cloud database in `us-east4`, whereas Neo4j, Memgraph, FalkorDB, and ArangoDB ran as Docker containers on the benchmark client machine.

As a result, CognoDB measurements include remote network round-trip time while the local databases avoid most network latency.

---

## Data loading observations

Memgraph produced the shortest measured total load time:

```text
4.36 seconds
```

followed by:

```text
ArangoDB   8.47 s
FalkorDB  14.56 s
Neo4j     32.17 s
CognoDB   81.67 s
```

The same locality limitation applies to loading.

The four Docker engines communicate locally, whereas data sent to CognoDB must cross a network connection to the managed service.

Therefore the measured loading differences represent **end-to-end client experience in this environment**, not isolated storage-engine ingest speed.

---

## Read latency observations

The local engines showed substantially lower client-observed lookup and traversal latencies.

For example:

```text
Memgraph point lookup p50:
0.64 ms

FalkorDB point lookup p50:
0.87 ms

Neo4j point lookup p50:
4.51 ms

ArangoDB point lookup p50:
44.25 ms

CognoDB point lookup p50:
332.81 ms
```

It would be incorrect to conclude from these values that one local database engine is hundreds of times intrinsically faster than CognoDB.

CognoDB includes remote-service and network latency that is absent from the localhost measurements.

---

## Traversal observations

CognoDB's measured median traversal latencies were:

```text
1-hop: 328.30 ms
2-hop: 274.68 ms
3-hop: 292.44 ms
```

The fact that the 2-hop median is lower than the 1-hop median demonstrates why graph traversal depth alone cannot be assumed to dominate these measurements.

For the remote CognoDB run, transport/service latency appears large enough that smaller differences in graph execution time may be masked by network variance.

A more rigorous causal analysis would require:

* server-side query execution timings
* network RTT measurements
* multiple independent benchmark runs
* all databases located in equivalent regions

Without those controls, the benchmark should report the observation without claiming a verified root cause.

---

## Tail latency

CognoDB's p95 values are substantially higher than its p50 values on several workloads.

For example:

```text
Aggregation
p50: 393.92 ms
p95: 1084.42 ms
```

and:

```text
2-hop traversal
p50: 274.68 ms
p95: 781.05 ms
```

This indicates greater end-to-end variability in this run.

Possible contributors could include:

* network variation
* managed-service scheduling
* burstable resource behavior
* background service activity
* query execution variance

The benchmark does not contain enough evidence to attribute the variability to any one cause.

---

## Mixed workload observations

At 40 concurrent clients:

```text
FalkorDB       1079.50 QPS
Memgraph        768.85 QPS
ArangoDB        516.28 QPS
Neo4j           325.54 QPS
CognoDB         122.05 QPS
```

Again, the local-vs-cloud difference prevents treating this as a clean engine ranking.

CognoDB does show substantial scaling from:

```text
1 client:   2.92 QPS
10 clients: 26.15 QPS
40 clients: 122.05 QPS
```

This suggests additional concurrency can hide a meaningful portion of the per-request waiting time seen by a single client.

---

# What this benchmark demonstrates

The benchmark successfully demonstrates:

* one reproducible public graph dataset
* more than 100,000 relationships
* deterministic sampling
* five database implementations
* parameterized queries
* identical logical workload definitions
* warm-up
* 120 measured read iterations
* p50 and p95 reporting
* ingest measurements
* 1-hop traversal
* 2-hop traversal
* 3-hop traversal
* indexed lookups
* aggregation
* concurrent mixed read/write workloads
* concurrency sweeps
* raw machine-readable results
* automated report generation
* resource metadata
* explicit fairness validation
* honest methodology caveats

It also demonstrates an important benchmarking principle:

> **Matching database workloads is not sufficient by itself. Infrastructure placement, network distance, resource allocation, persistence behavior, and platform architecture can materially affect observed results.**

---

# What should be improved in a follow-up run

A stronger second experiment would use:

```text
Independent benchmark client
          |
          ├── CognoDB
          |
          ├── Neo4j
          |
          ├── Memgraph
          |
          ├── FalkorDB
          |
          └── ArangoDB
```

with all five database servers located in the same or nearest-equivalent cloud region.

The self-hosted engines should again be capped to:

```text
0.5 vCPU
512 MiB RAM
```

and should additionally use a verified storage quota if strict 1 GiB storage parity is required.

This would remove the largest limitation in the current experiment: **localhost versus remote-cloud network asymmetry**.

---

# Reproducibility checklist

Before reproducing or publishing another benchmark run:

* [ ] Use one benchmark client machine.
* [ ] Record the benchmark client's environment.
* [ ] Use the same dataset files for every platform.
* [ ] Verify dataset checksums.
* [ ] Keep the sampling seed unchanged.
* [ ] Record every platform's exact deployment model.
* [ ] Record CPU limits.
* [ ] Record RAM limits.
* [ ] Record storage limits honestly.
* [ ] Record database region/location.
* [ ] Use identical warm-up counts.
* [ ] Use identical measured iteration counts.
* [ ] Use identical concurrency values.
* [ ] Run databases without unrelated workloads.
* [ ] Record failed queries and timeouts.
* [ ] Record service throttling or auto-pause behavior.
* [ ] Preserve raw JSON results.
* [ ] Run multiple full repetitions where time allows.
* [ ] Never hide a resource or region mismatch.

---

# Raw result artifacts

Each platform creates a timestamped machine-readable JSON result.

Examples:

```text
results/<timestamp>/cognodb.json
results/<timestamp>/neo4j.json
results/<timestamp>/memgraph.json
results/<timestamp>/falkordb.json
results/<timestamp>/arangodb.json
```

Each result contains information such as:

* benchmark timestamp
* dataset metadata
* dataset checksums
* client environment
* platform metadata
* resource metadata
* fairness evaluation
* ingest metrics
* read latency distributions
* mixed throughput
* failures
* footprint observations
* caveats

The JSON files are the source of truth for generated tables.

---

# Cold vs warm numbers

The primary read tables contain **warm measurements**.

The harness separates database reset/loading from measured read workloads.

If cold-start benchmarks are added in the future, they should be reported separately rather than mixed with the warm p50/p95 values.

---

# Error handling

The harness records benchmark failures instead of silently discarding them.

Examples include:

* connection errors
* query exceptions
* unavailable platforms
* timeout behavior
* failed concurrent operations

A failed query should never be counted as a successful low-latency operation.

---

# Security

Credentials are read only from environment variables.

The repository must not contain:

```text
.env
real passwords
private connection credentials
API secrets
```

`.gitignore` includes:

```gitignore
.env
.env.local
.env.*
!.env.example

.venv/
venv/
env/

__pycache__/
*.py[cod]
*.egg-info/
.pytest_cache/
.ruff_cache/

*.log
```

`.env.example` contains only placeholders.

Before publishing:

```powershell
git check-ignore -v .env
```

and:

```powershell
git ls-files .env
```

The second command should produce no output.

---

# Tests

Run:

```bash
pytest
```

and:

```bash
ruff check .
```

The test suite covers core benchmark functionality including:

* percentile calculation
* benchmark floors
* fairness validation
* deterministic behavior
* batching
* error accounting
* secret placeholder behavior

---

# Re-running with Docker

The competitor databases can be resource-capped with Docker.

Example Neo4j:

```powershell
docker run -d `
  --name wexa-neo4j `
  --cpus="0.5" `
  --memory="512m" `
  --memory-swap="512m" `
  -p 7474:7474 `
  -p 7687:7687 `
  -e NEO4J_AUTH=neo4j/YOUR_PASSWORD `
  -e NEO4J_server_memory_heap_initial__size=128m `
  -e NEO4J_server_memory_heap_max__size=192m `
  -e NEO4J_server_memory_pagecache_size=128m `
  neo4j:5-community
```

Verify resource enforcement:

```powershell
docker inspect wexa-neo4j --format "CPU={{.HostConfig.NanoCpus}} RAM={{.HostConfig.Memory}}"
```

Expected:

```text
CPU=500000000 RAM=536870912
```

---

# Extending the harness

The benchmark architecture separates workload execution from database-specific adapters.

A new graph engine can be added by implementing the adapter interface for:

* connection
* schema/index creation
* reset
* node loading
* relationship loading
* point lookup
* filtered lookup
* traversal
* aggregation
* write workload
* resource observation

This makes the repository usable beyond the original assignment.

---

# Limitations

The current benchmark has the following known limitations.

### 1. Region mismatch

```text
CognoDB: us-east4
Competitors: local benchmark machine
```

This is the most important limitation.

### 2. Network asymmetry

CognoDB includes remote network latency.

The Docker engines do not.

### 3. Docker disk quota

CPU and RAM were hard-capped.

Disk storage was not hard-limited to exactly 1 GiB per Docker engine.

### 4. Single primary benchmark run

The published table represents one collected result set per platform.

Multiple full independent repetitions would enable stronger run-to-run variance analysis.

### 5. Footprint observability

Some platforms do not expose host memory/storage/CPU usage through the benchmark client.

Those values are reported as:

```text
not observable
```

instead of estimated.

### 6. Database architecture differences

The compared products have different:

* storage engines
* persistence models
* network protocols
* query languages
* indexing implementations
* memory behavior
* managed vs self-hosted architecture

The benchmark attempts to make logical workloads equivalent without pretending that the underlying architectures are identical.

---

# Conclusion

This project successfully implements an automated benchmark harness across CognoDB and four other graph database systems using the same deterministic graph dataset and workload definitions.

The results show major differences in observed ingest throughput, query latency, tail latency, and concurrent throughput.

However, the largest lesson from the current experiment is methodological.

Because CognoDB was remote while the competing Docker engines were local, the recorded performance values combine **database performance with infrastructure placement and network effects**.

For that reason, this report intentionally avoids declaring a universal benchmark winner.

The current run is useful as:

* a reproducible engineering benchmark
* a validation of the cross-database harness
* a study of end-to-end client-observed performance
* an example of why resource and region parity must be treated explicitly

A follow-up run with all database servers in the same cloud region would provide a substantially stronger basis for direct engine comparison.

---

# References

Benchmark methodology and platform configuration should be checked against current vendor documentation before reproducing the experiment.

* CognoDB documentation:
  https://cognodb.com/docs

* CognoDB pricing:
  https://cognodb.com/pricing

* Neo4j documentation:
  https://neo4j.com/docs/

* Memgraph documentation:
  https://memgraph.com/docs

* FalkorDB documentation:
  https://docs.falkordb.com/

* ArangoDB documentation:
  https://docs.arango.ai/

* SNAP Epinions dataset:
  https://snap.stanford.edu/data/soc-Epinions1.html

---

# Submission

This repository was prepared for:

```text
Wexa AI
CognoDB Assignment 1
Graph Database Cloud Benchmarking
```

Required deliverable:

```text
Public GitHub repository URL
```

Submission email:

```text
hr@wexa.ai
```

Subject:

```text
CognoDB Assignment 1 – <Your Name>
```

The assignment does not require a hosted frontend or application demo for this benchmark task.

The repository contains:

* benchmark harness
* five database adapters
* dataset preparation
* reproducible configuration
* raw benchmark results
* generated result tables
* charts
* methodology
* fairness analysis
* caveats
* automated tests
* reproduction instructions
