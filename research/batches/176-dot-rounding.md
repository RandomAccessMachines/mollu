# Batch 176 · Retain the product scale through the dot fold

Delaying the rescale passed the 1e-5 gap gate on all six B176
packets. Rescaling first failed on all six with the same inputs
and same realized evaluation keys. Each draw used a disjoint
warmup and the 32-pair B174 packet. This isolates the effect on
the normalized dot at the larger ring. The comparison stops at
the dot and records no latency result.
[Protocol](176-dot-rounding-spec.md) ·
[Raw observations](../../benchmarks/batch-176-dot-rounding-raw.json) ·
[Exact receipt replay](../../benchmarks/batch-176-dot-rounding-replay.json)

| Operation or boundary | Rescale first | Rescale last |
| --- | ---: | ---: |
| Largest terminal normalized gap error | 1.34125e-5 | 6.03257e-6 |
| Largest local fold residual | 5.36988e-6 | 2.68629e-15 |
| Largest local rescale residual | 4.46907e-6 | 5.41417e-6 |

Local residuals are measured in decoded normalized units. A fold
residual is the decoded result minus the sum of both decoded
inputs to the ideal rotation and addition map. These measurements
include decoder error and give no independent bound on key-switch
error. Moving the folds before rescale suppresses their sampled
local error at the larger scale. The terminal rescale remains,
along with amplified error carried from the initial product.

On the same one-P basis the deployed shared arm needs three
Q19 instead of Q18 Galois keys. Charging the upgrade using the
actual B174 one-P serialization and actual Galois consumers adds
62,916,624 B. It leaves a forecast advantage of 22,020,816 B
(1.36%) against composed, before any separate change to either
bank. The held-key diagnostic uses the larger common key in
both paths. It provides neither a deployment receipt for the
forecast nor evidence of comparable security.

Run the same active gate and both real encrypted model successors
using the supported delayed dot. Compare those complete workloads
before adopting. An early-rescale path still needs a distinct
precision repair to keep its smaller key caps.

## Reproduce

In the B174 run command substitute an executable built from
`stories_dot_rounding_test.go` and the test name
`^TestBatch176DotRounding$`. Keep the B089, B132, B154 and B170
inputs and process controls. Set `MOLLU_B176_B174` to
`benchmarks/batch-174-paired-first-layer-pilot-raw.json` by absolute
path and set `MOLLU_B176_RECEIPT` to a fresh path. No checkpoint
file is needed for this dot-only diagnostic. It ran on the B174
macOS arm64 host under an ordinary cooperative lease. The executable
can record a numerical rejection without failing the diagnostic
itself. Phase/shape errors, changed inputs and nonfinite output
abort it. The archived `admit_late` field is independently
recomputed by `python3 -m experiments.replay_dot_rounding`.
