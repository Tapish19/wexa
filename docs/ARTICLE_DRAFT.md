# Five Graph Databases, One Graph, No Cherry-Picking

> Fill this article only after real runs exist. Do not invent numbers.

## Hook

Graph database benchmarks are easy to make misleading: change the graph, change the hardware, change the query semantics, or report only averages. This experiment tries to remove those escape hatches.

## What I compared

CognoDB Cloud plus four graph database alternatives, using one deterministic sample of the public SNAP Epinions trust network.

## Rules before results

- identical graph files
- documented resources
- one client machine and region
- fixed warm-up
- at least 100 measured reads per workload
- p50 and p95, not only averages
- fixed concurrency sweep
- failed operations counted
- raw JSON published

## The graph

Describe node/relationship counts from `data/manifest.json` and show the logical schema.

## What surprised me

Insert observations supported by real measurements.

## Where the benchmark is imperfect

List every tier mismatch, network caveat, throttling event, persistence difference, and unobservable footprint metric.

## What the numbers do NOT prove

This workload does not prove one database is universally faster. It measures one public graph, a bounded set of transactional traversals/lookups/updates, and the chosen resource envelope.

## Reproduce it

Link the public GitHub repo and give the one-command run path.
