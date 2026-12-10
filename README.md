# MetricEnvelope

A reusable latency-constraint primitive: GenLayer validators decide whether supplied
technical reports describe the same metric; exact integer arithmetic decides what
their declared bounds imply.

The owner locks a metric, its workload/aggregation/window, an inclusive upper
threshold in microseconds, and one to six supplied reports. Each report contains
`name`, complete context `text`, integer `lower`/`upper`, and `unit` (`us`, `ms`, `s`).
Independent validators rebuild the entire canonical receipt, including the ordered
semantic classifications, full prompt hash/byte count, unit conversions, interval
intersection, provenance and threshold result. This checks the meaningful outcome,
not merely the JSON format. The complete prompt is bounded without truncation.

## Deterministic outcome

- A known scope mismatch gives `OUT_OF_SCOPE`; ambiguity or unreadable output gives
  `UNRESOLVED`, never an approval.
- Comparable intervals are converted exactly to microseconds and intersected.
  Empty intersection gives `CONFLICT` with the lexicographically first disjoint
  report-index pair as a witness.
- A nonempty intersection is `CERTIFIED`. Its upper endpoint at or below the
  threshold gives `PASSES`; its lower endpoint above it gives `FAILS`; overlap
  across the threshold gives `STRADDLES`.
- The owner may `consume` an exact `PASSES` receipt once. Only
  `get_consumed_certificate` exposes a usable consumed certificate.

Each case binds its owner and ID into the input hash. Inputs never mutate. Accepted
unresolved receipts have at most three stored attempts; network disagreement does
not consume a stored attempt. Cancellation blocks assessment and consumption.

## Run and verify

`python test_contract.py -v` runs eight focused standard-library tests with controlled
model/runtime outputs. The [basic Studio path](STUDIO-TEST.md) was executed on Studio with the exact
source. Its recorded results are in [basic-demo.json](evidence/basic-demo.json).
Runtime header: v0.4.0, with an exact dependency pin in the source.

## Scope

These intervals constrain the **same declared quantity**. This is not statistical
pooling of independent samples. Numbers and text are requester-supplied assertions;
the contract neither authenticates measurements nor proves that the reports are
true. It interprets scope and computes consequences within that declared model.
It does not fetch URLs, move funds or make medical, legal, hiring or credit decisions.
The local tests are not an LLM accuracy or injection-resistance benchmark.

Limits: six reports, 1,200 context characters per report, 80 per report name,
600 for the metric, 800 for the shared context, and a 50,000-byte complete prompt.
Integer bounds are nonnegative and at most 10^12 in the source unit; the threshold
is at most 10^18 microseconds. Booleans are not accepted as integers.

## Recorded Studio release — December 10, 2026

[Live contract](https://explorer-studio-dev.genlayer.com/address/0x32053a30bb6602A0e623c6d27127795edA5930cd) on Studio, chain 61997. The complete deployed source matches this repository file.

- deployment: https://explorer-studio-dev.genlayer.com/tx/0x50a6d12ebd62dae4f24cf04a46ec9b6c3676cab609d4e132cc7a7d43c627d177
- open: https://explorer-studio-dev.genlayer.com/tx/0xa2ec8b01c16415567bcd7fa3cc1ccbf1b2986d2b6795cc365b44ed1e44031702
- assess: https://explorer-studio-dev.genlayer.com/tx/0x45f0b23d720a3e34fd64329193765c2b76da82aa1096b164fd19527b50bd56e5
- consume: https://explorer-studio-dev.genlayer.com/tx/0x502d3cb9b74b7166823b39c5150763ddf80003054070b709b86aadd8dd605501

One positive open/assess/consume path completed with accepted consensus and finalization. Full synthetic inputs, receipts and observations are in [basic-demo.json](evidence/basic-demo.json).

Source SHA-256: `88746ef3e73580a36530ae61411b493b2e621491519907122048650e574227ed`. Run `python test_contract.py` for the eight focused controlled-output local tests. These are separate from the live basic demonstration.
