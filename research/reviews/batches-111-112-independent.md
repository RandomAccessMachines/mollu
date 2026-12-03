# Independent review of guarded radix-lattice multiplication

Reviewed the lattice model using the 2026-08-14 PZZ revision and
the Batch 109 fixture at `e7e5a8971e73e0cd373a4eb91b529b290255e114`.
This review separates validity under exact torus arithmetic, phase
noise in the emitted lookup, and a paid product and continuation.
[PZZ §4.4, §4.6 and Appendix A](https://web.eecs.umich.edu/~cpeikert/pubs/bfv-hp.pdf) · [B111 lookup](../batches/111-digit-lookup.md) · [B112 masked product](../batches/112-digit-product.md)

## Terminal decoding and multiplication

Set `p=2^59`, `d=ceil(59/log₂ b)`, and `t=p/b^(d−1)`. Evaluation
at `b` modulo `p` maps integer polynomials of degree below `d` onto
`Z/pZ`. The bidiagonal columns `b e_j−e_(j+1)` and `t e_(d−1)`
are in the kernel. Their determinant has magnitude `b^(d−1)t=p`,
so they form a basis of the kernel. Discarding digit degrees `≥d`
preserves integer evaluation modulo `p` since `p` divides `b^d`.
The same public K-linear projection on fractional lifts discards the
corresponding high-degree error. Multiplying fractional lattice
cosets requires an explicit short lift of each ciphertext.
[PZZ Lemmas 4.6 and 4.9](https://web.eecs.umich.edu/~cpeikert/pubs/bfv-hp.pdf#page=26)

For a signed scalar `m`, the first `k<d` coordinates of `L⁻¹m`
are `m/b, …, m/b^k`. Zeroing the rest produces digit error
`−mB^k/b^k`. Small error in this single digit can pass a direct
read while still growing at a later product. In particular, a
lifted phase can contain `z(b−B)` for a nonzero carry `z`. Its
integer part decodes to the same residue as `m`. During
multiplication, its contribution against a fractional tail is no
longer an integer multiple of a lattice column.

The held-out row in Batch 109 draw 1, tokens `[59,218]`, head 0,
contains `a3=−2648` and `gap=59`. The independent executable
constructs two valid affine torus ciphertexts over a degree-2048
negacyclic ring with a shared binary secret from the long-key tail
support. It puts a small nonzero mask on the coefficient leaf. On
the gap leaf it puts mask values with magnitude `1/2−1/2^64` at the
signed extraction indices and computes the bodies to obtain the
specified zero-noise torus phases. Every chosen body and mask
already fits the greedy short-lift cells. The product has a nonzero
quadratic-secret component. The oracle checks the entire decoded
ring and also verifies that rounding the tensor from denominator
`2^128` back to `2^64` preserves each outcome.
[B109 held-out fixture](../../benchmarks/batch-109-modular-value-fixture.json) · [Independent source](../../experiments/stories_guarded_lift.py) · [Exact archive](../../benchmarks/batch-111-guarded-lift-exact.json)

| Radix | Retained planes | Gap lift carry | Dominant error at `X^0` | Product residue error at `X^0` |
| --- | ---: | ---: | ---: | ---: |
| `2^15` | 2 | 7 | `37981257/67108864` at digit 2 | `+2^30` |
| `2^15` | 3 | 7 | `37981257/2199023255552` at digit 3 | 0 |
| `2^10` | 3 | 203 | `34411017/67108864` at digit 3 | `+2^30` |
| `2^10` | 4 | 203 | `34411017/68719476736` at digit 4 | 0 |

At radix `2^15`, write `m=−2648`, `n=59`. The two-plane
constant phases are `m−mB²/b²` and `n+7(b−B)−nB²/b²`.
After subtracting their integral product lift, digit 2 is
`−2mn/b²−7m/b`, approximately `0.566`. It rounds to one,
adding `b²=2^30` to the intended residue. At radix `2^10` the
three-plane sample also introduces 20 spurious decoded `X`
coefficients. Each guarded control decodes correctly throughout
the ring. These are chosen ciphertext representatives of the
ordinary torus carrier, with no stochastic LUT or switch noise.
They rule out a uniform sparse multiplication guarantee based on
the leaf decoding condition alone. The frequency of these events
under the realized lookup is a separate question.

For two scalar leaves of magnitudes at most `M` and `G`, with
no noise besides the omitted tails, let `A` bound the maximum
absolute `X` coefficient of both lifted phases at each digit.
The product error satisfies
`A(M+G)/b^k + MG/b^(2k)` in the largest coefficient. The last term
drops when `2k≥d`. With a binary secret of weight at most `2048`
and greedy short ciphertext coefficients, `A=2049b/2` suffices.
Taking `M=2648` and `G=9386`, the bound is exactly
`12328833/1073741824 < 0.012` at either `(b,k)=(2^15,3)` or
`(2^10,4)`. Using centered torus coordinates directly can enlarge
the short bound to `2049(b+1)/2`, which still gives a bound below
`0.012` in both cases. This covers a scalar omitted tail, not a
general error polynomial in `X`. Multiplication by a general
error polynomial requires an appropriate ring convolution bound.

## Coordinate arithmetic and top radix

Writing `D=diag(1,…,1,t/b)` gives `L=(b−B)D` modulo `B^d`.
For fixed chosen input representatives `U,V`, the direct
lift-multiply-return product in coordinates is therefore
`D⁻¹[(b−B)(DU)(DV)]`. For `S=UV`, digit `j<d−1` is `bS_j−S_(j−1)`.
Writing `h=d−1`, `C=U_hV_0+U_0V_h`, the top digit is
`bC+(b/t)[b(S_h−C)−S_(h−1)]`. Every coefficient is integral
because `t` divides `b`. The exact archive confirms the identity
on 512 pairs of centered word vectors and checks the residue after
rounding from a numerator modulo `2^128`. The half-open nearest
word rule commutes with adding a multiple of `2^128` to the
numerator because it only adds a multiple of `2^64` to the
rounded quotient. This identity compares the same representative
choice in both arms. A greedy lift and a lift of individually
centered torus coordinates can select different representatives.
[B113 frozen product](../batches/113-coordinate-product.md) · [Exact archive](../../benchmarks/batch-111-guarded-lift-exact.json)

Likewise, a shorter target modulus multiplied by a known radix
power has a representative-safe embedding. If `p'=p/b^r`, then
inserting `r` all-zero low coordinate planes commutes with `L`
and implements multiplication by `b^r` on decoded residues.
The top radix stays `t`. Input lattice changes map to the larger
lattice, and the existing error polynomial is shifted without
magnitude amplification. The oracle checks this on 672 instances.
For the frozen cubic's shifts at exponents `27,18,9,0`, base
`2^9` gives exact term modulus widths `32,41,50,59`. This is an
exact alternative to treating discarded planes as if they were
still a full-width ciphertext. Allocations, evaluation keys,
relayout and the complete sum still need a paid implementation.

## Prepared scalar GGSW controls

The fixed balanced gap digits act by the integer polynomial
`g0+g1 B`. That product is well defined on the lattice coset.
Multiplication by `B` maps each low lattice column to the next
column and maps the penultimate column to `b/t` times the final
column. The top column maps to zero. The independent oracle
checks the coordinate identity on 512 instances. Because the
gap digits are scalars in the negacyclic ring, their ideal
products at `X^0` have no contribution from other `X` coefficients.
This gives interleaved lookup planes a different selected-coefficient
contract from an affine-by-affine polynomial product. General output
reuse still requires the other coefficients or a priced projection.
[B114 prepared gap control](../batches/114-asymmetric-digit-product.md)

For a `k`-plane coefficient, the deterministic error in this
exact plaintext operation is `−m/b^k` times `g0 B^k+g1 B^(k+1)`,
with high degrees projected out. At radix `2^10`, the B109
draw 1 row for tokens `[490,505]`, head 3, has `m=−2335` and
`g=g0=−315`. At two planes its residual is `−735525/1048576`,
which rounds to minus one and changes the result by `−2^20`.
This failure precedes external-product noise. A conservative
envelope from every integer gap between `−9386` and `9386` and
the admissible address cells has `|a3*g0|≤971360` and
`|a3*g1|≤1784` at this radix. For radix `2^15`, it gives
`|a3*g0|≤1334368` and `g1=0`. The deterministic error bounds
for `(b,k)=(2^15,2)` and `(2^10,3)` are then `0.001243` and
`0.000905` rounded upward. The prepared GGSW noise, gadget
rounding and cross-workload key exposure remain separate.
[Exact archive](../../benchmarks/batch-111-guarded-lift-exact.json)

## Encrypted experiment replay

Reviewed the stored receipts and verified their local executable
fingerprints. These checks use the reported lookup phases, residuals
and counts. They do not rerun the timed kernels or reconstruct the
unreleased masks and secrets.

- **B111 lookup.** Independent integer reconstruction from the
  reported torus phase errors agrees with all 256 selected
  prefix reads. Across 16 source inputs in two draws, the maximum
  reported address displacement is seven. Each clean full or
  guarded prefix decodes the intended whole ring. For the
  interleaved layout each tested full or guarded prefix decodes
  the requested coefficient zero and has a wrong coefficient
  elsewhere on all 16 inputs at either radix. Negacyclic parity
  explains why the requested coefficient can remain correct
  while the clean full-ring contract fails. [B111 protocol](../batches/111-digit-lookup.md)
- **B112 affine product.** Recomputing each rounded correction
  from the exact signed residual numerators at denominator
  `2^128` agrees with all 40 reported product reads. Every
  selected product fails. All sampled guarded and full-window
  input pairs decode at the selected coefficient, so increasing
  the guard cannot by itself address this measured failure.
  Noise along the actual chosen phase lifts remains relevant
  even when the intentional omitted tail is absent. The NTT
  product and its trusted read have different cost bounds from
  a ready output under the original affine secret.
  [B112 raw receipt](../../benchmarks/batch-112-digit-product-raw.json)
- **B113 fused coordinates.** The final receipt has matching
  synthetic rounded words on all 32 pairs. At radix bits 10 and
  word bits 48/64 the median paired fused/direct CPU ratios are
  `0.774715` and `0.835588`. At radix bits 15 they are
  `0.514767` and `0.880989`. The 15/48 comparison uses three
  versus two NTT primes. The other comparisons have equal
  prime counts. The generator's actual width is 61 bits.
  Using this width can affect the prime counts relative to a
  59-bit cap, especially at 10/48. The actual real lookup checks
  fail in all four profiles. A speed result for the exact word
  kernel does not qualify either word precision for this decoded
  product. [B113 timing receipt](../../benchmarks/batch-113-coordinate-product-timing.json) · [B113 lookup receipt](../../benchmarks/batch-113-coordinate-product-lookup.json)
- **B114 prepared GGSW.** Rebuilding the two balanced digit
  actions and adding the stored torus residuals agrees with all
  32 measured selected products. At radix `2^10`, the four-plane
  and full six-plane layouts pass all four sampled whole-ring
  products. The two-plane layout passes four selected coefficients
  and only two whole-ring checks. This finite observation is
  consistent with the independent two-plane counterexample.
  At radix `2^15`, the guarded and full layouts each pass only
  three of four selected products and two whole-ring checks.
  This path requires prepared GGSW values and uses a different
  noise and exposure contract from B112.
  [B114 raw receipt](../../benchmarks/batch-114-asymmetric-digit-product-raw.json)
- **B115 paired tiles.** Independent reconstruction of the
  signed Laurent rotation from the published table agrees on
  the wanted scalar and the expected count of nonzero odd
  coefficients. The quotient relation `X^N=−1` changes the
  sign of the `X^0` term moved to `X^(N−1)` by `X^−1`.
  All 32 arm readings report exact intended ring outputs and
  matching even results. The guarded arms use eight external
  products, computed as two legs times four source planes.
  The full arms use eleven. The median paired lookup CPU
  ratios are `0.499709` at four planes and `0.499466` at six.
  These two windows measure the same first Horner step with
  prepared gap digits, with separate and paired lookup
  layouts. The timings exclude contemporaneous server
  generation of those digits and all subsequent work.
  [B115 protocol](../batches/115-paired-horner-step.md)
- **B116 prepared cubic.** Folding the signed table and decoding
  the reported torus vectors independently reproduces all 64
  requested reads across both draws, including the 16 input
  tiles. The whole-ring counts pass `8/8 → 2/8 → 0/8` for
  repeated Horner and `8/8 → 8/8 → 8/8` with prepared powers.
  The final Horner stages each have 1,024 wrong even coefficients.
  At the extreme gap `−9728`, four balanced radix-1024 digits
  cover `−550293209600` to `549218418175`. The cube is
  `−920599396352`, so the fixed bank correctly uses five cube
  digits. The tested prepared arm uses 44 external products and
  1,966,400 prepared bytes per head. Its median product CPU is
  3.3595 ms against 2.5645 ms for the failed 33-product control.
  Both use the same shared lookup at 304.472 ms median CPU.
  [B116 raw receipt](../../benchmarks/batch-116-prepared-cubic-raw.json)
- **B117 guarded cubic.** Direct integer replay of the signed LUT
  and both torus outputs agrees with all 24 coefficient-zero
  reads. Each arm passes all 12 even-output and address gates.
  The guarded outputs accumulate 4,096 odd mismatches against
  their full intended ring references. The full arm has none.
  Each pair shares its input ciphertext, blind-rotation bank,
  and realized prepared power digits. Reducing the
  cutoff from `(6,6)` to `(5,4)` takes blind rotations from 11 to
  8 and external products from 44 to 37. Median diagnostic lookup
  plus product CPU is 308.755 ms full and 225.024 ms guarded.
  The median paired guarded/full ratio is `0.728753`. The bank
  sizes are identical at 123,863,080 source-key bytes and
  1,966,400 prepared power bytes per head. The observed cut ends
  before the encrypted value product and uses two key draws.
  [B117 raw receipt](../../benchmarks/batch-117-guarded-cubic-raw.json)

## Exact scope of the guarded cubic

For a cutoff `k`, the noiseless tail of a scaled coefficient `m`
is `−mB^k/b^k` in the digit polynomial. Each prepared power acts
by its balanced digit polynomial modulo `B⁶`. On the even
positions at `(5,4)`, this confines the tail to digit 4 (weighted
high block) and digit 5 (weighted low block and the first shift
of the high block). Exact signed arithmetic over every folded
table row and all six frozen gaps gives a maximum of `1/128`
at any digit. The sum of absolute contributions across both
blocks gives the looser bound `545474629/68719476736`.
These bounds cover the intentional omissions before lookup,
external-product, and rounding noise.

Two actual reached addresses reject the next smaller contiguous
cutoffs in the same six-plane contract. At `model:259:421:2`,
address 579 and `G=9228`, the even target `2^43` vanishes
at cutoff `(4,4)` before encryption error. At
`model:416:457:1`, address −118 and `G=−1869`, cutoff `(5,3)`
adds the erroneous residue `−1100585369600`. These are
noiseless tests on the original integer target.
[Exact archive](../../benchmarks/batch-111-guarded-lift-exact.json)

Even grading alone does not provide featurewise scalar
multiplication. For the observed `G=59`, address 1 witness,
all 1,024 even coefficients of the clear cubic polynomial
`F` are nonzero modulo `2^59`. Ordinary multiplication of
an even-monomial value vector by `F` introduces a nonzero
cross term at each different retained output position. For
example, for a value polynomial `X²`, the scalar-at-zero
contract gives zero at `X^0`. The ring product `F X²` gives
`506200431352` there through negative wrap. This rules out
that uncancelled multiplication and direct read on the
current layout. Feature mixing needs a priced extraction,
a different placement, or a cancellation operator.
[B116 witness](../../benchmarks/batch-116-prepared-cubic-raw.json) · [Exact archive](../../benchmarks/batch-111-guarded-lift-exact.json)

Reproduction from the Mollu root using the Python standard library.

```sh
python3 -m experiments.stories_guarded_lift --verify
```
