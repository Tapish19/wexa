# Methodology

## Benchmark question

How do five graph database platforms behave on the same relationship-heavy dataset and the same application-level workloads when measured from one client under documented resource constraints?

## Dataset control

The harness downloads SNAP soc-Epinions1 and creates one deterministic sampled dataset. `manifest.json` records the seed and SHA-256 hashes. Every platform must load those exact files.

## Client control

Run all databases from the same benchmark client machine. Record provider, machine type, vCPU/RAM, OS, Python version, region, and approximate network RTT to each database.

## Resource control

Populate `config/platforms.yaml` from the exact vendor console/docs. The fairness gate compares vCPU/RAM/storage against the configured tolerance. Unknown values are not considered equivalent.

## Ingest

Schema/index creation occurs before timed ingest. Node and relationship ingestion are timed separately using the same batch sizes. Counts are verified after loading; a mismatch aborts the run.

## Warm-up

Each read workload receives 25 warm-up requests by default. Warm-up samples are discarded. The next 120 requests are measured.

## Latency

Latency is client-observed elapsed wall time measured with `perf_counter_ns()`. This intentionally includes driver and network time because managed cloud latency is part of user experience.

Report p50 and p95 as required. Mean, min, max, standard deviation and errors are retained for auditability.

## Traversal semantics

Traversal workloads count walks at exact depth 1, 2, or 3 from a start node. Start nodes come from one fixed seeded set shared by all platforms.

## Mixed workload

Default mix is 90% two-hop reads and 10% indexed property updates. Writes modify a non-topological field so graph structure remains constant. Throughput is measured for a fixed 20-second interval at 1, 10, and 40 client workers.

## Failures

Failed operations are never silently discarded. They are counted. A platform-level exception writes a failed result artifact with a caveat before the CLI exits non-zero.

## Reporting

Raw JSON is the source of truth. Markdown tables and charts are generated from JSON rather than manually copied.
