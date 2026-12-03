# Batch 114 · Prepared signed GGSW gap

Frozen 2026-12-03 KST against `e7e5a8971e73e0cd373a4eb91b529b290255e114`.
Use the same clean B111 lookup output and sampled multipliers as B112.
The comparison replaces the affine gap ciphertext with two fresh
same-secret Fourier GGSW ciphertexts that encrypt balanced digits of
the same gap. This is a different input and key-exposure contract.
The client knows the gap before issuing these two ciphertexts.
[Ordinary encrypted product](112-digit-product.md) · [Lookup](111-digit-lookup.md)

Let the radix be `b = 2^w` at both `w = 10` and `w = 15`. For a
signed integer gap `g`, fix the half-open decomposition
`g = g0 + b*g1` with `g0` in `[-b/2,b/2)`. Always issue both
digits with gadget base `2^11` and three levels, including zero.
Let `r = 2^59/b^(d−1)` for the B112 carry lattice `L` of width `d`.
The degree shift by `B` maps a lattice column `b e_i−e_(i+1)`
to the next column until the final one, where it gives
`(b/r)*(r e_(d−1))`. It sends the last column to zero.
Thus the induced coordinate operator `T` is a shift to the next
plane with a factor `b/r` only at the top and no wrap.

Given ready GLWE coordinates `c`, compute
`ExternalProduct(GSW(g0), c) + T ExternalProduct(GSW(g1), c)`.
For `k < d` active lookup planes the count is `2*k` external
products and `min(d,k+1)` output planes. The full window uses
`2*d−1` external products and `d` output planes. Count the
top scaling and accumulation along with the actual external
products. Time issuance and evaluation separately. The measured
evaluator receives only the ciphertexts and public metadata.

The first pass uses the pinned evaluator's native Fourier GGSW
times GLWE product. Measure the sampled lift residual at the
selected coefficient and the new per-plane error relative to
the trusted torus equation `g0*phase(c)+T*g1*phase(c)`. The
latter includes gadget truncation, GGSW noise and floating-point
evaluation together. Exact integer field decoding is the gate.
Use one warmup from the same fresh key, then one trial for each
paired shape in B111. Keep the smallest tested failure and
compare full and guarded windows. This is a local diagnostic
of one coefficient-times-gap cut.

The GGSW ciphertexts include gadget-scaled encryptions involving
the ring secret. A numerical pass does not establish joint security
with the lookup bank. Fresh GGSW issuance cannot stand for a server
converting its encrypted internally computed gap. That conversion
needs a paid functional/circuit bootstrap or a different algebraic
producer. The result also excludes subsequent full cubic Horner
multiplications, value accumulation and next-layer conversion.
[Digit GSW prior art, Appendix B](https://web.eecs.umich.edu/~cpeikert/pubs/bfv-hp.pdf#page=44) · [TFHE external products and circuit bootstrapping](https://eprint.iacr.org/2018/421)

## Outcome

The actual base-10 four-plane guard and six-plane full-window
cuts each passed all four sampled coefficient-times-gap cases
over two key draws. These cases also passed at every ring
coefficient, comparing the decoded output with the clean input
coefficient polynomial times the same gap. One direct full-window
base-15 product failed even at the selected coefficient. The
base-10 two-plane result matched all selected words and left two
wrong ring outputs. This matters when the output remains a ring
ciphertext for a following operation.

| Base bits | Active lookup planes | Exact selected products | Exact ring products | Maximum selected cell residual | Median product CPU |
| --- | --- | --- | --- | --- | --- |
| 10 | 1 | 0/4 | 0/4 | 284.221 | 0.162 ms |
| 10 | 2 | 4/4 | 2/4 | 0.27757 | 0.306 ms |
| 10 | 4 | 4/4 | 4/4 | 0.006468 | 0.615 ms |
| 10 | 6 | 4/4 | 4/4 | 0.006468 | 0.830 ms |
| 15 | 1 | 0/4 | 0/4 | 35.476 | 0.165 ms |
| 15 | 2 | 3/4 | 2/4 | 0.82852 | 0.317 ms |
| 15 | 3 | 3/4 | 2/4 | 0.82852 | 0.460 ms |
| 15 | 4 | 3/4 | 2/4 | 0.82852 | 0.533 ms |

The failed radix-15 full case uses reached coefficient `851` and gap
`−1366`, returning `−1074904291` instead of `−1162466`. Its larger
literal multiplier and radix spend the local rounding margin before
another operation. The base-10 guarded arm retains exact outputs with
eight external products and five rank-one output planes (`163,840`
raw coefficient bytes). The full arm uses 11 products and six planes
(`196,608` bytes). Both retain the original quotient for the next
operation.

Each head has two same-issuance Fourier GGSW ciphertexts across all
paired windows, `393,280` serialized bytes together. The one-time
median issue CPU is `1.9675 ms`, excluding key setup, Fourier key
import, serialization and verification. Issuing the prepared gap
for eight heads would require `3,146,240` serialized bytes if they
were sent once and not batched. The product timer includes output
allocation, native external products, the carry shift and add. It
excludes lookup, key issuance and trusted diagnostics. One timed
invocation follows a warmup per shape. The arithmetic result shows
feasibility from a prepared input and the reported medians are
local diagnostics.

This conditional rank-one multiplication changes the error
mechanism: the reached lookup phase is multiplied by balanced
gap digits, and gadget/FFT errors add through a public shift. The
evaluator no longer multiplies by the large random lift of a second
GLWE phase. This is a viable component on base 10. A server-produced
gap in the required GGSW form and budget for subsequent nonlinear,
value and layout operations remain necessary for comparison with CKKS.
[Raw observations](../../benchmarks/batch-114-asymmetric-digit-product-raw.json) · [Exact selected-word replay](../../benchmarks/batch-114-asymmetric-digit-product-replay.json)

```sh
mkdir -p .check/b114
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b114/quantized.test .)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B111_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B111_RECEIPT=../../.check/b114/next-raw.json \
  ../../.check/b114/quantized.test -test.run '^TestBatch114' -test.v -test.count=1)
python3 -m experiments.stories_digit_product --batch 114 \
  --raw .check/b114/next-raw.json --binary .check/b114/quantized.test
python3 -m experiments.stories_digit_product --batch 114 \
  | diff - benchmarks/batch-114-asymmetric-digit-product-replay.json
```
