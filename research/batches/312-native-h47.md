# B312 · Native H47 CI qualifies the unrescaled live square

All six independent H47 draws passed hidden, live and projected
original-score, contrast, and square gates. All **24,576**
released square values rounded to the exact integer. Maximum
complex error was **0.0327519104** under the strict half-unit
gate. The actual complete tight packet was **17,443,936 bytes**
with zero evaluation-key bytes. This establishes a second
sampled terminal-integer implementation on the B301 workload
already used by retained BGV.
[Frozen native protocol](312-native-h47-spec.md) ·
[Exact native replay](../../benchmarks/batch-312-native-h47-replay.json) ·
[Retained BGV control](309-retained-bgv-square.md)

## Actual retained profile

Use N4096 CI and input scale `2^47` with ordered Q
`(288230376150876161,557057,709314416096919553,17592185438209,17592186028033)`.
The original layers drop 17592186028033 and 17592185438209 in
that order. All ten original heads retain their level-two scale,
near `2^56`, when copied to level one for delivery. The projection
round-trip checks 409,600 retained coefficient words per draw,
including both physical limbs, and preserves their metadata.
The degree-four live contrast restores the public offset 206 at
level two. The degree-eight square then subtracts center 5069736,
rounded to an exact integer at the physical squared scale.
The ordinary 128-bit scale tag remains near `2^112`, and the
square stays at level two through the reply frame. This profile
avoids the final rounded component division in B310.
[Prepared public plan and evaluator](../../experiments/quantized/two_stage_b312_native_h47_test.go) ·
[Public choice and exact H47/H48 capacities](312-ci-precision-headroom-scout.md)

| Frozen fixture | Fresh draw | Live contrast maximum complex error | Final square maximum complex error |
|---|---:|---:|---:|
| B303 synthetic warmup | 0 | 4.2438342e-6 | 0.028696813 |
| B303 synthetic warmup | 1 | 4.2580368e-6 | 0.026195440 |
| B301 mixed | 0 | 6.2300187e-6 | 0.027527574 |
| B301 mixed | 1 | 2.8143061e-6 | 0.014612809 |
| B301 mixed | 2 | 3.5388241e-6 | 0.019654073 |
| B301 mixed | 3 | 2.9257321e-6 | 0.032751910 |

All values were finite. Maximum hidden error was 4.2307704e-9.
Maximum original-score error on either the live or projected
path was 4.3394466e-6. The qualification retains the 0.25 gates
for these predecessor outputs and the contrast. The executed
arithmetic includes both square centering and original-score restoration.
The test checks the decoded values after the separate tight round trips.
[Native vectors and receipt, gzip](../../benchmarks/batch-312-native-h47-raw.json.gz)

## Phase and sampled error attribution

Let `N=4096` and `x=(x0,…,x4095)` be the actual
centered CI phase. The replay uses its conjugation-fixed lift
`(x0,x1,…,x(N−1),0,−x(N−1),…,−x1)` in the degree-`2N`
standard negacyclic ring. It computes the exact integer square,
checks the conjugation symmetry and subtracts the physical
center word. The resulting coefficients agree with every one
of the 24,576 centered native square phase words. The retained
product is 113888053674970564353841176323921851514881.
Every wrap quotient is zero. The smallest centered radius over
an observed unreduced peak is 9.4503. The compressed artifact
contains only trusted-test phase diagnostics and decoded slots
from fixed public inputs under discarded keys.

The replay also evaluates the exact complex square of each
recorded binary64 contrast before comparing with the complete
native output. The largest residual between native delivery
and this exact square was about 9.58e-8 across the six draws.
The ideal square of the observed contrast reached 0.0327519215
maximum error at the worst draw. Thus the observed error scale
tracks input contrast error closely in this profile. This is a
sampled attribution with explicit phase and decode observations.
It gives no uniform masked phase, arithmetic error, or arbitrary
packet certificate.
[Exact phase and all-slot comparator](../../experiments/replay_b312_native_h47.py)

## Actual packet price and scope

| Tight frame | H47 bytes | Retained BGV bytes on B301 |
|---|---:|---:|
| 64-column request | 14,811,168 | 9,699,360 |
| Ten original scores | 1,996,832 | 1,280,032 |
| Degree-eight square | 635,936 | 451,616 |
| Complete packet | **17,443,936** | **11,431,008** |

These are observed codec byte counts. CI delivers a real square
and BGV supplies a field square with exact trusted integer
recovery on the bounded fixture. Their shared terminal contract
does not settle interchangeability for a further encrypted
consumer. A full CPU comparison can now use the frozen H47 plan
on B301 as a qualified control. If it uses B303 warmups, the
retained BGV profile still needs separate qualification there.
Count fresh-client setup, all three in-process codecs, both
layers, the square, and trusted output restoration under its
own reserved protocol. Timing, peak live memory, uniform
precision and matched security remain open.
[B309 sample and byte scope](309-retained-bgv-square.md)

## Reproduction

The six encrypted draws ran on macOS arm64 with Go 1.25.2 and
Lattigo 6.2.0 under the ordinary one-CPU verification lease
`df5d4254-6aff-47e9-9e2f-2ea45e420b7f`. Compiled revision
`abfb97c36fa2ebdf6f6dbad56164f35dee98bb7d`, binary SHA-256
`b429c2ef6bc073f3d72393f9eb3afd503a122c7a379a3da444004ad9e7de926a`.
Decompressed native JSON SHA-256
`9016c3a1cf74d5f97720406e81e08763908180ffa6c820c3139cdfcb5404a4ba`.
The pinned exact scout is regenerated separately from the B310
and public model evidence. The archive replay verifies its hash
and actual H47 tags, exact tensor coefficients, integer rounding
and physical packet sizes.
[Execution log](../../benchmarks/batch-312-native-h47.log)

```sh
python3.12 -B -S -m experiments.replay_b312_native_h47 --verify
```

Re-execute the native test from the recorded clean revision with
fresh entropy. Retain the frozen exact scout for replay.

```sh
output="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b312-native-h47 \
  --kind verification --cpu 1 --ram-mib 2600 --scratch-mib 120 --wait-seconds 25 -- \
  env GOENV=off GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB \
  MOLLU_B312_SOURCE="$(git rev-parse HEAD)" MOLLU_B312_RECEIPT="$output/native.json" \
  sh -eu -c 'cd experiments/quantized && go test -mod=readonly -p=1 -c -o "$1" . &&
    "$1" -test.run="^TestBatch312NativeH47$" -test.count=1 -test.v' sh "$output/quantized.test"
```

Pass the generated receipt and binary to the replay with `--raw`
and `--binary` and the pinned scout with `--scout` if using a
checkout before its evidence commit. The public-only H48 scout
retains its separate scope.
