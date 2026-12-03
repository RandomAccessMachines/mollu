# Batch 200 · The high-code lift reaches the coefficients and fails at the consumer

Close both direct high-code return maps at the actual B168 Q4.
The ratio-preserving transfer gives the four gains after native
coefficient key switching. Its scale breaks the subsequent
square and value product even when the correct slots are granted.
The fixed-scale transfer lands in the required scale and keeps
the integer torus carries. Neither result costs out a different
scheme switch. [Frozen specification](200-high-code-return-spec.md) ·
[Native observations](../../benchmarks/batch-200-high-code-return-raw.json) ·
[Exact replay](../../benchmarks/batch-200-high-code-return-replay.json)

## Genuine coefficient return

Use two pairs of degree-512 bodies, with three shared masks
per pair. The left and right source columns of each mask are
interleaved into a degree-1,024 ring. Embed it by $Z=X^{16}$
at degree 16,384. The protected taps of each pair are coefficients
0 and 16. Their first selected neighbors have nonzero phase.
The deterministic public test inputs define gains
`(1/4, -3/8, 1/2, -1/4)` with signed torus carries
`(-2, 1, 3, -4)`. The input construction uses explicit binary
source columns and structurally valid synthetic masks. It
supplies no claim about the distribution of trained PBS outputs.

For torus $T=2^{64}$, gain units $S=2^{48}$, and B168 Q4
product $Q$, the centered component map
$c\mapsto\operatorname{RN}(Qc/T)$ rounds each body and
mask. The exact phase changes by $Qk$ at an integer torus
carry $k$, so reduction modulo $Q$ removes the carry.
The remaining component rounding error is bounded by
half the sum of the absolute secret coefficients plus
one half. The alternate map
$c\mapsto\operatorname{RN}(2^{34}c/S)$ lands at scale
$2^{34}$. Its decoded additive carry is $2^{16}k$.
These are statements about rounding the specified centered
representatives. The half-torus tie can depend on which
representative is rounded. The fixtures avoid that endpoint.

Two fresh destination draws use three native evaluation keys
and the same bank for both maps and both pairs in each draw.
Every ratio-preserving tap meets the gain error gate.
The fixed-scale lift misses at all four taps with the
predicted nonzero multiples of $2^{16}$. All distances from
the rounded linear phase are at most 146 integer coefficient
units in the archived draws. Each native key serializes to
7,865,056 B, for **23,595,168 B before slot assembly**.
The declared 17,960,822 B return allowance assumes the
narrower B197 bank estimate. The actual native bank alone
exceeds it. The coefficient probes preserve the nonzero
neighbors and do not perform a homomorphic extraction into slots.
[B197 geometry and seeded estimate](197-shared-mask-cohort.md)

## Why the correct gain cannot serve the next operation

If $\Delta=QS/T$, multiplying by scale $V$ and rescaling
by $d$ gives scale $\Delta V/d$ at modulus $Q/d$. A centered
constant coefficient bounds the magnitude of the decoded real
mean by $T/(2SV)$, independently of $d$. For the square
take $V=\Delta$. The bounds are $2^{-19}$ for a value at
scale $2^{34}$ and approximately $2.80\times10^{-43}$
for the gain square. The bound assumes centered decoding
in the stated interval. The native taps stay away from
the pinned CRT routine's odd-modulus midpoint convention.
[Lean capacity theorem](../../Mollu/ScaleCapacity.lean)

The exact constant-half witness maps to $(Q-1)/2^{17}$.
Multiplication by the exact scale-$2^{34}$ encoding of 1
gives $-2^{17}$ modulo $Q$. Rescaling by the fifth prime
rounds this to zero. In the separate native four-slot
probe we grant the slot assembly and freshly encrypt the
correct gain vectors under each destination key.

| Four-slot consumer | Carried ratio scale | Correct-scale control |
| --- | ---: | ---: |
| Max gain error | $1.12\times10^{-16}$ | $9.47\times10^{-10}$ |
| Max square error | 0.25 | $1.10\times10^{-6}$ |
| Max weighted-unit error | 0.500001 | $1.38\times10^{-6}$ |
| Constant-half weighted-unit error | 0.5000000003 | $1.87\times10^{-6}$ |

The native slot test isolates the scale failure and uses
a degree-two product followed by the ordinary one-prime
rescale. It supplies no paid slot assembly or end-to-end
weighted projection. The raw receipt binds the generated
fixture, the driver and binary, and each serialized bank.

## Scope of a polynomial repair

The exact replay constructs both quarter-scale signs at
all nine turns from −4 through 4 with bounded public
torus representatives and one fixed binary selector.
A real scalar polynomial correct within the gain gate
on that domain alternates sign on 18 ordered inputs.
There are at least 17 distinct roots, hence ordinary
multiplicative depth at least five. Under one rescale
per layer, a Q4 output needs an input at Q9 or higher.
In the declared one-P model, a Q9 ingress key and Q8
post-rescale relinearization alone cost 26,214,400 B,
beyond the width-two allowance before packing. This
prices the specified key schedule and machine-word RNS
geometry. Smaller carry domains, other schedules,
compression and a different normalization have their
own gates. PEGASUS accounts for repacking and Fmod
as separate operations. [PEGASUS §III-D](https://eprint.iacr.org/2020/1606.pdf#page=6) ·
[Independent review](../reviews/batch-200-independent.md)

## Reproduction

The native run used macOS ARM64, Go 1.25.2 and the
pinned Lattigo v6.2.0. Its accepted driver is in
`9aa96a4` and its two destination draws use fresh
entropy. An initial CRT fixture setup lacked initialized
integer output buffers and wrote no receipt. The exact
evaluation and serialized-key observations below use
the corrected code.

```sh
mkdir -p .check/b200
python3 -B -m experiments.high_code_return --fixture > .check/b200/taps.json
export MOLLU_B200_FIXTURE="$PWD/.check/b200/taps.json"
export MOLLU_B200_RECEIPT="$PWD/.check/b200/native-fresh.json"
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=4000MiB
python3 tools/research_resources.py run --owner mollu-b200-native --kind experiment \
  --cpu 2 --ram-mib 4096 --scratch-mib 512 --wait-seconds 60 -- \
  go -C experiments/quantized test -p=2 -run '^TestBatch200HighCodeReturn$' -count=1 -v
python3 -B -m experiments.high_code_return | diff - benchmarks/batch-200-high-code-return-replay.json
```
