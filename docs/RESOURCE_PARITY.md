# Resource parity notes

Resource parity is the highest-risk part of this assignment.

CognoDB's free c0 tier publicly advertises burstable 0.5 vCPU, 256 MB memory and 1 GB storage. Other vendors may expose different free-tier resources or may not publish exact compute allocation.

Do not “normalize” performance numbers mathematically after the fact. Either:

1. choose tiers/deployments that are genuinely close in resources, or
2. publish the mismatch and classify that comparison as exploratory rather than resource-parity-valid.

The harness implements option 2 safely by default: missing/mismatched specs cause the fairness gate to fail.

For a stronger submission, look for entry/trial configurations near a common envelope (for example 1 vCPU / 1 GB RAM / ~2 GB storage) and document cost/trial status. If a vendor cannot be configured close to that envelope, keep the platform but explain the limitation prominently.

Also control client-to-database geography. A 5–20 ms network difference can dominate sub-millisecond engine execution times.
