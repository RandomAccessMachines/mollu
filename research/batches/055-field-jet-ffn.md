# Batch 055 exact field contraction for a gated block

Frozen on 2026-12-03 KST before executing the encrypted
trial. Replace the finite imaginary step of the preceding
CKKS batches with a first-coefficient projection over the
plaintext field of BGV. Test exact execution on a deterministic
three-input, four-hidden, three-output gated block. Use the
payload and three independent keys declared in the Go fixture.
Stop at exactness and geometry for this batch. Timed claims
require a passing integer model and a real workload.
[Encrypted comparison](../../experiments/quantized/stories_ffn_field_jet_test.go)

## Identity and failure witness

For a field `K`, a primitive order-`m` root `ζ`, and
`m ≠ 0` in `K`, the linear functional

```text
(1/m) ∑_{j=0}^{m-1} ζ^(-j) F(G + ζ^j U)
```

keeps terms whose degree in the auxiliary variable is 1
modulo m. In the binomial expansion each term of auxiliary
degree k is multiplied by `(1/m) ∑ ζ^(j(k−1))`. If
`k ≡ 1 mod m`, all summands are 1. Otherwise multiplying
the sum by the nonzero field element `ζ^(k−1)−1` gives
zero by telescoping. Thus at degree nine, m=16 recovers
the exact first coefficient `U F'(G)`. At m=8 it also
keeps the degree-nine coefficient `F_9 U^9`. Freeze
`F=3x+2x²+2x³−2x⁵+2x⁷+2x⁹`; at `G=0,U=1`, m=8
gives 5 while the intended output is 3.

A universal linear projection from at most eight nonzero
evaluation nodes cannot recover the first coefficient of
every polynomial of degree at most nine. For nodes `z_i`
use the witness `x ∏(x−z_i)`, which vanishes at the nodes
but has a nonzero first coefficient. If a node is zero,
`∏(x−z_i)` itself is a witness. The same moment obstruction
applies to this fixed degree-nine F for unrestricted G and U
over the chosen field. Its nonzero ninth-degree coefficient
and nonzero binomial factors force every moment via the
distinct monomials `G^(9−k)U^k`. The polynomial identities
are determined by their values over this field since their
degrees in each variable are smaller than its order. This
is a restriction on evaluation-only linear extraction.

## Packed trial and stop rule

Use Lattigo v6.2.0 standard BGV with `N=1024`, `T=12289`,
Q bit requests 55, 50, 50, 50, 50 and one 55-bit P prime.
Use two batched rows, eight examples per row, four padded
features, and 16 contiguous direction slots per feature
and example in the field arm. The control uses one direction
and repeats its shorter tile by construction. The field arm
combines gate and up weights in one plaintext diagonal
map. It applies the public down map with weight
`ζ^(-j)/16` at direction j. Four rotate-adds across
columns 1, 2, 4 and 8 then obtain the full weighted sum
at the first direction of every output group. Add the
down bias after summing. Return the first direction per
group, with its other directions available as public-model
functions of the requester-owned input. Continuation that
needs a different canonical layout must charge its own
projection or masking.

The separated BGV control hoists the two independent
affine maps and computes the same `P(G)U` with `P=F'`.
For `v=G²,w=v²`, use
`P(G)=3+4G+6v+w(−10+14v+18w)` before multiplying by U.
The field arm uses
`F(Z)=Z(3+2v+w(−2+2v+2w))+2v` at `v=Z²,w=v²`.
Both paths need four relinearized ciphertext products,
depth four, and four rescales. The linear transforms use
public bias vectors and BSGS diagonals with capped keys.
Check every designated output against exact clear integer
modular arithmetic across three keys. Record each path's
diagonal counts, actual key cap union, serialized sizes and
output level. Preserve a precision or metadata failure as
a falsification of the chosen backend profile. The toy
parameters carry unestimated security.

### One wider-Q diagnostic

After resolving scalar destination metadata, the original
five-limb run passed its separated activation and failed
the level-zero down map. In one recorded draw the centered
encoded-message phase residual grew from log2 infinity
norm 29.61 to 47.41, past the simple 40.4-bit coefficient
headroom at the terminal Q prime for this T. Before running
the diagnostic, freeze one extension by an additional
50-bit Q prime. Preserve the original Q prefix, P, T,
affine maps and four standard rescales. Test level-one
output in both arms. Stop on its exactness gate. The extra
limb is charged in the measured shape.

At a real width-32 Stories260K block with 256 padded hidden
feature positions, 16 directions require 131,072 slots.
Even using both BGV rows at N=16384 needs eight ciphertexts
per plaintext prime. The separated real layout fits in one.
Counting only 172 logical features and nine evaluations
would still require at least four ciphertexts in a
literal simultaneous-slot layout. These occupancy
calculations precede independent output range, CRT lane and
cryptographic modulus choices.

## Observed encrypted result

The implementation now allocates scalar operation destinations
with the input scale. In the first implementation, scalar
`MulNew` and `AddNew` reset that scale to its default.
Checking the weighted sum of the square and fourth power
isolated the metadata error. The two branches and every
nonlinear stage passed after the correction.
[Lattigo scalar operation source](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go) ·
[Lattigo unary metadata initialization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator.go)

On five Q limbs, both corrected arms first failed at the
level-zero down map on each of three keys. The separated
arm's measured centered log2 phase-residual infinity norm
at that stage was 46.61–48.69 and the field arm's was
51.53–54.00. Those are sampled diagnostic quantities.
On six Q limbs, all prescribed intermediate and final
residues matched on all three keys. Both used degree one
and output level one. The field arm replaced two input
maps with one and used four additional rotate-adds after
the down map. Both used four ciphertext products.
[Short-Q failure](../../benchmarks/batch-055-field-jet-short-q-failure.txt) ·
[Passing BGV receipt](../../benchmarks/batch-055-field-jet-bgv.json)

| Six-Q shape | Separated | Field jet |
| --- | ---: | ---: |
| Input plaintext diagonal maps | 2 | 1 |
| Prepared input and down diagonals | 12 | 8 |
| Serialized evaluation bank | 2,067,366 B | 2,461,510 B |
| Serialized request | 98,702 B | 98,702 B |
| Serialized reply | 33,102 B | 33,102 B |

These are toy geometry results. At the real width and
three qualifying plaintext residues in the fixed Q0
screen, the literal field layout needs 24 simultaneous
nonlinear ciphertexts. Its directly packed request alone
contains at least 6,291,456 raw coefficient bytes even
with one Q limb. A server fanout can change the wire
count and must charge the extra transformations. This
geometry favors sparse-occupancy follow-ups over a
literal saturated layout. [Fixed-point screen](../../benchmarks/batch-055-stories-ffn-exact-basis.json)

The default test executes the six-limb trial with the
original prefix and P. The five-limb command reproduces
the recorded failing profile outside the default gate.

```sh
(cd experiments/quantized && GOMAXPROCS=2 \
  go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch055FieldJet(Algebra|BGV)$')
(cd experiments/quantized && GOMAXPROCS=2 MOLLU_FIELD_JET_SHORT_Q=1 \
  MOLLU_FIELD_JET_NOISE_DIAGNOSTIC=1 \
  go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch055FieldJetBGV$')
```

## Two-direction alternative

Over `Z/(p²)` for odd prime p, each power of the step
`pU` beyond the first vanishes. The exact finite
difference `F(G+pU)−F(G−pU)` is `2pU F'(G)`.
Dividing the canonical residue by p and multiplying by
`2^(-1) mod p` recovers the exact mod-p first coefficient.
Test this exhaustively at p=17 and test whether the pinned
BGV constructor accepts the composite batching modulus.
This construction uses two directions and recovers only a
mod-p result from a modulus of p². With the stock
plaintext-modulus ceiling `T ≤ Q[0]`, a first ciphertext
modulus near 2^47 permits a recovery prime below 2^24. A custom composite-ring
backend would require separate correctness and noise evidence.

### Bounded HElib follow-up

The reachable test in HElib v2.3.0 uses a BGV context with
`m=2048`, `p=12289`, `r=2`, a requested 305-bit chain
and two key-switching columns. Check the actual slot and
prime sets. Put both signs of each query on opposite
halves of an even slot dimension. Apply one half-cycle
rotation that exchanges all sign pairs everywhere before
subtraction. This makes the entire difference polynomial
zero modulo p. An adjacent-slot rotation would mix a
negative lane with the next query's positive lane. At
`G_0=0,G_1=1,U_0=U_1=1`, that stray difference reduces
to `−9 mod p` for the frozen integral. Checking only the
designated output lanes would miss the precondition.

Evaluate the same four-product integral and the bias-free
down map before subtracting signs. Then exercise
`Ctxt::divideByP()`, which multiplies components by the
inverse of p at the active ciphertext basis and lowers
the plaintext space. Finish with the inverse of two
modulo p and the public down bias. Test every slot's
divisibility before division in a local correctness check,
and verify the result at every designated output. Charge
the sign exchange, key and serialized cost. Compare the
same payload against the separate mod-p BGV circuit at
an observed basis before extrapolating. This describes one
future test. Its runtime, noise and related-key security
remain open.
[Pinned HElib prime-power context](https://github.com/homenc/HElib/blob/v2.3.0/include/helib/Context.h#L1033) ·
[Pinned HElib ciphertext division](https://github.com/homenc/HElib/blob/v2.3.0/src/Ctxt.cpp#L2231)

[Pollard, finite-field Fourier transforms](https://luca-giuzzi.unibs.it/corsi/Support/papers-cryptography/2004932.pdf) ·
[Smart–Vercauteren, homomorphic SIMD](https://eprint.iacr.org/2011/133) ·
[Gentry–Halevi–Smart, BGV SIMD circuits](https://eprint.iacr.org/2012/099)

The algebraic ingredients are established. The proposed
homomorphic arrangement and comparison keep provisional
novelty pending a closer layout-level prior-art review.
