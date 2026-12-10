# Reproduce the basic Studio path

The exact source has passed the recorded native basic path. To reproduce, deploy `MetricEnvelope.py` without constructor arguments.
Use synthetic records, an isolated test account and zero transaction value.

1. From one owner call `open_case` with:
   - `metric`: `Service X p95 request latency`
   - `context`: `Synthetic service X, workload W, observation window T. Both supplied records constrain this same exact p95 quantity, not separate samples.`
   - `threshold_us`: `30000`
   - `reports` (JSON string):

```json
[
  {"name":"A","text":"Synthetic constraint on service X p95 latency for workload W and observation window T. This is a closed interval constraint on the same exact quantity as record B.","lower":20,"upper":30,"unit":"ms"},
  {"name":"B","text":"Synthetic constraint on service X p95 latency for workload W and observation window T. This is a closed interval constraint on the same exact quantity as record A.","lower":25000,"upper":35000,"unit":"us"}
]
```

2. Read `get_case(0)`, copy its actual `case_hash`, then call
   `assess(0, exact_case_hash)`. Inspect the full persisted receipt. A matching
   complete semantic classification should derive intersection `[25000,30000]`
   microseconds and `PASSES` under the inclusive 30,000 threshold.
3. Call `consume(0, exact_receipt_hash)`. Verify `CONSUMED` and read
   `get_consumed_certificate(0)`. The returned numerical certificate must match
   the stored receipt.

Save the matching source hash, address, finalized assessment and consumption
transactions. Check consensus acceptance separately from transaction finalization
and leader execution. Preserve any unexpected outcome rather than claiming success.
This basic path is enough for the release; no additional edge-case sweep is required.
