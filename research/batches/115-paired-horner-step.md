# Batch 115 Paired coefficient tiles for the first Horner step

Frozen 2026-12-03 KST at `e7e5a89` after the paired-digit
interleave failed its whole-ring gate in Batch 111. Test the
first high polynomial block `512 a2 + G a3` of the Batch 107
integer cubic. The proposed interleave places different lookup
coefficients at the same radix depth in each accumulator, so
their full plaintext slot assignments are consistent across
planes. [Lookup](111-digit-lookup.md) · [Integer target](107-modular-attention-width.md) · [Prepared digit external products](114-asymmetric-digit-product.md)

Use the `2^10` radix at 59 plaintext bits with both the
four-plane guarded window and all six planes. Keep the Batch
106 `d3` blind-rotation profile and even address increments.
For each occupied even coefficient `2i`, let `C2[2i]=a2[i]`
and `C3[2i]=a3[i]`, with zero odd coefficients in these two
conceptual output polynomials. The separate reference emits
the coordinates of `C2` and `C3` independently, with two
blind rotations per plane, and evaluates `512 C2 + G C3`.

The paired layout emits `P=C2+X C3` in one blind rotation
per plane using adjacent coefficients. The expected ring
output is `512 P + X^−1 G P`. Its even part agrees with
the separate reference because `G` is constant as a plaintext
polynomial and `X^N=−1` has even `N`. The odd part may be
nonzero. This is a layout difference. It can also participate
in later products with even-graded plaintexts, as multiplication
by an even-graded plaintext preserves coefficient parity. The
paired step alone does not qualify that later noise or output
layout contract.

Both arms share the actual two Fourier GGSW ciphertexts that
encode balanced digits of the quantized gap `G` with the Batch
114 gadget. Use the same `digitExternalProduct` path on `P`
or `C3`. For the paired output, move the resulting GLWE
polynomials by `X^−1` and add `512 P` in torus coordinates.
The separate output adds `512 C2` with no monomial move.
This realizes the polynomial multiplier `512 + G X^−1`
without a second issuance or exposure for the public part.
The client gets the already-quantized gap before issuing its
two GGSW ciphertexts. A server-side producer is a different
interface and has a separate cost and security contract.

Use two fresh key draws. Within each draw, compare both
layouts per window on the same encrypted address packet,
the same rotation bank, and the same prepared gap pair.
The fixed order of probes is `witness:5:113:0`,
`model:273:426:5`, `edge:272:-1`, `limit:-4864`. Use the
same high-resolution gap words and exact nearest rounding
as Batch 111. Rotate the starting arm over the four layouts
per draw and probe. Time address rounding and the required
rotations, then time the external products, output scaling,
addition and monomial moves separately. Record phase and exact
digit-decode checks outside the timers. Check every even result
coefficient against the separate clear expression, every
coefficient against the arm-specific expression, and the
wanted coefficient zero. Record odd nonzero outputs explicitly.
Hold the source address displacement limit of ten. No data-
dependent operation or mode selection may affect the published
cost; both GGSW blocks are always issued, including zero digits.

The guarded windows use eight versus four rotations and nine
external products each. The full windows use twelve versus six
rotations and eleven external products each. Record separate
setup and ready-body costs. This is a diagnostic matched first
Horner step, excluding the full cubic, value mix, exact CRT
consumer and unresolved joint evaluation-key security.

Before Lean proof development, freeze `paired_horner_even` in
the existing `(1,X)` multiplication model. Let `Y=X²` be a
unit in the even subring. Multiply `(a2,a3)` by `(S,G/Y)` and
then by any even `(w,0)`. The first component must equal
`w·(S·a2+G·a3)` for all elements of that commutative ring.
This covers a following even plaintext action on the declared
phase. The proof has no premise giving bounds on ciphertext
errors or on the issuance of a later encrypted multiplier.

## Outcome

Both layouts returned the exact `512 a2 + G a3` at
coefficient zero and at all 1,024 even coefficients for
all eight paired packets. Each also matched its own complete
ring target. The maximum realized address displacement was
seven. The `(5,113)` fixture returned `−156232` in both
draws. The paired representation retained 6,016 nonzero
odd coefficients over the eight packets at either width,
as the clear polynomial predicts. Its full ring is therefore
different from the separate reference, and its useful even
projection is identical on the sample.

| Active planes | Layout | Lookup rotations | External products | Median lookup CPU | Median product CPU | Median total CPU |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 4 | Separate | 8 | 8 | 221.327 ms | 0.643 ms | 221.963 ms |
| 4 | Paired | 4 | 8 | 110.629 ms | 0.661 ms | 111.306 ms |
| 6 | Separate | 12 | 11 | 333.124 ms | 0.869 ms | 333.971 ms |
| 6 | Paired | 6 | 11 | 166.106 ms | 0.889 ms | 167.054 ms |

The actual guarded count is eight external products. The
original nine-product capacity would evaluate the low digit
against an additional zero lookup coordinate. The measured
kernel skips that operation and writes five planes. The full
kernel writes six planes. Paired ratios of total diagnostic
CPU medians were `0.501217` for the guarded window and
`0.500934` for the full window, computed from the ratios
within each packet and key draw. The paired arm charges one
public monomial move per output plane. Each comparison shares
the same `123,863,080`-byte rotation bank and `393,280`-byte
prepared GGSW pair per packet, with median GGSW issuance
CPU of `1.964 ms` outside both online intervals.

The largest measured digit residual was `0.073894` in the
separate arm and `0.062934` in the paired arm, in units of
a digit. The standalone replay derives a second bound by
summing the input lift maxima scaled by 512 and the absolute
balanced gap digits, then lifting the recorded coordinate
equation error. For these measured inputs the bound is below
`0.106678`, within the strict half-cell gate of the decoder.
Neither envelope is a distribution-level proof.
[Raw matched samples](../../benchmarks/batch-115-paired-horner-raw.json) · [Arithmetic replay](../../benchmarks/batch-115-paired-horner-replay.json)

This reduces the observed first-Horner-step layout cost versus
the separate digit layout. A server-produced gap, a complete
encrypted cubic, a value mix, and comparison with stock CKKS
remain open. A subsequent
test can avoid amplifying the noisy Horner outputs by large
scalars. Issue balanced polynomial multipliers
`512³+512²G X^−1` and `512G²+G³ X^−1` for low and high
coefficient pairs so their coefficient-zero sum is the cubic
numerator. Check the additional digit cost and the end of the
actual model cut independently.

```sh
mkdir -p .check/b115
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b115/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B115_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B115_RECEIPT=../../.check/b115/reproduction.json \
  ../../.check/b115/quantized.test -test.v -test.run '^TestBatch115PairedHorner(Clear)?$')
python3 -m experiments.stories_paired_horner --raw .check/b115/reproduction.json \
  --binary .check/b115/quantized.test
python3 -m experiments.stories_paired_horner | diff - benchmarks/batch-115-paired-horner-replay.json
```
