# Decisions from Batches 130–133

The shift-27 CRT fold now returns all 64 features on real
ciphertexts. Projected switching reduces the prepared input
from 545.52 MB to 34.13 MB per query and the external
products from 1,024 to 64. Its best passing profile still
loses to the stronger terminal packed CKKS control on CPU,
prepared wire, and key wire. Bottleneck measurements put
about 93% of projected-bundle online CPU in blind rotations.

| Control or candidate | Passing features or packets | Median online process CPU | Prepared wire | Reusable serialized key wire |
| --- | --- | ---: | ---: | ---: |
| B130 separated four-field fold | 512/512 features | 2,555.356 ms | 545,516,928 B | 124,125,320 B |
| B130 bundled four-field fold | 511/512 features | 2,145.328 ms | 545,516,928 B | 206,700,680 B |
| B131 projected separate | 512/512 features | 1,922.761 ms | 34,132,728 B | 132,254,760 B |
| B131 projected bundle | 512/512 features | 1,484.999 ms | 34,132,728 B | 214,830,120 B |
| B132 terminal CKKS single | 8/8 packets | 390.460 ms | 5,768,250 B | 40,896,382 B |
| B132 terminal CKKS occupied 32 | 2/2 packets | 388.426 ms | 5,768,250 B | 40,896,382 B |

Within B131 the bundled profile is 22.78% lower in paired
median online CPU with larger reusable keys. Its median
per-query preparation-plus-online CPU is 1,550.829 ms.
The terminal CKKS single is 413.128 ms at that boundary.
The CKKS 32-query packet is 411.944 ms, or 12.873 ms per
query including preparation. These are independent diagnostic
campaign summaries on the same four measured single-query
pairs. The two paths have distinct ingress ciphertexts,
prepared issuer obligations and terminal output formats.
No security-equivalent or encrypted-successor comparison has
been established.
[B130](../batches/130-four-field-full-value.md) · [B131](../batches/131-lane-projected-switch.md) · [B132](../batches/132-terminal-packed-ckks.md)

B133 can halve orbit calls if it accepts coarser addresses.
Keeping production rotation cost unchanged prices its lookup
stage alone at 692.184 ms. The full-domain numerical gate
also fails at coarse radius six. A native campaign on that
configuration cannot settle the main objective. Keep the
projection as a component. Change the nonlinear mechanism
before spending on smaller within-query schedules.
[B133](../batches/133-four-lane-geometry.md)

The next comparison should keep independent queries in one
packed arithmetic circuit from the gap to the value fold.
Start with a finite-model screen for a direct integer
polynomial on the archived gap grid, including every
intermediate sign, modulus and required rounding operation.
Charge any recoder that is needed before comparing operations
or wire. An arithmetic candidate that still requires one or
more functional rotations per input head needs a demonstrated
batch mechanism to compete with the occupied B132 control.
Keep the CKKS control at the same output accuracy and keep
an encrypted successor as a separate workload.

[Independent review](../reviews/batches-130-133-independent.md) · [Verification](../reviews/batches-130-133-verification.md)

## Reproduction

The encrypted collectors ran serially on Apple M1 Max,
macOS 27.2.1 arm64 and Go 1.25.2, in diagnostic local
windows. Inputs and key blocks use fresh entropy on each
native run. The default Python gate replays the archived
observations. Optional `--binary` binds a fresh raw record
to its measured binary.

```sh
mkdir -p .check/reproduce-wide-value
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/reproduce-wide-value/quantized.test)
while read -r batch test; do
  (cd experiments/quantized && env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
    "MOLLU_B${batch}_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json" \
    "MOLLU_B${batch}_VALUES=../../benchmarks/batch-109-modular-value-fixture.json" \
    "MOLLU_B${batch}_RECEIPT=../../.check/reproduce-wide-value/${batch}.json" \
    ../../.check/reproduce-wide-value/quantized.test -test.run "^${test}$" -test.v) || exit
done <<'ROSTER'
130 TestBatch130QuantizedFullValue
131 TestBatch131LaneProjectedValue
ROSTER
(cd experiments/quantized && env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B132_CHAIN=terminal \
  MOLLU_B132_B089=../../benchmarks/batch-089-two-token-lut.json \
  MOLLU_B132_FIXTURE=../../benchmarks/batch-132-terminal-packed-attention-fixture.json \
  MOLLU_B132_RECEIPT=../../.check/reproduce-wide-value/132.json \
  ../../.check/reproduce-wide-value/quantized.test -test.run '^TestBatch132TerminalPackedAttention$' -test.v)
```

```sh
python3 -m experiments.stories_quantized_full_value --require-arm separate
python3 -m experiments.stories_lane_projected_value --require-arm both
python3 -m experiments.stories_terminal_packed_attention replay --require-pass \
  --fixture benchmarks/batch-132-terminal-packed-attention-fixture.json \
  --raw benchmarks/batch-132-terminal-packed-attention-raw.json
python3 -m experiments.stories_four_lane_screen
```
