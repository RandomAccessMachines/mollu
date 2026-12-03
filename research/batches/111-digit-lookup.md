# Batch 111 Torus lookup into a radix lattice

Frozen 2026-12-03 KST at `e7e5a89`, before drawing the lookup
keys. Test whether the Batch 106 bank can supply the cubic
coefficient `a3` in coordinates of a 59-bit carry lattice. The
plaintext target and downstream 59-bit arithmetic requirement
are from Batch 107. The use of digit lattices for BFV plaintexts
follows Peikert, Zarchy and Zyskind. Reusing one ordinary blind
rotation bank for different coordinate functions is the tested
interface. [Raised lookup](106-raised-cubic-parameters.md) · [Output width](107-modular-attention-width.md) · [dBFV lattice representation](https://web.eecs.umich.edu/~cpeikert/pubs/bfv-hp.pdf#page=28)

Use `B=2^w`, with `w` equal to 15 or 10 and `d=ceil(59/w)`.
The diagonal of the carry lattice is `B` except for the last
diagonal entry `2^(59−(d−1)w)`. The subdiagonal entries are `−1`.
For coefficient `m=a3` and plane `j`, set the torus word to
`2^64 m / 2^min((j+1)w,59)` modulo `2^64`. This expression is
an integer for every test plane. Applying the full lattice basis
to the corresponding unwrapped coordinates gives `m` in digit
zero. A prefix of `k<d` coordinates with the remaining planes
zero adds `−m/B^k` in digit `k`, so a terminal range check for a
prefix differs from a check of its multiplication headroom.

Use two independent Batch 106 `d3` key draws. Within each draw,
share the same input packet, rounded address and realized bank
among two layouts at both radix choices. The clean layout
places one plane on even-indexed public LUT coefficients and
zero on odd coefficients, requiring one blind rotation per
plane. The interleaved layout places adjacent output planes in
one accumulator, using even and odd coefficients. Move each
odd-plane output by `X^−1` so its wanted word is at coefficient
zero. One paired rotation supplies two such scalar words. The
two whole ciphertext polynomials still have mixed signals away
from coefficient zero. Test the same even-only ring target for
both layouts to quantify that discrepancy before treating the
outputs as multiplicable ring ciphertexts.

The probe roster is fixed in this order:

1. `witness:5:113:0` with high-precision gap word `126909080447`
   and quantized nine-fraction-bit gap `59`. The Batch 107
   independent reference admits address −7 at this input.
   Use the realized noisy address in the encrypted run.
2. `model:259:421:0`
3. `model:259:421:1`
4. `model:273:426:5`
5. `edge:-272:1`
6. `edge:272:-1`
7. `limit:-4864`
8. `limit:4864`

Use the exact Batch 102 words for the last seven probes. Check the
Batch 106 address condition of a displacement of at most ten
steps. Report any violation separately from the lookup transport.
For each prefix `1,2,k_guard,d`, test coefficient-zero and full-ring
decoding of the intended clean signal, with exact per-digit nearest
integer evaluation modulo `2^59`. Record maximum absolute error
for the rotated native LUT phases, per-plane coefficient-zero
residuals and the exact peak carry-cell residual numerator over
`2^64`. The cell condition is strict magnitude less than `1/2`
of a turn in each target digit. A failed cell condition or
integer decode is evidence against the stated layout or prefix,
including when the wanted coefficient alone passes. Cross-check
the rotated native LUT equation separately from the carry basis.
The predeclared guard uses `k_guard=3` at base `2^15` and
`k_guard=4` at base `2^10` for the later product test.

Diagnostics time address rounding, full plane lookups and any
monomial moves. A prefix uses the first `k` clean rotations or
`ceil(k/2)` paired rotations. Diagnostic full-plane timings do
not separately time prefixes. Alternate which of the four arms
starts per draw and probe. Key generation, validation and any
separate product measurement are outside the lookup timer. Record
unreserved wall and CPU measurements and actual key bytes. Test
fixtures are public. Any product inputs and binary secret remain
in the test process. Released receipts contain only test phases,
errors, metadata, timing and fingerprints, with no mask or key
coefficients. The lookup key's joint secret exposure uses the
Batch 106 assumptions and is unresolved. A lookup result qualifies
neither multiplication nor the full attention pipeline.

## Outcome

Both fresh draws used one `123,863,080`-byte `d3` rotation
bank each. All 16 packets met the address gate with maximum
displacement seven. The table coefficient at the Batch 107
witness was `−2648` in both draws, and its retained gap word
was `59`. From two planes onward, coefficient zero decoded
exactly for both radices and both layouts. Whole-ring results
separated the layouts.

| Radix and layout | Full rotations | Full median CPU | Exact scalar outputs at two planes | Exact ring outputs at two planes | Wrong ring coefficients at two planes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `2^15` clean | 4 | 110.981 ms | 16 / 16 | 16 / 16 | 0 |
| `2^15` interleaved by plane | 2 | 55.491 ms | 16 / 16 | 0 / 16 | 11,008 |
| `2^10` clean | 6 | 166.592 ms | 16 / 16 | 16 / 16 | 0 |
| `2^10` interleaved by plane | 3 | 83.229 ms | 16 / 16 | 0 / 16 | 11,008 |

The full interleaved windows have the same wrong-coefficient
counts. This is deterministic mixing between different lattice
digits at the off-constant coordinates. Using only the public
rotated table and the measured native phase maxima, the scalar
replay pins the wrong count to one exact integer in every arm
and prefix. Maximum clean native torus errors were
`2,034,293,307,088` words at base `2^15` and
`2,077,452,721,152` at base `2^10`. The four-plane guard at base
`2^10` kept the largest tested clean carry residual below
`1.154e-4` in digit units. With one plane at base `2^10`, only
12/16 clean constant outputs matched and the 16 clean outputs
had 2,816 wrong ring coefficients. The noiseless fixture for
`−2648` confirms the missing carry `−3×1024`.

Keep independent clean planes for the first encrypted product.
The paired scalar extraction saves rotations for terminal
coefficient zero, while the corresponding whole-ring digit
layout fails. Pairing different function values **at the same
digit** is a separate layout with consistent radix semantics
at every coefficient. Batch 115 tests that version.
[Raw receipt](../../benchmarks/batch-111-digit-lookup-raw.json) · [Exact replay](../../benchmarks/batch-111-digit-lookup-replay.json) · [Paired function tiles](115-paired-horner-step.md)

```sh
mkdir -p .check/b111-lookup
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b111-lookup/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B111_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B111_RECEIPT=../../.check/b111-lookup/reproduction.json \
  ../../.check/b111-lookup/quantized.test -test.v -test.run '^TestBatch111Digit(Lookup|Encoding)$')
python3 -m experiments.stories_digit_lookup --raw .check/b111-lookup/reproduction.json \
  --binary .check/b111-lookup/quantized.test
python3 -m experiments.stories_digit_lookup | diff - benchmarks/batch-111-digit-lookup-replay.json
```
