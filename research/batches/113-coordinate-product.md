# Batch 113 fused coordinate-lattice product

Frozen 2026-12-03 KST at `e7e5a89` before implementing the
fused product. Track the exact degree-two product under the
same choice of centered coordinate representatives as the
direct lift. Keep $p=2^{59}$, ring $R=\mathbb{Z}[X]/(X^N+1)$,
$N=2048$, rank one, radix $b=2^{15}$ or $2^{10}$, and
$d=\lceil59/\log_2 b\rceil$. Use $t=p/b^{d-1}$ for the top
radix and $h=d-1$. The public plaintext embedding evaluates
$B$ at $b$ modulo $p$. Ciphertext arrays have one independent
torus coordinate per plane until the enlarged secret degree.
[Wide arithmetic baseline, §4.4–4.6 and Appendix A](https://web.eecs.umich.edu/~cpeikert/pubs/bfv-hp.pdf)

Let $L$ have columns $b e_j-e_{j+1}$ for $j<h$ and $t e_h$
for the top column. On centered integer coordinate numerators
$U,V$ at denominator $Q=2^w$, the direct product lifts with
$L$, multiplies modulo $B^d$, applies $L^{-1}$, then rounds
once back to denominator $Q$ in each component. The tested
values of $w$ are 64 and 48. At 48 bits round the normalized
coordinate with a positive endpoint clamp so the centered
input changes by at most one new step. Retain separate
precision evidence at each $w$.

Write $S=UV\pmod{B^d}$ using exact polynomial convolution
in the affine secret coefficients and the negacyclic ring.
For $j<h$ the fused pre-rounding numerator is
$W_j=b S_j-S_{j-1}$ with $S_{-1}=0$. Put
$H=\sum_{0<i<h}U_iV_{h-i}$ and $C=U_hV_0+U_0V_h$. Then
$W_h=(b^2/t)H+b C-(b/t)S_{h-1}$. Recover signed
unweighted convolution coefficients from odd NTT limbs
before shifting. Remainders modulo $Q^2$ suffice for the
final rounded $Q$-word outputs. The result retains three
ciphertext components and does not charge relinearization.

Compare against the same exact transform kernel on the
direct lift, including its inverse triangular transform in
NTT coordinates before CRT. Before paired measurements,
the prime cap increased from 59 to 61 bits so the direct
base-10, 48-bit arm could use two primes as well. Choose
the fewest primes at this cap justified by a safe uniform
coefficient bound in each arm. The fused arm pays an extra endpoint
convolution stream at the top. Charge all input transforms,
pointwise products, inverse transforms, full finite CRT
reconstruction, output rounding, allocations, and copies.
Test both public precisions with the same ready masked
coordinate arrays per paired observation. Identify local
diagnostic time separately from end-to-end query time.

Freeze three bounded Lean targets before proofs. First,
the top output formula satisfies the direct triangular
equation when $b/t$ is integral. Second, adding a multiple
of $Q^2$ to a signed numerator preserves its nearest $Q$
word with ties toward increasing representatives. Third,
clipping positive rounded endpoints preserves the centered
range and costs less than one coarse step on signed input
integers within the declared interval. An executable oracle
checks all components on small arbitrary centered words and
runtime differential checks compare the two kernels at
degree 2,048. Cross-check the output of real lookup products
where the underlying ciphertext phase gate supplies evidence.
Equal arithmetic under fixed representatives alone cannot
clear the input-noise, next-product, and security gates.

## Outcome

The signed bigint oracle agreed with both compact products
in the degree-16 tests, including negative midpoint words
and the lower, higher, and full active-plane counts. At
degree 2,048, all 32 timed pairs returned identical arrays.
The timer runs on prepared coordinate arrays. The 48-bit
public quantization is common to both arms and is outside
the timer. Both arms include output allocation and rounding.
Each profile has one disjoint warmup per arm, followed by
eight alternating paired input draws from a fixed PCG seed.
The times below are local process CPU diagnostics.

| Radix bits | Coordinate bits | NTT limbs, direct → fused | Median CPU, direct → fused | Median paired ratio | Median allocation, direct → fused |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 48 | 2 → 2 | 4.690 → 3.374 ms | 0.775 | 1,674,624 → 1,805,840 B |
| 10 | 64 | 3 → 3 | 6.845 → 5.716 ms | 0.836 | 2,364,096 → 2,544,560 B |
| 15 | 48 | 3 → 2 | 4.135 → 2.102 ms | 0.515 | 1,576,064 → 1,247,632 B |
| 15 | 64 | 3 → 3 | 4.543 → 4.009 ms | 0.881 | 1,576,064 → 1,756,528 B |

The same-public-layout direct control performs the inverse
triangular carry step in the NTT domain and needs CRT only
for its final stream. At 48 bits and radix 15, the unweighted
convolution saves a supported prime even against this control.
The other cases save time in the sampled kernel but allocate
more temporary bytes. Neither arm compresses the 64-bit
in-memory input or output words. The product remains quadratic
in the secret and emits the same coordinate payload.
[Raw timing](../../benchmarks/batch-113-coordinate-product-timing.json) · [Replay](../../benchmarks/batch-113-coordinate-product-replay.json)

On actual clean lookup GLWE inputs with full windows and
fresh masked gap peers, both kernels produced identical
rounded words in all 16 paired evaluations. Neither input
precision let any of its eight products decode correctly.
Four decoded failures also changed between 48 and 64 bits.
The speed result therefore supports the fixed-precision
arithmetic kernel. It does not repair the product-noise
failure or justify lowering coordinate precision in the
attention pipeline. [Raw masked products](../../benchmarks/batch-113-coordinate-product-lookup.json) · [Direct product diagnosis](112-digit-product.md)

```sh
mkdir -p .check/b113
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b113/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=1500MiB \
  MOLLU_B113_RECEIPT=../../.check/b113/next-timing.json \
  ../../.check/b113/quantized.test -test.run '^TestBatch113Coordinate(Exact|Timing)$' -test.v)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B111_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B111_RECEIPT=../../.check/b113/next-lookup.json \
  ../../.check/b113/quantized.test -test.run '^TestBatch113CoordinateLookup$' -test.v)
python3 -m experiments.stories_coordinate_product --binary .check/b113/quantized.test \
  --timing .check/b113/next-timing.json --lookup .check/b113/next-lookup.json
python3 -m experiments.stories_coordinate_product --verify benchmarks/batch-113-coordinate-product-replay.json
```
