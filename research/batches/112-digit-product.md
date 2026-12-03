# Batch 112 · A masked product in digit coordinates

Frozen 2026-12-03 KST against `e7e5a8971e73e0cd373a4eb91b529b290255e114`.
Test the first encrypted coefficient-times-gap multiplication in the
wide-integer route. A leaf succeeds if the reached cubic coefficient and the
separately encrypted gap both decode in `Z/2^59 Z`. A product
succeeds if the selected coefficient reads the exact product in that modulus,
with the noisy residue carried through a masked degree-two ciphertext.
[Batch 107 width](107-modular-attention-width.md) · [Continuation](../continuation.md)

## Frozen arithmetic

Let `H = 2^64`, `p = 2^59`, `b = 2^w` for `w = 10, 15`, and
`d = ceil(59/w)`. Both ready operands are rank-one GLWE ciphertexts
under a binary secret in `Z[X]/(X^N + 1)`. Plane `i` is represented by
64-bit torus words in each component. Choose the centered representative
\(z_{j,i}\in[-H/2,H/2)\) coefficient-wise, with \(j=0,1\) indexing the
body and mask. Use the bidiagonal lattice lift

\[
\hat c_{j,i}=H^{-1}(r_i z_{j,i}-z_{j,i-1}),\qquad
r_i=b\ (i<d-1),\quad r_{d-1}=p/b^{d-1},\quad z_{j,-1}=0.
\]

Zero-fill omitted coordinate planes, preserving the implied last nonzero
digit of the lift. Multiply the masked polynomials \(\hat c(B,S)\) and
\(\hat c'(B,S)\) in \(\mathbf Q[X,B,S]/(X^N+1)\), keeping S degree two.
Project to B degrees below \(d\). This K-linear projection preserves the
carry lattice modulo \(p\) because \(b^d\) is divisible by \(p\). It is
not an assertion that multiplication of fractional lattice cosets is
independent of representatives. Compute the exact denominator-\(H^2\)
numerators with four 50-bit NTT primes and signed CRT. The bound
`d N ((1 + ||s||₁)(b + 1) H/2)^2 < Q/2` suffices for unambiguous
reconstruction of the selected decrypted product coefficients. No
relinearization, modulus-down conversion, successor or packed-output
claim is within this experiment.
[PZZ multiplication and projection, §§4.4 and 4.6](https://web.eecs.umich.edu/~cpeikert/pubs/bfv-hp.pdf#page=26)

## Evidence gates

- Compare the NTT result with signed arbitrary-precision multiplication
  on a small ring and independently compare coefficient-zero phases on
  sampled larger-ring operands. The evaluator receives no secret.
- Pair each small-window lookup with a full-window control. Retain both
  the proposed interleaved and clean one-plane-per-rotation layouts if
  available. A fresh same-secret gap is a prepared operand. Its encryption
  and the measured lookup are separate from the product timer.
- Report decoded operands, exact target, decoded product, and lift error
  relative to independently decoded rounded input polynomials. Floor ties
  go upward. Product reconstruction, decryption, and diagnostics are
  outside the timer. Retain sampled failures.
- Count the exact intermediate in memory and the omitted conversion or
  relinearization for any practical use. The ring and shared key geometry
  come from the B106 diagnostic; the experiment does not equate the
  resulting joint security with stock CKKS.

## Outcome

The evaluator actually multiplies masked ciphertext components in four
50-bit NTT primes. It retains degree two in the secret and never takes
decrypted inputs. A separate coefficient-space signed `big.Int` oracle
agreed with every masked component on degree 16 for both radices and
every tested window. The trusted coefficient-zero convolution agreed
with all 40 independently decrypted degree-2048 products. Two full
fresh quiet leaves also passed both output controls `(-2648,59)` and
`(2648,−9386)` at each radix. The same evaluator fails when the left
operand comes from the actual B111 blind rotation.

| Base bits | Active lookup, gap planes | Exact leaves | Exact products | Largest selected digit residual | Median process CPU |
| --- | --- | --- | --- | --- | --- |
| 10 | 1, 1 | 0/4 | 0/4 | 165,005.65 | 1.151 ms |
| 10 | 2, 2 | 4/4 | 0/4 | 606.52 | 2.009 ms |
| 10 | 2, 6 | 4/4 | 0/4 | 606.52 | 3.408 ms |
| 10 | 4, 4 | 4/4 | 0/4 | 714.28 | 3.893 ms |
| 10 | 6, 6 | 4/4 | 0/4 | 838.46 | 4.673 ms |
| 15 | 1, 1 | 4/4 | 0/4 | 820,305.78 | 1.197 ms |
| 15 | 2, 2 | 4/4 | 0/4 | 190,977.92 | 2.088 ms |
| 15 | 2, 4 | 4/4 | 0/4 | 678,693.28 | 2.541 ms |
| 15 | 3, 3 | 4/4 | 0/4 | 837,824.80 | 2.786 ms |
| 15 | 4, 4 | 4/4 | 0/4 | 792,403.16 | 2.881 ms |

Every fresh gap decoded to a constant across the ring. In the 36 cases
where both selected leaf words were exact, zero products decoded to the
required word. The smallest selected product residual was `86.32325`
integer units at base 10. Its output was `18,343,668,176` instead of
`−156,232`. Among full base-10 windows, selected input residuals were at
most `4.81e-5` in the looked-up operand and `2.05e-12` in the fresh gap.
The actual lifted phase magnitudes reached about 40,000 at base 10 and
1.25 million at base 15. The independently measured convolution with
these large lifts accounts for error growth even with guard planes.

The evaluator timer includes validation, component lifts, NTTs and the
masked multiply. It excludes ring setup, one warmup product, encryption,
lookup, diagnostics and decryption. These are local CPU diagnostics.
The full base-10 output is `1,179,648` coefficient bytes with `84`
accumulated NTT-domain polynomial products. Base 15 uses `786,432`
bytes and `40` such products. Lowering, a priced next operation and
key switching would still be required for steady-state use. The error
failure applies before any such additional costs.

The unchanged carry-lattice representation can be kept after replacing
the gap's large lift with a prepared GGSW operand. Batch 114 evaluates
that different contract using the same lookup geometry.
[Prepared gap](114-asymmetric-digit-product.md) · [Raw and replay](../../benchmarks/batch-112-digit-product-replay.json)

```sh
mkdir -p .check/b112
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b112/quantized.test .)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B111_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B111_RECEIPT=../../.check/b112/next-raw.json \
  ../../.check/b112/quantized.test -test.run '^TestBatch112DigitProduct' -test.v -test.count=1)
python3 -m experiments.stories_digit_product --batch 112 \
  --raw .check/b112/next-raw.json --binary .check/b112/quantized.test
python3 -m experiments.stories_digit_product --batch 112 \
  | diff - benchmarks/batch-112-digit-product-replay.json
```
